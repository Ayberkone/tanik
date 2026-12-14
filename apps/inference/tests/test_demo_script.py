"""Tests for scripts/demo.sh — no Docker, no network.

Fake `docker` and `curl` executables go first on PATH and log their calls.
The fake curl fails health checks until FAKE_HEALTH_AFTER calls have been
made, so these tests cover the bounded health wait and the `down` path
without building any image.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "demo.sh"

FAKE_DOCKER = """#!/usr/bin/env bash
echo "docker $*" >> "$FAKE_LOG"
"""

FAKE_CURL = """#!/usr/bin/env bash
echo "curl $*" >> "$FAKE_LOG"
n=$(grep -c '^curl ' "$FAKE_LOG")
[ "$n" -ge "${FAKE_HEALTH_AFTER:-1}" ]
"""

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")


def _write_exe(path: Path, body: str) -> None:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run(tmp_path: Path, *args: str, **env_extra: str) -> tuple[subprocess.CompletedProcess, list[str]]:
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    _write_exe(bindir / "docker", FAKE_DOCKER)
    _write_exe(bindir / "curl", FAKE_CURL)
    log = tmp_path / "calls.log"
    log.write_text("")
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "FAKE_LOG": str(log),
        "DEMO_HEALTH_SLEEP": "0",
        **env_extra,
    }
    proc = subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60
    )
    return proc, log.read_text().splitlines()


def test_up_builds_waits_for_health_and_prints_urls(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, FAKE_HEALTH_AFTER="3")
    assert proc.returncode == 0, proc.stderr
    assert calls[0] == "docker compose up -d --build"
    health = [c for c in calls if c.startswith("curl ")]
    assert len(health) == 3
    assert all("http://localhost:8000/api/v1/health" in c for c in health)
    assert all("--max-time" in c for c in health)
    assert "http://localhost:3000" in proc.stdout
    assert "/api/v1/iris/enroll" in proc.stdout


def test_up_gives_up_after_bounded_tries(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, FAKE_HEALTH_AFTER="999", DEMO_HEALTH_TRIES="4")
    assert proc.returncode == 1
    assert len([c for c in calls if c.startswith("curl ")]) == 4
    assert "did not become healthy" in proc.stderr
    assert "docker compose logs inference" in proc.stderr


def test_down_only_stops(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, "down")
    assert proc.returncode == 0, proc.stderr
    assert calls == ["docker compose down"]


def test_unknown_command_is_usage_error(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, "bogus")
    assert proc.returncode == 2
    assert "usage:" in proc.stderr
    assert calls == []


def test_custom_api_url_is_polled(tmp_path: Path) -> None:
    proc, calls = _run(tmp_path, TANIK_API_URL="http://127.0.0.1:9999")
    assert proc.returncode == 0, proc.stderr
    assert "http://127.0.0.1:9999/api/v1/health" in calls[1]
