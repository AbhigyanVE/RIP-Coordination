# One command for all three portals:  python main.py
#   Client  http://localhost:8000/portal/
#   CAM     http://localhost:8001/portal/
#   BDM     http://localhost:8002
#   Admin   http://localhost:8003   (opens in your browser)
# Reads every secret from the .env in this folder and hands it to each portal.
# Ctrl+C stops all three.
import os, subprocess, sys, time, webbrowser
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
env_file = ROOT / ".env"
if not env_file.exists():
    sys.exit("No .env found. Copy .env.example to .env and fill it in.")

env = {**os.environ, **{k: v for k, v in dotenv_values(env_file).items() if v is not None}}
env["CLIENT_PORTAL_API_KEY"] = env.get("INTEGRATION_API_KEY", "")  # CAM must send the Client portal's key
env["PYTHONUNBUFFERED"] = "1"

# (name, folder, app, port). Each portal runs in its own folder, as its own process.
PORTALS = [
    ("Client", "client", "backend.main:app", 8000),
    ("CAM",    "CAM",    "main:app",         8001),  # single worker only (CSV locks)
    ("BDM",    "BDM",    "app:app",          8002),
    ("Admin",  "hub",    "app:app",          8003),  # admin hub, local demo only
]

procs = []
try:
    for name, folder, app, port in PORTALS:
        print(f"Starting {name} on http://localhost:{port}")
        procs.append((name, subprocess.Popen(
            [sys.executable, "-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(port)],
            cwd=ROOT / folder, env=env)))
        time.sleep(1.5)  # Client first, so CAM can reach it on startup
    print("\nAll portals running. Admin hub: http://localhost:8003  (Ctrl+C stops everything)\n")
    webbrowser.open("http://localhost:8003")
    while True:
        for name, p in procs:
            if p.poll() is not None:
                raise SystemExit(f"{name} stopped (exit code {p.returncode}). Check the error above.")
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    for name, p in procs:
        if p.poll() is None:
            p.terminate()
    for name, p in procs:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    print("All portals stopped.")
