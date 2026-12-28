import io
import json
import struct

import pytest
from PIL import Image

from hold_digitizer import finalize, sheet
from hold_digitizer.config import Settings
from hold_digitizer.dataset import HoldFolder, new_metadata, validate_folder, write_json
from hold_digitizer.errors import DigitizerError
from hold_digitizer.glb import Glb, export_texture, recolor_texture
from hold_digitizer.textures import (
    parse_color,
)


class FakeGlb:
    def surface_color(self):
        return "#FF3200"


GOOD_REPORT = {
    "triangles": 12000,
    "size": [0.3, 0.2, 0.1],
    "min_z": 0.0,
    "origin": [0, 0, 0.05],
    "has_parent": False,
}


@pytest.fixture
def hold(tmp_path, monkeypatch):
    """A generated hold, with Blender replaced by fakes."""
    folder = HoldFolder(tmp_path / "holds" / "0000000031")
    folder.root.mkdir(parents=True)
    folder.blend.write_text("cleaned")
    folder.glb.write_text("raw")
    write_json(folder.votes, [])
    write_json(folder.metadata, new_metadata("0000000031", color="#111111", manufacturer="Volx"))
    Image.new("RGB", (4, 4), (17, 17, 17)).save(folder.texture)

    def fake_export(blend, glb, blender, copyright_text):
        glb.write_text("clean")
        return GOOD_REPORT

    monkeypatch.setattr(finalize, "recolor_texture", lambda *args: None)

    def fake_sheet(glb, destination, blender, texture=None):
        destination.parent.mkdir(exist_ok=True)
        destination.write_text("sheet")

    monkeypatch.setattr(finalize, "find_blender", lambda settings: "blender")
    monkeypatch.setattr(
        finalize, "clean_blend", lambda blender, source, out: out.write_text("no paths")
    )
    monkeypatch.setattr(finalize, "export_glb", fake_export)
    monkeypatch.setattr(finalize, "render_sheet", fake_sheet)
    monkeypatch.setattr(
        finalize,
        "export_texture",
        lambda glb, out: Image.new("RGB", (4, 4), (255, 50, 0)).save(out),
    )
    monkeypatch.setattr(finalize, "Glb", lambda path: FakeGlb())
    return folder, Settings(folder.root.parent, tmp_path / "work", "", "")


def test_finalize_completes_the_folder(hold):
    folder, settings = hold
    folder.sheet("#111111").parent.mkdir()
    folder.sheet("#111111").write_text("stale")
    (folder.root / "hold.blend1").write_text("Blender backup")
    assert finalize.finalize_hold("0000000031", settings) == []
    assert len(list(settings.work_dir.glob("*/*/hold.blend1"))) == 1
    assert folder.glb.read_text() == "clean"
    assert folder.blend.read_text() == "no paths"
    assert [p.read_text() for p in settings.work_dir.glob("*/*/hold.blend")] == ["cleaned"]
    assert [p.name for p in folder.root.glob("360/*")] == ["ff3200.png"]
    metadata = json.loads(folder.metadata.read_text())
    assert metadata["color_of_scan"] == "#FF3200"
    assert metadata["manufacturer"] == "Volx"
    assert metadata["status"] == "to_identify"  # the model is still unknown
    assert [p.name for p in settings.holds_dir.iterdir()] == ["0000000031"]


def test_finalize_rebuilds_sheets_in_other_colors(hold):
    folder, settings = hold
    finalize.add_color("0000000031", "#00FF00", settings)
    folder.sheet("#00FF00").write_text("old model")
    finalize.finalize_hold("0000000031", settings)
    assert sorted(p.name for p in folder.root.glob("360/*")) == ["00ff00.png", "ff3200.png"]
    assert folder.sheet("#00FF00").read_text() == "sheet"


def test_failed_render_changes_nothing(hold, monkeypatch):
    folder, settings = hold
    before = folder.metadata.read_text()

    def broken(*args):
        raise DigitizerError("render failed")

    monkeypatch.setattr(finalize, "render_sheet", broken)
    with pytest.raises(DigitizerError, match="render failed"):
        finalize.finalize_hold("0000000031", settings)
    assert folder.glb.read_text() == "raw"
    assert folder.metadata.read_text() == before


def test_add_color(hold):
    folder, settings = hold
    finalize.add_color("0000000031", "#00FF00", settings)
    finalize.add_color("0000000031", "#00FF00", settings)
    assert json.loads(folder.metadata.read_text())["available_colors"] == ["#00FF00"]
    assert folder.sheet("#00FF00").name == "00ff00.png"


@pytest.mark.parametrize("bad", [["blue"], [5]])
def test_bad_color_in_metadata_stops_before_any_change(hold, bad):
    folder, settings = hold
    metadata = json.loads(folder.metadata.read_text()) | {"available_colors": bad}
    folder.metadata.write_text(json.dumps(metadata))
    with pytest.raises(DigitizerError, match="Not a hex colour"):
        finalize.finalize_hold("0000000031", settings)
    assert folder.glb.read_text() == "raw"
    assert "available_colors must look like" in " ".join(validate_folder(folder))


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"triangles": 40000}, "Decimate"),
        ({"min_z": -0.1}, "back of the hold"),
        ({"origin": [0.2, 0, 0]}, "X = 0"),
        ({"has_parent": True}, "parent"),
        ({"size": [30, 20, 10]}, "size"),
    ],
)
def test_cleanup_warnings(change, expected):
    warnings = finalize.cleanup_warnings(GOOD_REPORT | change)
    assert len(warnings) == 1 and expected in warnings[0]


