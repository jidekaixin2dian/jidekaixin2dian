"""Render the README from the frozen Git trees in herbarium-data.json.

python build/herbarium.py NotoSerifSC-VF.ttf

Uses Python 3.10+, fonttools and Noto Serif SC. Font source:
https://github.com/google/fonts/tree/3be84ecb1cb6f259e6766badc72d86fcb28f5232/ofl/notoserifsc
Only the letterforms used on the plates are outlined. The plants are SVG paths.
"""

import argparse
import hashlib
import json
import math
import random
from html import escape
from pathlib import Path

from fontTools.misc.roundTools import otRound
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "assets" / "herbarium"
PAPER = "#f7f3e8"
INK = "#242c24"


def path(d, fill="none", stroke="none", weight=1, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{weight}" {extra}/>'


def point(x, y):
    return f"{x:.2f},{y:.2f}"


def text(x, y, value, size, color=INK, italic=False):
    family = "Georgia,serif" if italic else "ui-monospace,Consolas,monospace"
    style = "italic" if italic else "normal"
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-family="{family}" font-style="{style}">{escape(value)}</text>'


class Letterpress:
    def __init__(self, font):
        self.cmap = font.getBestCmap()
        self.glyphs = font.getGlyphSet(location={"wght": 660})
        self.units = font["head"].unitsPerEm
        self.cache = {}

    def line(self, value, x, y, size, color=INK, advance=None):
        step = advance or size
        paths = []
        for i, char in enumerate(value):
            if char not in self.cache:
                pen = SVGPathPen(self.glyphs, ntos=lambda n: str(otRound(n)))
                self.glyphs[self.cmap[ord(char)]].draw(pen)
                self.cache[char] = pen.getCommands()
            scale = size / self.units
            paths.append(
                path(
                    self.cache[char],
                    fill=color,
                    extra=f'transform="translate({x + i * step:.2f} {y}) scale({scale} {-scale})"',
                )
            )
        return "".join(paths)


def leaf(x, y, ex, ey, breadth, fill, vein, ribs=False):
    dx, dy = ex - x, ey - y
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length

    def at(t, w=0):
        return point(x + dx * t + nx * w, y + dy * t + ny * w)

    blade = path(
        f"M{at(0)} Q{at(0.48, breadth * 1.15)} {at(1)} Q{at(0.61, -breadth)} {at(0)}Z",
        fill,
        vein,
        0.48,
    )
    blade += path(
        f"M{at(0.03)}Q{at(0.5, breadth * 0.1)} {at(0.96)}", stroke=vein, weight=0.56
    )
    if ribs:
        for t in (0.25, 0.42, 0.59, 0.73):
            w = breadth * math.sin(math.pi * t) * 0.36
            blade += path(
                f"M{at(t)}l{point(dx * 0.1 + nx * w, dy * 0.1 + ny * w)}M{at(t)}l{point(dx * 0.1 - nx * w, dy * 0.1 - ny * w)}",
                stroke=vein,
                weight=0.42,
            )
    return blade


def grass(curve, count, rng):
    parts = []
    for t, side in [(0.26, -1), (0.38, 1), (0.48, -1)]:
        x, y = curve(t)
        parts.append(
            leaf(
                x,
                y,
                x + side * rng.uniform(18, 33),
                y - rng.uniform(24, 46),
                3,
                "#949869",
                "#546449",
            )
        )
    n = 4 + round(math.log2(count + 1))
    for i in range(n):
        t = 0.59 + 0.39 * i / n
        x, y = curve(t)
        side = (-1) ** i
        length = (1 - 0.45 * i / n) * rng.uniform(12, 18)
        tx, ty = direction(curve, t)
        ex, ey = (
            x + (tx - ty * side * 0.59) * length,
            y + (ty + tx * side * 0.59) * length,
        )
        parts.append(
            path(
                f"M{point(ex, ey)}l{point((tx - ty * side * 0.36) * length, (ty + tx * side * 0.36) * length)}",
                stroke="#796c45",
                weight=0.72,
            )
        )
        parts.append(
            leaf(x, y, ex, ey, 5.4, "#d6aa68" if i % 3 else "#bd844d", "#71583b", True)
        )
    return "".join(parts)


def direction(curve, t):
    u, v = curve(t - 0.002)
    x, y = curve(t + 0.002)
    length = math.hypot(x - u, y - v)
    return (x - u) / length, (y - v) / length


def fern_pinna(x, y, ex, ey, width, shade):
    # Each leaflet has a serrated outline and oblique secondary veins.
    dx, dy = ex - x, ey - y
    size = math.hypot(dx, dy)
    nx, ny = -dy / size, dx / size

    def pt(t, amount):
        return point(x + dx * t + nx * amount, y + dy * t + ny * amount)

    edges = [pt(0, 0)]
    veins = []
    for side in (1, -1):
        indices = range(1, 7) if side == 1 else range(6, 0, -1)
        for j in indices:
            t = j / 8
            w = width * math.sin(math.pi * t) ** 0.82
            teeth = [pt(t - 0.045, side * w * 0.50), pt(t + 0.045, side * w)]
            edges.extend(teeth if side == 1 else reversed(teeth))
            veins.append("M" + pt(t - 0.08, 0) + "L" + pt(t + 0.035, side * w * 0.89))
        edges.append(pt(1, 0) if side == 1 else pt(0, 0))
    return path("M" + "L".join(edges) + "Z", shade, "#3c5946", 0.45) + path(
        "M" + pt(0, 0) + "L" + pt(1, 0) + "".join(veins), stroke="#486348", weight=0.43
    )


def fern(curve, count, rng):
    parts = []
    n = 8 + round(math.log2(count + 1))
    for i in range(n):
        t = 0.24 + 0.76 * i / n
        x, y = curve(t)
        tx, ty = direction(curve, t)
        w = (14 + 15 * math.log2(count + 1) / 4) * math.sin(
            math.pi * (0.21 + 0.77 * i / n)
        ) ** 0.82
        for side in (-1, 1):
            ex, ey = (
                x + (-ty * side + tx * 0.66) * w,
                y + (tx * side + ty * 0.66) * w + rng.uniform(-2, 2),
            )
            parts.append(
                fern_pinna(
                    x, y, ex, ey, w * 0.21, "#5e805e" if side == 1 else "#96a883"
                )
            )
    return "".join(parts)


def poppy(curve, count, rng, bloom):
    parts = []
    x, y = curve(1)
    if bloom:
        petals = []
        for i in range(5):
            a = i * 72 + rng.uniform(-12, 12)
            petal = path(
                "M0 1 C-8-7-22-12-20-26 Q-20-37-11-35 Q-4-40 3-35 Q14-39 20-28 Q24-14 4 0Z",
                ["#b85642", "#c9684d", "#cf7958", "#a94638", "#c3634b", "#d27b58"][i],
                "#854d3f",
                0.65,
            )
            for j in (-12, -6, 0, 6, 12):
                petal += path(
                    f"M0 0Q{j} -12 {j * 1.2} {-28 + abs(j) * 0.24}",
                    stroke="#934a39",
                    weight=0.52,
                )
            petals.append(
                f'<g transform="rotate({a:.1f}) scale({rng.uniform(0.90, 1.23):.2f} {rng.uniform(0.84, 1.12):.2f})">{petal}</g>'
            )
        for j in range(25):
            a = 2 * math.pi * j / 25
            ex, ey = 9 * math.cos(a), 9 * math.sin(a)
            petals.append(path(f"M0 0L{point(ex, ey)}", stroke="#3c3929", weight=0.76))
            petals.append(
                f'<circle cx="{ex:.2f}" cy="{ey:.2f}" r="1.12" fill="#433a27"/>'
            )
        petals.append('<circle r="4.8" fill="#77805c" stroke="#454e38"/>')
        parts.append(
            f'<g transform="translate({x:.2f} {y:.2f}) rotate(-17) scale(1.04 .83)">{"".join(petals)}</g>'
        )
    else:
        capsule = path(
            "M-2 2Q-4-1-6-6Q-13-17-6-22L6-22Q13-16 6-5L2 2Z", "#9da083", "#565e45", 0.8
        )
        for d in (-4, -2, 0, 2, 4):
            capsule += path(
                f"M{d} -22Q{d * 2.1} -14 {d * 0.5} 0", stroke="#65705a", weight=0.56
            )
        capsule += path(
            "M-8-23l4-2 2 1 2-3 2 3 2-1 5 2-5 2h-8z", "#696e51", "#49513c", 0.7
        )
        parts.append(
            f'<g transform="translate({x:.2f} {y:.2f}) rotate({rng.uniform(-22, 22):.1f})">{capsule}</g>'
        )
    lx, ly = curve(0.36)
    parts.append(
        leaf(
            lx,
            ly,
            lx + rng.choice([-1, 1]) * 24,
            ly - 26,
            5,
            "#9ca68b",
            "#67765c",
            True,
        )
    )
    return "".join(parts)


def stalk_curve(base_x, tip_x, tip_y, bend, sweep):
    def at(t):
        arc = math.sin(math.pi * t)
        x = base_x + (tip_x - base_x) * t**1.55 + bend * arc
        y = 270 + (tip_y - 270) * t - sweep * arc
        return x, y

    return at


def specimen(project, species):
    folders = sorted(
        project["directories"].items(), key=lambda item: (-item[1], item[0])
    )
    angles = (
        sorted([2 * i / (len(folders) - 1) - 1 for i in range(len(folders))], key=abs)
        if len(folders) > 1
        else [0]
    )
    max_count = folders[0][1]
    plants = []
    for rank, ((folder, count), spread) in enumerate(zip(folders, angles)):
        seed = hashlib.sha256((project["revision"] + "/" + folder).encode()).digest()
        rng = random.Random(seed)
        size = math.log1p(count) / math.log1p(max_count)
        ex = 146 + spread * 96 + rng.uniform(-5, 5)
        ey = 44 + (1 - size) * 105
        bx = 141 + rng.uniform(-5, 5)
        bend = -spread * rng.uniform(12, 28) + rng.uniform(-12, 12)
        sweep = rng.uniform(9, 19) * abs(spread)

        curve = stalk_curve(bx, ex, ey, bend, sweep)

        stem = "M" + " L".join(point(*curve(i / 22)) for i in range(23))
        group = path(
            stem,
            stroke="#4a5d47" if species != 0 else "#776a45",
            weight=1.05 + 0.7 * size,
        )
        if species == 0:
            group += grass(curve, count, rng)
        elif species == 1:
            group += fern(curve, count, rng)
        else:
            group += poppy(curve, count, rng, rank == 0)
        plants.append(f"<g><title>{escape(folder)} · {count}</title>{group}</g>")
    # Thin rootlets and a translucent paper mounting strip.
    for k in range(9):
        dx = (k - 4) * 3.3
        plants.append(
            path(
                f"M{142 + k % 3} 260q-2 12 {dx:.1f} {23 + k % 4 * 2}l{dx * 0.25:.1f} {3 + k % 3}",
                stroke="#8a7759",
                weight=0.7,
            )
        )
    plants.append(
        path("M119 235l43-5 2 12-44 5z", "#ddc990", "#bda877", 0.6, 'opacity=".72"')
    )
    return "".join(plants)


def svg(width, height, vw, vh, title, parts):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {vw} {vh}" role="img"><title>{escape(title)}</title><rect width="100%" height="100%" fill="{PAPER}"/>'
        + "\n".join(parts)
        + "</svg>\n"
    )


