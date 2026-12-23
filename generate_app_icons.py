#!/usr/bin/env python3
"""Generate JARVIS desktop and Android launcher icons from one design."""

import math
import struct
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ANDROID_RES = Path("mobile-app/android/app/src/main/res")
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
ANDROID_DENSITIES = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)


def _make_png(size: int, background: bool = False) -> bytes:
    center = size / 2
    scale = size / 512
    outer, middle, inner, core = (value * scale for value in (210, 145, 82, 34))
    line = max(1.0, 12 * scale)
    dark = (6, 17, 31, 255) if background else (0, 0, 0, 0)
    pixels = bytearray()

    def composite(base, color, alpha):
        if alpha <= 0:
            return base
        out_alpha = alpha + base[3] * (255 - alpha) // 255
        if not out_alpha:
            return (0, 0, 0, 0)
        channels = tuple(
            min(
                255,
                (color[index] * alpha + base[index] * base[3] * (255 - alpha) // 255)
                // out_alpha,
            )
            for index in range(3)
        )
        return (*channels, out_alpha)

    for y in range(size):
        dy = y + 0.5 - center
        for x in range(size):
            distance = math.hypot(x + 0.5 - center, dy)
            pixel = dark

            glow_strength = max(0.0, 1.0 - abs(distance - outer) / max(1.0, 18 * scale))
            if glow_strength:
                pixel = composite(pixel, (0, 200, 255), int(glow_strength * 70))

            outer_coverage = max(0.0, 1.0 - abs(distance - outer) / (line / 2 + 0.75))
            if outer_coverage:
                pixel = composite(pixel, (0, 200, 255), int(255 * outer_coverage))

            middle_coverage = max(0.0, 1.0 - abs(distance - middle) / (3 * scale + 0.75))
            if middle_coverage:
                pixel = composite(pixel, (102, 255, 255), int(240 * middle_coverage))

            if distance <= inner:
                pixel = composite(pixel, (0, 210, 255), 220)
            inner_coverage = max(0.0, 1.0 - abs(distance - inner) / (3 * scale + 0.75))
            if inner_coverage:
                pixel = composite(pixel, (0, 255, 255), int(255 * inner_coverage))
            if distance <= core:
                pixel = composite(pixel, (255, 255, 255), 255)

            pixels.extend(pixel)

    scanlines = b"".join(
        b"\x00" + pixels[row * size * 4 : (row + 1) * size * 4]
        for row in range(size)
    )
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", header) + _png_chunk(b"IDAT", zlib.compress(scanlines)) + _png_chunk(b"IEND", b"")


def _make_ico(sizes) -> bytes:
    images = [_make_png(size) for size in sizes]
    directory_size = 6 + 16 * len(images)
    entries = []
    offset = directory_size
    for size, image in zip(sizes, images):
        dimension = 0 if size == 256 else size
        entries.append(
            struct.pack(
                "<BBBBHHII",
                dimension,
                dimension,
                0,
                0,
                1,
                32,
                len(image),
                offset,
            )
        )
        offset += len(image)
    return struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries) + b"".join(images)


def _write_android_resources(root: Path) -> None:
    for folder, size in ANDROID_DENSITIES.items():
        target = root / ANDROID_RES / folder
        target.mkdir(parents=True, exist_ok=True)
        icon = _make_png(size, background=True)
        (target / "ic_launcher.png").write_bytes(icon)
        (target / "ic_launcher_round.png").write_bytes(icon)

    values = root / ANDROID_RES / "values"
    values.mkdir(parents=True, exist_ok=True)
    (values / "launcher_icon_colors.xml").write_text(
        """<resources>
    <color name="launcher_background">#06111F</color>
</resources>
""",
        encoding="utf-8",
    )

    adaptive = root / ANDROID_RES / "mipmap-anydpi-v26"
    adaptive.mkdir(parents=True, exist_ok=True)
    adaptive_xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
"""
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        (adaptive / name).write_text(adaptive_xml, encoding="utf-8")

    foreground = root / ANDROID_RES / "drawable" / "ic_launcher_foreground.xml"
    foreground.parent.mkdir(parents=True, exist_ok=True)
    foreground.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="@android:color/transparent"
        android:strokeColor="#00C8FF"
        android:strokeWidth="4"
        android:pathData="M54,14 A40,40 0,1 1,54,94 A40,40 0,1 1,54,14 Z" />
    <path
        android:fillColor="@android:color/transparent"
        android:strokeColor="#66FFFF"
        android:strokeWidth="2"
        android:pathData="M54,27 A27,27 0,1 1,54,81 A27,27 0,1 1,54,27 Z" />
    <path
        android:fillColor="#00D2FF"
        android:strokeColor="#00FFFF"
        android:strokeWidth="2"
        android:pathData="M54,37 A17,17 0,1 1,54,71 A17,17 0,1 1,54,37 Z" />
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M54,47 A7,7 0,1 1,54,61 A7,7 0,1 1,54,47 Z" />
</vector>
""",
        encoding="utf-8",
    )


def generate_icons(root: Path = ROOT) -> None:
    root = Path(root)
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    (assets / "jarvis.png").write_bytes(_make_png(512))
    (assets / "jarvis.ico").write_bytes(_make_ico(ICON_SIZES))
    _write_android_resources(root)


if __name__ == "__main__":
    generate_icons()
