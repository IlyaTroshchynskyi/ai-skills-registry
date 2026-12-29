"""Services for the build and the tests, such as a database: containers on free ports, removed after the run."""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from common.results import read_json

PORT = re.compile(r"\{port:([\w-]+)\}")
NAME = re.compile(r"[\w-]+")
IMAGE = re.compile(r"[\w][\w./:@-]*")
READY_S = 60.0
DOCKER_S = 60.0


class NotStarted(Exception):
    """Nothing was run, so the result says nothing about the project."""


class ServiceError(NotStarted):
    """A service could not be started."""


def read_services(path: Path | None) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Read which containers to start, and which settings the commands of the project get."""
    if not path:
        return [], {}
    try:
        plan = read_json(path)
        services = [
            {
                "name": str(item["name"]),
                "image": str(item["image"]),
                "port": int(item["port"]),
                "settings": {str(key): str(value) for key, value in (item.get("settings") or {}).items()},
                "ready": item.get("ready") is not False and str(item.get("ready") or ""),
            }
            for item in plan.get("services") or []
        ]
        settings = {str(key): str(value) for key, value in (plan.get("settings") or {}).items()}
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        raise ServiceError(f"{path.name} is not in the expected form: {error!r}") from error
    for item in services:
        if not NAME.fullmatch(item["name"]) or not IMAGE.fullmatch(item["image"]):
            raise ServiceError(f"{path.name}: a strange name or image: {item['name']}, {item['image']}")
        if item["ready"] is not False and not item["ready"].strip():
            raise ServiceError(
                f"{path.name}: {item['name']} needs 'ready', a command that fails until the service answers, "
                "or false if there is none"
            )
    return services, settings


def docker(*words: str, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
    limit = timeout or DOCKER_S
    try:
        return subprocess.run(["docker", *words], capture_output=True, text=True, errors="replace", timeout=limit)
    except subprocess.TimeoutExpired as error:
        raise ServiceError(f"docker {words[0]} gave no answer in {limit:.0f} s") from error


def start(service: dict[str, Any], container: str) -> int:
    """Start one container that only this machine can reach, and return the free port that Docker chose."""
    settings = [word for key, value in service["settings"].items() for word in ("-e", f"{key}={value}")]
    address = f"127.0.0.1::{service['port']}"
    # Without `never` Docker would download the image, and nobody agreed to that.
    done = docker("run", "-d", "--name", container, "--pull", "never", "-p", address, *settings, service["image"])
    if done.returncode:
        raise ServiceError(f"{service['name']} ({service['image']}) did not start: {done.stderr.strip()[-300:]}")
    found = re.search(r":(\d+)\s*$", docker("port", container, f"{service['port']}/tcp").stdout)
    if not found:
        raise ServiceError(f"{service['name']} ({service['image']}) stopped at once or opened no port")
    return int(found.group(1))


def answers(service: dict[str, Any], container: str, port: int, timeout: float) -> bool:
    if service["ready"]:
        try:
            return docker("exec", container, "sh", "-c", service["ready"], timeout=timeout).returncode == 0
        except ServiceError:
            return False
    # Docker itself opens the port, so this does not show that the service behind it answers.
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def wait_for(service: dict[str, Any], container: str, port: int) -> None:
    end = time.monotonic() + READY_S
    while (left := end - time.monotonic()) > 0:
        if answers(service, container, port, left):
            return
        time.sleep(0.5)
    raise ServiceError(f"{service['name']} ({service['image']}) was not ready after {READY_S:.0f} s")


def remove(container: str) -> bool:
    try:
        done = docker("rm", "-f", "-v", container)
    except ServiceError:
        return False
    return done.returncode == 0 or "No such container" in done.stderr


@contextmanager
def running(services: list[dict[str, Any]], not_removed: list[str]) -> Iterator[dict[str, int]]:
    """Keep the containers alive for the run, and remove them whatever happens. Those that stay are named."""
    if services and not shutil.which("docker"):
        raise ServiceError("docker is not installed")
    containers: list[str] = []
    ports: dict[str, int] = {}
    try:
        for service in services:
            containers.append(f"assess-{service['name']}-{uuid.uuid4().hex[:8]}")
            ports[service["name"]] = start(service, containers[-1])
        for service, container in zip(services, containers):
            wait_for(service, container, ports[service["name"]])
        yield ports
    finally:
        not_removed += [container for container in containers if not remove(container)]


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def filled(settings: dict[str, str], ports: dict[str, int]) -> dict[str, str]:
    """Put real ports for `{port:db}`. A name that is no service gets a free port, the same one everywhere."""
    known = dict(ports)
    for value in settings.values():
        for name in PORT.findall(value):
            known.setdefault(name, 0)
            known[name] = known[name] or free_port()
    return {key: PORT.sub(lambda match: str(known[match.group(1)]), value) for key, value in settings.items()}
