import os
import json
import getpass
import datetime

LOG = "audit.log"

def registrar(evento, **datos):
    reg = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "usuario": getpass.getuser(),
        "evento": evento,
        **datos,
    }
    with open(LOG, "a") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    os.chmod(LOG, 0o600)
