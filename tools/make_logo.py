"""Draws the project logo and the in-game icon with code.

usage: python -X utf8 tools/make_logo.py
writes art/logo.png (400x400, for the project page), art/icon_preview.png and SpamFolder/Icon.tga (64x64, for the
minimap button and the game's addon list).  Needs Pillow.  Everything is drawn here: no game art is used.
"""
import math
import pathlib

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
S = 4  # drawn four times as large and scaled down, for smooth edges

INK = (38, 26, 20, 255)
SKIN, SKIN_DARK = (112, 172, 74, 255), (74, 128, 52, 255)
VEST = (92, 58, 132, 255)
MANILA, MANILA_DARK, MANILA_EDGE = (236, 190, 98, 255), (201, 151, 66, 255), (122, 84, 30, 255)
PAPER = (252, 248, 236, 255)
RED = (184, 40, 32, 255)


def pts(points, k=S):
    return [(x * k, y * k) for x, y in points]


def outlined(draw, points, fill, width=3.0, k=S):
    p = pts(points, k)
    draw.polygon(p, fill=fill)
    draw.line(p + [p[0]], fill=INK, width=int(width * k), joint="curve")


def scribble(draw, x0, x1, y, k, colour, waves=5.0, height=2.6, width=2.0):
    """A wavy line that reads as writing but says nothing."""
    steps = 60
    line = []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        line.append((x * k, (y + math.sin(t * waves * 2 * math.pi + x0) * height * (0.6 + 0.4 * math.sin(t * 9 + y))) * k))
    draw.line(line, fill=colour, width=int(width * k), joint="curve")


