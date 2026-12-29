"""How analyzers and tests run: an environment without credentials and, where the system allows it, no network."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

KEPT_VARIABLES = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR")


def clean_environment(home: str) -> dict[str, str]:
    kept = {name: os.environ[name] for name in KEPT_VARIABLES if name in os.environ}
    return {**kept, "HOME": home, "XDG_CACHE_HOME": home, "XDG_CONFIG_HOME": home, "NO_COLOR": "1"}


PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
CERTIFICATES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE")


def network_settings() -> dict[str, str]:
    """Return how this machine reaches the network. Only for commands that the person allowed to use it."""
    names = (*PROXIES, "NO_PROXY", "no_proxy", *CERTIFICATES)
    return {name: os.environ[name] for name in names if os.environ.get(name)}


def proxy_logins() -> list[str]:
    """Return the logins in the addresses of proxies, such as `user:password`, so that no output shows them."""
    addresses = [os.environ.get(name, "") for name in PROXIES]
    return sorted({text.rpartition("@")[0].rpartition("://")[2] for text in addresses if "@" in text})


def network_block() -> list[str]:
    """Return the start of a command that runs without network, but may talk to itself on 127.0.0.1."""
    program = shutil.which("unshare")
    if not program:
        return []
    # Only root of a namespace may switch on its loopback. The second namespace gives the user their own ID back,
    # because tools such as Maven look into the home folder that belongs to the ID.
    inner = f'ip link set lo up 2>/dev/null; exec "$0" -U --map-user={os.getuid()} --map-group={os.getgid()} "$@"'
    for block in ([program, "-rn", "sh", "-c", inner, program], [program, "-rn"]):
        if subprocess.run([*block, "true"], capture_output=True).returncode == 0:
            return block
    return []


def package_folders() -> dict[str, str]:
    """Name the folders with installed packages for tools that would look for them in the empty home of a run."""
    places = {"NUGET_PACKAGES": ".nuget/packages", "GOMODCACHE": "go/pkg/mod"}
    return {name: os.environ.get(name) or str(Path.home() / folder) for name, folder in places.items()}
