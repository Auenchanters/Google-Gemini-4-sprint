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


def test_sound_motion_and_cutscene_web_contract() -> None:
    from ground_truth.main import WEB_DIR

    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")

    # Part 2a: no white-noise rain static; subway motif + Sound toggle + SOURCES.md
    assert "buildCrossfadedRainBuffer" not in js
    assert "rainGain" not in js
    assert "playSubwayPass" in js
    assert "playUiSound" in js
    assert "Sound: off" in html
    assert (WEB_DIR / "assets" / "audio" / "SOURCES.md").is_file()

    # Part 2b: living motion + prefers-reduced-motion respect
    assert "ambient-rain-canvas" in html
    assert "room-lamp-rig" in html
    assert "typeOutReply" in js
    assert "prefers-reduced-motion: reduce" in css

    # Part 2c: cutscene player overlay with Skip, Esc, poster, and reduced-motion still
    assert "cutscene-overlay" in html
    assert "cutscene-skip" in html
    assert "cutscene-still" in html
    assert "playCutscene" in js
    video_dir = WEB_DIR / "assets" / "video"
    for name in ("intro", "twist", "confession", "wrong_suspect", "room_loop"):
        mp4 = video_dir / f"{name}.mp4"
        poster = video_dir / f"{name}_poster.jpg"
        assert mp4.is_file(), f"missing {mp4}"
        assert poster.is_file(), f"missing {poster}"
        assert mp4.stat().st_size <= 6 * 1024 * 1024, f"{name}.mp4 exceeds 6 MB"
        if name != "room_loop":
            assert f"assets/video/{name}.mp4" in js
            assert f"assets/video/{name}_poster.jpg" in js
    client = make_client()
    assert client.get("/assets/video/intro.mp4").status_code == 200
    assert client.get("/assets/video/room_loop_poster.jpg").status_code == 200
