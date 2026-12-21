"""Check deployment settings and migrate before accepting traffic."""

import os
import subprocess
import sys
from pathlib import Path


root = Path(__file__).resolve().parents[1]
subprocess.run(
    [sys.executable, "manage.py", "check", "--deploy"],
    cwd=root / "backend",
    check=True,
)
subprocess.run(
    [sys.executable, "manage.py", "migrate", "--noinput"],
    cwd=root / "backend",
    check=True,
)
port = int(os.environ.get("PORT", "10000"))
os.execvp("gunicorn", [
    "gunicorn", "--chdir", str(root / "backend"),
    "config.wsgi:application", "--bind", f"0.0.0.0:{port}",
    "--workers", "1", "--threads", "4", "--timeout", "180",
    "--access-logfile", "-", "--error-logfile", "-",
    # %(U)s excludes query strings, including OAuth code/state.
    "--access-logformat", '%(h)s %(t)s "%(m)s %(U)s %(H)s" %(s)s %(b)s',
])
