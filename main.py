#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard - one-frame picture entry.

Writes one 1024x1024 PNG to /output/entry.png (or argv[1] if given).
Pure standard library: a small supersampling rasterizer plus a PNG
encoder, so the grader needs nothing installed.

Candidate concepts drafted before choosing (win method):
1. CHOSEN - "It already sent." A huge orange tabby sits squarely on the
   keyboard, staring at the viewer with wide innocent eyes, one paw
   raised in denial, the other paw still planted on a giant red ENTER
   key. Behind it the monitor glows with rows of keyboard gibberish and
   a red SENT TO BOSS! stamp. Sharpest because the twist (the damage is
   already done, and it went to the boss) reads at thumbnail size with
   no caption, and every judge element is oversized: cat, keyboard,
   paw on keys, gibberish screen, denying face.
2. "Office worker." The cat sits upright in a necktie, paws hovering
   over the keys like an employee caught slacking, gibberish on screen.
   Rejected: the tie gag needs a second look and shrinks the face,
   which is where the denial has to read.
3. "Freeze frame." The cat is caught mid-leap off the keyboard, keys
   flying, screen full of gibberish. Rejected: motion blur and flying
   keys fight thumbnail legibility, and a fleeing cat denies less than
   a frozen one staring straight at you.
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _set(x, y, color):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS)):
        base = y * SW
        for x in range(int(x0 * SS), int(x1 * SS)):
            i = (base + x) * 3
            buf[i:i + 3] = bytes(color)


def ellipse(cx, cy, rx, ry, color):
    for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (y / SS - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        for x in range(int((cx - half) * SS), int((cx + half) * SS) + 1):
            _set(x, y, color)


def ring(cx, cy, rx, ry, width, color, a0=0.0, a1=360.0):
    for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        for x in range(int((cx - rx) * SS), int((cx + rx) * SS) + 1):
            dx, dy = (x / SS - cx) / rx, (y / SS - cy) / ry
            d = dx * dx + dy * dy
            inner = 1 - width / min(rx, ry)
            if inner * inner <= d <= 1.0:
                ang = math.degrees(math.atan2(-dy, dx)) % 360
                if a0 <= ang <= a1:
                    _set(x, y, color)


def polygon(points, color):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        py = y / SS
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= py < y2) or (y2 <= py < y1):
                nodes.append(x1 + (py - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i] * SS), int(nodes[i + 1] * SS) + 1):
                _set(x, y, color)


def rrect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                    (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color)


def line(x1, y1, x2, y2, width, color):
    pad = width
    for y in range(int((min(y1, y2) - pad) * SS), int((max(y1, y2) + pad) * SS) + 1):
        for x in range(int((min(x1, x2) - pad) * SS), int((max(x1, x2) + pad) * SS) + 1):
            px, py = x / SS, y / SS
            dx, dy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
            if math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)) <= width / 2:
                _set(x, y, color)


def polyline(points, width, color):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, color)


# 5x7 bitmap font, rows top to bottom, '#' = ink.
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': ".###./..#../..#../..#../..#../..#../.###.",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/#...#/##..#/#.#.#/#..##/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    ';': "...../..#../..#../...../..#../..#../.#...",
    ',': "...../...../...../...../..#../..#../.#...",
    '.': "...../...../...../...../...../...../..#..",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    ':': "...../..#../..#../...../..#../..#../.....",
    ' ': "...../...../...../...../...../...../.....",
}


def text(s, x, y, scale, color, spacing=1.35):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for row, line_s in enumerate(glyph):
            for col, px in enumerate(line_s):
                if px == '#':
                    rect(cx + col * scale, y + row * scale,
                         cx + (col + 1) * scale, y + (row + 1) * scale, color)
        cx += 5 * scale * spacing
    return cx


def text_width(s, scale, spacing=1.35):
    return len(s) * 5 * scale * spacing - 5 * scale * (spacing - 1)


