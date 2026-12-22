#!/usr/bin/env python3
"""Paws Nowhere Near.

One square picture: a house cat sitting calmly beside a freshly
knocked-over coffee mug, acting completely innocent.  The cat sits
bolt upright on the left with both front paws tucked neatly together
-- nowhere near the mug -- wearing enormous wide innocent eyes.
On the right the red mug lies on its side in a spreading coffee
spill, steam still curling up.  A short trail of coffee paw prints
wanders from the spill toward the cat and then, suspiciously, stops.

Rendered procedurally with the standard library only (a small
scanline rasteriser plus a zlib PNG writer).  No third-party imports,
so the grader environment needs nothing beyond Python itself.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
CREAM_WALL_TOP = (250, 226, 183)
CREAM_WALL_BOT = (243, 199, 148)
WALL_TRIM = (222, 166, 112)
TABLE_TOP = (168, 104, 62)
TABLE_BOT = (128, 74, 42)
TABLE_LINE = (110, 62, 36)
SHADOW = (146, 90, 54)
OUTLINE = (74, 44, 30)
CAT = (240, 148, 64)          # ginger
CAT_DARK = (205, 105, 38)     # tabby stripes
CAT_LIGHT = (252, 222, 178)   # chest, muzzle, paws
CAT_PINK = (244, 150, 150)
EYE_WHITE = (255, 252, 246)
IRIS = (74, 160, 92)
PUPIL = (38, 30, 28)
MUG = (204, 52, 48)
MUG_DARK = (158, 36, 36)
MUG_LIGHT = (236, 110, 96)
COFFEE = (74, 42, 24)
COFFEE_LIGHT = (116, 72, 40)
STEAM = (255, 246, 230)
PLANT = (86, 150, 84)
PLANT_DARK = (58, 116, 62)
POT = (178, 92, 62)
WINDOW = (178, 220, 232)
WINDOW_FRAME = (255, 244, 220)
SUN = (252, 206, 92)
CLOCK_FACE = (255, 248, 232)


class Canvas:
    """A tiny RGB rasteriser built on fast scanline span fills."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.w - 1, int(round(x1)))
        if x1 < x0:
            return
        row = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(color) * n

    def vgradient(self, y0, y1, top, bot):
        for y in range(max(0, y0), min(self.h, y1)):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            color = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, self.w - 1, color)

    # -- shapes --------------------------------------------------------
    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        """Filled ellipse, optionally rotated by rot radians."""
        if rx <= 0 or ry <= 0:
            return
        reach = math.hypot(rx, ry) + 2
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        for y in range(int(cy - reach), int(cy + reach) + 1):
            dy = y - cy
            # Solve ((dx cos + dy sin)/rx)^2 + ((-dx sin + dy cos)/ry)^2 = 1
            a = (cos_r / rx) ** 2 + (sin_r / ry) ** 2
            b = 2 * dy * (cos_r * sin_r / rx ** 2 - sin_r * cos_r / ry ** 2)
            c = (dy * sin_r / rx) ** 2 + (dy * cos_r / ry) ** 2 - 1
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self.span(y, cx + (-b - root) / (2 * a),
                      cx + (-b + root) / (2 * a), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def polyline(self, points, width, color):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            self.thick_line(x0, y0, x1, y1, width, color)

    def bezier(self, p0, p1, p2, p3, width, color):
        pts = []
        for i in range(41):
            t = i / 40
            u = 1 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, width, color)

    def arc(self, cx, cy, rx, ry, start, end, width, color):
        pts = []
        steps = 48
        for i in range(steps + 1):
            a = start + (end - start) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)


