"""Stage 1 spike: publish one JUnit report twice with the official plugin and count what appears."""

import os
import ssl
import subprocess
import sys
from pathlib import Path

from kiwi_local import ADMIN_PASSWORD, ADMIN_USER, CA_FILE, LOCAL_DIR, URL
from tcms_api import TCMS

REPORT = Path(__file__).parent / "spike_report.xml"


def plugin_env() -> dict[str, str]:
    """The plugin reads only ~/.tcms.conf, so give it a private home instead of the user's."""
    home = LOCAL_DIR / "home"
    home.mkdir(parents=True, exist_ok=True)
    (home / ".tcms.conf").write_text(
        f"[tcms]\nurl = {URL}\nusername = {ADMIN_USER}\npassword = {ADMIN_PASSWORD}\n",
        encoding="utf-8",
    )
    return os.environ | {
        "HOME": str(home),
        "USERPROFILE": str(home),
        "SSL_CERT_FILE": str(CA_FILE),
        "TCMS_PRODUCT": "spike",
        "TCMS_PRODUCT_VERSION": "1.0",
        "TCMS_BUILD": "build-1",
    }


def counts() -> dict[str, int]:
    os.environ["SSL_CERT_FILE"] = str(CA_FILE)
    ssl.create_default_context()  # fail early if the certificate file is unreadable
    rpc = TCMS(URL, ADMIN_USER, ADMIN_PASSWORD).exec
    product = {"name": "spike"}
    found = rpc.Product.filter(product)
    if not found:
        return {"cases": 0, "plans": 0, "runs": 0, "executions": 0, "comments": 0}
    pid = found[0]["id"]
    executions = rpc.TestExecution.filter({"run__plan__product": pid})
    return {
        "cases": len(rpc.TestCase.filter({"category__product": pid})),
        "plans": len(rpc.TestPlan.filter({"product": pid})),
        "runs": len(rpc.TestRun.filter({"plan__product": pid})),
        "executions": len(executions),
        "comments": sum(len(rpc.TestExecution.get_comments(e["id"])) for e in executions),
    }


def publish(env: dict[str, str]) -> None:
    command = [
        sys.executable,
        "-c",
        "import sys; from tcms_junit_plugin import main; main(sys.argv)",
        str(REPORT),
    ]
    subprocess.run(command, env=env, check=True)


def main() -> None:
    env = plugin_env()
    print("before        ", counts())
    for attempt in (1, 2):
        publish(env)
        print(f"after send {attempt}  ", counts())
    run_id = max(run["id"] for run in TCMS(URL, ADMIN_USER, ADMIN_PASSWORD).exec.TestRun.filter({}))
    publish(env | {"TCMS_RUN_ID": str(run_id)})
    print("same run id   ", counts())


if __name__ == "__main__":
    main()
