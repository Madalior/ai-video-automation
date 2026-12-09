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


def ensure_local_tls_cert(cert_dir: Path):
    """Generates or reuses a local self-signed TLS cert with localhost/127.0.0.1 SANs."""
    cert_path = cert_dir / "localhost.crt"
    key_path = cert_dir / "localhost.key"
    if cert_path.exists() and key_path.exists():
        return (str(cert_path), str(key_path))

    try:
        import datetime
        import ipaddress
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID

        cert_dir.mkdir(parents=True, exist_ok=True)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Going Merry Local Dev"),
        ])
        now = datetime.datetime.now(datetime.timezone.utc)
        san = x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
        ])
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=365))
            .add_extension(san, critical=False)
            .sign(key, hashes.SHA256())
        )
        key_path.write_bytes(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        return (str(cert_path), str(key_path))
    except Exception as e:
        print(f"[TLS] ⚠️ Falling back to Werkzeug adhoc SSL cert: {e}")
        return "adhoc"


if __name__ == "__main__":
    print("\n" + "═" * 68)
    print("  🚢 GOING MERRY™ — AUTONOMOUS FLEET COMMAND & CLOUD LAUNCHER")
    print("═" * 68)

    use_https = ("--https" in sys.argv) or (os.environ.get("USE_HTTPS", "").lower() in ("1", "true", "yes"))

    # 0. Import Web App first (avoid circular import), then migrate database schema
    from web_app.app import app
    try:
        from web_app.models import migrate_db
        migrate_db()
    except Exception as e:
        print(f"[DB] ⚠️ Migration notice: {e}")

    # 1. Start Residential Gateway for Anti-Ban IP Protection
    start_residential_gateway(port=1080)

    # 2. Initialize Cloud GPU Cluster
    init_cloud_cluster()

    # 3. Start Background Queue Worker Daemon
    start_background_queue_worker()

    # 4. Configure and run Web App

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5000))
    scheme = "https" if use_https else "http"
    ssl_context = ensure_local_tls_cert(ROOT_DIR / "temp" / "local_tls") if use_https else None

    print("\n" + "─" * 68)
    print(f"  🌐 COMMAND DASHBOARD : {scheme}://localhost:{port} (or {scheme}://127.0.0.1:{port})")
    print(f"  📱 NETWORK ACCESS    : {scheme}://10.62.20.160:{port} (LAN / Mobile)")
    print("  🔐 MASTER OPERATOR   : Passcode: Booma@07")
    print("  🛡️ RESIDENTIAL PROXY : socks5://127.0.0.1:1080")
    print("  ☁️ CLOUD ACCEL       : Enabled (Lightning AI & Kaggle T4 GPU)")
    print("─" * 68 + "\n")

    app.run(host=host, port=port, debug=False, threaded=True, ssl_context=ssl_context)
