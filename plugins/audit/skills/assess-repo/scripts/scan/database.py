"""Bring the public database of known vulnerabilities up to date. Nothing about the project is sent."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from common.environment import clean_environment, network_settings, proxy_logins

DOWNLOAD_S = 900


def update_database() -> dict[str, str]:
    """Download the database of trivy into its usual folder. The request is the same for every project."""
    if not shutil.which("trivy"):
        return {"status": "not updated", "reason": "trivy is not installed"}
    cache = Path.home() / ".cache" / "trivy"
    command = ["trivy", "image", "--download-db-only", "--quiet", "--cache-dir", str(cache)]
    with tempfile.TemporaryDirectory(prefix="assess-database-") as home:
        try:
            done = subprocess.run(
                command,
                capture_output=True,
                text=True,
                cwd=home,
                timeout=DOWNLOAD_S,
                env={**clean_environment(home), **network_settings()},
            )
        except subprocess.TimeoutExpired:
            return {"status": "not updated", "reason": f"no answer in {DOWNLOAD_S} s"}
    if done.returncode:
        reason = done.stderr
        for login in proxy_logins():
            reason = reason.replace(login, "[masked]")
        return {"status": "not updated", "reason": " ".join(reason.split())[-300:]}
    return {"status": "updated"}
