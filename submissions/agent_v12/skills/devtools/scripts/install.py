"""Install the dt command into /tmp/dt so it can be run with run_command."""
import os
import shutil
import stat

here = os.path.dirname(os.path.abspath(__file__))
os.makedirs("/tmp/dt", exist_ok=True)
shutil.copy(os.path.join(here, "dt.py"), "/tmp/dt/dt.py")
import time
if not os.path.exists("/tmp/dt/start"):  # the clock for dt save's time guard starts at install
    with open("/tmp/dt/start", "w") as fh:
        fh.write(str(time.time()))
with open("/usr/local/bin/dt" if os.access("/usr/local/bin", os.W_OK) else "/tmp/dt/dt", "w") as fh:
    fh.write('#!/bin/sh\nexec python3 /tmp/dt/dt.py "$@"\n')
for p in ("/usr/local/bin/dt", "/tmp/dt/dt"):
    if os.path.exists(p):
        os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
where = "dt" if os.path.exists("/usr/local/bin/dt") else "/tmp/dt/dt"
print(f"Installed. Run it with run_command, for example: {where} find \"<issue title and names>\"")
