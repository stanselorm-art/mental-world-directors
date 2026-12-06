"""Original, offline Northline paper-workshop art and measured-plan scene builder.

The caller supplies the measured duration, approved formula result and exact shot
windows. This module never calculates or changes the shot count. All picture
assets are original procedural drawings; the only copied asset is the existing
licensed demonstration font, accompanied by its notice. No network is used.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDTH, HEIGHT, SUPER = 1920, 1080, 2
CANVAS = (WIDTH * SUPER, HEIGHT * SUPER)
INK, PAPER, BRASS, SLATE = "#192c35", "#ece2d0", "#d6a15f", "#78969c"
PALETTE = [INK, PAPER, BRASS, SLATE]
ART_SEED = 713031
MOTIFS = ["clock", "exploded_system", "intake_workshop", "desk_packet",
          "workshop_destination", "missing_note_slot", "conveyor_stop",
          "converging_record", "shared_record", "direct_route",
          "ownership_stamp", "open_portal"]
# Families deliberately repeat. A distinct asset name must not evade the
# nonadjacent same-motif comparison required by the uniqueness gate.
MOTIF_GROUPS = ["mechanical-system", "mechanical-system", "workshop-architecture",
                "paper-information", "workshop-architecture", "paper-information",
                "transport-path", "paper-information", "paper-information",
                "transport-path", "marking-mechanism", "transport-path"]
COPY_INDICES = [[1], [4], [6], [9, 10], [15], [17], [21], [25], [31, 32], [33], [36], [38]]
COPY_TEXT = ["delay", "system", "Northline", "seven\ndesks", "workshop", "missing",
             "line", "replaced", "shared\nrecord", "Fewer", "ownership", "moving"]
TEXT_POSES = [([115, 650], [710, 250], 180), ([1030, 750], [760, 240], 172),
              ([1020, 190], [800, 220], 132), ([110, 150], [560, 385], 150),
              ([90, 235], [1000, 210], 145), ([1270, 440], [590, 200], 112),
              ([175, 220], [800, 250], 172), ([105, 75], [950, 230], 154),
              ([85, 420], [810, 390], 151), ([1070, 160], [680, 230], 160),
              ([90, 205], [970, 215], 142), ([120, 305], [980, 250], 186)]


def _px(box):
    return tuple(round(value * SUPER) for value in box)


def _points(points):
    return [(round(x * SUPER), round(y * SUPER)) for x, y in points]


def _blank():
    return Image.new("RGBA", CANVAS)


def _mask():
    return Image.new("L", CANVAS)


def _polygon(points):
    mask = _mask()
    ImageDraw.Draw(mask).polygon(_points(points), fill=255)
    return mask


def _rectangle(box, radius=0):
    mask = _mask()
    draw = ImageDraw.Draw(mask)
    if radius:
        draw.rounded_rectangle(_px(box), round(radius * SUPER), fill=255)
    else:
        draw.rectangle(_px(box), fill=255)
    return mask


def _ellipse(box):
    mask = _mask()
    ImageDraw.Draw(mask).ellipse(_px(box), fill=255)
    return mask


def _ring(cx, cy, radius, width):
    return ImageChops.subtract(_ellipse((cx-radius, cy-radius, cx+radius, cy+radius)),
                               _ellipse((cx-radius+width, cy-radius+width, cx+radius-width, cy+radius-width)))


def _shift(mask, dx, dy):
    shifted = _mask()
    shifted.paste(mask, (round(dx * SUPER), round(dy * SUPER)))
    return shifted


def _material(colour, seed, *, strength=2.0, slope=9):
    """A finite native-resolution paper field, enlarged only for edge AA."""
    rng = np.random.default_rng(seed)
    coarse = Image.fromarray(rng.integers(0, 256, (24, 40), dtype=np.uint8), "L")
    coarse = np.asarray(coarse.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC), np.float32) / 255 - .5
    fine = rng.normal(0, strength, (HEIGHT, WIDTH)).astype(np.float32)
    directional = np.linspace(slope, -slope * .45, WIDTH, dtype=np.float32)[None, :]
    rgb = np.array(tuple(bytes.fromhex(colour[1:])), np.float32)
    image = Image.fromarray(np.uint8(np.clip(rgb + (fine + coarse * strength * 2 + directional)[..., None], 0, 255)), "RGB")
    return image.resize(CANVAS, Image.Resampling.BICUBIC)


class Painter:
    def __init__(self, seed):
        self.seed = seed
        self.materials = {}

    def paper(self, colour):
        if colour not in self.materials:
            offset = int.from_bytes(sha256(colour.encode()).digest()[:4], "little")
            self.materials[colour] = _material(colour, self.seed + offset)
        return self.materials[colour]

    def paint(self, canvas, mask, colour, *, opacity=255):
        layer = self.paper(colour).convert("RGBA")
        if opacity != 255:
            mask = mask.point(lambda value: round(value * opacity / 255))
        layer.putalpha(mask)
        canvas.alpha_composite(layer)

    def shadow(self, canvas, mask, *, offset=(16, 24), radius=14, opacity=90):
        alpha = _shift(mask, *offset).filter(ImageFilter.GaussianBlur(radius * SUPER))
        alpha = alpha.point(lambda value: round(value * opacity / 255))
        layer = Image.new("RGBA", CANVAS, (3, 13, 18, 0))
        layer.putalpha(alpha)
        canvas.alpha_composite(layer)

    def relief(self, canvas, mask, colour=PAPER, *, depth=(16, 18), edge="#a38d6b", shadow=True):
        if shadow:
            self.shadow(canvas, mask, offset=(depth[0] + 9, depth[1] + 15))
        steps = max(1, round(max(abs(depth[0]), abs(depth[1])) / 3))
        for index in range(steps, 0, -1):
            fraction = index / steps
            self.paint(canvas, _shift(mask, depth[0] * fraction, depth[1] * fraction),
                       edge if index % 3 else "#b8a582")
        self.paint(canvas, mask, colour)

    def line(self, canvas, points, colour=BRASS, width=9, opacity=255):
        mask = _mask()
        ImageDraw.Draw(mask).line(_points(points), fill=255, width=max(1, round(width * SUPER)), joint="curve")
        self.paint(canvas, mask, colour, opacity=opacity)


def _card(painter, canvas, box, *, colour=PAPER, folded=False, lines=True, depth=(12, 15)):
    left, top, right, bottom = box
    fold = min(80, (right-left) * .18) if folded else 0
    shape = (_polygon([(left, top), (right-fold, top), (right, top+fold), (right, bottom), (left, bottom)])
             if fold else _rectangle(box, 8))
    painter.relief(canvas, shape, colour, depth=depth)
    if fold:
        painter.paint(canvas, _polygon([(right-fold, top), (right-fold, top+fold), (right, top+fold)]), "#b8aa8d")
    if lines:
        for index, relative in enumerate((.28, .41, .54, .67)):
            y = top + (bottom-top) * relative
            painter.line(canvas, [(left + (right-left)*.14, y), (right - (right-left)*(.14 + .035*index), y)],
                         INK, max(4, (right-left)*.016), 170)
    return shape


def _gear(painter, canvas, cx, cy, radius, teeth=14, *, colour=BRASS, hole=.28, depth=(14, 18)):
    points = []
    for index in range(teeth * 4):
        angle = index * math.pi * 2 / (teeth * 4)
        r = radius * (1 if index % 4 in (1, 2) else .87)
        points.append((cx+math.cos(angle)*r, cy+math.sin(angle)*r))
    shape = ImageChops.subtract(_polygon(points), _ellipse((cx-radius*hole, cy-radius*hole, cx+radius*hole, cy+radius*hole)))
    painter.relief(canvas, shape, colour, depth=depth)
    painter.paint(canvas, _ring(cx, cy, radius*.60, max(2, radius*.018)), "#f1d2a0")
    return shape


def _world(painter, index):
    palette = (INK, "#233e47", INK, "#213942", "#1d343b", INK,
               "#203a43", INK, "#294851", INK, "#1b3039", "#233e47")
    image = painter.paper(palette[index]).convert("RGBA")
    # Off-axis paper walls and light gradients belong to the workshop's space.
    if index in (2, 4, 8):
        painter.paint(image, _polygon([(0, 0), (520, 0), (1100, HEIGHT), (0, HEIGHT)]), "#304c53", opacity=90)
    elif index in (3, 9):
        painter.paint(image, _polygon([(0, 870), (WIDTH, 250), (WIDTH, HEIGHT), (0, HEIGHT)]), "#30464c", opacity=150)
    elif index in (5, 10):
        painter.paint(image, _polygon([(0, 0), (WIDTH, 0), (WIDTH, 135), (0, 690)]), "#2a4248", opacity=130)
    return image


def _arch_mask(box, inner):
    def filled(bounds):
        left, top, right, bottom = bounds
        radius = (right-left)/2
        return ImageChops.lighter(_ellipse((left, top, right, top+2*radius)),
                                  _rectangle((left, top+radius, right, bottom)))
    return ImageChops.subtract(filled(box), filled(inner))


def _art(index):
    """Return independent full-canvas semantic planes and concrete design notes."""
    painter = Painter(ART_SEED + index * 101)
    background, midground, hero = _world(painter, index), _blank(), _blank()
    extras = {}
    if index == 0:
        # A cropped, tactile clock dominates the right frame. The restraint is a
        # separate depth plane, not a generic icon below a centred heading.
        painter.relief(midground, _polygon([(620, 1000), (705, 1040), (1840, 190), (1780, 112)]), SLATE,
                       depth=(6, 7), edge="#425c62")
        painter.relief(hero, _ring(1450, 555, 610, 116), BRASS, depth=(22, 25))
        painter.paint(hero, _ring(1450, 555, 487, 6), PAPER)
        for tick in range(60):
            angle = tick*math.pi/30
            outer, inner = 466, 425 if tick % 5 == 0 else 445
            painter.line(hero, [(1450+math.sin(angle)*inner, 555-math.cos(angle)*inner),
                                (1450+math.sin(angle)*outer, 555-math.cos(angle)*outer)],
                         PAPER if tick % 5 == 0 else SLATE, 9 if tick % 5 == 0 else 3)
        painter.relief(hero, _polygon([(1439, 552), (1442, 205), (1465, 205), (1465, 561)]), PAPER, depth=(7, 8))
        painter.relief(hero, _polygon([(1446, 544), (1160, 718), (1177, 743), (1459, 567)]), BRASS, depth=(7, 8))
        painter.relief(hero, _ellipse((1415, 520, 1485, 590)), PAPER, depth=(5, 7))
        bbox, anchor = [840, -55, 2060, 1165], [1450, 555]
        composition = "A giant clock is cropped by the top, right and lower edges; the single word sits low left against dark paper."
        action = "The restrained clock eases toward a halt while its separate diagonal binding remains under tension."
    elif index == 1:
        # An exploded diagonal assembly makes the hidden system visible.
        painter.line(midground, [(210, 895), (1590, 210)], SLATE, 18)
        for cx, cy, r in ((1130, 475, 170), (1510, 280, 105)):
            _gear(painter, midground, cx, cy, r, 11, colour=SLATE, depth=(10, 12))
        painter.relief(midground, _ring(1120, 475, 202, 12), PAPER, depth=(4, 4))
        _gear(painter, hero, 580, 700, 328, 15, depth=(25, 28))
        painter.relief(hero, _ring(580, 700, 202, 60), PAPER, depth=(11, 15))
        painter.relief(hero, _ellipse((538, 658, 622, 742)), SLATE, depth=(12, 14))
        bbox, anchor = [252, 372, 908, 1028], [580, 700]
        composition = "A large lower-left gear balances a lower-right keyword in clear negative space, with smaller exploded parts receding along a rising shaft."
        action = "The separated components spread along their shared shaft and settle into an intelligible system."
    elif index == 2:
        # Low, wide intake architecture and an oblique paper loading route.
        painter.relief(midground, _polygon([(1110, 990), (1915, 715), (1915, 875), (1240, 1080)]), SLATE,
                       depth=(8, 12), edge="#4f6a6b")
        for step in range(5):
            x, y = 1370 + step*92, 870-step*35
            _card(painter, midground, (x, y, x+95, y+76), colour=PAPER, lines=False, depth=(7, 9))
        painter.relief(hero, _polygon([(95, 515), (700, 305), (1215, 520), (600, 730)]), PAPER, depth=(20, 25))
        painter.relief(hero, _polygon([(95, 515), (600, 730), (600, 1005), (95, 790)]), SLATE,
                       depth=(12, 14), edge="#48626a")
        painter.relief(hero, _polygon([(600, 730), (1215, 520), (1215, 800), (600, 1005)]), "#baad90", depth=(12, 15))
        painter.paint(hero, _polygon([(825, 708), (1085, 617), (1085, 846), (825, 938)]), INK)
        painter.line(hero, [(133, 548), (565, 731)], PAPER, 8)
        for j in range(4):
            x = 155+j*100
            painter.paint(hero, _polygon([(x, 603+j*42), (x+60, 629+j*42), (x+60, 691+j*42), (x, 665+j*42)]), INK)
        bbox, anchor = [95, 305, 1215, 1005], [655, 655]
        composition = "A low isometric workshop fills the left and bottom; an order-loading strip arrives from the right, below the Northline wordmark."
        action = "Order cards advance down the intake strip toward the receiving opening."
    elif index == 3:
        # Seven countable desk islands and a separate travelling paper packet.
        centres = [(650, 770), (800, 600), (950, 780), (1100, 560), (1250, 725), (1400, 490), (1550, 670)]
        painter.line(midground, centres, BRASS, 8)
        for cx, cy in centres:
            painter.relief(midground, _polygon([(cx-95, cy-45), (cx+5, cy-98), (cx+110, cy-48), (cx+5, cy+7)]), PAPER,
                           depth=(9, 13))
            for dx in (-65, 75):
                painter.paint(midground, _polygon([(cx+dx, cy-20), (cx+dx+14, cy-20), (cx+dx+14, cy+95), (cx+dx, cy+95)]), SLATE)
        # Leave every desk top visible in the settled composition. The packet
        # previously covered the sixth top, making the stated count ambiguous.
        _card(painter, hero, (1510, 100, 1790, 410), colour=PAPER, folded=True, depth=(18, 22))
        painter.paint(hero, _rectangle((1548, 334, 1690, 359), 4), BRASS)
        bbox, anchor = [1510, 100, 1790, 410], [1650, 255]
        composition = "Seven small physical desks form a zigzag across the lower right; a large paper packet and tall left copy reveal the cost of the handoffs."
        action = "The packet travels above the seven desk islands and settles near the last handoff."
    elif index == 4:
        painter.relief(midground, _polygon([(0, 1050), (1165, 690), (1280, 790), (180, 1080)]), SLATE,
                       depth=(7, 12), edge="#445e65")
        for step in range(8):
            x, y = 240+step*115, 980-step*33
            painter.line(midground, [(x, y), (x+170, y+43)], "#b7baa6", 8)
        # A tall workshop facade is a destination, unlike shot 3's wide intake.
        painter.relief(hero, _polygon([(1110, 410), (1480, 175), (1825, 410), (1825, 1015), (1110, 1015)]), PAPER,
                       depth=(26, 27))
        painter.relief(hero, _polygon([(1075, 405), (1480, 145), (1855, 405), (1820, 454), (1480, 230), (1115, 454)]), BRASS,
                       depth=(12, 17))
        painter.paint(hero, _rectangle((1310, 620, 1615, 1018)), INK)
        for left in (1190, 1580):
            painter.paint(hero, _rectangle((left, 464, left+145, 555), 5), SLATE)
            painter.line(hero, [(left+72, 464), (left+72, 555)], PAPER, 5)
        painter.paint(hero, _rectangle((1350, 663, 1570, 1018)), "#b18c55", opacity=100)
        packet = _blank()
        _card(painter, packet, (1370, 824, 1555, 970), colour=BRASS, folded=True, lines=False, depth=(8, 10))
        extras["arrival"] = packet
        bbox, anchor = [1075, 145, 1855, 1018], [1465, 581]
        composition = "A steep diagonal route reaches a tall lit workshop at the far right; the destination keyword sits to the left in open space."
        action = "The last stretch of route meets the workshop threshold and settles there."
    elif index == 5:
        # The missing element is a real transparent aperture through the folder.
        for j in range(3):
            _card(painter, midground, (300+j*46, 230-j*26, 1130+j*46, 890-j*26), colour=SLATE, lines=False)
        folder = _polygon([(130, 260), (310, 205), (570, 205), (645, 270), (1205, 270), (1160, 972), (165, 945)])
        aperture = _rectangle((410, 415, 925, 730), 10)
        folder = ImageChops.subtract(folder, aperture)
        painter.relief(hero, folder, PAPER, depth=(20, 23))
        painter.paint(hero, _rectangle((225, 346, 485, 372), 4), BRASS)
        painter.line(hero, [(410, 760), (925, 760)], "#b2a184", 6)
        for x in (410, 925):
            painter.line(hero, [(x, 398), (x, 380)], BRASS, 5)
        bbox, anchor = [130, 205, 1205, 972], [667, 588]
        composition = "A cropped, off-axis paper folder exposes a large empty note-shaped aperture; a small right-hand keyword names the absence."
        action = "The folder opens away from the stack, exposing an empty slot instead of an expected note."
    elif index == 6:
        # The parcel and stop gate are separate moving planes with real contact.
        painter.relief(midground, _polygon([(115, 780), (1650, 780), (1810, 962), (230, 962)]), SLATE,
                       depth=(12, 20), edge="#46636a")
        for j in range(15):
            painter.relief(midground, _ellipse((150+j*99, 815, 218+j*99, 907)), "#526d73", depth=(4, 6), shadow=False)
        painter.relief(hero, _rectangle((1290, 260, 1390, 898), 12), BRASS, depth=(20, 22))
        painter.relief(hero, _polygon([(1218, 898), (1470, 898), (1530, 958), (1180, 958)]), PAPER, depth=(11, 15))
        parcel = _blank()
        parcel_top = _polygon([(990, 588), (1153, 523), (1270, 591), (1110, 660)])
        painter.shadow(parcel, parcel_top, offset=(7, 11), radius=9, opacity=75)
        painter.paint(parcel, parcel_top, PAPER)
        painter.paint(parcel, _polygon([(990, 588), (1110, 660), (1110, 816), (990, 747)]), BRASS)
        painter.paint(parcel, _polygon([(1110, 660), (1270, 591), (1270, 748), (1110, 816)]), SLATE)
        extras["parcel"] = parcel
        bbox, anchor = [1180, 260, 1530, 973], [1340, 616]
        composition = "A broad low conveyor runs into a tall right-hand stop gate; one parcel physically reaches that gate while the restrained copy sits above the belt."
        action = "The parcel reaches the gate, contacts it, and stops; the conveyor's blocked state remains visible."
    elif index in (7, 8):
        # The identical record stays in place over the match cut. Its system
        # changes from many handoffs converging to one record serving everyone.
        if index == 7:
            for j in range(5):
                top, left = 190+j*115, 180+j*112
                _card(painter, midground, (left, top, left+340, top+258), colour=SLATE, folded=True, depth=(9, 11))
                painter.line(midground, [(left+340, top+130), (1185, 530)], BRASS, 6)
        else:
            for cx, cy in ((350, 260), (600, 785), (930, 130), (1000, 925)):
                painter.line(midground, [(1190, 535), (cx+85, cy+65)], BRASS, 10)
                painter.relief(midground, _polygon([(cx, cy), (cx+155, cy-35), (cx+220, cy+65), (cx+65, cy+100)]), SLATE,
                               depth=(9, 14), edge="#4e6b71")
                painter.paint(midground, _ellipse((cx+65, cy+20, cx+105, cy+60)), PAPER)
        record_painter = Painter(ART_SEED + 9000)
        _card(record_painter, hero, (1160, 210, 1660, 920), colour=PAPER, folded=True, depth=(22, 26))
        record_painter.paint(hero, _rectangle((1232, 720, 1538, 775), 5), BRASS)
        record_painter.paint(hero, _ellipse((1510, 826, 1582, 898)), SLATE)
        bbox, anchor = [1160, 210, 1660, 920], [1410, 565]
        composition = ("An inward cascade of five handoff cards crowds the left; one tall record is held at the right."
                       if index == 7 else "A single right-hand record radiates connections to four separated workstations, freeing a large left reading space.")
        action = ("The old handoff cards converge toward the one stable record."
                  if index == 7 else "New shared connections extend from the stable record to the separated stations and settle.")
    elif index == 9:
        old = [(160, 780), (430, 350), (700, 820), (1020, 350), (1330, 820), (1700, 400)]
        painter.line(midground, old, SLATE, 20, 115)
        for cx, cy in old:
            painter.relief(midground, _ellipse((cx-35, cy-35, cx+35, cy+35)), "#506a70", depth=(5, 7), shadow=False)
        arrow = _polygon([(115, 680), (1460, 680), (1460, 570), (1800, 755), (1460, 940), (1460, 825), (115, 825)])
        painter.relief(hero, arrow, BRASS, depth=(18, 25))
        painter.line(hero, [(200, 709), (1420, 709)], "#f2d7af", 6)
        bbox, anchor = [115, 570, 1800, 940], [957, 755]
        composition = "A long low folded-paper arrow replaces the tall zigzag; the keyword occupies the quiet upper-right field."
        action = "The short direct route advances across the old zigzag and settles as the dominant path."
    elif index == 10:
        _card(painter, midground, (760, 620, 1780, 1000), colour=PAPER, lines=False, depth=(13, 18))
        imprint = _blank()
        painter.paint(imprint, _ring(1280, 845, 117, 14), BRASS)
        painter.line(imprint, [(1215, 845), (1260, 889), (1355, 790)], BRASS, 18)
        extras["imprint"] = imprint
        painter.relief(hero, _rectangle((1000, 650, 1570, 800), 18), BRASS, depth=(19, 24))
        painter.relief(hero, _polygon([(1110, 650), (1170, 470), (1400, 470), (1460, 650)]), PAPER, depth=(17, 19))
        painter.relief(hero, _rectangle((1180, 255, 1390, 495), 30), BRASS, depth=(22, 22))
        painter.relief(hero, _ellipse((1120, 145, 1450, 365)), PAPER, depth=(20, 24))
        bbox, anchor = [1000, 145, 1590, 824], [1295, 485]
        composition = "A giant stamp hangs over a low right-hand record; one large left headline names ownership while the imprint appears only after contact."
        action = "The stamp presses the record; contact precedes the visible ownership imprint and a settled hold."
    else:
        painter.relief(midground, _polygon([(570, 1080), (1365, 740), (1525, 740), (1120, 1080)]), SLATE,
                       depth=(8, 11), edge="#49656d")
        for j in range(9):
            x, y = 710+j*76, 1022-j*32
            painter.line(midground, [(x, y), (x+170, y+35)], PAPER, 7, 135)
        _gear(painter, midground, 880, 825, 124, 12, colour=BRASS, depth=(11, 15))
        portal = _arch_mask((1220, 110, 1780, 995), (1340, 345, 1660, 1010))
        painter.relief(hero, portal, PAPER, depth=(30, 25))
        painter.line(hero, [(1220, 390), (1220, 990)], "#fff4dc", 5)
        parcel = _blank()
        _card(painter, parcel, (1375, 645, 1580, 813), colour=BRASS, folded=True, lines=False, depth=(10, 13))
        extras["parcel"] = parcel
        bbox, anchor = [1220, 110, 1780, 995], [1500, 552]
        composition = "An open paper portal rises on the right; a working gear and routed packet advance toward its bright opening while the final word sits left."
        action = "The packet moves along the reopened route into the portal, then the clear path holds through the end."
    return {"background": background, "midground": midground, "hero": hero, "extras": extras,
            "bbox": bbox, "anchor": anchor, "composition": composition, "dominant_action": action}


def _save(image, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Associated-alpha reduction prevents invisible RGB from making dark fringes.
    native = image.convert("RGBa").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).convert("RGBA")
    native.save(path, compress_level=7)
    return native


def _at_screen(layer, x=960, y=540, z=0, scale=1):
    p = 1200 / (1200 + z)
    return {**layer, "x": WIDTH/2+(x-WIDTH/2)/p, "y": HEIGHT/2+(y-HEIGHT/2)/p,
            "z": z, "scale": scale/p}


def _move_keys(start, end, *, dx=0, dy=0, z=0, x=960, y=540, scale=1):
    p = 1200/(1200+z)
    wx, wy = WIDTH/2+(x-WIDTH/2)/p, HEIGHT/2+(y-HEIGHT/2)/p
    return [{"frame": start, "x": wx+dx/p, "y": wy+dy/p, "scale": scale/p},
            {"frame": end, "x": wx, "y": wy, "scale": scale/p, "easing": "ease_in_out_quint"}]


def _word_frame(word, fps, key):
    explicit = word.get(key + "_frame")
    if type(explicit) is int:
        return explicit
    seconds = word.get(key, word.get(key + "_seconds"))
    value = Fraction(str(seconds))*fps
    return (2*value.numerator+value.denominator)//(2*value.denominator)


def _normalized(text):
    return re.sub(r"[^\w]", "", text.casefold())


def build_art(out, plan, words, *, tier_a_plates=None, motion_skill=None):
    """Build original art for the caller's immutable measured 12-shot plan.

    Returns scene, shot_records, boundary_records, assets and three style-frame
    indices. Bboxes are [left,top,right,bottom] in each 1920x1080 hero source;
    bbox describes the primary authored outline; alpha_bbox is measured from PNG.
    No visual review or delivery pass is invented here.
    """
    out = Path(out).resolve()
    fps = Fraction(str(plan["fps"]))
    shots = plan["shots"]
    if fps != 24 or len(shots) != 12 or plan["total_frames"] != 349:
        raise ValueError("This authored demo art requires its actual 24 fps, 349-frame, 12-shot Northline plan; reauthor for a different measured plan.")
    if plan.get("formula", {}).get("rounded_shots") != len(shots):
        raise ValueError("Demo shot count must match the caller's unchanged approved formula result")
    if len(words) != 40:
        raise ValueError("Northline art requires all 40 actual script word timing records")
    if motion_skill is None:
        motion_skill = Path(__file__).resolve().parents[2] / "skills/direct-mental-world-motion"
    motion = Path(motion_skill).resolve()
    scripts = motion / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from compositor.renderer import project
    from compositor.typography import render_type
    if Path(project.__code__.co_filename).resolve() != scripts / "compositor/renderer.py":
        raise ValueError("The imported compositor does not belong to the selected local motion companion")
    font_root = motion / "scripts/compositor/examples/assets"
    # Check every exact-font plane with the actual shared layout engine before
    # spending time drawing art. A second guessed width estimator is unnecessary.
    for content, (_, plane_size, font_size) in zip(COPY_TEXT, TEXT_POSES):
        render_type({"size": plane_size, "font": str(font_root / "DejaVuSerif-Bold.ttf"),
                     "font_size": font_size, "text": content, "padding": 8, "align": "left",
                     "vertical_align": "middle", "tracking": -.5, "line_spacing": 1.01,
                     "wrap": False}, frame=0, fps=1, asset_root=font_root)
    assets_dir = out / "assets/demo-art"
    assets_dir.mkdir(parents=True, exist_ok=False)
    for name in ("DejaVuSans.ttf", "DejaVuSerif-Bold.ttf", "DejaVu-LICENSE.txt"):
        if not (font_root/name).is_file():
            raise ValueError(f"Missing exact licensed demo font/notice: {font_root/name}")
        shutil.copy2(font_root/name, assets_dir/name)
    display_font = "assets/demo-art/DejaVuSerif-Bold.ttf"
    font = "assets/demo-art/DejaVuSans.ttf"
    assets, metadata, shot_records, scene_shots = [], [], [], []
    transition_types = ["iris", "dissolve", "wipe", "passing", "fade", "wipe", "dissolve",
                        "foreground_match_cut", "wipe", "dissolve", "wipe"]
    for index, source_shot in enumerate(shots):
        sid = source_shot["id"]
        start, end = source_shot["start_frame"], source_shot["end_frame"]
        art = _art(index)
        paths = {}
        native_hero = None
        for role in ("background", "midground", "hero"):
            relative = f"assets/demo-art/{sid}-{role}.png"
            native = _save(art[role], out/relative)
            if role == "hero":
                native_hero = native
            if role == "background":
                native.resize((2112, 1188), Image.Resampling.LANCZOS).save(out/relative, compress_level=7)
            paths[role] = relative
            assets.append({"path": relative, "sha256": sha256((out/relative).read_bytes()).hexdigest(),
                           "shot_id": sid, "role": role, "origin": "original_local_procedural_art", "seed": ART_SEED+index*101})
        for name, image in art["extras"].items():
            relative = f"assets/demo-art/{sid}-{name}.png"
            _save(image, out/relative)
            paths[name] = relative
            assets.append({"path": relative, "sha256": sha256((out/relative).read_bytes()).hexdigest(),
                           "shot_id": sid, "role": name, "origin": "original_local_procedural_art"})
        hero_id = "hero_" + sid
        hero_path = paths["hero"]
        if tier_a_plates is not None:
            replacement = Path(tier_a_plates[sid]).resolve()
            with Image.open(replacement) as plate:
                if plate.size != (WIDTH, HEIGHT) or plate.mode != "RGBA":
                    raise ValueError("Tier A replacement must be an exact 1920x1080 RGBA hero plate")
            hero_path = str(replacement)
        action_start, action_end = start+3, min(end-8, start+12)
        if index == 7:
            action_end = 225
        elif index == 8:
            action_end = 249
        elif index == 6:
            action_end = start+8
        elif index == 10:
            action_end = 309
        elif index == 11:
            action_end = 336
        # Copy holds avoid all animated transition windows. The match cut has
        # no image blend, so the old and new completed reading blocks can meet.
        visible_start = start + (0 if index in (0, 8) else 3)
        visible_end = end - (0 if index in (7, 11) else 3)
        # The first visible temporal sample may still average a partly hidden
        # subframe. Reading starts one output frame later. The evidence window
        # around the instantaneous record cut is also excluded from read holds.
        read_start = visible_start+1
        read_end = min(visible_end, end-1) if index == 7 else visible_end
        min_hold = math.ceil((.25+.3*len(COPY_INDICES[index])) * float(fps))
        if read_end-read_start < min_hold:
            raise ValueError(f"{sid}: authored copy lacks its actual minimum readable interval")
        top_left, plane_size, font_size = TEXT_POSES[index]
        word_cues, cue_records = [], []
        for display_token, source_index in zip(COPY_TEXT[index].split(), COPY_INDICES[index]):
            source_word = words[source_index]
            actual_token = source_word.get("text", source_word.get("normalized_text"))
            if _normalized(actual_token) != _normalized(display_token):
                raise ValueError(f"{sid}: visible copy no longer matches the selected script word")
            actual_start = _word_frame(source_word, fps, "start")
            actual_end = _word_frame(source_word, fps, "end")
            highlight_start = max(actual_start, visible_start)
            if abs(highlight_start-actual_start) > 2 or highlight_start >= visible_end:
                raise ValueError(f"{sid}: selected word cannot be highlighted within two visible frames of the actual word start")
            highlight_end = max(highlight_start+1, min(actual_end, visible_end))
            word_cues.append({"text": display_token, "start_frame": highlight_start, "end_frame": highlight_end})
            cue_records.append({"word": display_token, "source_word_index": source_index,
                                "source_token": actual_token, "aligned_start_frame": actual_start,
                                "highlight_frame": highlight_start, "delta_frames": highlight_start-actual_start,
                                "timing_basis": source_word.get("timing_basis", "synthetic_timing"),
                                "normalization": "case and punctuation only; original source token retained"})
        mid = _at_screen({"id": "mechanism_"+sid, "role": "midground", "kind": "image", "path": paths["midground"],
                          "size": [WIDTH, HEIGHT], "keyframes": _move_keys(action_start, action_end, dx=-26, dy=10)}, z=0)
        main = _at_screen({"id": hero_id, "role": "foreground", "kind": "image", "path": hero_path,
                           "size": [WIDTH, HEIGHT], "keyframes": _move_keys(action_start, action_end, dx=14, dy=-9, z=-600)}, z=-600)
        if index in (7, 8):
            main["keyframes"] = [{"frame": start-3, "x": 960, "y": 540, "scale": .5},
                                 {"frame": end+3, "x": 960, "y": 540, "scale": .5}]
        if index == 1:
            mid["keyframes"] = _move_keys(action_start, action_end, dx=-155, dy=80)
            main["keyframes"] = _move_keys(action_start, action_end, dx=95, dy=-65, z=-600)
        if index == 2:
            mid["keyframes"] = _move_keys(action_start, action_end, dx=180, dy=-50)
        if index == 7:
            mid["keyframes"] = _move_keys(action_start, action_end, dx=-135, dy=-32)
            # Leave a dark reading field above the cascade throughout its move.
            # These cards remain independent from the matched foreground record.
            for key in mid["keyframes"]:
                key["y"] += 140
        if index == 8:
            mid["keyframes"] = [{"frame": start, "x": 1000, "y": 540, "opacity": .25},
                                {"frame": action_end, "x": 960, "y": 540, "opacity": 1, "easing": "ease_in_out_quint"}]
        if index == 3:
            main["keyframes"] = _move_keys(action_start, action_end, dx=-450, dy=140, z=-600)
        if index == 10:
            mid["keyframes"] = [{"frame": start-3, "x": 960, "y": 540},
                                {"frame": end+3, "x": 960, "y": 540}]
            main["keyframes"] = [{"frame": start+3, "x": 960, "y": 500, "scale": .5},
                                 {"frame": start+7, "x": 960, "y": 565, "scale": .5, "easing": "ease_in_out_quint"},
                                 {"frame": start+11, "x": 960, "y": 520, "scale": .5, "easing": "ease_out_cubic"}]
        if index == 6:
            main["keyframes"] = [{"frame": start-3, "x": 960, "y": 540, "scale": .5},
                                 {"frame": end+3, "x": 960, "y": 540, "scale": .5}]
            mid["keyframes"] = _move_keys(action_start, start+7, dx=-26, dy=0)
        position = (top_left[0]+plane_size[0]/2, top_left[1]+plane_size[1]/2)
        text = _at_screen({"id": "copy_"+sid, "role": "foreground", "kind": "text", "size": plane_size,
                           "font": display_font, "font_size": font_size, "text": COPY_TEXT[index], "color": PAPER,
                           "padding": 8, "align": "left", "vertical_align": "middle", "tracking": -.5,
                           "line_spacing": 1.01, "wrap": False, "words": word_cues,
                           "highlight": {"style": "underline", "color": BRASS, "width": 7},
                           "keyframes": [{"frame": visible_start-1, "opacity": 0, "easing": "hold"},
                                         {"frame": visible_start, "opacity": 1, "easing": "hold"},
                                         {"frame": visible_end-1, "opacity": 1},
                                         {"frame": visible_end, "opacity": 0, "easing": "hold"}]}, *position, z=-600)
        layers = [
            _at_screen({"id": "world_"+sid, "role": "background", "kind": "image", "path": paths["background"],
                        "size": [2112, 1188]}, z=1800), mid, main,
        ]
        contact = None
        if index == 4:
            layers.append(_at_screen({"id": "arrival_"+sid, "role": "foreground", "kind": "image", "path": paths["arrival"],
                                      "size": [WIDTH, HEIGHT], "keyframes": _move_keys(start+3, action_end, dx=-470, dy=140, z=-600)}, z=-600))
        if index == 6:
            parcel = _at_screen({"id": "parcel_"+sid, "role": "foreground", "kind": "image", "path": paths["parcel"],
                                  "size": [WIDTH, HEIGHT], "keyframes": _move_keys(start+3, start+7, dx=-110, dy=0, z=-600)}, z=-600)
            # The parcel's visible right edge x=1270 plus its 20 px shift meets
            # the gate's actual left edge x=1290 at the contact sample.
            for key in parcel["keyframes"]:
                key["x"] += 10
            layers.append(parcel)
            contact = {"frame": start+7, "first_consequence_frame": start+8,
                       "source_contact": [1290, 650], "description": "Parcel right edge reaches stop-gate left edge; motion then holds."}
        if index == 10:
            layers.append(_at_screen({"id": "imprint_"+sid, "role": "midground", "kind": "image", "path": paths["imprint"],
                                      "size": [WIDTH, HEIGHT], "keyframes": [{"frame": start+8, "opacity": 0},
                                          {"frame": start+9, "opacity": 1, "easing": "ease_out_cubic"}]}, z=0))
            contact = {"frame": start+7, "first_consequence_frame": start+8,
                       "source_contact": [1280, 850], "description": "Stamp reaches paper plane before the ring/check imprint becomes visible."}
        if index == 11:
            layers.append(_at_screen({"id": "parcel_"+sid, "role": "foreground", "kind": "image", "path": paths["parcel"],
                                      "size": [WIDTH, HEIGHT], "keyframes": _move_keys(start+3, action_end, dx=-450, dy=190, z=-600)}, z=-600))
        layers += [text, _at_screen({"id": "air_"+sid, "role": "atmosphere", "kind": "texture", "texture": "dust",
                                    "size": [1000, 600], "seed": ART_SEED+index+800,
                                    "animated": True, "options": {"color": PAPER, "opacity": .12, "count": 22, "radius": 1.4,
                                                                        "velocity": [.07, -.10]}, "blend_mode": "screen"}, z=-700, scale=2.1)]
        direction = -1 if index % 2 else 1
        camera = {"focal_length": 1200, "easing": "ease_in_out_quint", "keyframes": [
            {"frame": start-3, "x": -6*direction, "y": -2, "zoom": 1},
            {"frame": end+3, "x": 6*direction, "y": 2, "zoom": 1.008}]}
        if index in (7, 8):
            # The foreground match is pixel-stable at the cut. Parallax occurs
            # elsewhere in each shot and never substitutes for local action.
            camera["keyframes"] = ([{"frame": start-3, "x": -5, "y": -2, "zoom": 1.006},
                                     {"frame": end-8, "x": 0, "y": 0, "zoom": 1},
                                     {"frame": end+3, "x": 0, "y": 0, "zoom": 1}] if index == 7 else
                                    [{"frame": start-3, "x": 0, "y": 0, "zoom": 1},
                                     {"frame": start+8, "x": 0, "y": 0, "zoom": 1},
                                     {"frame": end+3, "x": 5, "y": 2, "zoom": 1.008}])
        meaning = {"background": "The Northline paper workshop/archive expresses the organization as a material information system.",
                   "midground": art["dominant_action"], "foreground": COPY_TEXT[index].replace("\n", " ") + ": " + art["composition"],
                   "atmosphere": "Sparse drifting paper dust and film grain give the shared workshop a coherent air and surface."}
        scene_shots.append({"id": sid, "start_frame": start, "end_frame": end, "hero_layer": hero_id,
                            "camera": camera, "layers": layers, "meaning": meaning,
                            "parallax_ratios": {"background": .4, "midground": 1, "foreground": 2}})
        geometry = {"source_size": [WIDTH, HEIGHT], "bbox": art["bbox"], "bbox_convention": "left,top,right,bottom; primary authored outline before relief depth/shadows; alpha_bbox measures the saved pixels; deliberate crop allowed",
                    "alpha_bbox": list(native_hero.getbbox()), "anchor": art["anchor"], "screen_center": [960, 540],
                    "layer_z": -600, "layer_scale": .5, "layer_id": hero_id, "path": hero_path}
        metadata.append({"shot_id": sid, "motif": MOTIFS[index], "path": hero_path, "size": [WIDTH, HEIGHT],
                         "bbox": art["bbox"], "alpha_bbox": list(native_hero.getbbox()), "anchor": art["anchor"], "layer_id": hero_id})
        shot_records.append({"id": sid, "visual_proposition": art["dominant_action"], "composition": art["composition"],
            "meaning": meaning, "camera_intent": "Quiet eased lateral/push parallax around an independently changing mechanism; 0.4:1:2 projection ratios.",
            "layer_roles": {"background": ["world_"+sid], "midground": [layer["id"] for layer in layers if layer["role"] == "midground"],
                            "foreground": [layer["id"] for layer in layers if layer["role"] == "foreground"]},
            "subject_roles": ["inanimate " + MOTIFS[index].replace("_", " "), "paper information mechanism", "exact narration keyword"],
            "motif_group": MOTIF_GROUPS[index], "dominant_action": art["dominant_action"],
            "action_start_frame": action_start, "action_end_frame": action_end,
            "hold_start_frame": action_end, "hold_end_frame": visible_end,
            "visible_copy": [{"id": "copy_"+sid, "text": COPY_TEXT[index], "start_frame": read_start,
                              "end_frame": read_end, "actual_visibility_start_frame": visible_start,
                              "actual_visibility_end_frame": visible_end,
                              "layer_id": "copy_"+sid, "minimum_hold_frames": min_hold,
                              "word_cues": cue_records}], "hero_geometry": geometry, "contact": contact,
            "review_status": "not_reviewed_by_generator"})
        # Release the supersampled art before building the next shot.
        del art, native_hero
    boundaries = []
    def projected_state(layer, camera, frame, point):
        def at(time):
            value = project(layer, camera, time, WIDTH, HEIGHT)
            dx = (point[0]-layer["size"][0]/2)*value["scale"]*value["scale_x"]
            dy = (point[1]-layer["size"][1]/2)*value["scale"]*value["scale_y"]
            angle = math.radians(value["rotation"])
            return {"x": (value["x"]+dx*math.cos(angle)-dy*math.sin(angle))/WIDTH,
                    "y": (value["y"]+dx*math.sin(angle)+dy*math.cos(angle))/HEIGHT,
                    "scale": value["scale"], "rotation": value["rotation"], "opacity": value["opacity"]}
        value, before, after = at(frame), at(frame-.001), at(frame+.001)
        for output_key, input_key in (("vx", "x"), ("vy", "y"), ("scale_rate", "scale"), ("omega", "rotation")):
            value[output_key] = (after[input_key]-before[input_key])/.002*float(fps)
        return value
    for index, kind in enumerate(transition_types):
        outgoing, incoming = scene_shots[index:index+2]
        cut = outgoing["end_frame"]
        transition = {"from": outgoing["id"], "to": incoming["id"], "type": kind,
                      "start_frame": cut-3, "cut_frame": cut, "end_frame": cut+3,
                      "field": INK, "direction": "right", "anchor": [.755, .515] if index == 0 else [.5, .5]}
        if kind == "foreground_match_cut":
            transition["start_frame"] = transition["end_frame"] = cut
        if kind == "wipe":
            transition["direction"] = "down" if index == 8 else "right"
        ownership = None
        if kind == "passing":
            passing_id = "incoming_jamb_"+incoming["id"]
            transition["passing_layer"] = passing_id
            incoming["layers"].append(_at_screen({"id": passing_id, "role": "midground", "kind": "shape",
                "size": [130, 1240], "primitives": [{"shape": "rectangle", "box": [0, 0, 130, 1240], "fill": BRASS}],
                "surface_texture": {"kind": "paper", "seed": ART_SEED+900},
                "keyframes": [{"frame": cut-3, "x": -250, "y": 540},
                              {"frame": cut+3, "x": 1865, "y": 540, "easing": "linear"},
                              {"frame": incoming["end_frame"], "x": 1865, "y": 540}]}, z=0))
            ownership = {"incoming_shot": incoming["id"], "layer_id": passing_id, "persists_to_frame": incoming["end_frame"],
                         "role": "The incoming workshop's right door jamb crosses the frame and settles as part of that architecture."}
            shot_records[index+1]["layer_roles"]["midground"].append(passing_id)
        anchor = {"kind": "matched_record" if kind == "foreground_match_cut" else "semantic_handoff",
                  "screen_position": [1410, 565] if kind == "foreground_match_cut" else None,
                  "layer_scale": .5 if kind == "foreground_match_cut" else None,
                  "screen_scale": 1 if kind == "foreground_match_cut" else None, "rotation": 0,
                  "velocity": [0, 0] if kind == "foreground_match_cut" else None}
        state = {"x": .5, "y": .5, "scale": 1, "vx": 0, "vy": 0,
                 "scale_rate": 0, "rotation": 0, "omega": 0, "opacity": 1}
        handoff_kind = {"fade": "field", "dissolve": "field", "iris": "aperture", "wipe": "edge",
                        "passing": "object", "foreground_match_cut": "object"}[kind]
        out_anchor = in_anchor = "shared " + handoff_kind
        owner = "shared"
        if kind == "foreground_match_cut":
            out_layer = next(layer for layer in outgoing["layers"] if layer["id"] == outgoing["hero_layer"])
            in_layer = next(layer for layer in incoming["layers"] if layer["id"] == incoming["hero_layer"])
            state = projected_state(out_layer, outgoing["camera"], cut, [1410, 565])
            incoming_state = projected_state(in_layer, incoming["camera"], cut, [1410, 565])
            if any(abs(state[key]-incoming_state[key]) > 1e-9 for key in state):
                raise ValueError("The actual projected record states fail the intended foreground match cut")
            out_anchor, in_anchor = out_layer["id"], in_layer["id"]
        elif kind == "passing":
            layer = next(item for item in incoming["layers"] if item["id"] == passing_id)
            state = projected_state(layer, incoming["camera"], cut, [130, 620])
            out_anchor = in_anchor = passing_id + " leading alpha edge"
            owner = incoming["id"]
        elif kind == "iris":
            state.update(x=transition["anchor"][0], y=transition["anchor"][1], opacity=0)
            out_anchor = in_anchor = "closed iris centre; scale reference is the full-frame matte, not a zero-radius object"
        elif kind == "dissolve":
            state["opacity"] = .5
            out_anchor = in_anchor = "shared half-weight full-frame dissolve field"
        elif kind == "fade":
            out_anchor = in_anchor = "opaque Northline ink field at complete fade closure"
        elif kind == "wipe":
            axis = "y" if transition["direction"] == "down" else "x"
            dimension = HEIGHT if axis == "y" else WIDTH
            state[axis] = (dimension+1)/(2*dimension)
            state["vy" if axis == "y" else "vx"] = (dimension+1)/(6*dimension)*float(fps)
            out_anchor = in_anchor = "moving full-frame " + transition["direction"] + " reveal edge"
        handoff = {"kind": handoff_kind, "frame": cut, "outgoing_anchor": out_anchor,
                   "incoming_anchor": in_anchor, "owner": owner, "out_state": state, "in_state": deepcopy(state),
                   "state_units": "x/y normalized viewport; velocities per second; scale relative to full source-plane projection"}
        if ownership:
            handoff.update(incoming_role=ownership["role"], persists_until_frame=ownership["persists_to_frame"])
        boundaries.append({**transition, "semantic_cause": f"{shot_records[index]['dominant_action']} leads to {shot_records[index+1]['dominant_action']}",
                           "motion_path": "Hold the record's actual source outline and screen anchor while the surrounding system changes." if kind == "foreground_match_cut" else
                                          "Continue both authored mechanisms through their handles; protect the completed keyword reading interval.",
                           "anchor_metadata": anchor, "incoming_ownership": ownership, "handoff": handoff})
    scene = {"schema": "mental-world-compositor/1", "width": WIDTH, "height": HEIGHT, "fps": str(fps),
             "total_frames": plan["total_frames"], "seed": ART_SEED, "background": INK,
             "brand_colors": PALETTE, "purpose": "Original fictional Northline production demo; local authored identity, measured voice and synthetic word timings.",
             "motion_blur": {"subframes": 3, "shutter": .5},
             "finishing": {"grade": {"saturation": 1}, "bloom": {"threshold": .84, "radius": 7, "strength": .055},
                           "halation": {"radius": 6, "strength": .022, "color": BRASS},
                           "vignette": {"strength": .12, "roundness": 1.6},
                           "grain": {"strength": .008, "size": 1, "luminance_weight": .7},
                           "aberration_px": 0, "sharpen": {"radius": .65, "percent": 12, "threshold": 2}},
             "shots": scene_shots, "transitions": [{key: value for key, value in record.items()
                    if key not in {"semantic_cause", "motion_path", "anchor_metadata", "incoming_ownership", "handoff"}} for record in boundaries]}
    provenance = {"schema": "mental-world-demo-art/1", "brand": {"name": "Northline", "status": "fictional authored demonstration identity",
                   "palette": PALETTE, "display_font": "MW Demo Serif Bold", "supporting_font": "MW Demo Sans",
                   "world": "A sculptural paper workshop/archive with brass guide paths, warm grazing light and tactile information mechanisms.",
                   "brand_engine_result": "not_claimed"}, "heroes": metadata, "shot_records": shot_records, "assets": assets,
                   "source": str(Path(__file__).resolve()), "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                   "review_status": "No visual review is performed or certified by asset generation."}
    (out/"art-provenance.json").write_text(json.dumps(provenance, indent=2)+"\n", encoding="utf-8")
    return {"scene": scene, "shot_records": shot_records, "boundary_records": boundaries,
            "assets": assets, "style_frame_indices": [18, 135, 260], "art_provenance": provenance}
