#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Draws one single-frame picture, entirely with code, to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png for local runs): a cat sitting primly
with a halo, eyes serenely closed, beside a tipped milk carton whose
spilled milk carries a trail of pawprints straight to its (milky) paws.
Pure standard library: no third-party packages, no network, no files read.
1024x1024 PNG, well under the 1 MiB gate cap.

Run locally:  mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2  # supersample: draw at 2048, downsample to 1024


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def hline(self, x0, x1, y, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def vgrad(self, top, bottom, y0=0, y1=None):
        y1 = self.h if y1 is None else y1
        for y in range(y0, y1):
            t = (y - y0) / max(1, y1 - y0 - 1)
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.hline(0, self.w - 1, y, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.hline(int(cx - dx), int(cx + dx), y, rgb)

    def ring(self, cx, cy, rx, ry, width, rgb):
        # Elliptical ring (halo): outer ellipse minus inner, scanline-wise.
        cx, cy, rx, ry, width = cx * SS, cy * SS, rx * SS, ry * SS, width * SS
        irx, iry = rx - width, ry - width * 0.55
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            ti = (y - cy) / iry if iry > 0 else 2
            if abs(ti) < 1:
                dxi = irx * math.sqrt(1 - ti * ti)
                self.hline(int(cx - dx), int(cx - dxi), y, rgb)
                self.hline(int(cx + dxi), int(cx + dx), y, rgb)
            else:
                self.hline(int(cx - dx), int(cx + dx), y, rgb)

    def polygon(self, pts, rgb):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(xs[i]), int(xs[i + 1]), y, rgb)

    def thick_line(self, x1, y1, x2, y2, width, rgb):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         width / 2, width / 2, rgb)

    def arc(self, cx, cy, r, a0, a1, width, rgb, ry=None):
        steps = 64
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = cx + r * math.cos(a)
            y = cy + (ry if ry is not None else r) * math.sin(a)
            if prev is not None:
                self.thick_line(prev[0], prev[1], x, y, width, rgb)
            prev = (x, y)


def downsample(src, w, h):
    out = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * w * SS + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += src.px[i]
                    g += src.px[i + 1]
                    b += src.px[i + 2]
            j = (y * w + x) * 3
            n = SS * SS
            out[j], out[j + 1], out[j + 2] = r // n, g // n, b // n
    return out


def write_png(path, rgb, w, h):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


# Palette
WALL_TOP = (250, 238, 214)
WALL_BOT = (243, 222, 188)
FLOOR = (196, 141, 92)
FLOOR_DARK = (172, 118, 72)
RUG = (94, 140, 160)
RUG_EDGE = (74, 116, 136)
ORANGE = (238, 145, 58)
ORANGE_DARK = (205, 108, 36)
CREAM = (255, 244, 224)
PINK = (244, 160, 160)
INK = (70, 44, 30)
MILK = (255, 255, 252)
CARTON_BLUE = (66, 120, 190)
CARTON_DARK = (46, 92, 152)
GOLD = (250, 199, 64)
SHADOW = (150, 100, 60)


def pawprint(c, cx, cy, scale, rgb):
    c.ellipse(cx, cy, 17 * scale, 13 * scale, rgb)
    for dx, dy in ((-20, -13), (-7, -19), (7, -19), (20, -13)):
        c.ellipse(cx + dx * scale, cy + dy * scale, 6.5 * scale, 8 * scale, rgb)


