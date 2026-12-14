#!/usr/bin/env python3
"""Loaf Achieved! — a flour-dusted robot's first sourdough.

A deterministic, standard-library-only illustration rendered at 2x and
box-downsampled to a 1024x1024 PNG.  No randomness, no assets: every
shape is drawn from signed-distance style primitives on a float canvas.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 1  # drawn natively at gate size; shapes are large and soft-edged by palette


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(lerp(c1[i], c2[i], t) for i in range(3))


class Canvas:
    """Tiny RGB float canvas with alpha-blended shape primitives."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h and alpha > 0:
            i = (y * self.w + x) * 3
            keep = 1.0 - alpha
            self.px[i] = int(self.px[i] * keep + color[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * keep + color[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * keep + color[2] * alpha)

    def fill_span(self, x0, x1, y, color, alpha):
        x0 = max(0, x0); x1 = min(self.w - 1, x1)
        if x1 < x0 or not (0 <= y < self.h):
            return
        i = (y * self.w + x0) * 3
        j = (y * self.w + x1 + 1) * 3
        if alpha >= 1.0:
            self.px[i:j] = bytes(int(round(c)) for c in color) * (x1 - x0 + 1)
        else:
            keep = 1.0 - alpha
            seg = self.px[i:j]
            self.px[i:j] = bytes(int(seg[k] * keep + color[k % 3] * alpha)
                                 for k in range(len(seg)))

    def vertical_gradient(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            c = mix(top, bottom, t ** 1.15)
            base = y * self.w * 3
            self.px[base:base + self.w * 3] = bytes(int(round(v)) for v in c) * self.w

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        if rot == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                v = (y - cy) / ry
                if abs(v) > 1.0:
                    continue
                half = rx * math.sqrt(1.0 - v * v)
                self.fill_span(int(cx - half), int(cx + half), y, color, alpha)
            return
        reach = max(rx, ry) + 2
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(int(cy - reach), int(cy + reach) + 1):
            for x in range(int(cx - reach), int(cx + reach) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cosr + dy * sinr) / rx
                v = (-dx * sinr + dy * cosr) / ry
                if u * u + v * v <= 1.0:
                    self.blend(x, y, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        x0, y0, x1, y1, r = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
        for y in range(int(y0), int(y1) + 1):
            qy = max(y0 + r - y, 0, y - (y1 - r))
            inset = r - math.sqrt(max(0.0, r * r - qy * qy)) if qy else 0
            self.fill_span(int(x0 + inset), int(x1 - inset), y, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(n):
                xi, yi = pts[i]
                xj, yj = pts[(i + 1) % n]
                if (yi > y) != (yj > y):
                    nodes.append(xi + (xj - xi) * (y - yi) / (yj - yi))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                self.fill_span(int(nodes[k]), int(nodes[k + 1]), y, color, alpha)

    def ring(self, cx, cy, rx, ry, width, color, alpha=1.0, a0=0.0, a1=math.tau):
        steps = max(24, int(max(rx, ry) * 6 / max(width, 1)))
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width / 2, width / 2, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        x0, y0, x1, y1, r = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                qx = max(x0 + r - x, 0, x - (x1 - r))
                qy = max(y0 + r - y, 0, y - (y1 - r))
                if qx * qx + qy * qy <= r * r:
                    self.blend(x, y, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            for x in range(int(min(xs)), int(max(xs)) + 1):
                inside = False
                j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                        inside = not inside
                    j = i
                if inside:
                    self.blend(x, y, color, alpha)

    def thick_line(self, p0, p1, width, color, alpha=1.0):
        steps = max(2, int(math.dist(p0, p1) * 3 / max(width, 1)))
        for s in range(steps + 1):
            t = s / steps
            self.ellipse(lerp(p0[0], p1[0], t), lerp(p0[1], p1[1], t),
                         width / 2, width / 2, color, alpha)

    def curve(self, pts, width, color, alpha=1.0):
        for a, b in zip(pts, pts[1:]):
            self.thick_line(a, b, width, color, alpha)

    def blob(self, cx, cy, rx, ry, wobble, phase, color, alpha=1.0, droop=0.0):
        """Organic closed shape: radius modulated by a few harmonics."""
        pts = []
        for s in range(72):
            a = math.tau * s / 72
            r = 1.0 + wobble * math.sin(3 * a + phase) + 0.5 * wobble * math.sin(5 * a)
            x = cx + rx * r * math.cos(a)
            y = cy + ry * r * math.sin(a)
            if math.cos(a) > 0:  # right side sags under its own ambition
                y += droop * math.cos(a) ** 2 * (0.5 + 0.5 * math.sin(a))
            pts.append((x, y))
        self.polygon(pts, color, alpha)
        return pts

    def sparkle(self, cx, cy, r, color, alpha=0.95):
        self.polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
                      (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
                      (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
                      (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color, alpha)

    def to_png_bytes(self):
        raw = bytearray()
        for y in range(H):
            raw.append(0)
            for x in range(W):
                acc = [0.0, 0.0, 0.0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.px[i]
                        acc[1] += self.px[i + 1]
                        acc[2] += self.px[i + 2]
                n = SS * SS
                raw += bytes(max(0, min(255, round(v / n))) for v in acc)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# ---------------------------------------------------------------- palette
CREAM = (255, 238, 205)
WALL_TOP = (255, 224, 178)
WALL_BOT = (244, 164, 96)
WOOD = (146, 90, 52)
WOOD_DARK = (110, 63, 36)
TEAL = (64, 145, 150)
TEAL_DARK = (42, 102, 110)
METAL = (214, 226, 228)
METAL_SHADE = (158, 182, 190)
FACE = (38, 52, 66)
GLOW = (255, 214, 110)
CRUST = (196, 116, 44)
CRUST_LIGHT = (232, 164, 84)
CRUST_DARK = (146, 76, 30)
FLOUR = (255, 252, 244)
BLUSH = (244, 138, 120)
RED = (205, 74, 60)


def kitchen(cv):
    cv.vertical_gradient(WALL_TOP, WALL_BOT)
    # arched window, morning light (left)
    cv.rrect(56, 120, 300, 560, 118, WOOD_DARK)
    cv.rrect(76, 140, 280, 540, 100, (255, 240, 196))
    cv.ellipse(150, 250, 52, 52, (255, 205, 92))
    cv.ellipse(150, 250, 78, 78, (255, 220, 140), 0.35)
    cv.blob(220, 470, 90, 34, 0.08, 1.0, (250, 202, 140))
    cv.blob(120, 510, 80, 30, 0.08, 3.0, (243, 182, 118))
    cv.thick_line((178, 150), (178, 535), 12, WOOD_DARK)
    cv.thick_line((82, 350), (274, 350), 12, WOOD_DARK)
    # shelf with jars (right, kept quiet so the loaf owns the frame)
    cv.rrect(760, 452, 992, 474, 8, WOOD)
    for x, hgt, col in ((796, 74, (222, 120, 84)), (858, 96, TEAL), (924, 66, (236, 184, 96))):
        cv.rrect(x, 452 - hgt, x + 44, 452, 10, col)
        cv.rrect(x - 3, 452 - hgt - 14, x + 47, 452 - hgt + 4, 6, WOOD_DARK)
        cv.rrect(x + 8, 452 - hgt + 16, x + 20, 440, 5, (255, 255, 255), 0.28)
    # hanging string lights
    pts = [(x, 58 + 34 * math.sin(x / 1024 * math.pi)) for x in range(-10, 1035, 32)]
    cv.curve(pts, 4, (120, 74, 44), 0.85)
    for i, x in enumerate(range(70, 1000, 116)):
        y = 58 + 34 * math.sin(x / 1024 * math.pi)
        cv.thick_line((x, y), (x, y + 22), 4, (120, 74, 44))
        cv.ellipse(x, y + 36, 26, 26, GLOW, 0.30)
        cv.ellipse(x, y + 36, 13, 15, (255, 226, 150))
    # counter / floorboards
    cv.polygon([(0, 838), (1024, 838), (1024, 1024), (0, 1024)], WOOD)
    cv.polygon([(0, 838), (1024, 838), (1024, 866), (0, 866)], (176, 116, 68))
    for y in (912, 962):
        cv.thick_line((0, y), (1024, y), 5, WOOD_DARK, 0.55)
    for x in range(90, 1024, 190):
        cv.thick_line((x, 870), (x - 26, 1024), 4, WOOD_DARK, 0.35)


def flour_mess(cv):
    """The lost fight: tipped sack, spill, puffs, tiny footprints."""
    cv.ellipse(512, 884, 430, 46, (124, 74, 42))  # grounding shadow
    # tipped flour sack, bottom-left
    cv.blob(150, 806, 96, 74, 0.06, 0.6, (226, 196, 152))
    cv.blob(150, 806, 96, 74, 0.06, 0.6, (0, 0, 0), 0.0)
    cv.rrect(86, 742, 214, 786, 18, (198, 164, 116))
    cv.ellipse(150, 818, 46, 34, (246, 236, 216))
    cv.thick_line((112, 818), (188, 818), 9, RED)
    cv.ellipse(232, 800, 44, 30, FLOUR)                 # mouth of the sack
    cv.blob(300, 846, 120, 30, 0.10, 2.0, FLOUR)        # spill
    cv.blob(430, 862, 90, 22, 0.10, 4.0, FLOUR)
    for x, y, r in ((262, 762, 26), (316, 724, 18), (214, 706, 14), (368, 762, 13)):
        cv.ellipse(x, y, r, r * 0.82, (253, 249, 240))      # lingering puffs
    for x, y in ((520, 906), (586, 928), (652, 906)):   # floury footprints
        cv.ellipse(x, y, 17, 10, (248, 240, 224))
        cv.ellipse(x + 22, y - 8, 8, 6, (248, 240, 224))


def loaf_and_board(cv):
    # steam first, so it curls behind nothing important
    for x0, sway in ((600, 26), (700, -30), (796, 22)):
        pts = [(x0 + sway * math.sin(t * 2.4), 92 - t * 52) for t in
               (i / 14 for i in range(15))]
        cv.curve(pts, 13, (252, 234, 208))
        cv.curve(pts, 6, (255, 250, 240))
    # the board, tilted — the loaf is already winning
    cv.polygon([(408, 392), (932, 306), (946, 348), (422, 436)], WOOD)
    cv.polygon([(408, 392), (932, 306), (936, 322), (412, 408)], (178, 118, 70))
    cv.ellipse(444, 410, 16, 12, WOOD_DARK)             # handle hole
    # lopsided sourdough: proud dome, flat base, sagging right cheek.
    # Control points are smoothed with a Catmull-Rom loop.
    def smooth(pts, dy=0):
        out = []
        n = len(pts)
        for i in range(n):
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            for s in range(10):
                t = s / 10
                out.append(tuple(
                    0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                           + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                           + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                    + (dy if k == 1 else 0) for k in range(2)))
        return out

    crust = [(478, 358), (460, 266), (514, 166), (620, 106), (758, 100),
             (858, 150), (904, 246), (890, 340), (818, 380), (658, 388),
             (538, 380)]
    cv.polygon(smooth(crust, dy=12), CRUST_DARK)
    cv.polygon(smooth(crust), CRUST)
    inner = [(502, 322), (492, 242), (540, 168), (632, 126), (742, 122),
             (826, 164), (860, 240), (802, 302), (660, 324), (558, 332)]
    cv.polygon(smooth(inner), CRUST_LIGHT)
    cv.ellipse(582, 180, 56, 30, (246, 190, 112))
    # flour dusting on the crust
    for x, y, rx in ((566, 208, 46), (676, 176, 58), (780, 208, 38)):
        cv.ellipse(x, y, rx, rx * 0.30, (240, 202, 148))
    # scoring slashes, opening like a grin
    for x, y, ln in ((552, 238, 76), (656, 212, 90), (756, 232, 72)):
        cv.thick_line((x - ln / 2, y + 14), (x + ln / 2, y - 16), 17, (250, 226, 178))
        cv.thick_line((x - ln / 2, y + 14), (x + ln / 2, y - 16), 7, (255, 244, 214))
    for hx, hy in ((452, 430), (748, 384)):   # hands gripping the board edge
        cv.ellipse(hx, hy, 26, 24, METAL)
        for dx in (-15, 0, 15):
            cv.ellipse(hx + dx, hy - 20, 9, 13, METAL)
    # crumbs escaping downhill
    for x, y, r in ((918, 356, 9), (884, 392, 7), (946, 402, 6), (852, 424, 5)):
        cv.ellipse(x, y, r, r * 0.8, CRUST_LIGHT)


def robot(cv):
    # legs and big earnest shoes
    cv.thick_line((330, 806), (316, 866), 34, METAL_SHADE)
    cv.thick_line((436, 806), (452, 866), 34, METAL_SHADE)
    cv.ellipse(306, 878, 52, 22, RED)
    cv.ellipse(462, 878, 52, 22, RED)
    cv.ellipse(290, 868, 26, 10, (255, 255, 255), 0.35)
    # arms hoisting the board (drawn before torso so shoulders tuck in)
    cv.curve([(262, 668), (202, 536), (330, 432), (458, 400)], 40, TEAL_DARK)
    cv.curve([(262, 668), (202, 536), (330, 432), (458, 400)], 30, TEAL)
    cv.curve([(502, 656), (612, 520), (742, 372)], 40, TEAL_DARK)
    cv.curve([(502, 656), (612, 520), (742, 372)], 30, TEAL)
    cv.ellipse(456, 424, 27, 27, METAL)                 # hands gripping board
    cv.ellipse(746, 368, 27, 27, METAL)
    for dx in (-16, 0, 16):
        cv.ellipse(456 + dx, 406, 9, 13, METAL)
        cv.ellipse(746 + dx, 350, 9, 13, METAL)
    # torso: rounded tin body
    cv.blob(384, 722, 138, 128, 0.02, 1.4, METAL_SHADE)
    cv.blob(384, 712, 134, 124, 0.02, 1.4, METAL)
    cv.ellipse(330, 656, 52, 70, (236, 242, 242))
    # apron, thoroughly floured
    cv.polygon([(306, 640), (462, 640), (492, 824), (276, 824)], (250, 246, 236))
    cv.polygon([(306, 640), (462, 640), (470, 700), (298, 700)], (240, 231, 214))
    cv.thick_line((306, 640), (340, 596), 13, RED)      # neck straps
    cv.thick_line((462, 640), (428, 596), 13, RED)
    cv.rrect(344, 742, 424, 806, 14, (238, 228, 208))   # pocket
    cv.thick_line((344, 742), (424, 742), 6, (214, 198, 172))
    cv.ellipse(384, 700, 21, 21, RED)                   # heart-ish badge
    cv.polygon([(384, 724), (362, 702), (406, 702)], RED)
    for x, y, rx in ((322, 676, 34), (446, 716, 40), (360, 792, 48), (452, 796, 30)):
        cv.ellipse(x, y, rx, rx * 0.42, (243, 237, 224))     # flour on apron
    # neck + head
    cv.rrect(356, 566, 412, 606, 12, METAL_SHADE)
    cv.ellipse(206, 500, 30, 44, TEAL)                  # ear caps
    cv.ellipse(562, 500, 30, 44, TEAL)
    cv.ellipse(206, 500, 15, 24, GLOW)
    cv.ellipse(562, 500, 15, 24, GLOW)
    cv.blob(384, 486, 182, 158, 0.015, 0.4, METAL_SHADE)
    cv.blob(384, 476, 178, 154, 0.015, 0.4, METAL)
    cv.ellipse(306, 404, 74, 48, (238, 244, 244))
    # face screen
    cv.rrect(252, 398, 516, 572, 84, FACE)
    cv.rrect(252, 398, 516, 470, 84, (52, 70, 88))
    # eyes: one wide and glowing with pride, one squinting (flour got in)
    cv.ellipse(326, 478, 34, 42, GLOW)
    cv.ellipse(326, 478, 34, 42, (255, 236, 170), 0.0)
    cv.ellipse(338, 462, 11, 14, (255, 255, 255))
    cv.ring(446, 486, 34, 20, 13, GLOW, a0=math.pi * 1.08, a1=math.pi * 1.92)
    # proud little smile, slightly wobbly
    cv.ring(384, 512, 40, 30, 11, GLOW, a0=math.pi * 0.18, a1=math.pi * 0.82)
    cv.ellipse(282, 528, 26, 15, BLUSH)           # cheeks
    cv.ellipse(486, 528, 26, 15, BLUSH)
    # flour all over the face and head
    for x, y, rx in ((292, 426, 30), (478, 420, 25), (518, 538, 19), (262, 536, 17)):
        cv.ellipse(x, y, rx, rx * 0.36, FLOUR)
    # tilted chef hat, also losing to the flour
    cv.ellipse(296, 302, 92, 58, FLOUR)
    cv.ellipse(234, 324, 56, 44, FLOUR)
    cv.ellipse(362, 320, 60, 48, FLOUR)
    cv.rrect(228, 338, 372, 382, 18, (244, 238, 226))
    cv.thick_line((228, 368), (372, 368), 6, (220, 208, 186))
    cv.ellipse(314, 294, 38, 20, (255, 255, 255))
    # antenna with a triumphant glow
    cv.curve([(470, 356), (512, 300), (548, 282)], 10, METAL_SHADE)
    cv.ellipse(556, 278, 30, 30, GLOW, 0.35)
    cv.ellipse(556, 278, 16, 16, GLOW)


FONT = {
    "L": ["1000", "1000", "1000", "1000", "1111"],
    "O": ["0110", "1001", "1001", "1001", "0110"],
    "A": ["0110", "1001", "1111", "1001", "1001"],
    "F": ["1111", "1000", "1110", "1000", "1000"],
    "C": ["0111", "1000", "1000", "1000", "0111"],
    "H": ["1001", "1001", "1111", "1001", "1001"],
    "I": ["111", "010", "010", "010", "111"],
    "E": ["1111", "1000", "1110", "1000", "1111"],
    "V": ["1001", "1001", "1001", "1001", "0110"],
    "D": ["1110", "1001", "1001", "1001", "1110"],
    "!": ["1", "1", "1", "0", "1"],
    " ": ["00", "00", "00", "00", "00"],
}


def plaque(cv):
    text = "LOAF ACHIEVED!"
    cell = 9
    width = sum((len(FONT[ch][0]) + 1) * cell for ch in text) - cell
    x0, y0 = 512 - width // 2, 946
    cv.rrect(x0 - 34, y0 - 26, x0 + width + 34, y0 + 5 * cell + 26, 22, WOOD_DARK)
    cv.rrect(x0 - 26, y0 - 18, x0 + width + 26, y0 + 5 * cell + 18, 16, (250, 240, 218))
    x = x0
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rrect(x + col * cell, y0 + row * cell,
                             x + col * cell + cell - 1, y0 + row * cell + cell - 1,
                             0, (146, 76, 30))
        x += (len(glyph[0]) + 1) * cell


def render():
    cv = Canvas(W * SS, H * SS)
    kitchen(cv)
    flour_mess(cv)
    robot(cv)
    loaf_and_board(cv)   # board + loaf above the hands, steam on top
    for x, y, r in ((150, 640, 20), (880, 560, 24), (952, 180, 18), (96, 300, 15)):
        cv.sparkle(x, y, r, (255, 232, 160))
    plaque(cv)
    return cv.to_png_bytes()


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    data = render()
    # gate self-check before writing anything
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert struct.unpack(">II", data[16:24]) == (W, H), "wrong size"
    assert len(data) <= 1_048_576, "over the 1 MiB gate"
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    print(f"wrote {out}: {W}x{H}, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