# ------------------------------------------------------------------- scene
def draw_room(c):
    c.vgradient(0, 640, CREAM_WALL_TOP, CREAM_WALL_BOT)
    c.vgradient(640, H, TABLE_TOP, TABLE_BOT)
    c.rect(0, 632, W - 1, 646, WALL_TRIM)
    # tabletop planks
    for y in (730, 830, 930):
        c.rect(0, y, W - 1, y + 5, TABLE_LINE)
    for x, y in ((180, 646), (520, 730), (860, 646), (300, 830), (700, 930)):
        c.rect(x, y, x + 5, y + 84, TABLE_LINE)

    # window, top right, with a calm morning sun
    c.rect(716, 64, 956, 330, WINDOW_FRAME)
    c.rect(734, 82, 938, 312, WINDOW)
    c.circle(868, 150, 42, SUN)
    c.ellipse(790, 250, 74, 26, (255, 255, 255))
    c.ellipse(880, 272, 62, 22, (255, 255, 255))
    c.rect(828, 82, 842, 312, WINDOW_FRAME)
    c.rect(734, 188, 938, 202, WINDOW_FRAME)
    c.rect(700, 330, 972, 350, WINDOW_FRAME)

    # little plant on the sill
    c.polygon([(748, 300), (796, 300), (788, 344), (756, 344)], POT)
    for dx, dy, r in ((-18, -34, 24), (16, -40, 26), (0, -58, 28),
                      (-30, -14, 18), (30, -16, 18)):
        c.circle(772 + dx, 300 + dy, r, PLANT)
    c.circle(760, 252, 12, PLANT_DARK)
    c.circle(788, 240, 12, PLANT_DARK)

    # wall clock, top left -- the moment of the crime
    c.circle(128, 140, 74, OUTLINE)
    c.circle(128, 140, 64, CLOCK_FACE)
    for k in range(12):
        a = k * math.pi / 6
        c.circle(128 + 50 * math.cos(a), 140 + 50 * math.sin(a), 4, OUTLINE)
    c.thick_line(128, 140, 128, 98, 9, OUTLINE)
    c.thick_line(128, 140, 162, 156, 9, OUTLINE)
    c.circle(128, 140, 8, MUG)

    # hanging picture frame, centre top
    c.rect(420, 70, 620, 210, OUTLINE)
    c.rect(434, 84, 606, 196, (255, 240, 214))
    c.ellipse(520, 158, 66, 30, PLANT)
    c.circle(478, 118, 24, SUN)
    c.polygon([(520, 196), (560, 120), (606, 196)], PLANT_DARK)
    c.polygon([(434, 196), (482, 132), (528, 196)], PLANT)


def draw_spill_and_mug(c):
    # soft shadows first
    c.ellipse(800, 878, 238, 44, SHADOW)
    # the spill: one big spreading puddle with lobes and droplets.
    # A lighter rim under a darker middle keeps it reading as liquid
    # coffee rather than a hole in the table.
    c.ellipse(812, 884, 212, 58, COFFEE_LIGHT)
    c.ellipse(676, 862, 96, 38, COFFEE_LIGHT)
    c.ellipse(918, 908, 96, 40, COFFEE_LIGHT)
    c.ellipse(782, 922, 150, 36, COFFEE_LIGHT)
    c.ellipse(812, 882, 188, 48, COFFEE)
    c.ellipse(690, 862, 76, 30, COFFEE)
    c.ellipse(912, 906, 78, 32, COFFEE)
    c.ellipse(790, 916, 128, 28, COFFEE)
    c.ellipse(766, 868, 96, 20, COFFEE_LIGHT)
    c.ellipse(700, 856, 44, 14, COFFEE_LIGHT)
    for x, y, r in ((596, 896, 13), (636, 930, 10), (972, 856, 12),
                    (946, 952, 11), (712, 956, 9), (872, 820, 8),
                    (612, 838, 8), (988, 916, 8)):
        c.circle(x, y, r, COFFEE)
    # splash spikes where the coffee landed
    for x, y, dx, dy in ((648, 846, -34, -26), (700, 830, -12, -38),
                         (930, 846, 30, -30), (884, 828, 8, -36)):
        c.polygon([(x - 9, y), (x + 9, y), (x + dx, y + dy)], COFFEE)

    # coffee still pouring from the mug mouth into the puddle
    c.polygon([(676, 742), (716, 756), (742, 862), (688, 866)], COFFEE)
    c.polygon([(690, 748), (706, 756), (722, 856), (700, 858)], COFFEE_LIGHT)

    # the tipped mug, lying on its side, mouth toward the cat
    # handle first (behind the body), sticking up
    c.arc(812, 700, 74, 62, math.pi * 1.05, math.pi * 2.05, 34, OUTLINE)
    c.arc(812, 700, 74, 62, math.pi * 1.05, math.pi * 2.05, 20, MUG)
    # body: a lying trapezoid with a dark outline pass
    c.polygon([(676, 688), (896, 664), (912, 824), (688, 852)], OUTLINE)
    c.polygon([(688, 698), (886, 676), (900, 812), (698, 840)], MUG)
    c.polygon([(700, 712), (880, 692), (886, 736), (704, 758)], MUG_LIGHT)
    # base of the mug (right end)
    c.ellipse(898, 744, 30, 76, OUTLINE)
    c.ellipse(898, 744, 22, 66, MUG_DARK)
    c.ellipse(898, 744, 12, 44, MUG)
    # mouth of the mug (left end) with coffee inside
    c.ellipse(690, 770, 40, 86, OUTLINE)
    c.ellipse(690, 770, 32, 76, (255, 240, 224))
    c.ellipse(692, 774, 24, 62, COFFEE)
    c.ellipse(686, 742, 12, 26, COFFEE_LIGHT)
    # a drip running down the mug's side
    c.thick_line(760, 812, 756, 856, 13, COFFEE)
    c.circle(756, 862, 10, COFFEE)