# Palette
WALL_TOP = (24, 62, 78)
WALL_BOT = (13, 38, 52)
DESK = (92, 58, 38)
FRAME = (22, 28, 44)
SCREEN = (255, 246, 219)
INK = (38, 44, 74)
RED = (214, 40, 48)
ORANGE = (245, 141, 42)
ORANGE_D = (214, 104, 24)
CREAM = (255, 238, 205)
PINK = (247, 141, 160)
KEY = (238, 234, 222)
KEY_D = (196, 198, 210)
BOARD = (42, 50, 74)
GREEN = (46, 160, 90)
WHITE = (255, 255, 255)
BLACK = (24, 20, 24)


def draw():
    # Room: wall gradient + desk.
    for y in range(H):
        t = y / H
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        rect(0, y, W, y + 1, c)
    rect(0, 900, W, H, DESK)
    rect(0, 900, W, 916, (116, 76, 48))

    # Monitor behind the cat.
    rrect(66, 44, 958, 586, 34, FRAME)
    rrect(96, 74, 928, 540, 20, SCREEN)
    rect(96, 74, 928, 140, (255, 214, 150))          # mail header band
    text("TO: BOSS", 126, 92, 5.2, INK)
    ellipse(884, 107, 17, 17, RED)                   # close dot
    line(876, 99, 892, 115, 6, WHITE)
    line(892, 99, 876, 115, 6, WHITE)
    # Gibberish the cat typed, big enough to read as gibberish.
    text("ASDFGHJKL;;;", 122, 168, 7.4, INK)
    text("QWERTYUIOP!!", 122, 252, 7.4, INK)
    text("ZXCVBNM,,,,", 122, 336, 7.4, INK)
    text("ASDF ASDF;;", 122, 420, 7.4, (150, 150, 170))
    # The twist: a red stamp, the mail already went out. Kept clear of
    # the head so the whole word reads at thumbnail size.
    stamp = [(714, 418), (928, 418), (928, 516), (714, 516)]
    polygon(stamp, RED)
    inner = [(725, 428), (917, 428), (917, 506), (725, 506)]
    polygon(inner, SCREEN)
    text("SENT!", 824 - text_width("SENT!", 6.0) / 2, 447, 6.0, RED)
    # Monitor stand.
    polygon([(462, 586), (562, 586), (592, 660), (432, 660)], FRAME)

    # Keyboard in perspective, cat sits on it.
    polygon([(118, 748), (906, 748), (986, 1024), (38, 1024)], BOARD)
    polygon([(118, 748), (906, 748), (918, 786), (106, 786)], (58, 68, 96))
    rows = [(792, 852, 150, 874, 12), (862, 928, 128, 896, 11)]
    letters = ["QWERTYUIOP[]", "ASDFGHJKL;"]
    for (y0, y1, x0, x1, n), row_letters in zip(rows, letters):
        kw = (x1 - x0) / n
        for i in range(n):
            kx0 = x0 + i * kw + 5
            kx1 = x0 + (i + 1) * kw - 5
            rrect(kx0, y0, kx1, y1, 9, KEY_D)
            rrect(kx0, y0 - 6, kx1, y1 - 6, 9, KEY)
            if i < len(row_letters):
                text(row_letters[i], (kx0 + kx1) / 2 - 10, y0 + 12, 4, INK)
    # Bottom row: space bar left, giant red ENTER right.
    rrect(150, 942, 560, 1006, 12, KEY_D)
    rrect(150, 934, 560, 998, 12, KEY)
    rrect(584, 942, 676, 1006, 12, KEY_D)
    rrect(584, 934, 676, 998, 12, KEY)
    rrect(700, 950, 920, 1014, 14, (150, 22, 30))   # pressed shadow
    rrect(700, 938, 920, 1002, 14, RED)              # the ENTER key
    # Label sits below where the paw lands, so ENTER stays readable.
    text("ENTER", 810 - text_width("ENTER", 5.4) / 2, 960, 5.4, WHITE)

    # Tail curling out on the left, striped.
    polyline([(330, 850), (220, 880), (168, 820), (196, 742)], 62, ORANGE)
    for tx, ty in ((214, 866), (178, 806), (192, 752)):
        ellipse(tx, ty, 26, 15, ORANGE_D)

    # Body sitting squarely on the keyboard.
    ellipse(500, 726, 238, 196, ORANGE)
    ellipse(500, 770, 148, 138, CREAM)
    for sx in (330, 372, 628, 670):                  # flank stripes
        line(sx, 648, sx - 14, 716, 17, ORANGE_D)
    # Hind paws splayed on the keys.
    ellipse(300, 896, 86, 46, ORANGE)
    ellipse(664, 896, 80, 44, ORANGE)
    for tx in (258, 300, 342):
        line(tx, 868, tx, 900, 7, ORANGE_D)

    # Raised denying paw (viewer left): pad to the camera, "wasn't me".
    line(360, 668, 252, 540, 92, ORANGE)
    ellipse(238, 500, 76, 88, ORANGE)
    ellipse(238, 522, 40, 34, PINK)                  # main pad
    for tx, ty in ((186, 452), (228, 436), (272, 444), (300, 476)):
        ellipse(tx, ty, 19, 24, PINK)                # toe beans

    # Guilty paw (viewer right) planted on the red ENTER key.
    line(640, 690, 786, 900, 96, ORANGE)
    for sx, sy in ((688, 756), (724, 816)):
        line(sx - 30, sy - 18, sx + 34, sy + 22, 16, ORANGE_D)
    ellipse(802, 914, 84, 44, ORANGE)                # paw on the key
    for tx in (752, 802, 852):
        line(tx, 884, tx, 918, 8, ORANGE_D)          # toe separations
    # Impact starburst where paw meets key.
    for ang in (200, 235, 270, 305, 340):
        a = math.radians(ang)
        line(802 + 96 * math.cos(a), 930 + 60 * math.sin(a),
             802 + 140 * math.cos(a), 930 + 92 * math.sin(a), 11, (255, 196, 40))

    # Ears, flattened back in caught-in-the-act alarm.
    polygon([(356, 356), (318, 168), (492, 262)], ORANGE)
    polygon([(648, 356), (688, 168), (514, 262)], ORANGE)
    polygon([(368, 330), (348, 214), (456, 272)], PINK)
    polygon([(636, 330), (658, 214), (550, 272)], PINK)

    # Head: the whole denial lives here.
    ellipse(502, 452, 212, 196, ORANGE)
    ellipse(502, 540, 132, 96, CREAM)                # muzzle / cheeks
    for sx in (440, 502, 564):                       # forehead stripes
        line(sx, 272, sx, 330, 19, ORANGE_D)
    for sx, sy, ex, ey in ((318, 452, 372, 466), (318, 512, 372, 504),
                           (686, 452, 632, 466), (686, 512, 632, 504)):
        line(sx, sy, ex, ey, 15, ORANGE_D)           # cheek stripes

    # Huge innocent eyes, pupils up and pleading.
    for ex in (420, 584):
        ellipse(ex, 438, 60, 74, WHITE)
        ellipse(ex, 424, 37, 48, GREEN)
        ellipse(ex, 420, 19, 30, BLACK)
        ellipse(ex - 13, 398, 11, 14, WHITE)
        ellipse(ex + 14, 442, 6, 8, WHITE)
    # Raised worried brows.
    ring(420, 452, 72, 92, 13, ORANGE_D, 35, 145)
    ring(584, 452, 72, 92, 13, ORANGE_D, 35, 145)

    # Nose and tiny shocked "o" mouth.
    polygon([(478, 528), (526, 528), (502, 556)], PINK)
    ellipse(502, 592, 21, 27, (120, 52, 44))
    ellipse(502, 600, 12, 14, (196, 92, 92))
    # Whiskers, stiff with alarm.
    for wy, tilt in ((528, -26), (556, 0), (584, 26)):
        line(392, wy, 238, wy + tilt, 6, WHITE)
        line(612, wy, 766, wy + tilt, 6, WHITE)

    # Sweat drops flying off: caught.
    for dx, dy, s in ((268, 300, 1.0), (742, 286, 1.15), (700, 196, 0.8)):
        polygon([(dx, dy - 34 * s), (dx - 20 * s, dy + 16 * s),
                 (dx + 20 * s, dy + 16 * s)], (110, 200, 245))
        ellipse(dx, dy + 14 * s, 20 * s, 18 * s, (110, 200, 245))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    draw()
    size = write_png(out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