def paper(w, h, angle, k=S, alpha=255, red_line=False, tail=False):
    """A slip of chat with scribbles on it, turned by angle degrees."""
    pad = 14
    layer = Image.new("RGBA", (int((w + 2 * pad) * k), int((h + 2 * pad) * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    box = [pad * k, pad * k, (pad + w) * k, (pad + h) * k]
    if tail:
        outlined(d, [(pad + 4, pad + h - 14), (pad - 12, pad + h + 6), (pad + 20, pad + h - 3)], PAPER, 2.5, k)
    d.rounded_rectangle(box, radius=int(7 * k), fill=PAPER, outline=INK, width=int(2.5 * k))
    if tail:
        d.polygon(pts([(pad + 5, pad + h - 13), (pad + 2, pad + h - 4), (pad + 18, pad + h - 4)], k), fill=PAPER)
    rows = max(2, int(h // 11))
    for r in range(rows):
        y = pad + (r + 1) * h / (rows + 1)
        end = pad + w - 9 - (w * 0.3 if r == rows - 1 else 0)
        scribble(d, pad + 9, end, y, k, RED if (red_line and r == 0) else (70, 62, 58, 255))
    if alpha < 255:
        layer.putalpha(layer.getchannel("A").point(lambda v: v * alpha // 255))
    return layer.rotate(angle, expand=True, resample=Image.BICUBIC)


def place(canvas, layer, cx, cy, k=S):
    canvas.alpha_composite(layer, (int(cx * k - layer.width / 2), int(cy * k - layer.height / 2)))


def background(size):
    k = size / 400
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow = Image.radial_gradient("L").resize((int(size * 1.5), int(size * 1.5)))
    inner, outer = Image.new("RGBA", (size, size), (64, 72, 132, 255)), Image.new("RGBA", (size, size), (26, 28, 58, 255))
    mask = Image.new("L", (size, size), 255)
    mask.paste(glow, (int(-size * 0.2), int(-size * 0.3)))
    field = Image.composite(outer, inner, mask)
    lines = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    for i in range(-400, 400, 26):  # faint slanted lines, like a wall of chat going by
        d.line([(i * k, 0), ((i + 400) * k, 400 * k)], fill=(255, 255, 255, 14), width=int(5 * k))
    field = Image.alpha_composite(field, lines)
    shape = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shape).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(64 * k), fill=255)
    base.paste(field, (0, 0), shape)
    ImageDraw.Draw(base).rounded_rectangle([int(3 * k), int(3 * k), size - 1 - int(3 * k), size - 1 - int(3 * k)],
                                           radius=int(61 * k), outline=(12, 13, 30, 255), width=int(6 * k))
    return base


def chaikin(points, rounds=3, closed=True):
    """Rounds the corners of a line of points.  Two points close together keep a corner sharp."""
    for _ in range(rounds):
        new = []
        count = len(points) if closed else len(points) - 1
        if not closed:
            new.append(points[0])
        for i in range(count):
            (x0, y0), (x1, y1) = points[i], points[(i + 1) % len(points)]
            new.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            new.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        if not closed:
            new.append(points[-1])
        points = new
    return points


def blob(canvas, control, fill, inside=(), width=3.0, rounds=3, outline=INK):
    """A rounded shape.  inside is a list of (colour, points): shades and lights painted only within the shape."""
    edge = pts(chaikin(control, rounds))
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).polygon(edge, fill=255)
    canvas.paste(Image.new("RGBA", canvas.size, fill), (0, 0), mask)
    for colour, points in inside:
        part = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(part).polygon(pts(chaikin(points, rounds)), fill=255)
        canvas.paste(Image.new("RGBA", canvas.size, colour), (0, 0), ImageChops.multiply(mask, part))
    if width:
        ImageDraw.Draw(canvas).line(edge + [edge[0]], fill=outline, width=int(width * S), joint="curve")


def stroke(canvas, control, width=2.0, colour=INK, rounds=3):
    ImageDraw.Draw(canvas).line(pts(chaikin(control, rounds, closed=False)), fill=colour, width=int(width * S), joint="curve")


SKIN_LIGHT = (156, 206, 104, 255)
VEST_DARK, SHIRT, GOLD = (62, 38, 96, 255), (240, 230, 204, 255), (244, 200, 66, 255)
MOUTH, TONGUE = (60, 18, 28, 255), (214, 96, 110, 255)


def goblin(canvas):
    """A long-eared, long-nosed trader in profile, crying his wares to the right.  Drawn here from nothing."""

    def g(points):  # where he stands, and how big
        return [(2 + 0.9 * x, 6 + 0.9 * y) for x, y in points]

    def t(points):  # his shoulders, a little higher than first drawn
        return g([(x, y - 18) for x, y in points])

    d = ImageDraw.Draw(canvas)
    # ear, behind the head: long, swept back, with two gold rings
    blob(canvas, g([(98, 128), (62, 84), (24, 52), (8, 44), (9, 46), (18, 86), (38, 124), (60, 152), (86, 162)]), SKIN,
         inside=[(SKIN_DARK, g([(88, 136), (58, 96), (26, 62), (32, 92), (50, 128), (76, 154)])),
                 (SKIN_LIGHT, g([(60, 80), (26, 52), (12, 46), (30, 64), (56, 90)]))])
    for cx, cy in g([(27, 102), (43, 128)]):
        d.ellipse([(cx - 7) * S, (cy - 3) * S, (cx + 7) * S, (cy + 11) * S], outline=INK, width=int(5.5 * S))
        d.ellipse([(cx - 6) * S, (cy - 2) * S, (cx + 6) * S, (cy + 10) * S], outline=GOLD, width=int(3.5 * S))
    # shoulders and vest
    blob(canvas, t([(4, 470), (8, 318), (26, 276), (64, 254), (124, 252), (156, 272), (172, 320), (176, 470)]), VEST,
         inside=[(VEST_DARK, t([(96, 250), (180, 262), (180, 470), (118, 470), (112, 330)])),
                 (SHIRT, t([(64, 250), (86, 318), (92, 470), (104, 470), (100, 318), (116, 250)]))])
    blob(canvas, t([(60, 252), (88, 306), (74, 324), (52, 290)]), VEST_DARK, rounds=2, width=2.5)          # lapels
    blob(canvas, t([(118, 252), (94, 306), (110, 324), (128, 288)]), VEST_DARK, rounds=2, width=2.5)
    for cx, cy in t([(93, 340), (94, 372), (95, 404)]):                                                     # buttons
        d.ellipse([(cx - 5) * S, (cy - 5) * S, (cx + 5) * S, (cy + 5) * S], fill=GOLD, outline=INK, width=int(2 * S))
    blob(canvas, g([(80, 196), (132, 222), (126, 246), (94, 262), (72, 244)]), SKIN_DARK, rounds=2)          # neck
    blob(canvas, t([(66, 256), (88, 268), (66, 284)]), RED, rounds=1, width=2.5)                            # bow tie
    blob(canvas, t([(112, 256), (90, 268), (112, 284)]), RED, rounds=1, width=2.5)
    d.ellipse([c * S for c in (t([(83, 262)])[0] + t([(95, 276)])[0])], fill=RED, outline=INK, width=int(2.5 * S))
    # head: round skull, heavy brow, long hooked nose, strong chin
    head = [(118, 58), (150, 66), (168, 86), (168, 100), (160, 108), (174, 116), (208, 136), (234, 154), (235, 157),
            (216, 168), (188, 162), (176, 166), (178, 174), (172, 202), (169, 222), (168, 225), (150, 238), (120, 236),
            (92, 222), (72, 196), (54, 160), (52, 120), (70, 82), (94, 62)]
    blob(canvas, g(head), SKIN,
         inside=[(SKIN_DARK, g([(40, 168), (66, 160), (96, 204), (140, 222), (182, 214), (190, 250), (40, 250)])),
                 (SKIN_DARK, g([(184, 158), (240, 156), (240, 176), (184, 172)])),
                 (SKIN_DARK, g([(40, 110), (60, 110), (70, 150), (62, 176), (40, 176)])),
                 (SKIN_LIGHT, g([(84, 70), (118, 62), (146, 72), (150, 84), (112, 76), (90, 90)])),
                 (SKIN_LIGHT, g([(178, 122), (206, 138), (226, 152), (204, 146), (180, 130)]))])
    stroke(canvas, g([(186, 164), (168, 158), (146, 164), (130, 178)]), 2.2)                                # cheek line
    stroke(canvas, g([(196, 156), (202, 160), (208, 158)]), 2.0)                                            # nostril
    stroke(canvas, g([(100, 108), (112, 104), (122, 108)]), 1.8, SKIN_DARK)                                 # brow wrinkles
    stroke(canvas, g([(96, 96), (112, 90), (128, 94)]), 1.8, SKIN_DARK)
    # mouth, wide open, with tongue and teeth; one of them gold
    blob(canvas, g([(128, 180), (150, 170), (176, 169), (179, 176), (173, 204), (150, 208), (130, 198)]), MOUTH,
         inside=[(TONGUE, g([(136, 198), (154, 188), (172, 194), (170, 210), (140, 210)]))], rounds=2, width=2.6)
    for points, colour in (([(139, 174), (149, 173), (144, 185)], PAPER), ([(153, 172), (164, 171), (159, 185)], GOLD),
                           ([(167, 171), (176, 171), (172, 182)], PAPER), ([(148, 206), (157, 206), (152, 194)], PAPER),
                           ([(162, 205), (171, 204), (167, 194)], PAPER)):
        p = pts(g(points))
        d.polygon(p, fill=colour)
        d.line(p + [p[0]], fill=INK, width=int(1.6 * S), joint="curve")
    # eye under an angry brow
    blob(canvas, g([(132, 106), (144, 99), (160, 103), (162, 110), (150, 117), (136, 115)]), (252, 228, 96, 255), rounds=2, width=2.2)
    d.ellipse([c * S for c in (g([(147, 101)])[0] + g([(153, 116)])[0])], fill=INK)
    blob(canvas, g([(116, 90), (142, 88), (172, 100), (170, 108), (142, 101), (118, 100)]), INK, rounds=2, width=0)
    for x0, y0, x1, y1 in ((172, 160, 187, 153), (175, 173, 192, 174), (172, 186, 187, 193)):                # shout marks
        d.line(pts([(x0, y0), (x1, y1)]), fill=PAPER, width=int(3.5 * S))


def folder(canvas, k=S, dx=0, dy=0, label=True, slips=()):
    """The folder: back, whatever is going in, then the front with its label."""
    d = ImageDraw.Draw(canvas)

    def move(points):
        return [(x + dx, y + dy) for x, y in points]

    outlined(d, move([(150, 228), (158, 206), (232, 206), (242, 226), (372, 226), (372, 362), (136, 362), (136, 228)]),
             MANILA_DARK, 3, k)
    for layer, cx, cy in slips:
        place(canvas, layer, cx + dx, cy + dy, k)
    d = ImageDraw.Draw(canvas)
    outlined(d, move([(118, 258), (388, 258), (374, 368), (134, 368)]), MANILA, 3, k)
    d.line(pts(move([(126, 268), (380, 268)]), k), fill=(255, 226, 150, 255), width=int(3 * k))
    if label:
        box = [(174 + dx) * k, (288 + dy) * k, (336 + dx) * k, (344 + dy) * k]
        d.rounded_rectangle(box, radius=int(6 * k), fill=PAPER, outline=MANILA_EDGE, width=int(2.5 * k))
        font = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", int(38 * k))
        left, top, right, bottom = d.textbbox((0, 0), "SPAM", font=font)
        d.text(((box[0] + box[2]) / 2 - (left + right) / 2, (box[1] + box[3]) / 2 - (top + bottom) / 2), "SPAM", font=font, fill=RED)


def logo():
    size = 400 * S
    canvas = background(size)
    place(canvas, paper(52, 36, -24, alpha=150), 318, 62)
    place(canvas, paper(46, 32, 20, alpha=120), 362, 132)
    place(canvas, paper(40, 28, -8, alpha=95), 246, 40)
    goblin(canvas)
    place(canvas, paper(76, 50, -8, red_line=True), 252, 120)
    folder(canvas, slips=[(paper(66, 44, 22), 298, 196), (paper(58, 40, 52), 322, 246)])
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([c * S for c in (130, 362, 384, 384)], fill=(0, 0, 0, 90))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6 * S)))
    shape = Image.new("L", canvas.size, 0)  # nothing sticks out of the rounded square
    ImageDraw.Draw(shape).rounded_rectangle([0, 0, size - 1, size - 1], radius=64 * S, fill=255)
    clipped = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    clipped.paste(canvas, (0, 0), shape)
    return clipped.resize((400, 400), Image.LANCZOS)


def icon():
    """The folder alone, with a slip of chat going in: what still reads at the size of a minimap button."""
    k = 2.6
    size = int(400 * k)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    folder(canvas, k=k, dx=-54, dy=-88, label=False,
           slips=[(paper(120, 86, 14, k=k, red_line=True), 256, 196)])
    d = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", int(64 * k))
    left, top, right, bottom = d.textbbox((0, 0), "SPAM", font=font)
    d.text((200 * k - (left + right) / 2, 228 * k - (top + bottom) / 2), "SPAM", font=font, fill=RED)
    box = canvas.getbbox()
    side = max(box[2] - box[0], box[3] - box[1])
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(canvas.crop(box), ((side - (box[2] - box[0])) // 2, (side - (box[3] - box[1])) // 2))
    return square


if __name__ == "__main__":
    (ROOT / "art").mkdir(exist_ok=True)
    picture = logo()
    picture.save(ROOT / "art" / "logo.png")
    small = icon()
    small.resize((256, 256), Image.LANCZOS).save(ROOT / "art" / "icon_preview.png")
    small.resize((64, 64), Image.LANCZOS).save(ROOT / "SpamFolder" / "Icon.tga")
    print("logo", picture.size, "- icon 64x64 written")
