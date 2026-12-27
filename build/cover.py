"""生成 README 使用的两张封面。只读本地字体，渲染在独立进程中进行。

使用 Blender 5.3、Python 3.10+、numpy、Pillow、fonttools、brotli。
运行 python build/cover.py ../jidekaixin2dian.github.io/fonts
Blender 未加入 PATH 时可传 --blender 可执行文件路径。默认使用 CPU，--gpu 使用 OptiX。
--palette 可选 titanium（默认）、pine、copper 或 graphite。用 --out 指定另一输出目录以保留现用封面。
字体文件和授权见
https://github.com/jidekaixin2dian/jidekaixin2dian.github.io/tree/e28aead2a76386c420c109638c89db997bb5c073/fonts
"""

import argparse
import hashlib
import subprocess
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "assets" / "profile"
SCENE = Path(__file__).resolve().with_name("cover_blender_scene.py")
FONTS = {
    "jk-text": "0fd969c444076ef8ca1091ca90247db3d8a5ae3f68a2e6977ac20b341841fba5",
    "manrope-latin": "a03e40f3d53430e2688e573fbe36be76b3dfb8ab5f404aec8f06965f2bb16e78",
}
SCALE = 2


def check_fonts(folder):
    for name, expected in FONTS.items():
        path = folder / f"{name}.woff2"
        if not path.is_file():
            raise FileNotFoundError(f"找不到字体文件 {path}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"请使用文件开头标注的字体版本。{path.name}")


@lru_cache(None)
def face(folder, name, weight):
    with TTFont(folder / f"{name}.woff2") as font:
        font.flavor = None
        instance = instantiateVariableFont(font, {"wght": weight})
        buf = BytesIO()
        instance.save(buf)
        return buf.getvalue()


# 电影胶片色卡中的银盐、北欧冬日和罗马午后。各组依次为材质、字色、小字、标点和背景。
PALETTES = {
    "titanium": ("titanium", "#17191d", "#42484d", "#f24f19", "f4f5f6"),
    "graphite": ("titanium", "#f4f3ee", "#c8c7c3", "#ff5e29", "0c0d0e"),
    "pine": ("pine", "#0d2426", "#335253", "#bd6a35", "eff4f6"),
    "copper": ("copper", "#321912", "#684035", "#bc4a25", "f7f3ef"),
}


def backdrop(width, height, mobile, palette):
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    pixels = np.empty((height, width, 3), dtype=np.float32)
    pixels[:] = np.frombuffer(bytes.fromhex(PALETTES[palette][-1]), dtype=np.uint8)

    def light(color, cx, cy, rx, ry, slope, strength=1):
        dx = x - cx
        distance = (dx / rx) ** 2 + ((y - cy + slope * dx) / ry) ** 2
        alpha = strength * np.exp(-distance)
        rgb = np.frombuffer(bytes.fromhex(color), dtype=np.uint8)
        pixels[:] += (rgb - pixels) * alpha[:, :, None]

    if palette == "titanium":
        light("ffffff", 0.45, 0.52, 0.32, 0.74, 1.28)
        light("c2c8cc", 0.88, 0.50, 0.35, 0.90, 0.65, 0.87)
        light("eef2f3", 0.71, 0.12, 0.31, 0.42, 2.1)
        light("969ea7", 0.99, 0.90, 0.35, 0.32, 0.49, 0.60)
    elif palette == "graphite":
        light("202123", 0.48, 0.09, 0.32, 0.83, 1.65)
        light("454649", 0.885, 0.50, 0.286, 0.80, 0.53, 0.97)
        light("919296", 0.845, 0.05, 0.26, 0.27, 1.82, 0.81)
        light("141516", 0.77, 1.05, 0.27, 0.37, 0.68, 0.91)
    elif palette == "pine":
        light("fafafa", 0.38, 0.32, 0.39, 0.67, 1)
        light("a9c4c4", 0.88, 0.61, 0.34, 0.90, 0.65, 0.97)
        light("e8f2ec", 0.735, 0.10, 0.275, 0.38, 1.85)
        light("658584", 0.98, 0.99, 0.24, 0.36, 0.56, 0.61)
    elif palette == "copper":
        light("fdfaf5", 0.50, 0.44, 0.47, 0.60, 2.15)
        light("d7b09c", 0.87, 0.56, 0.39, 1.10, -0.57, 0.74)
        light("fff9f1", 0.75, 0.16, 0.26, 0.36, 1.55)
        light("bf9985", 0.98, 0.84, 0.45, 0.55, 0.80, 0.90)

    # 阴影落在最低的那段弧面下，手机上位置跟着构图移动。
    sx, sy = (0.79, 0.865) if mobile else (0.81, 0.94)
    light("0c0d0e", sx, sy, 0.045, 0.021, 0, 0.38)
    light("1c1a18", sx - 0.01, sy, 0.092, 0.042, 0, 0.26)
    light("2a2727", sx - 0.02, sy, 0.145, 0.13, 0.12, 0.16)
    return Image.fromarray(np.rint(pixels).astype(np.uint8))


def lettering(size, fonts, mobile, palette):
    _, ink, caption, accent, _ = PALETTES[palette]
    # 字先按最终尺寸的两倍排好，再整体缩小，避免字间距舍入误差。
    scale = SCALE * 2
    layer = Image.new("RGBA", (size[0] * 2, size[1] * 2))
    pen = ImageDraw.Draw(layer)

    @lru_cache(None)
    def font(name, weight, points):
        return ImageFont.truetype(BytesIO(face(fonts, name, weight)), points * scale)

    def line(x, baseline, text, points, weight, color=ink, tracking=0):
        for char in text:
            glyph = font("manrope-latin" if char.isascii() else "jk-text", weight, points)
            pen.text((round(x * scale), baseline * scale), char, font=glyph, fill=color, anchor="ls")
            x += glyph.getlength(char) / scale + tracking
        return x

    mark_x, mark_y, mark_size = (50, 97, 68) if mobile else (85, 112, 62)
    end = line(mark_x, mark_y, "jk", mark_size, 800, tracking=-4)
    line(end + 2, mark_y, ".", mark_size, 800, accent)
    if mobile:
        line(45, 226, "记得", 92, 710, tracking=-3)
        line(45, 329, "开心一点", 92, 710, tracking=-3)
        line(49, 422, "和 AI 一起做工具，", 40, 510, caption)
        line(49, 476, "也给 AI 写插件。", 40, 510, caption)
    else:
        line(79, 302, "记得开心一点", 112, 705, tracking=-4)
        line(84, 391, "和 AI 一起做工具，也给 AI 写插件。", 34, 470, caption, 0.2)
    return layer.resize(size, Image.Resampling.LANCZOS)


def cover(knot, fonts, mobile, palette):
    if mobile:
        width, height, span, cx, cy = 864, 530, 374, 635, 257
    else:
        width, height, span, cx, cy = 1440, 500, 425, 1108, 245
    size = (width * SCALE, height * SCALE)
    span *= SCALE
    art = knot.resize((span, round(span * knot.height / knot.width)), Image.Resampling.LANCZOS)
    left = round(cx * SCALE - art.width / 2)
    top = round(cy * SCALE - art.height / 2)
    text = lettering(size, fonts, mobile, palette)
    gap = left - text.getbbox()[2]
    margin = min(top, size[1] - top - art.height, size[0] - left - art.width)
    if gap < 30 * SCALE or margin < 16 * SCALE:
        raise ValueError("请检查文字间距与三叶结的边缘留白。")

    image = backdrop(*size, mobile, palette).convert("RGBA")
    image.alpha_composite(art, (left, top))
    image.alpha_composite(text)
    return image.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", type=Path)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--palette", choices=PALETTES, default="titanium")
    args = parser.parse_args()
    try:
        check_fonts(args.fonts)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with TemporaryDirectory() as directory:
        png = Path(directory).resolve() / "knot.png"
        command = [
            args.blender, "--background", "--factory-startup", "--python-exit-code", "1",
            "--python", str(SCENE), "--", str(png), "--finish", PALETTES[args.palette][0],
        ]
        if args.gpu:
            command.append("--gpu")
        subprocess.run(command, check=True)
        with Image.open(png) as render:
            knot = render.crop(render.getbbox())
        for mobile, name in [(False, "cover.webp"), (True, "cover-mobile.webp")]:
            image = cover(knot, args.fonts, mobile, args.palette)
            image.save(Path(directory) / name, quality=96, method=6)
        args.out.mkdir(parents=True, exist_ok=True)
        for path in Path(directory).glob("*.webp"):
            (args.out / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    main()
