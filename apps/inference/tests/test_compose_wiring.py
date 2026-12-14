"""docker-compose wiring: the browser-side client must reach the inference API.

In the compose stack the *user's browser* runs the client bundle, so two things
have to agree or every enroll/verify fails with a CORS / connection error:

1. The `NEXT_PUBLIC_API_BASE_URL` baked into the client bundle must point at a
   port the inference service actually publishes on the host.
2. Every host origin a user may open the client on must be in the inference
   service's `TANIK_CORS_ALLOW_ORIGINS`, and the real CORS middleware must
   answer a preflight from it.

No Docker needed: parses docker-compose.yml and drives the FastAPI app.
"""
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from tanik_inference.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text())
SERVICES = COMPOSE["services"]


def _published_host_ports(service: dict) -> set:
    ports = set()
    for entry in service.get("ports", []):
        parts = str(entry).split(":")
        if len(parts) >= 2:
            ports.add(int(parts[-2]))
    return ports


def _cors_origins() -> list:
    raw = SERVICES["inference"]["environment"]["TANIK_CORS_ALLOW_ORIGINS"]
    return Settings(cors_allow_origins=raw).cors_allow_origins


def _client_origins() -> list:
    port = next(iter(_published_host_ports(SERVICES["client"])))
    return [f"http://localhost:{port}", f"http://127.0.0.1:{port}"]


def test_client_bundle_targets_published_inference_port():
    base = SERVICES["client"]["build"]["args"]["NEXT_PUBLIC_API_BASE_URL"]
    url = urlparse(base)
    assert url.hostname in {"localhost", "127.0.0.1"}, (
        "browser runs on the host; it cannot resolve the internal `inference` name"
    )
    assert url.port in _published_host_ports(SERVICES["inference"])


def test_server_side_base_uses_internal_hostname():
    internal = SERVICES["client"]["environment"]["INTERNAL_API_BASE_URL"]
    assert urlparse(internal).hostname == "inference"


def test_both_services_share_a_network():
    assert set(SERVICES["client"]["networks"]) & set(SERVICES["inference"]["networks"])


@pytest.mark.parametrize("origin", _client_origins())
def test_every_client_origin_is_allowed(origin):
    assert origin in _cors_origins()


@pytest.mark.parametrize("origin", _client_origins())
def test_preflight_from_client_origin_succeeds(origin):
    # Same middleware config as tanik_inference.main, fed the compose allowlist.
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.post("/api/v1/iris/verify")
    def _verify():
        return {}

    res = TestClient(app).options(
        "/api/v1/iris/verify",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == origin


def test_preflight_from_unlisted_origin_is_refused():
    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=_cors_origins(), allow_methods=["POST"])
    res = TestClient(app).options(
        "/x",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in res.headers
