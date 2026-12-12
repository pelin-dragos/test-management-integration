"""Settings of the disposable local Kiwi TCMS. Not secrets: it listens on 127.0.0.1 only."""

from pathlib import Path

DOMAIN = "localhost:8443"
URL = f"https://{DOMAIN}/xml-rpc/"
ADMIN_USER = "admin"
ADMIN_EMAIL = "admin@example.test"
ADMIN_PASSWORD = "local-admin-only"

LOCAL_DIR = Path(__file__).resolve().parent.parent / ".local"
CA_FILE = LOCAL_DIR / "tls" / "ca.pem"
