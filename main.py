#!/usr/bin/env python3
"""Deny Everything: a golden retriever sitting proudly in exploded sofa
cushion fluff, editorial-cartoon style, drawn with a tiny stdlib-only
flat-shape rasterizer (2x supersampling) and a hand-rolled PNG encoder.

Writes /output/entry.png (1024x1024).  For local tests the output path
may be overridden with the ENTRY_OUT environment variable or argv[1];
the default is always /output/entry.png.
"""

import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
SS = 2  # supersampling factor
SW = W * SS
SH = H * SS

# --- palette: limited, punchy -------------------------------------------
INK = (43, 26, 18)          # very dark brown outline
WALL = (18, 74, 78)         # deep teal wall
WALL_D = (14, 60, 64)       # wall shade band
FLOOR = (122, 78, 52)       # warm wood floor
FLOOR_D = (104, 64, 42)
SOFA = (214, 74, 56)        # coral / brick red sofa
SOFA_D = (178, 54, 40)      # sofa shade
SOFA_L = (232, 102, 78)     # sofa light
CUSH = (226, 92, 66)        # side cushions
CUSH_D = (196, 66, 46)
FLAP = (248, 158, 110)       # torn cushion flap, frayed edge / inside-out
FLAP_D = (222, 104, 66)
FLAP_IN = (132, 34, 30)      # dark maroon inside face of the torn cushion
FLAP_IN_L = (168, 52, 40)    # fold highlight on that inside face
FLUFF = (252, 248, 240)     # cushion stuffing
FLUFF_S = (228, 218, 200)   # fluff shade
DOG = (232, 168, 76)        # golden coat
DOG_D = (196, 126, 48)      # darker golden (ears, tail shade)
DOG_L = (246, 198, 120)     # light golden chest
CREAM = (250, 228, 190)     # muzzle / belly cream
NOSE = (52, 34, 28)


