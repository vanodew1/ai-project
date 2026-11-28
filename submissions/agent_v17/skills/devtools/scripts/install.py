"""Install the dt command into /tmp/dt so it can be run with run_command."""
import os
import shutil
import stat

here = os.path.dirname(os.path.abspath(__file__))
os.makedirs("/tmp/dt", exist_ok=True)
shutil.copy(os.path.join(here, "dt.py"), "/tmp/dt/dt.py")
# Each task's clock and saved attempts live in their own folder; dt.py creates it on first use.
with open("/usr/local/bin/dt" if os.access("/usr/local/bin", os.W_OK) else "/tmp/dt/dt", "w") as fh:
    fh.write('#!/bin/sh\nexec python3 /tmp/dt/dt.py "$@"\n')
for p in ("/usr/local/bin/dt", "/tmp/dt/dt"):
    if os.path.exists(p):
        os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
where = "dt" if os.path.exists("/usr/local/bin/dt") else "/tmp/dt/dt"
print(f"Installed. Run it with run_command, for example: {where} find \"<issue title and names>\"")
