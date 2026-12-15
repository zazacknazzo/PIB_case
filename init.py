import os
import platform
import secrets
import sys
from pathlib import Path

os.umask(0o077)
p = Path(".env")
if not p.exists():
    template = Path(".env.example").read_text()
    for k in ("PIB_WAHA_KEY", "PIB_HOOK_SECRET"):
        template = template.replace(k + "=", k + "=" + secrets.token_hex(32))
    if platform.machine() in ("arm64", "aarch64"):
        template = template.replace("waha:noweb", "waha:noweb-arm")
    if len(sys.argv) == 3:
        template = template.replace(
            "PIB_ACCOUNT=", "PIB_ACCOUNT=" + sys.argv[1]
        ).replace("PIB_ALLOWED=", "PIB_ALLOWED=" + sys.argv[2])
    with p.open("x") as f:
        f.write(template)
Path("runtime").mkdir(exist_ok=True)
