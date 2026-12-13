"""The signed-in session: a fresh token, kept by the site only as its hash (in the site's own data,
SITE_DIR, outside the project), and handed to seed.sh (which puts it in the run's Chrome profile)
through a file in the run's home that seed.sh deletes."""
import hashlib
import os
import secrets
from pathlib import Path

token = secrets.token_urlsafe(24)
(Path(os.environ["SITE_DIR"]) / "session_hash.py").write_text(f'HASH = "{hashlib.sha256(token.encode()).hexdigest()}"\n')
(Path.cwd().parent / ".aurora-token").write_text(token)
