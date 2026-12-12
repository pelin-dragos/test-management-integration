"""Start the local Kiwi TCMS and prepare a fresh instance. Safe to run again."""

import subprocess

import trustme
from kiwi_local import ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_USER, CA_FILE, DOMAIN


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", "compose", *args], check=check, text=True, capture_output=True)


def manage(*args: str, env: dict[str, str] | None = None, check: bool = True) -> str:
    flags = [item for key, value in (env or {}).items() for item in ("-e", f"{key}={value}")]
    result = compose("exec", "-T", *flags, "web", "/Kiwi/manage.py", *args, check=check)
    return result.stdout + result.stderr


def make_certificate() -> None:
    """Issue a certificate for localhost from a throwaway authority, once per checkout."""
    if CA_FILE.exists():
        return
    tls = CA_FILE.parent
    tls.mkdir(parents=True, exist_ok=True)
    authority = trustme.CA()
    server = authority.issue_cert("localhost", "127.0.0.1")
    server.private_key_pem.write_to_path(tls / "server.key")
    (tls / "server.key").chmod(0o644)  # the container user must be able to read it
    server.cert_chain_pems[0].write_to_path(tls / "server.crt")
    authority.cert_pem.write_to_path(CA_FILE)


def main() -> None:
    make_certificate()
    compose("up", "-d", "--wait")
    manage("upgrade", "--noinput")
    created = manage(
        "createsuperuser",
        "--noinput",
        "--username",
        ADMIN_USER,
        "--email",
        ADMIN_EMAIL,
        env={"DJANGO_SUPERUSER_PASSWORD": ADMIN_PASSWORD},
        check=False,
    )
    if "successfully" not in created and "already taken" not in created:
        raise SystemExit(f"Could not create the Kiwi user:\n{created}")
    manage("set_domain", DOMAIN)
    # A new instance has no classification, and a product cannot be created without one.
    manage(
        "shell",
        "-c",
        "from tcms.management.models import Classification as C;"
        "C.objects.get_or_create(name='Portfolio')",
    )
    print(f"Kiwi TCMS is ready at https://{DOMAIN}")


if __name__ == "__main__":
    main()
