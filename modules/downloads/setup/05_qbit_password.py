"""Before qBittorrent starts (T-025): corner's password into its config.

qBittorrent's image makes a random password on first start and only prints
it in the log. corner writes its own (made by corner up, kept in .env) as the
hash qBittorrent keeps, so corner can sign in from the first start on. Runs
before every `docker compose up`: it changes the file only when the password
in it isn't corner's."""
import os
from pathlib import Path

import downloadkit as dk
from corner import setupkit as kit

password = kit.setting("qbit_password")
conf = Path(os.environ["CORNER_DATA"]) / "apps" / "downloads" / "qbittorrent" / dk.CONF
text = conf.read_text() if conf.is_file() else ""
if dk.pbkdf2_matches(dk.conf_password(text), password):
    kit.done("qBittorrent has corner's password")

conf.parent.mkdir(parents=True, exist_ok=True)
tmp = conf.with_name(conf.name + ".corner-tmp")
tmp.write_text(dk.with_password(text, password))
tmp.chmod(0o600)
tmp.replace(conf)
kit.done("corner's password written into qBittorrent's settings" if text
         else "qBittorrent's settings made with corner's password")
