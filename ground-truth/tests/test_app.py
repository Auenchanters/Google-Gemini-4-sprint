from fastapi.testclient import TestClient

from ground_truth.config import Settings
from ground_truth.main import SECURITY_HEADERS, create_app


def make_client() -> TestClient:
    settings = Settings(gemini_api_key=None, model="m")
    return TestClient(create_app(settings))


def test_healthz_reports_ok() -> None:
    response = make_client().get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"


def test_index_is_served_with_security_headers() -> None:
    response = make_client().get("/")
    assert response.status_code == 200
    assert "Ground Truth" in response.text
    for header, value in SECURITY_HEADERS.items():
        assert response.headers[header] == value


def test_unknown_and_traversal_paths_are_404() -> None:
    client = make_client()
    assert client.get("/no-such-file.txt").status_code == 404
    assert client.get("/../pyproject.toml").status_code == 404


def test_asset_manifest_files_exist_and_are_served() -> None:
    import json

    from ground_truth.main import WEB_DIR

    manifest = json.loads((WEB_DIR / "assets" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest, "manifest is empty"
    for asset in manifest:
        assert (WEB_DIR / asset["file"]).is_file(), asset["file"]
        assert asset["accent"] in (None, "red", "blue")
    response = make_client().get("/" + manifest[0]["file"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
