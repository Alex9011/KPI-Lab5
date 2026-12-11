"""Fallback renderer for this lab's PlantUML component notation.

It parses component.puml with the same parser as check.py. Coordinates are the
layout for this small model; labels, providers and required edges come from
the source. GitHub Actions uses official PlantUML instead.
"""
from pathlib import Path
from xml.sax.saxutils import escape
import math
import re
import sys

from PIL import Image, ImageDraw, ImageFont
from check import ROOT, parse_model, contracts, expected_nodes, manifest_data
import json

SOURCE = (ROOT / "component.puml").read_text(encoding="utf-8")
nodes, provided, required, errors = parse_model(SOURCE)
external = "IdentityProvider" in nodes
providers, deps = contracts(external)
if errors or {n: (v[0], v[2]) for n, v in nodes.items()} != expected_nodes(external) or dict(provided) != providers or required != deps:
    raise SystemExit("Unsupported component model; use the official PlantUML renderer")

W, H, SCALE = 1480 if external else 1180, 1265, 1.5
INK, BORDER, BACK = "#252525", "#555555", "#ffffff"

def font(n, bold=False):
    candidates = [
        Path("C:/Windows/Fonts") / ("arialbd.ttf" if bold else "arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
    ]
    for f in candidates:
        if f.exists():
            return ImageFont.truetype(str(f), int(n * SCALE))
    return ImageFont.truetype("DejaVuSans.ttf", int(n * SCALE))

def xy(p):
    return tuple(round(z * SCALE) for z in p)

class Drawing:
    def __init__(self):
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            '<title>Бібліотечна система — компонентна модель</title>',
            '<desc>Rendered from component.puml by the local component renderer.</desc>',
            f'<rect width="{W}" height="{H}" fill="white"/>',
        ]
        self.image = Image.new("RGB", xy((W, H)), "white")
        self.draw = ImageDraw.Draw(self.image)

    def rect(self, x, y, w, h, fill=BACK, stroke=BORDER, sw=1.2):
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        self.draw.rectangle(xy((x, y, x+w, y+h)), fill=fill, outline=stroke, width=max(1, round(sw*SCALE)))

    def ellipse(self, x, y, rx, ry, fill=BACK, stroke=INK, sw=1.2):
        self.svg.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        self.draw.ellipse(xy((x-rx, y-ry, x+rx, y+ry)), fill=fill, outline=stroke, width=max(1, round(sw*SCALE)))

    def line(self, pts, dashed=False, arrow=False, stroke=INK, sw=1.4):
        points = " ".join(f"{x},{y}" for x, y in pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.svg.append(f'<polyline points="{points}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"{dash}/>')
        if dashed:
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                dx, dy = x2-x1, y2-y1
                distance = math.hypot(dx, dy)
                if not distance:
                    continue
                t = 0
                while t < distance:
                    e = min(t + 7, distance)
                    self.draw.line([xy((x1+dx*t/distance, y1+dy*t/distance)),
                                    xy((x1+dx*e/distance, y1+dy*e/distance))],
                                   fill=stroke, width=max(1, round(sw*SCALE)))
                    t += 12
        else:
            self.draw.line([xy(p) for p in pts], fill=stroke, width=max(1, round(sw*SCALE)), joint="curve")
        if arrow:
            x, y = pts[-1]
            px, py = pts[-2]
            a = math.atan2(y-py, x-px)
            length, angle = 9, math.pi/6
            p1 = (x-length*math.cos(a-angle), y-length*math.sin(a-angle))
            p2 = (x-length*math.cos(a+angle), y-length*math.sin(a+angle))
            self.line([p1, (x, y), p2], stroke=stroke, sw=sw)

    def text(self, x, y, text, size=15, bold=False, anchor="middle", fill=INK):
        weight = "bold" if bold else "normal"
        self.svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="middle" font-family="Arial, DejaVu Sans, sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}">{escape(text)}</text>')
        align = {"middle": "mm", "start": "lm", "end": "rm"}[anchor]
        self.draw.text(xy((x, y)), text, font=font(size, bold), fill=fill, anchor=align)

    def multiline(self, x, y, value, size=16, line_height=21, bold=False):
        labels = value.split(r"\n")
        for i, label in enumerate(labels):
            self.text(x, y+(i-(len(labels)-1)/2)*line_height, label, size, bold)

    def save(self):
        render = ROOT / "render"
        render.mkdir(exist_ok=True)
        (render / "component.svg").write_text("\n".join(self.svg + ["</svg>"]) + "\n", encoding="utf-8", newline="\n")
        self.image.save(render / "component.png")
        manifest = manifest_data("Local source-based component renderer (Pillow/SVG)", render)
        (render / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

d = Drawing()
title = re.search(r"(?m)^title (.+)$", SOURCE)[1]
system_name = re.search(r'(?m)^rectangle "([^"]+)" as System \{$', SOURCE)[1]
backend_name = re.search(r'(?m)^\s*package "([^"]+)" as Backend \{$', SOURCE)[1]
d.text(W/2, 27, title, 22, True)
d.rect(45, 175, 1070, 985, stroke="#444444", sw=1.7)
d.text(58, 192, system_name, 17, True, "start")
d.rect(75, 433, 1010, 517, stroke="#777777", sw=1.2)
d.text(88, 450, backend_name, 15, True, "start")

actors = {"Reader": (330, 85), "Librarian": (575, 85), "Cataloger": (820, 85)}
# Centers and node sizes; only layout is fixed, content is taken from the source.
boxes = {
    "UI": (575, 303, 304, 60),
    "API": (575, 508, 260, 62),
    "CatalogService": (200, 700, 212, 58),
    "MemberService": (455, 700, 212, 58),
    "LoanService": (710, 700, 212, 58),
    "AccessGuard": (985, 700, 184, 58),
    "DataAccess": (455, 902, 230, 60),
    "LibraryDB": (455, 1094, 295, 80),
}
circles = {
    "IUserUI": (575, 230),
    "ILibraryAPI": (575, 390),
    "ICatalog": (200, 615),
    "IMembers": (455, 615),
    "ILoans": (710, 615),
    "IAuthorization": (985, 615),
    "ILibraryData": (455, 827),
    "IStorage": (455, 1008),
}
if external:
    boxes["IdentityProvider"] = (1370, 700, 178, 62)
    circles["IIdentity"] = (1175, 700)

R = 10
# Draw provided associations directly from the interface/provider declarations.
for interface, provider in provided:
    x, y = circles[interface]
    cx, cy, w, h = boxes[provider]
    if interface == "IIdentity":
        d.line([(x+R, y), (cx-w/2, cy)])
    else:
        d.line([(x, y+R), (cx, cy-h/2)])

paths = {
    "D01": ([(330, 153), (567, 222)], (422, 162)),
    "D02": ([(575, 153), (575, 220)], (592, 185)),
    "D03": ([(820, 153), (583, 222)], (734, 162)),
    "D04": ([(575, 333), (575, 380)], (596, 354)),
    "D05": ([(645, 539), (645, 562), (985, 562), (985, 605)], (1004, 581)),
    "D06": ([(505, 539), (505, 562), (200, 562), (200, 605)], (220, 581)),
    "D07": ([(540, 539), (540, 582), (455, 582), (455, 605)], (477, 596)),
    "D08": ([(610, 539), (610, 582), (710, 582), (710, 605)], (731, 596)),
    "D09": ([(200, 729), (200, 790), (445, 790), (445, 827)], (221, 759)),
    "D10": ([(455, 729), (455, 817)], (476, 758)),
    "D11": ([(710, 729), (710, 790), (465, 790), (465, 827)], (731, 759)),
    "D12": ([(455, 932), (455, 998)], (476, 967)),
}
if external:
    paths["D13"] = ([(1077, 700), (1165, 700)], (1128, 685))
for dep_id in required:
    pts, pos = paths[dep_id]
    d.line(pts, dashed=True, arrow=True)
    d.text(pos[0], pos[1], dep_id, 13)

# A UML actor, component (with component icon), interface and database.
for alias, (x, y) in actors.items():
    d.ellipse(x, y-18, 11, 11)
    d.line([(x, y-7), (x, y+22)])
    d.line([(x-22, y+6), (x+22, y+6)])
    d.line([(x-16, y+40), (x, y+22), (x+16, y+40)])
    d.text(x, 139, nodes[alias][1], 16)

for alias, (x, y) in circles.items():
    d.ellipse(x, y, R, R, sw=1.5)
    if alias == "IIdentity":
        d.text(x, y-24, nodes[alias][1], 14)
    elif alias == "IAuthorization":
        d.text(x-14, y, nodes[alias][1], 14, anchor="end")
    else:
        d.text(x+14, y, nodes[alias][1], 14, anchor="start")

for alias, (cx, cy, w, h) in boxes.items():
    x, y = cx-w/2, cy-h/2
    kind, label, _, stereo = nodes[alias]
    if kind == "database":
        # The same cylinder is drawn in SVG and PNG by combining a body and ellipses.
        d.ellipse(cx, y+h-10, w/2, 10)
        d.rect(x, y+10, w, h-20, stroke=BACK)
        d.line([(x, y+10), (x, y+h-10)], stroke=BORDER)
        d.line([(x+w, y+10), (x+w, y+h-10)], stroke=BORDER)
        d.ellipse(cx, y+10, w/2, 10)
        d.multiline(cx, cy+6, label, 15, 19)
    else:
        d.rect(x, y, w, h, sw=1.4)
        # Standard UML component mark.
        ix, iy = x+w-27, y+7
        d.rect(ix, iy, 18, 19, sw=1)
        d.rect(ix-4, iy+3, 9, 5, sw=1)
        d.rect(ix-4, iy+11, 9, 5, sw=1)
        if stereo:
            d.text(cx-5, cy-13, f"«{stereo}»", 12)
            d.multiline(cx-5, cy+9, label, 14)
        else:
            d.multiline(cx-8, cy, label, 16)

note = re.search(r"(?ms)^note right of UI\s*\n(.*?)^end note", SOURCE)
if note:
    # Draw the same UML note as declared in the source.
    labels = [line.strip() for line in note[1].strip().splitlines()]
    d.line([(727, 303), (766, 303)], dashed=True, stroke=BORDER, sw=1.0)
    d.rect(766, 259, 324, 88, fill="#ffffff", stroke="#777777", sw=1.0)
    for i, item in enumerate(labels):
        d.text(783, 279 + i*23, item, 14, anchor="start")

legend = re.search(r"(?ms)^legend bottom\s*\n(.*?)^endlegend", SOURCE)[1]
for i, item in enumerate(legend.strip().splitlines()):
    d.text(57, 1185+i*24, item.strip(), 15, anchor="start")

d.save()
print("Rendered component.svg and component.png from component.puml with the local renderer")