def draw():
    c = Canvas(W * SS, H * SS)
    # Room: wall, baseboard, floor planks.
    c.vgrad(WALL_TOP, WALL_BOT, 0, 640 * SS)
    c.polygon([(0, 640), (W, 640), (W, H), (0, H)], FLOOR)
    for i, y in enumerate(range(700, H, 72)):
        c.polygon([(0, y), (W, y), (W, y + 5), (0, y + 5)], FLOOR_DARK)
    c.polygon([(0, 622), (W, 622), (W, 648), (0, 648)], (255, 250, 238))
    # Framed picture on the wall: a fish, crooked (also the cat's work).
    c.polygon([(96, 120), (330, 92), (352, 300), (118, 328)], (120, 82, 52))
    c.polygon([(118, 142), (312, 118), (330, 280), (136, 304)], (214, 236, 242))
    c.ellipse(215, 212, 62, 34, (240, 120, 80))
    c.polygon([(268, 212), (312, 182), (312, 244)], (240, 120, 80))
    c.ellipse(178, 202, 7, 7, INK)

    # Rug under the cat.
    c.ellipse(640, 880, 330, 104, RUG_EDGE)
    c.ellipse(640, 876, 306, 92, RUG)

    # Spilled milk puddle (left) with drips.
    c.ellipse(238, 856, 196, 58, MILK)
    c.ellipse(360, 884, 110, 38, MILK)
    c.ellipse(120, 892, 74, 28, MILK)
    c.ellipse(430, 838, 44, 18, MILK)

    # Tipped milk carton lying on its side, mouth toward the puddle.
    # Body (rotated rectangle), gable top, cap, label stripe + cow spot.
    c.polygon([(150, 700), (330, 648), (386, 760), (206, 812)], MILK)
    c.polygon([(150, 700), (206, 812), (252, 800), (196, 688)], CARTON_BLUE)
    c.polygon([(330, 648), (386, 760), (428, 726), (372, 622)], CARTON_DARK)
    c.polygon([(372, 622), (428, 726), (452, 700), (396, 600)], MILK)
    c.ellipse(424, 664, 26, 34, CARTON_BLUE)          # cap
    c.ellipse(424, 664, 15, 21, (255, 255, 255))
    c.ellipse(288, 724, 40, 30, INK)                  # cow spot
    c.ellipse(238, 762, 24, 18, INK)
    c.thick_line(404, 700, 438, 800, 13, MILK)        # milk pouring out
    c.ellipse(442, 812, 30, 14, MILK)

    # Pawprint trail in milk: puddle -> cat. The evidence.
    for cx, cy, s in ((478, 786, 1.0), (500, 862, 1.05), (566, 812, 1.0),
                      (572, 922, 1.1)):
        pawprint(c, cx, cy, s, MILK)

    # ---- The cat: sitting primly, far too calm. ----
    cx = 688
    c.ellipse(cx, 918, 196, 34, SHADOW)               # ground shadow
    # Tail curled neatly around the front.
    c.arc(cx - 6, 806, 168, math.radians(18), math.radians(168), 44, ORANGE, ry=112)
    c.arc(cx - 6, 806, 168, math.radians(96), math.radians(168), 44, ORANGE_DARK, ry=112)
    # Body and chest.
    c.ellipse(cx, 716, 158, 196, ORANGE)
    c.ellipse(cx, 748, 92, 150, CREAM)
    # Side stripes.
    for dy in (-96, -44, 8):
        c.thick_line(cx - 150, 716 + dy, cx - 104, 728 + dy, 15, ORANGE_DARK)
        c.thick_line(cx + 150, 716 + dy, cx + 104, 728 + dy, 15, ORANGE_DARK)
    # Front legs together, paws side by side (one dipped in milk).
    c.ellipse(cx - 44, 800, 34, 104, ORANGE)
    c.ellipse(cx + 44, 800, 34, 104, ORANGE)
    c.ellipse(cx - 46, 902, 42, 24, CREAM)
    c.ellipse(cx + 46, 902, 42, 24, MILK)             # the milky paw
    pawprint(c, cx + 46, 946, 0.9, MILK)
    # Head.
    c.polygon([(cx - 118, 428), (cx - 96, 300), (cx - 26, 384)], ORANGE)
    c.polygon([(cx + 118, 428), (cx + 96, 300), (cx + 26, 384)], ORANGE)
    c.polygon([(cx - 100, 404), (cx - 90, 332), (cx - 44, 384)], PINK)
    c.polygon([(cx + 100, 404), (cx + 90, 332), (cx + 44, 384)], PINK)
    c.ellipse(cx, 452, 138, 122, ORANGE)
    for dx in (-46, 0, 46):                            # forehead stripes
        c.thick_line(cx + dx, 338, cx + dx, 380, 13, ORANGE_DARK)
    c.ellipse(cx, 512, 76, 54, CREAM)                  # muzzle
    # Serene closed eyes (perfectly innocent), tiny smile.
    c.arc(cx - 56, 448, 30, math.radians(15), math.radians(165), 9, INK, ry=20)
    c.arc(cx + 56, 448, 30, math.radians(15), math.radians(165), 9, INK, ry=20)
    c.polygon([(cx - 13, 492), (cx + 13, 492), (cx, 508)], (232, 110, 120))
    c.arc(cx - 18, 508, 18, math.radians(10), math.radians(120), 7, INK, ry=14)
    c.arc(cx + 18, 508, 18, math.radians(60), math.radians(170), 7, INK, ry=14)
    # Milk moustache: the giveaway.
    c.ellipse(cx - 30, 532, 34, 13, MILK)
    c.ellipse(cx + 30, 532, 34, 13, MILK)
    c.ellipse(cx, 544, 16, 10, MILK)
    # Whiskers.
    for sgn in (-1, 1):
        for dy, tilt in ((-8, -16), (6, 0), (20, 16)):
            c.thick_line(cx + sgn * 66, 500 + dy, cx + sgn * 168, 500 + dy + tilt, 5, (255, 255, 255))
    # Halo, tilted just slightly. Butter wouldn't melt.
    c.ring(cx + 8, 268, 96, 30, 15, GOLD)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw()
    rgb = downsample(canvas, W, H)
    write_png(os.path.join(out_dir, "entry.png"), rgb, W, H)


if __name__ == "__main__":
    main()
