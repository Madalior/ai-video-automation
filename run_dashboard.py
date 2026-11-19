"""
Going Merry — Command Center & Cloud Services Launcher
======================================================
Launches:
1. SOCKS5 Residential IP Anti-Ban Gateway (Port 1080)
2. Cloud GPU Cluster Auto-Discovery & Router (Lightning AI + Kaggle T4)
3. Background Task Queue Worker Daemon (SQLite Queue Manager)
4. Going Merry Fleet Web Dashboard (http://127.0.0.1:5000)
"""

import os
import sys
import time
import socket
import threading
from pathlib import Path
from dotenv import load_dotenv

# Ensure root directory is importable
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

# Ensure UTF-8 output on Windows
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

load_dotenv()


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Checks if a TCP port is currently occupied."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def start_residential_gateway(port: int = 1080):
    """Starts the built-in SOCKS5 Residential Proxy Server in background."""
    if is_port_in_use(port):
        print(f"[GATEWAY] 🛡️ SOCKS5 Residential Proxy already running on 127.0.0.1:{port}")
        return

    try:
        from home_wifi_gateway import Socks5Server
        server = Socks5Server(host="127.0.0.1", port=port)
        t = threading.Thread(target=server.start, name="Socks5ServerThread", daemon=True)
        t.start()
        time.sleep(0.5)
        print(f"[GATEWAY] 🛡️ SOCKS5 Residential Proxy active on 127.0.0.1:{port} (Anti-ban residential IP)")
    except Exception as e:
        print(f"[GATEWAY] ⚠️ SOCKS5 proxy notice: {e}")


def start_background_queue_worker():
    """Starts the background queue worker daemon thread for async job processing."""
    try:
        from worker import run_worker_loop
        t = threading.Thread(target=run_worker_loop, kwargs={"poll_interval": 4.0}, name="QueueWorkerThread", daemon=True)
        t.start()
        print(f"[WORKER]  👷 Background Queue Worker Daemon active (SQLite Task Queue)")
    except Exception as e:
        print(f"[WORKER]  ⚠️ Worker startup notice: {e}")


def init_cloud_cluster():
    """Initializes and reports status of the distributed Cloud GPU Cluster."""
    try:
        from clipper.core.gpu_cluster import cluster
        workers = cluster.get_configured_workers()
        print(f"[CLUSTER] ☁️ Cloud GPU Cluster initialized: {len(workers)} worker node(s) configured.")
        for idx, w in enumerate(workers, 1):
            print(f"          • Node {idx}: {w}")
    except Exception as e:
        print(f"[CLUSTER] ⚠️ Cloud cluster init notice: {e}")


if __name__ == "__main__":
    print("\n" + "═" * 68)
    print("  🚢 GOING MERRY™ — AUTONOMOUS FLEET COMMAND & CLOUD LAUNCHER")
    print("═" * 68)

    # 1. Start Residential Gateway for Anti-Ban IP Protection
    start_residential_gateway(port=1080)

    # 2. Initialize Cloud GPU Cluster
    init_cloud_cluster()

    # 3. Start Background Queue Worker Daemon
    start_background_queue_worker()

    # 4. Import and run Web App
    from web_app.app import app

    print("\n" + "─" * 68)
    print("  🌐 COMMAND DASHBOARD : http://127.0.0.1:5000")
    print("  🔐 MASTER OPERATOR   : Passcode: Booma@07")
    print("  🛡️ RESIDENTIAL PROXY : socks5://127.0.0.1:1080")
    print("  ☁️ CLOUD ACCEL       : Enabled (Lightning AI & Kaggle T4 GPU)")
    print("─" * 68 + "\n")

    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
