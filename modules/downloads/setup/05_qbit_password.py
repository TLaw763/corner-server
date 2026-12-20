"""Before qBittorrent starts (T-025): corner's password into its config.

qBittorrent's image makes a random password on first start and only prints
it in the log. corner writes its own (made by corner up, kept in .env) as the
hash qBittorrent keeps, so corner can sign in from the first start on. Runs
before every `docker compose up`: it changes the file only when the password
in it isn't corner's, and only while qBittorrent is stopped (a running
qBittorrent writes its own settings back over the file)."""
import os
import socket
from pathlib import Path

import downloadkit as dk
from corner import setupkit as kit

password = kit.setting("qbit_password")
conf = Path(os.environ["CORNER_DATA"]) / "apps" / "downloads" / "qbittorrent" / dk.CONF
text = conf.read_text() if conf.is_file() else ""
if dk.pbkdf2_matches(dk.conf_password(text), password):
    kit.done("qBittorrent has corner's password")


def answering(port):
    """corner up checked its ports already: anything on qBittorrent's is qBittorrent."""
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=2):
            return True
    except OSError:
        return False


if text and answering(kit.setting("qbit_port")):
    container = f"{os.environ.get('CORNER_PROJECT', 'corner')}-qbittorrent-1"
    kit.fail("qBittorrent's password isn't corner's (changed in its page?), and corner can only put its own "
             f"back while qBittorrent is stopped: docker stop {container}, then corner up")

conf.parent.mkdir(parents=True, exist_ok=True)
tmp = conf.with_name(conf.name + ".corner-tmp")
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # never readable by others, not even briefly
with os.fdopen(fd, "w") as out:
    out.write(dk.with_password(text, password))
os.chmod(tmp, 0o600)   # in case an old temp file was left with other modes
tmp.replace(conf)
kit.done("corner's password written into qBittorrent's settings" if text
         else "qBittorrent's settings made with corner's password")
