"""Before Prowlarr starts (T-046): no login asked from the home network, unless
an admin has turned that on in the hub (Admin > Sign-in for the download apps)."""
import os
from pathlib import Path

from corner import setupkit as kit

changed = kit.open_at_home(Path(os.environ["CORNER_DATA"]) / "apps/downloads/prowlarr/config.xml")
kit.done("Prowlarr asks for no login at home; the hub's admin page can turn it on" if changed
         else "Prowlarr's sign-in setting left as it is")