class Canvas:
    """Flat-shape rasterizer over an RGB bytearray at supersample size."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        row = y * self.w * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def poly(self, pts, col):
        """Filled polygon, scanline even-odd."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        if rot == 0.0:
            y0 = max(0, int(cy - ry))
            y1 = min(self.h - 1, int(cy + ry))
            for y in range(y0, y1 + 1):
                t = (y + 0.5 - cy) / ry
                if abs(t) >= 1.0:
                    continue
                dx = rx * math.sqrt(1.0 - t * t)
                self._span(y, cx - dx, cx + dx, col)
        else:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(48):
                a = 2.0 * math.pi * i / 48
                ex, ey = rx * math.cos(a), ry * math.sin(a)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.poly(pts, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def rrect(self, x, y, w, h, r, col, rot=0.0):
        """Rounded rectangle, optionally rotated about its centre."""
        cx, cy = x + w / 2.0, y + h / 2.0
        pts = []
        corners = [(x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                    (x + r, y + h - r, 90), (x + r, y + r, 180)]
        for ccx, ccy, start in corners:
            for i in range(9):
                a = math.radians(start + i * 11.25)
                pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
        if rot:
            ca, sa = math.cos(rot), math.sin(rot)
            pts = [(cx + (px - cx) * ca - (py - cy) * sa,
                    cy + (px - cx) * sa + (py - cy) * ca) for px, py in pts]
        self.poly(pts, col)

    def line(self, pts, width, col, cap=True):
        """Thick polyline with round joints/caps (stamped circles)."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            steps = max(1, int(math.hypot(bx - ax, by - ay) / max(1.0, r * 0.6)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(ax + (bx - ax) * t, ay + (by - ay) * t, r, col)
        if cap:
            self.circle(pts[0][0], pts[0][1], r, col)
            self.circle(pts[-1][0], pts[-1][1], r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col):
        pts = []
        steps = max(8, int(abs(a1 - a0) * 40))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, width, col)


def bez(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def blob(cv, cx, cy, r, col, squash=0.78, seed=0):
    """One puff of stuffing: a cluster of overlapping circles."""
    bumps = [(0.0, 0.0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.16, 0.7),
             (-0.34, -0.34, 0.62), (0.36, -0.32, 0.6), (0.0, 0.34, 0.72)]
    for i, (dx, dy, s) in enumerate(bumps):
        wob = 1.0 + 0.08 * math.sin(seed * 2.7 + i * 1.9)
        cv.ellipse(cx + dx * r, cy + dy * r * squash,
                   r * s * wob, r * s * squash * wob, col)


def puff(cv, cx, cy, r, seed=0, outline=7.0):
    """Outlined fluff puff: ink silhouette, shade, then white top."""
    blob(cv, cx, cy, r + outline, INK, seed=seed)
    blob(cv, cx, cy + r * 0.10, r, FLUFF_S, seed=seed)
    blob(cv, cx, cy - r * 0.08, r * 0.94, FLUFF, seed=seed)


def shape(cv, pts, col, outline=8.0):
    """Filled polygon with a thick ink outline drawn first (expanded
    by stroking the same path), the editorial-cartoon house style."""
    if outline:
        cv.line(pts + [pts[0]], outline * 2, INK)
    cv.poly(pts, col)


def ell_o(cv, cx, cy, rx, ry, col, outline=8.0, rot=0.0):
    if outline:
        cv.ellipse(cx, cy, rx + outline, ry + outline, INK, rot)
    cv.ellipse(cx, cy, rx, ry, col, rot)


def rrect_o(cv, x, y, w, h, r, col, outline=8.0, rot=0.0):
    if outline:
        cv.rrect(x - outline, y - outline, w + 2 * outline,
                 h + 2 * outline, r + outline, INK, rot)
    cv.rrect(x, y, w, h, r, col, rot)


# ---------------------------------------------------------------- scene
def draw():
    cv = Canvas(SW, SH, WALL)
    s = SS  # scale helper: design coords are in final 1024 space

    def X(v):
        return v * s

    # wall shade band + floor
    cv.poly([(0, X(828)), (SW, X(828)), (SW, SH), (0, SH)], FLOOR)
    cv.line([(0, X(828)), (SW, X(828))], X(7), INK)
    for fx in (150, 420, 700, 920):  # floor board seams
        cv.line([(X(fx), X(900)), (X(fx - 60), SH)], X(4), FLOOR_D)
    # a simple framed picture on the wall, slightly crooked (aftermath)
    cv.rrect(X(96), X(120), X(150), X(190), X(8), INK, rot=0.045)
    cv.rrect(X(110), X(134), X(122), X(162), X(5), (240, 226, 196), rot=0.045)
    cv.circle(X(171), X(196), X(30), DOG)          # portrait of a good boy
    cv.ellipse(X(141), X(206), X(14), X(30), DOG_D, rot=0.3)
    cv.ellipse(X(201), X(206), X(14), X(30), DOG_D, rot=-0.3)
    cv.circle(X(160), X(192), X(4), INK)
    cv.circle(X(182), X(192), X(4), INK)
    cv.ellipse(X(171), X(210), X(9), X(6), NOSE)
    # wall clock, also crooked, other side
    cv.circle(X(862), X(196), X(66), INK)
    cv.circle(X(862), X(196), X(56), (240, 226, 196))
    cv.line([(X(862), X(196)), (X(862), X(158))], X(7), INK)
    cv.line([(X(862), X(196)), (X(892), X(212))], X(7), INK)
    cv.circle(X(862), X(196), X(6), SOFA)

    # ---- sofa ---------------------------------------------------------
    # shadow under sofa
    cv.ellipse(X(512), X(884), X(430), X(44), (96, 58, 38))
    # backrest
    rrect_o(cv, X(128), X(430), X(768), X(300), X(70), SOFA, X(9))
    cv.rrect(X(150), X(452), X(724), X(90), X(45), SOFA_L)
    # back cushions: left & right intact, tilted away from the blast
    rrect_o(cv, X(156), X(448), X(238), X(232), X(52), CUSH, X(8), rot=-0.09)
    rrect_o(cv, X(630), X(448), X(238), X(232), X(52), CUSH, X(8), rot=0.09)
    cv.circle(X(275), X(564), X(11), CUSH_D)   # buttons
    cv.circle(X(749), X(564), X(11), CUSH_D)
    cv.circle(X(275), X(564), X(5), SOFA_D)
    cv.circle(X(749), X(564), X(5), SOFA_D)
    # seat base
    rrect_o(cv, X(120), X(668), X(784), X(168), X(48), SOFA_D, X(9))
    cv.rrect(X(120), X(668), X(784), X(56), X(28), SOFA)
    # seat cushions left/right intact
    rrect_o(cv, X(196), X(636), X(220), X(96), X(38), CUSH, X(8), rot=-0.05)
    rrect_o(cv, X(608), X(636), X(220), X(96), X(38), CUSH, X(8), rot=0.05)
    # armrests (drawn over seat ends)
    rrect_o(cv, X(84), X(540), X(150), X(296), X(64), SOFA, X(9))
    rrect_o(cv, X(790), X(540), X(150), X(296), X(64), SOFA, X(9))
    cv.ellipse(X(159), X(566), X(62), X(30), SOFA_L)
    cv.ellipse(X(865), X(566), X(62), X(30), SOFA_L)
    # little feet
    rrect_o(cv, X(168), X(828), X(44), X(48), X(10), INK, 0)
    rrect_o(cv, X(812), X(828), X(44), X(48), X(10), INK, 0)

    # ---- exploded middle cushion -------------------------------------
    # burst star of torn fabric behind the fluff mound
    cx, cy = X(512), X(660)
    star = []
    spikes = [(-348, -30), (-238, -128), (-282, -238), (-128, -188),
              (-112, -300), (0, -220), (112, -300), (130, -186),
              (284, -236), (240, -126), (350, -28), (252, 30),
              (308, 104), (156, 74), (134, 154), (0, 104),
              (-136, 154), (-158, 74), (-310, 104), (-254, 28)]
    for dx, dy in spikes:
        star.append((cx + X(dx), cy + X(dy)))
    shape(cv, star, FLAP_D, X(8))
    inner = [(cx + (px - cx) * 0.82, cy + (py - cy) * 0.82) for px, py in star]
    cv.poly(inner, FLAP)
    # seam stitch dashes along two flap edges
    for t in range(1, 6):
        f = t / 6.0
        cv.circle(cx + X(-238 + 128 * f), cy + X(-210 + 42 * f), X(4), INK)
        cv.circle(cx + X(240 - 128 * f), cy + X(-208 + 42 * f), X(4), INK)

    # fluff mound erupting from the cushion, spilling over the seat
    mound = [(512, 560, 150), (392, 612, 118), (632, 612, 118),
             (300, 668, 92), (724, 668, 92), (440, 672, 110),
             (584, 672, 110), (512, 700, 128), (352, 726, 84),
             (672, 726, 84)]
    for i, (mx, my, mr) in enumerate(mound):
        puff(cv, X(mx), X(my), X(mr), seed=i + 1, outline=X(7))

    # ---- torn cushion flaps, peeled outward like a banana skin -------
    # Two BIG dark inside-faces flanking the dog, drawn over the fluff
    # mound (so the tear reads even at thumbnail size) but under the dog
    # (drawn next), so he stays dominant.  Jagged torn edge on top with a
    # pale frayed rim, smooth seam edge underneath with cream stitching.
    def torn_flap(mirror):
        # design coords, left flap: hinge at the dog, tip flung outward
        pts = [(398, 492), (350, 448), (322, 482), (284, 424),
               (248, 464), (206, 404), (174, 450), (128, 398),   # jagged tear
               (112, 488), (136, 586), (198, 664), (282, 708),
               (372, 698),                                        # seam edge
               (390, 606), (380, 544)]                            # inner edge
        cen = (262, 556)
        if mirror:
            pts = [(1024 - px, py) for px, py in pts]
            cen = (1024 - cen[0], cen[1])

        def scaled(p):
            return (X(p[0]), X(p[1]))

        def inset(p, dist):
            dx, dy = cen[0] - p[0], cen[1] - p[1]
            d = math.hypot(dx, dy) or 1.0
            return (p[0] + dx / d * dist, p[1] + dy / d * dist)

        shape(cv, [scaled(p) for p in pts], FLAP_IN, X(9))
        # fold shading: a lighter wedge fanning from the hinge to the tip
        hinge = (372, 698) if not mirror else (1024 - 372, 698)
        wedge = [hinge, inset(pts[7], 6), inset(pts[9], 10),
                 inset(pts[11], 14)]
        cv.poly([scaled(p) for p in wedge], FLAP_IN_L)
        # crease lines fanning out from the hinge
        for target in (pts[3], pts[5], pts[8]):
            end = inset(target, 30)
            cv.line([scaled(hinge), scaled(end)], X(6), INK)
        # pale frayed rim just inside the jagged torn edge
        rim = [scaled(inset(p, 17)) for p in pts[:8]]
        cv.line(rim, X(11), FLAP)
        # cream seam stitches just inside the smooth outer edge
        seam = [inset(p, 27) for p in pts[7:13]]
        for i in range(len(seam) - 1):
            ax, ay = seam[i]
            bx, by = seam[i + 1]
            for t0, t1 in ((0.12, 0.42), (0.58, 0.88)):
                cv.line([scaled((ax + (bx - ax) * t0, ay + (by - ay) * t0)),
                         scaled((ax + (bx - ax) * t1, ay + (by - ay) * t1))],
                        X(7), CREAM)

    torn_flap(False)
    torn_flap(True)

    # stuffing fibres bursting out of the tear: wavy, springy strands
    # (a sine wave along the burst direction, never a straight stick)
    def fibre(x0, y0, x1, y1, amp, waves):
        dx, dy = x1 - x0, y1 - y0
        d = math.hypot(dx, dy) or 1.0
        px, py = -dy / d, dx / d
        pts = []
        for i in range(41):
            t = i / 40.0
            wob = math.sin(t * waves * 2.0 * math.pi) * amp * (1.0 - 0.45 * t)
            pts.append((X(x0 + dx * t + px * wob),
                        X(y0 + dy * t + py * wob)))
        cv.line(pts, X(10), INK)
        cv.line(pts, X(4.5), FLUFF)

    fibre(358, 508, 196, 362, 27, 2.2)
    fibre(666, 508, 828, 362, 27, 2.2)
    fibre(364, 586, 176, 598, 21, 2.6)

    # ---- the dog, planted proudly on top ------------------------------
    # tail curling out to the right, feathery
    tail = bez((X(618), X(640)), (X(730), X(660)), (X(786), X(596)),
               (X(762), X(512)))
    cv.line(tail, X(64), INK)
    cv.line(tail, X(48), DOG)
    tail2 = bez((X(630), X(626)), (X(726), X(640)), (X(772), X(584)),
                (X(752), X(520)))
    cv.line(tail2, X(20), DOG_L)
    # haunches (sitting base, wide)
    ell_o(cv, X(512), X(618), X(168), X(118), DOG, X(9))
    ell_o(cv, X(396), X(652), X(76), X(88), DOG, X(8), rot=0.35)
    ell_o(cv, X(628), X(652), X(76), X(88), DOG, X(8), rot=-0.35)
    # hind paws peeking out at the base, cream toes
    ell_o(cv, X(382), X(724), X(58), X(30), DOG_L, X(7), rot=0.15)
    ell_o(cv, X(642), X(724), X(58), X(30), DOG_L, X(7), rot=-0.15)
    for tx in (356, 382, 408):
        cv.line([(X(tx), X(706)), (X(tx), X(726))], X(5), INK)
    for tx in (616, 642, 668):
        cv.line([(X(tx), X(706)), (X(tx), X(726))], X(5), INK)
    # torso: chest puffed out
    torso = (bez((X(424), X(660)), (X(408), X(520)), (X(428), X(420)),
                 (X(468), X(372))) +
             bez((X(468), X(372)), (X(496), X(348)), (X(528), X(348)),
                 (X(556), X(372))) +
             bez((X(556), X(372)), (X(596), X(420)), (X(616), X(520)),
                 (X(600), X(660))) +
             bez((X(600), X(660)), (X(556), X(692)), (X(468), X(692)),
                 (X(424), X(660))))
    shape(cv, torso, DOG, X(9))
    # cream chest bib
    bib = (bez((X(470), X(392)), (X(448), X(500)), (X(456), X(600)),
               (X(478), X(664))) +
           bez((X(478), X(664)), (X(500), X(680)), (X(524), X(680)),
               (X(546), X(664))) +
           bez((X(546), X(664)), (X(568), X(600)), (X(576), X(500)),
               (X(554), X(392))) +
           bez((X(554), X(392)), (X(528), X(374)), (X(496), X(374)),
               (X(470), X(392))))
    cv.poly(bib, CREAM)
    # front legs: straight, neat, side by side ("good boy" pose)
    rrect_o(cv, X(452), X(560), X(52), X(168), X(24), DOG, X(8))
    rrect_o(cv, X(520), X(560), X(52), X(168), X(24), DOG, X(8))
    ell_o(cv, X(478), X(730), X(40), X(24), DOG_L, X(7))
    ell_o(cv, X(546), X(730), X(40), X(24), DOG_L, X(7))
    for tx in (464, 492):
        cv.line([(X(tx), X(716)), (X(tx), X(736))], X(5), INK)
    for tx in (532, 560):
        cv.line([(X(tx), X(716)), (X(tx), X(736))], X(5), INK)
    # collar: a prim red band, tag glinting — a respectable citizen
    collar = (bez((X(446), X(398)), (X(492), X(428)), (X(532), X(428)),
                  (X(578), X(398))) +
              bez((X(578), X(398)), (X(534), X(452)), (X(490), X(452)),
                  (X(446), X(398))))
    shape(cv, collar, (38, 110, 116), X(7))
    cv.circle(X(512), X(448), X(17), INK)
    cv.circle(X(512), X(448), X(12), (250, 204, 84))
    cv.circle(X(512), X(448), X(4), INK)

    # ears first (behind head), long floppy darker-gold
    ear_l = (bez((X(446), X(188)), (X(372), X(198)), (X(344), X(300)),
                 (X(372), X(406))) +
             bez((X(372), X(406)), (X(392), X(446)), (X(442), X(442)),
                 (X(460), X(396))) +
             bez((X(460), X(396)), (X(474), X(300)), (X(472), X(224)),
                 (X(446), X(188))))
    shape(cv, ear_l, DOG_D, X(9))
    ear_r = [(X(1024) - px, py) for px, py in reversed(ear_l)]
    shape(cv, ear_r, DOG_D, X(9))
    # head, chin up
    ell_o(cv, X(512), X(272), X(130), X(110), DOG, X(9))
    # forehead light patch
    cv.ellipse(X(512), X(206), X(72), X(44), DOG_L)
    # muzzle: cream, pushed slightly up (nose in the air)
    ell_o(cv, X(512), X(336), X(74), X(56), CREAM, X(8))
    # nose
    ell_o(cv, X(512), X(306), X(30), X(22), NOSE, X(5))
    cv.ellipse(X(500), X(298), X(10), X(6), (120, 96, 88), rot=-0.4)
    # smug little asymmetric smile, curving up on his left
    cv.arc(X(512), X(330), X(34), X(30), math.radians(18),
           math.radians(96), X(8), INK)
    cv.arc(X(512), X(330), X(34), X(30), math.radians(96),
           math.radians(150), X(8), INK)
    cv.line([(X(545), X(344)), (X(562), X(334))], X(8), INK)  # smirk hook
    # eyes: half-closed, pupils slid sideways AWAY from the wreckage
    for ex, look in ((458, -1), (566, -1)):
        ell_o(cv, X(ex), X(262), X(27), X(24), (255, 252, 246), X(6))
        cv.circle(X(ex + look * 11), X(266), X(11), INK)       # pupil aside
        cv.circle(X(ex + look * 11 - 4), X(261), X(3.5), (255, 255, 255))
        # heavy smug eyelid line across the top half
        cv.arc(X(ex), X(258), X(28), X(24), math.radians(180),
               math.radians(360), X(9), INK)
        cv.line([(X(ex - 28), X(258)), (X(ex + 28), X(254))], X(7), INK)
    # raised brows, innocent arcs high above the eyes
    cv.arc(X(456), X(232), X(34), X(20), math.radians(195),
           math.radians(335), X(9), INK)
    cv.arc(X(568), X(232), X(34), X(20), math.radians(205),
           math.radians(345), X(9), INK)
    # cheek blush of pure innocence
    cv.ellipse(X(424), X(322), X(24), X(13), (238, 150, 104), rot=0.2)
    cv.ellipse(X(600), X(322), X(24), X(13), (238, 150, 104), rot=-0.2)

    # ---- incriminating evidence ---------------------------------------
    puff(cv, X(500), X(158), X(52), seed=31, outline=X(6))   # fluff wig
    puff(cv, X(388), X(368), X(30), seed=32, outline=X(6))   # on the ear
    puff(cv, X(602), X(372), X(18), seed=33, outline=X(5))   # on the cheek
    puff(cv, X(478), X(700), X(26), seed=34, outline=X(5))   # on a paw
    puff(cv, X(468), X(512), X(20), seed=35, outline=X(5))   # on the chest
    puff(cv, X(576), X(596), X(16), seed=36, outline=X(5))   # on the flank
    # loose threads curling off the torn seam
    cv.line(bez((X(300), X(560)), (X(262), X(540)), (X(252), X(576)),
                (X(224), X(566))), X(5), INK)
    cv.line(bez((X(724), X(560)), (X(762), X(540)), (X(772), X(576)),
                (X(800), X(566))), X(5), INK)
    # torn fabric scraps still flying from the blast, dark inside-face up
    for scrap in ([(166, 336), (240, 326), (208, 360), (230, 390),
                   (176, 384)],
                  [(858, 344), (784, 334), (816, 368), (794, 398),
                   (848, 392)]):
        shape(cv, [(X(px), X(py)) for px, py in scrap], FLAP_IN, X(6))
        cv.line([(X(scrap[4][0] + 12), X(scrap[4][1] - 8)),
                 (X(scrap[1][0] - 16), X(scrap[1][1] + 12))], X(5), FLAP)
    # motion arcs trailing the puffs still floating down
    for fx, fy, fr in ((268, 300, 30), (756, 268, 36), (692, 150, 24)):
        cv.arc(X(fx), X(fy), X(fr + 24), X(fr + 20), math.radians(38),
               math.radians(102), X(6), INK)
        cv.arc(X(fx), X(fy), X(fr + 42), X(fr + 36), math.radians(52),
               math.radians(92), X(6), INK)
    # a ripped-off piece of cushion cover draped over the left armrest,
    # inside-out peach face, jagged hem, stitching along the top edge
    drape = [(96, 692), (152, 666), (216, 684), (204, 788), (176, 736),
             (150, 802), (124, 742), (100, 784)]
    shape(cv, [(X(px), X(py)) for px, py in drape], FLAP, X(8))
    # folded-over top band in the cover's outer coral
    cv.poly([(X(96), X(692)), (X(152), X(666)), (X(216), X(684)),
             (X(210), X(720)), (X(152), X(702)), (X(100), X(724))], CUSH_D)
    for sx, sy in ((122, 724), (152, 714), (184, 722)):  # seam stitches
        cv.line([(X(sx - 9), X(sy)), (X(sx + 9), X(sy - 3))], X(6), INK)
    # fluff drifts on armrests + floor, puffs still floating down
    puff(cv, X(160), X(548), X(46), seed=41, outline=X(6))
    puff(cv, X(866), X(548), X(46), seed=42, outline=X(6))
    puff(cv, X(238), X(884), X(64), seed=43, outline=X(7))
    puff(cv, X(786), X(892), X(72), seed=44, outline=X(7))
    puff(cv, X(512), X(916), X(58), seed=45, outline=X(7))
    puff(cv, X(120), X(936), X(44), seed=46, outline=X(6))
    puff(cv, X(904), X(940), X(44), seed=47, outline=X(6))
    for i, (fx, fy, fr) in enumerate([(268, 300, 30), (756, 268, 36),
                                      (196, 452, 24), (828, 440, 26),
                                      (336, 168, 22), (692, 150, 24),
                                      (140, 640, 20), (884, 656, 20)]):
        puff(cv, X(fx), X(fy), X(fr), seed=50 + i, outline=X(5))

    return cv


def downsample(cv):
    """Box-average the supersampled canvas down to 1024x1024 RGB rows."""
    rows = []
    px, w = cv.px, cv.w
    for y in range(H):
        row = bytearray(W * 3)
        base0 = (2 * y) * w * 3
        base1 = (2 * y + 1) * w * 3
        for x in range(W):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3] + 2) >> 2
            row[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4] + 2) >> 2
            row[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + r for r in rows)
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = os.environ.get("ENTRY_OUT") or (sys.argv[1] if len(sys.argv) > 1
                                         else "/output/entry.png")
    size = write_png(out, downsample(draw()))
    print(f"wrote {out} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