def draw_paw_prints(c):
    """Coffee paw prints wander from the spill toward the cat, then stop.

    Drawn last, along the front of the table where nothing hides them:
    three prints heading left, the last one stopping well short of the
    cat's neatly tucked paws.  Whoever made them, it was not this cat.
    """
    prints = [(628, 922, -0.4), (552, 952, -0.8), (484, 918, -1.2)]
    for x, y, rot in prints:
        c.ellipse(x, y, 21, 15, COFFEE, rot=rot)
        for dx, dy in ((-21, -15), (0, -23), (21, -15)):
            ca, sa = math.cos(rot), math.sin(rot)
            c.circle(x + dx * ca - dy * sa, y + dx * sa + dy * ca, 8,
                     COFFEE)


def draw_cat(c):
    cx = 372  # cat centre; mug is far away on the right, obviously

    # ground shadow
    c.ellipse(cx + 6, 894, 252, 42, SHADOW)

    # tail curled neatly around the left side, tip pointing away
    tail = [(cx - 150, 856), (cx - 238, 838), (cx - 262, 762),
            (cx - 238, 694), (cx - 190, 664)]
    c.polyline(tail, 58, OUTLINE)
    c.polyline(tail, 44, CAT)
    for x, y in ((cx - 252, 800), (cx - 250, 736), (cx - 216, 682)):
        c.thick_line(x - 18, y + 12, x + 20, y - 14, 15, CAT_DARK)
    c.circle(cx - 188, 662, 24, CAT_LIGHT)

    # haunches and upright pear-shaped body
    c.ellipse(cx - 138, 806, 104, 96, OUTLINE)
    c.ellipse(cx + 138, 806, 104, 96, OUTLINE)
    c.ellipse(cx - 138, 806, 94, 86, CAT)
    c.ellipse(cx + 138, 806, 94, 86, CAT)
    c.ellipse(cx, 688, 196, 226, OUTLINE)
    c.ellipse(cx, 688, 186, 216, CAT)
    # cream chest bib
    c.ellipse(cx, 716, 104, 168, CAT_LIGHT)
    # body tabby stripes on the flanks
    for side in (-1, 1):
        for i, y in enumerate((600, 664, 728)):
            c.thick_line(cx + side * 168, y, cx + side * 122, y + 26,
                         16, CAT_DARK)
    # one small coffee drop on the chest.  Pure coincidence.
    c.circle(cx + 40, 652, 13, COFFEE)
    c.polygon([(cx + 29, 646), (cx + 51, 646), (cx + 40, 616)], COFFEE)
    c.circle(cx + 35, 648, 4, COFFEE_LIGHT)

    # front legs: straight down, paws tucked together, nowhere near
    for side in (-1, 1):
        lx = cx + side * 52
        c.ellipse(lx, 756, 42, 128, OUTLINE)
        c.ellipse(lx, 756, 34, 120, CAT)
        c.ellipse(lx, 872, 46, 30, OUTLINE)
        c.ellipse(lx, 872, 38, 23, CAT_LIGHT)
        for dx in (-14, 14):
            c.thick_line(lx + dx, 856, lx + dx, 884, 5, OUTLINE)

    # ears, pricked up in perfect innocence
    for side in (-1, 1):
        base_x = cx + side * 96
        tip_x = cx + side * 150
        c.polygon([(base_x - 62, 316), (tip_x, 148), (base_x + 74, 292)],
                  OUTLINE)
        c.polygon([(base_x - 50, 308), (tip_x, 166), (base_x + 60, 288)],
                  CAT)
        c.polygon([(base_x - 26, 296), (tip_x - side * 6, 206),
                   (base_x + 34, 284)], CAT_PINK)

    # big round head
    c.ellipse(cx, 384, 196, 172, OUTLINE)
    c.ellipse(cx, 384, 186, 162, CAT)
    # forehead tabby stripes
    for dx in (-62, 0, 62):
        c.thick_line(cx + dx, 238, cx + dx, 292, 17, CAT_DARK)
    for side in (-1, 1):
        c.thick_line(cx + side * 168, 384, cx + side * 126, 398, 15,
                     CAT_DARK)
        c.thick_line(cx + side * 162, 446, cx + side * 122, 450, 15,
                     CAT_DARK)
    # cream muzzle
    c.ellipse(cx, 478, 104, 66, CAT_LIGHT)

    # raised brows: who, me?
    for side in (-1, 1):
        c.arc(cx + side * 82, 336, 52, 30, math.pi * 1.12, math.pi * 1.88,
              11, OUTLINE)
    # enormous wide innocent eyes, locked on the viewer
    for side in (-1, 1):
        ex = cx + side * 82
        c.ellipse(ex, 392, 56, 64, OUTLINE)
        c.ellipse(ex, 392, 49, 57, EYE_WHITE)
        c.ellipse(ex, 398, 34, 42, IRIS)
        c.ellipse(ex, 400, 19, 30, PUPIL)
        c.circle(ex - 13, 378, 12, EYE_WHITE)
        c.circle(ex + 14, 420, 6, EYE_WHITE)

    # tiny pink nose and a very small, very flat mouth
    c.polygon([(cx - 20, 458), (cx + 20, 458), (cx, 482)], CAT_PINK)
    c.thick_line(cx, 482, cx, 498, 6, OUTLINE)
    c.arc(cx - 22, 494, 22, 14, math.pi * 0.15, math.pi * 0.95, 6, OUTLINE)
    c.arc(cx + 22, 494, 22, 14, math.pi * 0.05, math.pi * 0.85, 6, OUTLINE)
    # blush of innocence
    c.ellipse(cx - 132, 470, 30, 16, CAT_PINK)
    c.ellipse(cx + 132, 470, 30, 16, CAT_PINK)

    # whiskers, all present and accounted for
    for side in (-1, 1):
        for dy, tilt in ((-18, -34), (4, -6), (26, 24)):
            c.thick_line(cx + side * 74, 472 + dy,
                         cx + side * 226, 472 + dy + tilt, 5,
                         (255, 250, 238))


def draw_steam(c):
    # steam still curling off the fresh spill
    c.bezier((740, 806), (706, 736), (776, 700), (742, 624), 17, STEAM)
    c.bezier((838, 796), (806, 720), (880, 684), (846, 600), 15, STEAM)
    c.bezier((700, 700), (668, 646), (722, 618), (700, 552), 13, STEAM)


def render():
    c = Canvas(W, H)
    draw_room(c)
    draw_spill_and_mug(c)
    draw_cat(c)
    draw_paw_prints(c)
    draw_steam(c)
    return c


# --------------------------------------------------------------------- png
def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h,
                                         8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "output"
        os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(render(), path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
