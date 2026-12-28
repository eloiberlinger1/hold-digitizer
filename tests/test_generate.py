import json
from pathlib import Path

import pytest
from PIL import Image

from hold_digitizer import cli, config, generate
from hold_digitizer.config import Settings
from hold_digitizer.dataset import METADATA_KEYS, new_metadata, normalize_hold_id
from hold_digitizer.engines import RawModel, apple
from hold_digitizer.errors import DigitizerError
from hold_digitizer.textures import average_color


class FakeEngine:
    error = None

    def check(self):
        pass

    def generate(self, photos_dir, output_dir, *, detail):
        if self.error:
            raise DigitizerError(self.error)
        obj, texture = output_dir / "raw.obj", output_dir / "raw_tex0.png"
        obj.write_text("o hold")
        Image.new("RGB", (8, 8), (200, 100, 50)).save(texture)
        return RawModel(obj=obj, texture=texture)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "IMG_1.HEIC").write_bytes(b"photo")
    engine = FakeEngine()
    monkeypatch.setattr(generate, "get_engine", lambda name: engine)
    monkeypatch.setattr(generate, "find_blender", lambda settings: "blender")
    monkeypatch.setattr(generate.shutil, "which", lambda name: name)
    monkeypatch.setattr(generate, "run_script", lambda *a, produces, **k: produces.touch())
    monkeypatch.setattr(generate, "clean_blend", lambda blender, source, out: out.touch())
    monkeypatch.setattr(generate, "export_glb", lambda blend, glb, *a: glb.touch())
    settings = Settings(tmp_path / "holds", tmp_path / "work", "", "")
    return photos, settings, engine


def test_creates_the_dataset_layout(setup):
    photos, settings, _ = setup
    folder = generate.generate_hold(photos, "0000000031", settings)
    names = sorted(p.name for p in folder.root.iterdir())
    assert names == ["hold.blend", "hold.glb", "metadata.json", "texture.png", "votes.json"]
    metadata = json.loads(folder.metadata.read_text())
    assert tuple(metadata) == METADATA_KEYS
    assert (metadata["id"], metadata["status"]) == (31, "to_clean")
    assert metadata["color_of_scan"] == "#C86432"
    assert json.loads(folder.votes.read_text()) == []
    assert (photos / "IMG_1.HEIC").exists()


def test_existing_hold_is_refused_then_backed_up(setup):
    photos, settings, _ = setup
    folder = generate.generate_hold(photos, "0000000031", settings)
    (folder.root / "marker").write_text("old")
    with pytest.raises(DigitizerError, match="already exists"):
        generate.generate_hold(photos, "0000000031", settings)
    generate.generate_hold(photos, "0000000031", settings, overwrite=True)
    assert not (folder.root / "marker").exists()
    assert len(list(settings.work_dir.glob("*/*/replaced/marker"))) == 1


def test_failed_generation_leaves_existing_hold_alone(setup):
    photos, settings, engine = setup
    folder = generate.generate_hold(photos, "0000000031", settings)
    before = folder.metadata.read_text()
    engine.error = "nope"
    with pytest.raises(DigitizerError, match="nope"):
        generate.generate_hold(photos, "0000000031", settings, overwrite=True)
    assert folder.metadata.read_text() == before


def test_empty_photo_folder(tmp_path):
    with pytest.raises(DigitizerError, match="No photos"):
        generate.find_photos(tmp_path)


@pytest.mark.parametrize("bad", ["", "0", "-1", "abc", "12345678901", "../1"])
def test_bad_hold_ids(bad):
    with pytest.raises(DigitizerError):
        normalize_hold_id(bad)


def test_hold_id_is_padded():
    assert normalize_hold_id("31") == "0000000031"
    assert new_metadata("0000000031")["hold_id"] == "0000000031"


def test_average_color_ignores_unused_black(tmp_path):
    image = Image.new("RGB", (10, 10))
    image.paste((10 * 16, 32, 48), (0, 0, 5, 10))
    image.save(tmp_path / "t.png")
    assert average_color(tmp_path / "t.png") == "#A02030"


def test_apple_engine_explains_non_mac(monkeypatch):
    monkeypatch.setattr(apple.platform, "system", lambda: "Linux")
    with pytest.raises(DigitizerError, match="needs a Mac"):
        apple.AppleEngine().check()


def test_apple_engine_retries_then_reports_reasons(tmp_path, monkeypatch):
    commands = []

    def fake_run(command, log_path):
        commands.append(command)
        return "not enough overlap"

    engine = apple.AppleEngine()
    monkeypatch.setattr(engine, "check", lambda: None)
    monkeypatch.setattr(engine, "build", lambda: Path("tool"))
    monkeypatch.setattr(apple, "_run_logged", fake_run)
    with pytest.raises(DigitizerError, match="not enough overlap"):
        engine.generate(tmp_path, tmp_path / "out", detail="medium")
    assert len(commands) == 3
    assert "high" not in commands[0] and "--no-masking" in commands[2]


def test_wrong_blender_path(tmp_path):
    settings = Settings(tmp_path, tmp_path, "", str(tmp_path / "missing"))
    with pytest.raises(DigitizerError, match="BLENDER_PATH"):
        config.find_blender(settings)


def test_cli_prints_errors_without_traceback(tmp_path, capsys):
    assert cli.main(["generate", str(tmp_path / "nope"), "--hold-id", "1"]) == 1
    assert "Photo folder not found" in capsys.readouterr().err


def test_apple_engine_starts_with_an_empty_output_folder(tmp_path, monkeypatch):
    """Object Capture fails with invalidOutput if the folder already contains a file."""

    def fake_run(command, log_path):
        attempt_dir = Path(command[2])
        assert list(attempt_dir.iterdir()) == []
        assert attempt_dir not in log_path.parents
        (attempt_dir / "m.obj").touch()
        (attempt_dir / "m_tex0.png").touch()

    engine = apple.AppleEngine()
    monkeypatch.setattr(engine, "check", lambda: None)
    monkeypatch.setattr(engine, "build", lambda: Path("tool"))
    monkeypatch.setattr(apple, "_run_logged", fake_run)
    model = engine.generate(tmp_path, tmp_path / "out", detail="medium")
    assert model.obj.name == "m.obj"


def test_overwrite_keeps_what_people_added(setup):
    photos, settings, _ = setup
    folder = generate.generate_hold(
        photos, "0000000031", settings, info={"manufacturer": "Volx", "size": "M"}
    )
    old = json.loads(folder.metadata.read_text()) | {"note": "nice", "created_at": 5, "status": ""}
    folder.metadata.write_text(json.dumps(old))
    folder.votes.write_text('["vote"]')
    generate.generate_hold(
        photos, "0000000031", settings, overwrite=True, info={"size": "L", "model": None}
    )
    new = json.loads(folder.metadata.read_text())
    assert (new["manufacturer"], new["note"], new["created_at"]) == ("Volx", "nice", 5)
    assert (new["size"], new["model"], new["status"]) == ("L", "unknown", "to_clean")
    assert folder.votes.read_text() == '["vote"]'


def test_home_folder_is_expanded(monkeypatch):
    monkeypatch.setenv("HOLDS_DIR", "~/somewhere")
    assert config.load_settings().holds_dir == Path.home() / "somewhere"


def test_several_textures_are_refused(tmp_path):
    for name in ("m.obj", "m_tex0.png", "m_tex1.png"):
        (tmp_path / name).touch()
    with pytest.raises(DigitizerError, match="lower --detail"):
        apple.find_model(tmp_path)