def header(typeface, mobile=False):
    if mobile:
        parts = [
            typeface.line("代码植物志", 17, 67, 52),
            path("M309 22v52", stroke="#aeaa91", weight=1),
            typeface.line("记得开心一点", 323, 48, 28),
            text(324, 77, "jidekaixin2dian", 23, "#626955", True),
        ]
        return svg(550, 94, 550, 94, "代码植物志 · 记得开心一点", parts)
    parts = [
        typeface.line("代码植物志", 30, 80, 63, advance=67),
        path("M515 25v50", stroke="#aeaa91", weight=1),
        typeface.line("记得开心一点", 540, 49, 22),
        text(541, 76, "Herbarium / jidekaixin2dian", 19, "#626955", True),
    ]
    return svg(846, 107, 846, 107, "代码植物志 · 记得开心一点", parts)


def plate(typeface, project, species, mobile):
    names = ["帧律", "工具闸门", "磁盘体检"]
    labels = ["游戏帧时间测量", "对话工具管理", "磁盘占用分析"]
    latin = project["repository"]
    plant = specimen(project, species)
    # The vertical plate works like a book illustration. The small-screen edition
    # is a horizontal specimen label with its own crop and reading size.
    if mobile:
        parts = [
            f'<g transform="translate(26 4) scale(.75)">{plant}</g>',
            path("M256 35v164", stroke="#c7c3ae", weight=1),
            typeface.line(names[species], 279, 96, 44),
            text(280, 135, latin, 28, "#505842", True),
            typeface.line(labels[species], 280, 182, 28, "#4c5548"),
        ]
        return svg(550, 225, 550, 225, names[species] + " · " + latin, parts)
    parts = [
        plant,
        path("M23 301H266", stroke="#aaa891", weight=0.8),
        typeface.line(names[species], 24, 344, 34),
        text(25, 369, latin, 20, "#515b49", True),
        typeface.line(labels[species], 25, 401, 20, "#485343"),
    ]
    return svg(266, 389, 290, 424, names[species] + " · " + latin, parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    args = parser.parse_args()
    data = json.loads((HERE / "herbarium-data.json").read_text("utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    with TTFont(args.font) as font:
        typeface = Letterpress(font)
        (OUT / "title.svg").write_text(header(typeface), encoding="utf-8", newline="\n")
        (OUT / "title-mobile.svg").write_text(
            header(typeface, True), encoding="utf-8", newline="\n"
        )
        species_ids = {"fps-tune": 0, "dsh-toolgate": 1, "storage-analyzer": 2}
        for project in data:
            species = species_ids[project["repository"]]
            for mobile, suffix in [(False, ""), (True, "-mobile")]:
                art = plate(typeface, project, species, mobile)
                (OUT / (project["repository"] + suffix + ".svg")).write_text(
                    art, encoding="utf-8", newline="\n"
                )


if __name__ == "__main__":
    main()
