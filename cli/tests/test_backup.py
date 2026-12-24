"""corner backup and restore (T-042), with real SQLite databases and folders."""
import contextlib
import fcntl
import io
import json
import os
import re
import shutil
import sqlite3
import tarfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from corner import REPO_ROOT, backup, cli, nightly
from corner.doctor import GB, Finding
from corner.errors import CornerError
from corner.modules import load_module, scan
from corner.site import load_site

from .helpers import TempTree

NOW = datetime(2026, 12, 24, 4, 15, tzinfo=timezone.utc)
usage = lambda free: (lambda path: shutil._ntuple_diskusage(1000 * GB, 0, int(free * GB)))


class Base(TempTree):
    def setUp(self):
        super().setUp()
        self.data = self.root / "data"
        self.site_path = self.site("[modules.web]\n")
        self.module("web", '''
            [backup]
            folders = ["apps/web"]
            skip = ["apps/web/logs", "apps/web/logs.db"]
            stays = ["apps/web/covers", "apps/web/secret.key"]
        ''', compose=False)
        self.write("data/.env", "CORNER_X='very-secret'\n")
        self.write("data/apps/web/config.xml", "<v>1</v>\n")
        self.write("data/apps/web/logs/web.txt", "log")
        self.write("data/apps/web/covers/a/1.jpg", "poster")
        self.write("data/apps/web/secret.key", "session-secret")
        self.write("data/apps/other/x", "no module names this folder")
        self.write("data/modules/plug/module.toml", "installed plugin")
        self.write("data/modules/.previous/plug/module.toml", "older copy")
        self.open = []
        self.db = self.database("web.db")
        self.database("logs.db")
        self.said = []

    def tearDown(self):
        for conn in self.open:
            conn.close()
        super().tearDown()

    def database(self, name):
        """A WAL database its app keeps open, with rows not yet in the main file."""
        conn = sqlite3.connect(self.data / "apps/web" / name)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE seen(title TEXT)")
        conn.execute("INSERT INTO seen VALUES ('one')")
        conn.commit()
        self.open.append(conn)
        return conn

    def close_apps(self):
        while self.open:
            self.open.pop().close()

    def modules(self):
        return list(scan([self.mods])[0].values())

    def make(self, now=NOW, **kw):
        kw.setdefault("usage", usage(400))
        return backup.make(load_site(self.site_path), self.modules(), now=now, say=self.said.append, **kw)

    def names(self, archive):
        with tarfile.open(archive) as tar:
            return set(tar.getnames())

    def restore(self, archive, now=NOW + timedelta(hours=1), **kw):
        kw.setdefault("stop", self.close_apps)
        kw.setdefault("confirm", lambda: True)
        kw.setdefault("usage", usage(400))
        return backup.restore(load_site(self.site_path), archive, now=now, say=self.said.append, **kw)

    def undo(self, now=NOW + timedelta(hours=2)):
        return backup.undo(load_site(self.site_path), stop=self.close_apps, confirm=lambda: True, now=now,
                           say=self.said.append)

    def titles(self):
        with contextlib.closing(sqlite3.connect(self.data / "apps/web/web.db")) as conn:
            return [r[0] for r in conn.execute("SELECT title FROM seen")]

    def temp_left(self):
        return list((self.data / "backups").glob(".tmp-*"))