def test_validate_reports_differences(hold):
    folder, _ = hold
    (folder.root / "0000000031.obj").touch()
    problems = " ".join(validate_folder(folder))
    assert "missing 360/111111.png" in problems
    assert "unexpected file 0000000031.obj" in problems


def test_sheet_tiles_read_left_to_right(tmp_path, monkeypatch):
    def fake_render(blender, script, args, *, produces):
        for index in range(36):
            tile = Image.new("RGBA", (512, 512), (index, 0, 0, 255))
            tile.save(produces.parent / f"view_{index:03d}.png")

    monkeypatch.setattr(sheet, "run_script", fake_render)
    monkeypatch.setattr(sheet, "compress_png", lambda *a, **k: None)
    sheet.render_sheet(tmp_path / "hold.glb", tmp_path / "360" / "x.png", "blender")
    with Image.open(tmp_path / "360" / "x.png") as image:
        assert image.size == (3072, 3072)
        assert image.getpixel((512 * 1 + 5, 5))[0] == 1
        assert image.getpixel((5, 512 + 5))[0] == 6


def make_glb(path, texture, materials=1):
    """A square whose mapping uses only the left half of its texture."""
    buffer = io.BytesIO()
    texture.save(buffer, "PNG")
    uv = struct.pack("<8f", 0, 0, 0.5, 0, 0.5, 1, 0, 1)
    chunks = [uv, struct.pack("<6H", 0, 1, 2, 0, 2, 3), buffer.getvalue()]
    views, binary = [], b""
    for chunk in chunks:
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(chunk)})
        binary += chunk + b"\0" * (-len(chunk) % 4)
    textured = {"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}
    primitive = {"attributes": {"TEXCOORD_0": 0}, "indices": 1, "material": 0}
    text = json.dumps(
        {
            "buffers": [{"byteLength": len(binary)}],
            "bufferViews": views,
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 4},
                {"bufferView": 1, "componentType": 5123, "count": 6},
            ],
            "meshes": [{"primitives": [primitive]}],
            "materials": [textured] * materials,
            "textures": [{"source": 0}],
            "images": [{"bufferView": 2, "mimeType": "image/png"}],
        }
    ).encode()
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 0, len(text), b"JSON")
        + text
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def test_color_ignores_texture_that_is_not_on_the_model(tmp_path):
    texture = Image.new("RGB", (64, 64), (255, 255, 255))  # white floor
    texture.paste((10, 5, 3), (0, 0, 40, 64))  # nearly black hold
    make_glb(tmp_path / "hold.glb", texture)
    assert Glb(tmp_path / "hold.glb").surface_color() == "#0A0503"


def test_small_texture_is_exported_unchanged(tmp_path):
    glb = tmp_path / "hold.glb"
    make_glb(glb, Image.new("RGB", (8, 8), (1, 2, 3)))
    before = glb.read_bytes()
    export_texture(glb, tmp_path / "texture.png")
    assert glb.read_bytes() == before
    with Image.open(tmp_path / "texture.png") as image:
        assert image.getpixel((0, 0)) == (1, 2, 3)


def test_large_texture_is_shrunk_in_the_glb_too(tmp_path):
    glb = tmp_path / "hold.glb"
    make_glb(glb, Image.new("RGB", (4096, 64), (200, 0, 0)))
    export_texture(glb, tmp_path / "texture.png")
    changed = Glb(glb)
    assert changed.view(changed.image["bufferView"]) == (tmp_path / "texture.png").read_bytes()
    assert changed.surface_color() == "#C80000"
    with Image.open(tmp_path / "texture.png") as image:
        assert image.size == (2048, 32)


@pytest.mark.parametrize("materials", [0, 2])
def test_one_textured_material_is_required(tmp_path, materials):
    make_glb(tmp_path / "hold.glb", Image.new("RGB", (8, 8)), materials)
    with pytest.raises(DigitizerError, match=f"found {materials}"):
        Glb(tmp_path / "hold.glb")


def test_recolor_hits_the_target_despite_leftover_floor(tmp_path):
    texture = Image.new("RGB", (64, 64), (255, 255, 255))  # white floor
    texture.paste((90, 90, 90), (0, 0, 40, 64))
    texture.save(tmp_path / "in.png")
    make_glb(tmp_path / "hold.glb", texture)
    recolor_texture(tmp_path / "in.png", tmp_path / "out.png", "#FF8800", tmp_path / "hold.glb")
    with Image.open(tmp_path / "out.png") as image:
        assert image.getpixel((5, 5)) == (255, 136, 0)


def test_parse_color():
    assert parse_color("f80") == parse_color("#ff8800") == "#FF8800"
    with pytest.raises(DigitizerError):
        parse_color("orange")
