"""Reading and changing the colour texture inside a GLB file."""

from __future__ import annotations

import io
import json
import struct
from array import array
from pathlib import Path

from PIL import Image, ImageDraw, ImageStat

from .errors import DigitizerError
from .textures import MAX_TEXTURE_BYTES, MAX_TEXTURE_SIDE, average_color, prepare_texture

INDEX_TYPES = {5121: "B", 5123: "H", 5125: "I"}
FLOAT = 5126


class Glb:
    def __init__(self, path: Path):
        data = path.read_bytes()
        if len(data) < 20 or data[:4] != b"glTF":
            raise DigitizerError(f"{path} is not a GLB file")
        length = struct.unpack_from("<I", data, 12)[0]
        self.path = path
        self.json = json.loads(data[20 : 20 + length])
        self.binary = data[20 + length + 8 :]
        textured = [
            index
            for index, material in enumerate(self.json.get("materials", []))
            if "baseColorTexture" in material.get("pbrMetallicRoughness", {})
        ]
        if len(textured) != 1:
            raise DigitizerError(
                f"The hold must use exactly one material with a colour texture, found "
                f"{len(textured)}. Fix the materials in Blender."
            )
        self.material = textured[0]
        info = self.json["materials"][self.material]["pbrMetallicRoughness"]["baseColorTexture"]
        self.image = self.json["images"][self.json["textures"][info["index"]]["source"]]
        self.uv_set = info.get("texCoord", 0)

    def view(self, index: int) -> bytes:
        view = self.json["bufferViews"][index]
        start = view.get("byteOffset", 0)
        return self.binary[start : start + view["byteLength"]]

    def _numbers(self, accessor_index: int, typecode: str, width: int) -> array:
        """Read a tightly packed accessor, which is how Blender writes them."""
        accessor = self.json["accessors"][accessor_index]
        numbers = array(typecode)
        start = accessor.get("byteOffset", 0)
        size = accessor["count"] * width * numbers.itemsize
        numbers.frombytes(self.view(accessor["bufferView"])[start : start + size])
        return numbers

    def surface_mask(self, size: tuple[int, int]) -> Image.Image:
        """White where the texture is used by the model, black elsewhere."""
        mask = Image.new("L", size)
        draw = ImageDraw.Draw(mask)
        for mesh in self.json["meshes"]:
            for primitive in mesh["primitives"]:
                uv_index = primitive["attributes"].get(f"TEXCOORD_{self.uv_set}")
                if primitive.get("material") != self.material or uv_index is None:
                    continue
                if self.json["accessors"][uv_index]["componentType"] != FLOAT:
                    raise DigitizerError(f"{self.path} has an unsupported texture mapping")
                uv = self._numbers(uv_index, "f", 2)
                points = [
                    (u * size[0], v * size[1]) for u, v in zip(uv[::2], uv[1::2], strict=True)
                ]
                kind = self.json["accessors"][primitive["indices"]]["componentType"]
                corners = self._numbers(primitive["indices"], INDEX_TYPES[kind], 1)
                for i in range(0, len(corners), 3):
                    draw.polygon([points[corner] for corner in corners[i : i + 3]], fill=255)
        return mask

    def surface_color(self) -> str:
        """Average colour of the visible surface, without cut-off or unused texture areas."""
        with Image.open(io.BytesIO(self.view(self.image["bufferView"]))) as image:
            return average_color(image, self.surface_mask(image.size))

    def replace_image(self, png: bytes) -> None:
        """Swap the colour texture and rewrite the file."""
        target = self.image["bufferView"]
        binary = bytearray()
        for index, view in enumerate(self.json["bufferViews"]):
            content = png if index == target else self.view(index)
            view["byteOffset"], view["byteLength"] = len(binary), len(content)
            binary += content + b"\0" * (-len(content) % 4)
        self.image["mimeType"] = "image/png"
        self.json["buffers"][0]["byteLength"] = len(binary)
        self.binary = bytes(binary)
        text = json.dumps(self.json, ensure_ascii=False, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        total = 12 + 8 + len(text) + 8 + len(binary)
        self.path.write_bytes(
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(text), b"JSON")
            + text
            + struct.pack("<I4s", len(binary), b"BIN\0")
            + self.binary
        )


def export_texture(glb_path: Path, destination: Path) -> None:
    """Save the GLB's colour texture as a web-sized PNG, shrinking it in the GLB too if needed."""
    glb = Glb(glb_path)
    data = glb.view(glb.image["bufferView"])
    destination.write_bytes(data)
    with Image.open(io.BytesIO(data)) as image:
        fits = image.format == "PNG" and max(image.size) <= MAX_TEXTURE_SIDE
    if not fits or len(data) > MAX_TEXTURE_BYTES:
        prepare_texture(destination, destination)
        glb.replace_image(destination.read_bytes())


def recolor_texture(source: Path, destination: Path, color: str, glb: Path) -> None:
    """Repaint the texture of a hold in another colour, keeping its light and dark details."""
    with Image.open(source) as image:
        gray = image.convert("L")
    # Only the visible surface counts: the texture may still contain floor that was cut off.
    mean = ImageStat.Stat(gray, Glb(glb).surface_mask(gray.size)).mean[0] or 1
    target = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    channels = [
        gray.point([min(255, round(level / mean * channel)) for level in range(256)])
        for channel in target
    ]
    Image.merge("RGB", channels).save(destination)