class MakeTests(Base):
    def test_what_goes_in_and_what_stays_out(self):
        archive = self.make()
        self.assertRegex(archive.name, r"^manual-2026-12-24_\d{6}\.tar\.gz$")
        names = self.names(archive)
        for want in ("manifest.json", "site.toml", "apps/web/config.xml", "apps/web/web.db", "modules/plug/module.toml"):
            self.assertIn(want, names)
        for no in names:
            self.assertNotRegex(no, r"logs|covers|secret|\.env|-wal|-shm|other|\.previous")
        raw = b""
        with tarfile.open(archive) as tar:
            for m in tar.getmembers():
                raw += tar.extractfile(m).read() if m.isreg() else b""
        self.assertNotIn(b"very-secret", raw)
        self.assertNotIn(b"session-secret", raw)

    def test_owner_only(self):
        archive = self.make()
        self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
        self.assertEqual(archive.parent.stat().st_mode & 0o777, 0o700)

    def test_a_database_in_use_is_copied_whole_with_only_finished_writes(self):
        self.db.execute("INSERT INTO seen VALUES ('two')")
        self.db.commit()
        self.db.execute("INSERT INTO seen VALUES ('half')")   # not committed while the copy is made
        archive = self.make()
        self.db.commit()
        with tarfile.open(archive) as tar:
            (self.root / "copy.db").write_bytes(tar.extractfile("apps/web/web.db").read())
        with contextlib.closing(sqlite3.connect(self.root / "copy.db")) as conn:
            self.assertEqual([r[0] for r in conn.execute("SELECT title FROM seen")], ["one", "two"])

    def test_a_damaged_database_saves_nothing_and_keeps_the_older_ones(self):
        first = self.make()
        self.close_apps()
        path = self.data / "apps/web/web.db"
        with contextlib.closing(sqlite3.connect(path)) as conn:
            conn.executemany("INSERT INTO seen VALUES (?)", [("x" * 500,)] * 200)
            conn.commit()
        blob = bytearray(path.read_bytes())
        blob[8192:16384] = b"\xff" * 8192
        path.write_bytes(blob)
        with self.assertRaises(CornerError) as ctx:
            self.make(now=NOW + timedelta(days=1))
        self.assertIn("web.db", ctx.exception.problems[0])
        self.assertIn("nothing was saved", ctx.exception.problems[0])
        self.assertEqual(list((self.data / "backups").glob("*.tar.gz")), [first])
        self.assertEqual(self.temp_left(), [])

    def test_rows_that_break_the_apps_own_rules_are_not_damage(self):
        self.db.execute("CREATE TABLE strict_ish(a TEXT)")
        self.db.execute("INSERT INTO strict_ish VALUES (NULL)")
        self.db.execute("PRAGMA writable_schema=ON")
        self.db.execute("UPDATE sqlite_master SET sql='CREATE TABLE strict_ish(a TEXT NOT NULL)' WHERE name='strict_ish'")
        self.db.commit()
        self.close_apps()
        with contextlib.closing(sqlite3.connect(self.data / "apps/web/web.db")) as conn:
            self.assertIn("NULL value in", conn.execute("PRAGMA integrity_check").fetchone()[0])
        self.assertTrue(self.make().is_file())

    def test_harmless_rows_dont_hide_damage_behind_them(self):
        """integrity_check stops at 100 rows by default. The index keeps the right
        number of entries: newer SQLite counts those first, before any row."""
        self.db.execute("CREATE TABLE a(x TEXT)")
        self.db.executemany("INSERT INTO a VALUES (?)", [(None,)] * 170)
        self.db.execute("CREATE INDEX a_x ON a(x)")
        self.db.commit()
        self.db.execute("PRAGMA writable_schema=ON")
        self.db.execute("UPDATE sqlite_master SET sql='CREATE TABLE a(x TEXT NOT NULL)' WHERE name='a'")
        index = self.db.execute("SELECT sql, rootpage FROM sqlite_master WHERE name='a_x'").fetchone()
        self.db.execute("DELETE FROM sqlite_master WHERE name='a_x'")
        self.db.commit()
        self.close_apps()
        path = self.data / "apps/web/web.db"
        with contextlib.closing(sqlite3.connect(path)) as conn:   # changes the index never hears about
            conn.execute("UPDATE a SET x = 'new' WHERE rowid > 150")
            conn.commit()
            conn.execute("PRAGMA writable_schema=ON")
            conn.execute("INSERT INTO sqlite_master VALUES ('index', 'a_x', 'a', ?, ?)", (index[1], index[0]))
            conn.commit()
        with contextlib.closing(sqlite3.connect(path)) as conn:
            first = [r[0] for r in conn.execute("PRAGMA integrity_check")]
            self.assertTrue(len(first) == 100 and all("NULL value" in r for r in first))
        with self.assertRaises(CornerError) as ctx:
            self.make()
        self.assertIn("damaged", ctx.exception.problems[0])

    def test_an_order_only_the_app_knows_is_a_note_not_an_error(self):
        self.db.create_collation("APPSORT", lambda a, b: (a > b) - (a < b))
        self.db.execute("CREATE INDEX i ON seen(title COLLATE APPSORT)")
        self.db.commit()
        archive = self.make()
        notes = backup.read_archive(archive)[0]["notes"]
        self.assertEqual(len(notes), 1)
        self.assertIn("not fully checked", notes[0])

    def test_a_database_that_stays_locked_gives_up(self):
        clock = iter([0, 10_000, 20_000])
        with self.assertRaises(CornerError) as ctx:
            backup.copy_database(self.data / "apps/web/web.db", self.root / "c.db", limit=60, clock=lambda: next(clock))
        self.assertIn("still locked", ctx.exception.problems[0])

    def test_links_are_left_out_and_said_so(self):
        (self.data / "apps/web/elsewhere").symlink_to("/etc")
        (self.data / "apps/web/one").symlink_to("/etc/hostname")
        archive = self.make()
        self.assertFalse({n for n in self.names(archive) if "elsewhere" in n or n.endswith("/one")})
        self.assertEqual(len(backup.read_archive(archive)[0]["notes"]), 2)

    @unittest.skipIf(os.getuid() == 0, "root reads everything")
    def test_a_file_that_cant_be_read_stops_the_backup(self):
        os.chmod(self.data / "apps/web/config.xml", 0)
        with self.assertRaises(CornerError) as ctx:
            self.make()
        self.assertIn("config.xml", ctx.exception.problems[0])

    def test_refuses_when_the_disk_would_get_too_full(self):
        with self.assertRaises(CornerError) as ctx:
            self.make(usage=usage(9))
        self.assertIn("min_free_gb", ctx.exception.problems[0])

    def test_one_at_a_time_and_leftovers_are_cleared(self):
        left = self.data / "backups" / ".tmp-old"
        left.mkdir(parents=True)
        with open(self.data / "backups" / ".lock", "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            with self.assertRaises(CornerError) as ctx:
                self.make()
            self.assertIn("another backup or restore", ctx.exception.problems[0])
        self.make()
        self.assertFalse(left.exists())


class RestoreTests(Base):
    def change(self):
        """What happened after the backup."""
        self.db.execute("INSERT INTO seen VALUES ('later')")
        self.db.commit()
        self.write("data/apps/web/config.xml", "<v>2</v>\n")
        self.write("data/apps/web/new.txt", "made after the backup")
        self.write("data/apps/web/covers/a/2.jpg", "poster fetched later")

    def test_round_trip_and_undo(self):
        archive = self.make()
        self.change()
        before = self.restore(archive)
        self.assertEqual(self.titles(), ["one"])
        self.assertEqual((self.data / "apps/web/config.xml").read_text(), "<v>1</v>\n")
        self.assertFalse((self.data / "apps/web/new.txt").exists())
        self.assertFalse((self.data / "apps/web/web.db-wal").exists())   # never the old one beside the new database
        # What stays on this machine is still there, and still in the replaced copy.
        for rel in ("covers/a/1.jpg", "covers/a/2.jpg", "secret.key"):
            self.assertTrue((self.data / "apps/web" / rel).is_file(), rel)
            self.assertTrue((before / "apps/web" / rel).is_file(), rel)
        self.assertEqual((self.data / ".env").read_text(), "CORNER_X='very-secret'\n")
        self.assertTrue((self.data / "apps/other/x").is_file())          # not in the backup: untouched
        self.assertEqual(self.temp_left(), [])

        self.undo()
        self.assertEqual(self.titles(), ["one", "later"])
        self.assertTrue((self.data / "apps/web/new.txt").is_file())
        self.assertFalse(before.exists())
        self.undo(now=NOW + timedelta(hours=3))                          # undo the undo
        self.assertEqual(self.titles(), ["one"])

    def test_onto_an_empty_data_folder_from_a_copied_file(self):
        archive = self.root / "usb.tar.gz"
        shutil.copy(self.make(), archive)
        text = self.site_path.read_text()
        self.close_apps()
        shutil.rmtree(self.data)
        self.write("data/site.toml", text)
        self.restore(backup.find(load_site(self.site_path), str(archive)))
        self.assertEqual(self.titles(), ["one"])
        self.assertTrue((self.data / "modules/plug/module.toml").is_file())
        self.undo()   # there was no apps/web: gone again
        self.assertFalse((self.data / "apps/web").exists())

    def test_no_means_nothing_changes(self):
        archive = self.make()
        self.change()
        stopped = []
        self.assertIsNone(self.restore(archive, confirm=lambda: False, stop=lambda: stopped.append(1)))
        self.assertEqual((stopped, (self.data / "apps/web/config.xml").read_text()), ([], "<v>2</v>\n"))

    def test_a_cut_off_archive_is_refused_before_anything_stops(self):
        archive = self.make()
        blob = archive.read_bytes()
        for broken in (blob[:-20], blob[:len(blob) // 2], b"not a backup"):
            archive.write_bytes(broken)
            stopped = []
            with self.assertRaises(CornerError):
                self.restore(archive, stop=lambda: stopped.append(1))
            self.assertEqual(stopped, [])
        self.assertIsNone(backup.listing(load_site(self.site_path))[0]["manifest"])

    def test_one_changed_byte_anywhere_is_found(self):
        archive = self.make()
        blob = archive.read_bytes()
        for at in range(20, len(blob), max(1, len(blob) // 60)):   # past gzip's own header
            changed = bytearray(blob)
            changed[at] ^= 0x10
            archive.write_bytes(changed)
            with self.assertRaises(CornerError, msg=f"byte {at} of {len(blob)}"):
                backup.read_archive(archive)

    def test_a_failed_move_takes_the_others_back(self):
        archive = self.make()
        self.change()
        real, calls = os.rename, []

        def rename(src, dst):
            calls.append(dst)
            if len(calls) == 6:   # after site.toml and the plugins, in the middle of apps/web
                raise OSError(28, "No space left on device")
            real(src, dst)
        with mock.patch.object(backup.os, "rename", rename), self.assertRaises(CornerError) as ctx:
            self.restore(archive)
        self.assertIn("everything is as it was", ctx.exception.problems[0])
        self.assertEqual(self.titles(), ["one", "later"])
        self.assertTrue((self.data / "modules/plug/module.toml").is_file())
        self.assertTrue(self.site_path.is_file())
        with self.assertRaises(CornerError):   # nothing to undo
            self.undo()

    def test_a_restore_cut_off_halfway_can_be_undone(self):
        archive = self.make()
        self.change()

        def die(*args, **kw):
            raise KeyboardInterrupt
        with mock.patch.object(backup, "_keep_here", die), self.assertRaises(KeyboardInterrupt):
            self.restore(archive)   # apps/web is swapped; its posters aren't back yet
        self.undo()
        self.assertEqual(self.titles(), ["one", "later"])
        self.assertTrue((self.data / "apps/web/covers/a/2.jpg").is_file())

    def test_a_site_file_on_another_disk_still_goes_both_ways(self):
        archive = self.make()
        self.change()
        self.site_path.write_text(self.site_path.read_text() + "# edited later\n")
        real = os.rename

        def rename(src, dst):
            if "site.toml" in (Path(src).name, Path(dst).name):
                raise OSError(18, "Invalid cross-device link")
            real(src, dst)
        with mock.patch.object(backup.os, "rename", rename):
            self.restore(archive)
            self.assertNotIn("edited later", self.site_path.read_text())
            self.undo()
        self.assertIn("edited later", self.site_path.read_text())

    def test_an_app_folder_on_another_disk_is_refused_before_anything_stops(self):
        archive, stopped = self.make(), []
        with mock.patch.object(backup.os.path, "ismount", lambda p: str(p).endswith("apps/web")):
            with self.assertRaises(CornerError) as ctx:
                self.restore(archive, stop=lambda: stopped.append(1))
        self.assertIn("another disk", ctx.exception.problems[0])
        self.assertEqual(stopped, [])

    def test_another_installs_data_folder_is_refused(self):
        archive = self.make()
        self.site_path.write_text(self.site_path.read_text().replace(str(self.data), str(self.root / "else")))
        (self.root / "else").mkdir()
        with self.assertRaises(CornerError) as ctx:
            self.restore(archive)
        self.assertIn("data folder", ctx.exception.problems[0])

    def test_archives_that_reach_outside_are_refused(self):
        def archive(members, entries=({"path": "apps/web", "bytes": 1},)):
            path = self.root / "evil.tar.gz"
            with tarfile.open(path, "w:gz") as tar:
                text = json.dumps({"schema": 1, "made": NOW.isoformat(), "entries": list(entries), "notes": []}).encode()
                backup._add_bytes(tar, "manifest.json", io.BytesIO(text), len(text), 0o600, 0)
                for info in members:
                    tar.addfile(info, io.BytesIO(b""))
            return path
        link = tarfile.TarInfo("apps/web/l")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc"
        for member in (tarfile.TarInfo("apps/web/../../x"), tarfile.TarInfo("/etc/x"), tarfile.TarInfo(".env"),
                       tarfile.TarInfo("apps/other/x"), link):
            with self.assertRaises(CornerError, msg=member.name):
                self.restore(archive([member]))
        for path in ("../x", "/etc", ".env", "backups", "apps", "apps/..", "apps/web/../../x"):
            with self.assertRaises(CornerError, msg=path):
                self.restore(archive([], [{"path": path}]))
        with self.assertRaises(CornerError):   # one inside the other
            self.restore(archive([], [{"path": "apps/web"}, {"path": "apps/web/x"}]))


class KeepTests(Base):
    def test_daily_and_weekly(self):
        noon = datetime(2026, 12, 24, 12).astimezone()   # local: days and weeks are the owner's
        times = [noon - timedelta(days=n) for n in range(60)]
        keep = sorted(backup.to_keep(times, 7, 4), reverse=True)
        self.assertEqual(keep[:7], times[:7])
        self.assertEqual([t.isocalendar()[1] for t in keep[7:]], [50, 49])   # weeks 52 and 51 are in the daily ones
        self.assertEqual(backup.to_keep([times[40], times[59]], 7, 4), {times[40], times[59]})  # off for a month

    def test_prune_removes_only_nightly_ones(self):
        for day in range(4):
            self.make(now=NOW + timedelta(days=day), kind="nightly")
        by_hand = self.make(now=NOW - timedelta(days=300))
        broken = self.data / "backups" / "nightly-2020-01-01_000000.tar.gz"
        broken.write_bytes(b"?")
        backup.prune(load_site(self.site_path), 2, 0, say=self.said.append)
        left = sorted(p.name for p in (self.data / "backups").glob("*.tar.gz"))
        self.assertEqual(len(left), 4)
        self.assertIn(by_hand.name, left)
        self.assertIn(broken.name, left)

    def test_checks_and_list(self):
        site = load_site(self.site_path)
        fine = Finding("ok", "nightly")
        self.assertIn("no backup yet", backup.checks(site, fine)[0].message)
        self.make()
        levels = [f.level for f in backup.checks(site, fine, now=NOW + timedelta(hours=5))]
        self.assertEqual(levels, ["ok", "ok", "warn"])   # the last: only on this machine
        old = backup.checks(site, fine, now=NOW + timedelta(hours=49))[0]
        self.assertEqual(old.level, "warn")
        self.assertIn("49 h ago", old.message)
        backup.print_list(site, say=self.said.append)
        self.assertTrue(any(line.startswith("manual-2026-12-24_") for line in self.said))

    def test_status_for_the_hub(self):
        site = load_site(self.site_path)
        backup.write_status(site, True)                    # not rendered yet: no hub folder made
        self.assertFalse((self.data / "hub").exists())
        self.write("data/hub/hub.json", "{}")
        backup.write_status(site, False)
        read = lambda: json.loads((self.data / "hub/backups.json").read_text())
        self.assertEqual(read(), {"schema": 1, "count": 0, "nightly": False, "elsewhere": False, "last": None})
        self.make()
        backup.write_status(site, True)
        self.assertEqual((read()["count"], read()["last"]["made"]), (1, "2026-12-24T04:15:00+00:00"))


class NightlyTests(Base):
    def run_apply(self, wanted=True, answers=None):
        calls = []

        def runner(cmd, capture=True):
            calls.append(cmd[cmd.index("--user") + 1:])
            return (answers or {}).get(cmd[cmd.index("--user") + 1], 0), ""
        self.said.clear()
        nightly.apply(load_site(self.site_path), wanted, runner, say=self.said.append)
        return calls

    def allow(self):
        (self.linger / nightly.getpass.getuser()).touch()

    def test_without_lingering_it_gives_the_command_and_writes_nothing(self):
        self.assertEqual(self.run_apply(), [])
        self.assertIn("sudo loginctl enable-linger", self.said[0])
        self.assertFalse(self.units.exists())

    def test_on_then_unchanged_then_off(self):
        self.allow()
        self.assertEqual(self.run_apply()[-1], ["enable", "--now", "corner-backup.timer"])
        self.assertIn("OnCalendar=*-*-* 04:15:00", (self.units / "corner-backup.timer").read_text())
        self.assertEqual(self.run_apply(), [["is-active", "corner-backup.timer"]])
        self.assertEqual(self.said, [])
        self.run_apply(wanted=False)
        self.assertEqual(list(self.units.iterdir()), [])

    def test_a_failure_is_a_warning_and_leaves_nothing_behind(self):
        self.allow()
        self.run_apply(answers={"enable": 1})
        self.assertTrue(self.said[0].startswith("warn:"))
        self.assertEqual(list(self.units.iterdir()), [])

    def test_a_renamed_project_takes_its_old_timer_away(self):
        self.allow()
        self.run_apply()
        other = self.units / "corner-backup-neighbour.service"
        other.write_text('ExecStart="corner" "backup" "--site" "/elsewhere/site.toml"\n')
        self.site_path.write_text(self.site_path.read_text().replace("[site]\n", '[site]\ncompose_project = "home"\n'))
        self.assertIn(["disable", "--now", "corner-backup.timer"], self.run_apply())
        self.assertEqual(sorted(p.name for p in self.units.iterdir()),
                         ["corner-backup-home.service", "corner-backup-home.timer", other.name])

    def test_words_are_taken_literally_by_systemd(self):
        self.assertEqual(nightly._quote('/a b/100%/$x"'), '"/a b/100%%/$$x\\""')

    def test_doctors_line(self):
        site = load_site(self.site_path)
        answers = {"is-active": 0, "is-failed": 1}
        check = lambda wanted=True: nightly.check(site, wanted, lambda cmd, capture=True: (answers[cmd[4]], ""))
        self.assertEqual(check(False).level, "ok")
        self.assertIn("enable-linger", check().message)
        self.allow()
        self.assertIn("run corner up", check().message)
        self.run_apply()
        self.assertEqual(check().level, "ok")
        answers["is-failed"] = 0
        self.assertIn("journalctl", check().message)


class CommandTests(Base):
    def corner(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([*args, "--site", str(self.site_path)])
        return code, out.getvalue(), err.getvalue()

    def setUp(self):
        super().setUp()
        self.site_path.write_text(self.site_path.read_text() + "[core]\nmin_free_gb = 1\n")

    def test_backup_list_restore(self):
        code, out, err = self.corner("backup")
        self.assertEqual(code, 0, err)
        name = re.search(r"(manual-\S+)\.tar\.gz", out).group(1)
        self.assertIn(name, self.corner("backup", "--list")[1])
        self.write("data/apps/web/config.xml", "<v>2</v>\n")
        with mock.patch.object(cli.up_mod, "up") as up:
            code, out, err = self.corner("restore", name)   # no terminal to ask in
            self.assertEqual((code, up.called), (1, False))
            self.assertIn("--yes", err)
            self.close_apps()
            code, out, err = self.corner("restore", name, "--yes")
            self.assertEqual((code, up.called), (0, True), err)
        self.assertEqual((self.data / "apps/web/config.xml").read_text(), "<v>1</v>\n")

    def test_restore_repairs_a_broken_or_missing_site_file(self):
        good = self.site_path.read_text()
        name = re.search(r"(manual-\S+)\.tar\.gz", self.corner("backup")[1]).group(1)
        self.close_apps()
        for broken in (good.replace("min_free_gb = 1", 'min_free_gb = "lots"'), "not toml [", None):
            self.site_path.unlink()
            if broken:
                self.site_path.write_text(broken)
            with mock.patch.object(cli.up_mod, "up") as up, mock.patch.object(backup, "_begin", self.begin_later()):
                code, _, err = self.corner("restore", name, "--yes")
            self.assertEqual((code, up.called), (0, True), err)
            self.assertEqual(self.site_path.read_text(), good)

    def begin_later(self):
        """Restores in the same second would want the same folder name."""
        self.later = getattr(self, "later", 0) + 1
        real, extra = backup._begin, timedelta(seconds=self.later)
        return lambda folder, entries, restored, site, now: real(folder, entries, restored, site, now + extra)

    def test_nightly_makes_room_first_when_fewer_are_kept(self):
        for day in range(1, 6):
            self.make(now=NOW - timedelta(days=day), kind="nightly")
        self.site_path.write_text(self.site_path.read_text() + "backup_daily = 1\nbackup_weekly = 0\n")
        with mock.patch.object(backup, "make", side_effect=CornerError("not enough room")):
            self.assertEqual(self.corner("backup", "--nightly")[0], 1)
        left = [b["name"] for b in backup.listing(load_site(self.site_path))]
        self.assertEqual(len(left), 1)
        self.assertTrue(left[0].startswith("nightly-2026-12-23"))

    def test_restore_needs_a_name_or_undo(self):
        self.assertEqual(self.corner("restore")[0], 1)
        self.assertEqual(self.corner("restore", "x", "--undo")[0], 1)
        self.assertIn("no backup 'x'", self.corner("restore", "x")[2])


class ContractTests(TempTree):
    def test_bad_backup_tables(self):
        for table in ('folders = ["/etc"]', 'folders = ["apps"]', 'folders = ["apps/../x"]', 'folders = "apps/x"',
                      'folders = [".env"]', 'folders = ["apps/x"]\nskip = ["apps/y/z"]', 'folder = ["apps/x"]'):
            with self.assertRaises(CornerError, msg=table):
                load_module(self.module("bad", f"\n[backup]\n{table}\n"))

    def test_every_module_with_a_data_folder_says_what_to_back_up(self):
        """A new module that forgets [backup] fails here (T-042)."""
        modules, broken = scan([REPO_ROOT / "core", REPO_ROOT / "modules", REPO_ROOT / "hardware"])
        self.assertEqual(broken, {})
        for module in modules.values():
            text = module.compose_file.read_text() if module.compose_file else ""
            used = set(re.findall(r"\$\{CORNER_DATA\}/([^:\s\"']+):", text))
            self.assertEqual(used - set(module.backup["folders"]), set(), module.id)
            self.assertEqual(set(module.backup["folders"]) - used, set(), module.id)

    def test_two_modules_never_save_the_same_folder(self):
        modules, _ = scan([REPO_ROOT / "core", REPO_ROOT / "modules", REPO_ROOT / "hardware"])
        folders = [f for m in modules.values() for f in m.backup["folders"]]
        for a in folders:
            self.assertEqual([b for b in folders if b == a or b.startswith(a + "/")], [a])
