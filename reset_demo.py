"""Archive a stopped local demo without touching WAHA or the historical Nexo DB."""

import os
import socket
import sqlite3
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from app.sales import Sales


def reset(path):
    archive = (
        path.parent
        / "archives"
        / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    )
    archive.mkdir(mode=0o700, parents=True)
    stage = archive / "fresh.sqlite3"
    Sales(stage)
    if path.exists():
        db = sqlite3.connect(path, timeout=1)
        try:
            if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
                raise SystemExit("Pare a Ópria antes de arquivar.")
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise SystemExit(
                    "Falha na verificação da base. Arquivamento interrompido."
                )
        finally:
            db.close()
        for suffix in ("-wal", "-shm", ""):
            src = path.with_name(path.name + suffix)
            if src.exists():
                src.rename(archive / src.name)
    stage.rename(path)
    return archive


if __name__ == "__main__":
    os.umask(0o077)
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 8791))
        except OSError:
            raise SystemExit(
                "Pare o servidor na porta 8791 antes de reiniciar a demo."
            ) from None
        print("Ensaio novo. Arquivo anterior em", reset(Path("runtime/opria.sqlite3")))
