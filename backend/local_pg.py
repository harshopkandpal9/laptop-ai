from pathlib import Path
import subprocess
import secrets
import sys

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"
DATA = LOCAL / "postgres"
BIN = ROOT / "node_modules/@embedded-postgres/windows-x64/native/bin"
PASSWORD = LOCAL / "password"
PORT = 55432


def control(*args, check=True):
    return subprocess.run([BIN / "pg_ctl.exe", "-D", DATA, *args], check=check)


def start():
    LOCAL.mkdir(exist_ok=True)
    if not (DATA / "PG_VERSION").exists():
        if not PASSWORD.exists():
            PASSWORD.write_text(secrets.token_hex(32), encoding="ascii")
        subprocess.run([BIN / "initdb.exe", "-D", DATA, "-U", "orbit",
                        "--auth=scram-sha-256", "--pwfile", PASSWORD,
                        "--encoding=UTF8", "--locale=C"], check=True)
    if control("status", check=False).returncode:
        control("start", "-w", "-l", LOCAL / "postgres.log",
                "-o", f"-h 127.0.0.1 -p {PORT}")


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        control("stop", "-m", "fast")
    else:
        start()
