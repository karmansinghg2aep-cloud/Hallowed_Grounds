"""Create textured, transparent analog-horror boss portraits using pygame only.

Run from the game folder with: .venv/bin/python tools/generate_boss_sprites.py
The sprites are original game assets; their ink-and-film treatment follows the
reference image without copying its creatures.
"""
import os
import random

import pygame


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(ROOT, "assets", "boss_sprites")
SCALE = 3
WIDTH, HEIGHT = 192, 256
PALETTE = {
    # Keep the shadows charcoal instead of pure black so etched anatomy reads in dim rooms.
    "doorstalker": ((23, 20, 20), (105, 103, 100), (225, 222, 210)),
    "beamer": ((20, 23, 26), (111, 110, 105), (222, 219, 203)),
    "summoner": ((25, 22, 22), (117, 113, 105), (231, 223, 204)),
    "guardian": ((23, 23, 21), (119, 117, 108), (216, 213, 198)),
    "warden": ((22, 20, 25), (107, 105, 111), (224, 219, 215)),
    "secret_boss": ((23, 22, 20), (108, 105, 98), (225, 218, 200)),
    "porter": ((25, 21, 20), (119, 112, 101), (226, 214, 187)),
    "laundress": ((23, 23, 25), (129, 126, 124), (231, 226, 219)),
    "stoker": ((27, 20, 19), (128, 99, 88), (236, 209, 193)),
    "index_boss": ((20, 23, 25), (105, 113, 115), (222, 224, 210)),
    "original": ((24, 19, 25), (118, 103, 113), (231, 215, 226)),
}


def xy(point):
    return tuple(int(round(value * SCALE)) for value in point)


def polygon(surface, points, color, width=0):
    pygame.draw.polygon(surface, color, [xy(point) for point in points], width * SCALE)


def line(surface, points, color, width=1):
    pygame.draw.lines(surface, color, False, [xy(point) for point in points], max(1, width * SCALE))


def ellipse(surface, rect, color, width=0):
    x, y, w, h = rect
    pygame.draw.ellipse(surface, color, pygame.Rect(int(x * SCALE), int(y * SCALE),
                                                    int(w * SCALE), int(h * SCALE)), width * SCALE)


def rect(surface, values, color, width=0):
    x, y, w, h = values
    pygame.draw.rect(surface, color, pygame.Rect(int(x * SCALE), int(y * SCALE),
                                                 int(w * SCALE), int(h * SCALE)), width * SCALE)


def build_silhouette(kind, seed):
    rng = random.Random(seed)
    ink, mid, bone = PALETTE[kind]
    canvas = pygame.Surface((WIDTH * SCALE, HEIGHT * SCALE), pygame.SRCALPHA, 32)
    # Distorted, too-narrow body: shoulders disappear into a long, damaged coat.
    torso = [(94, 104), (112, 93), (137, 96), (157, 112), (174, 151),
             (163, 174), (154, 162), (162, 216), (178, 252), (145, 244),
             (128, 232), (111, 248), (78, 254), (91, 215), (98, 166),
             (82, 187), (68, 166), (77, 130)]
    # A few identities break the human outline before details are added.
    if kind in ("guardian", "secret_boss", "index_boss"):
        torso = [(85, 104), (111, 88), (145, 95), (170, 124), (166, 164),
                 (154, 173), (164, 216), (181, 249), (144, 245), (127, 230),
                 (109, 246), (72, 252), (89, 207), (96, 165), (78, 182), (66, 157)]
    polygon(canvas, [(x + 2, y + 2) for x, y in torso], (0, 0, 0, 220))
    polygon(canvas, torso, ink + (255,))
    polygon(canvas, torso, mid + (190,), 1)
    # Long, asymmetrical arms with joints and finger-like splinters.
    arm_paths = [
        [(86, 120), (69, 145), (55, 180), (45, 207)],
        [(151, 120), (168, 142), (175, 178), (187, 204)],
    ]
    if kind == "guardian":
        arm_paths += [[(92, 148), (68, 169), (56, 201)], [(151, 151), (175, 170), (184, 201)]]
    for path in arm_paths:
        line(canvas, path, ink + (255,), 9 if kind != "guardian" else 7)
        line(canvas, path, mid + (220,), 2)
        ex, ey = path[-1]
        for finger in (-1, 0, 1):
            length = rng.randint(11, 20)
            line(canvas, [(ex, ey), (ex + finger * 7 + rng.randint(-2, 2), ey + length)],
                 mid + (230,), 2)
    # Broad, broken planes give the coat and body volume before the fine engraving pass.
    torso_light = mid + (58,)
    polygon(canvas, [(100, 111), (116, 103), (143, 108), (153, 139), (145, 179),
                     (132, 221), (115, 229), (99, 190), (95, 151)], torso_light)
    for seam in range(5):
        x = 105 + seam * 9
        line(canvas, [(x, 122), (x + rng.randint(-4, 4), 153),
                      (x - rng.randint(-4, 4), 189), (x + rng.randint(-3, 3), 215)],
             mid + (92,), 1)
    # Short, uneven hatch strokes follow the body's folds instead of reading as clean stripes.
    for hatch in range(38):
        x = rng.randrange(96, 153)
        y = rng.randrange(120, 226)
        length = rng.randrange(3, 13)
        line(canvas, [(x, y), (x + rng.randint(-4, 2), y + length)],
             bone + (rng.randrange(28, 95),), 1)
    # Head profiles are identity-specific rather than a shared cute cartoon face.
    if kind == "doorstalker":
        polygon(canvas, [(99, 42), (114, 24), (143, 28), (153, 53), (145, 99),
                         (127, 111), (108, 98), (95, 67)], mid + (255,))
        ellipse(canvas, (116, 43, 17, 49), ink + (255,))
        ellipse(canvas, (121, 50, 7, 31), bone + (255,))
        ellipse(canvas, (123, 55, 4, 16), ink + (255,))
        # Broken doorframe and hinge joints grow out of the shoulders.
        line(canvas, [(86, 111), (78, 79), (80, 38), (91, 20)], bone + (165,), 3)
        line(canvas, [(166, 112), (174, 78), (171, 40), (160, 24)], mid + (210,), 3)
        for y in (52, 90, 132):
            ellipse(canvas, (73, y, 8, 8), bone + (220,), 1)
    elif kind == "beamer":
        ellipse(canvas, (96, 24, 62, 79), mid + (255,))
        rect(canvas, (102, 38, 48, 40), ink + (255,))
        ellipse(canvas, (108, 42, 37, 31), bone + (255,))
        ellipse(canvas, (120, 45, 20, 25), ink + (255,))
        ellipse(canvas, (127, 48, 7, 11), bone + (255,))
        # Reel housings and broken cable tendons.
        for x in (98, 157):
            ellipse(canvas, (x - 13, 28, 27, 27), ink + (255,), 3)
            ellipse(canvas, (x - 5, 36, 11, 11), bone + (220,), 2)
        for i in range(4):
            line(canvas, [(100 + i * 4, 91), (88 + i * 8, 113), (105 + i * 6, 129)], mid + (210,), 2)
    elif kind == "summoner":
        ellipse(canvas, (101, 32, 52, 69), mid + (255,))
        # Powdered legal wig, a collapsed jaw, and a hanging court ribbon.
        for x, y, radius in ((104, 42, 9), (120, 29, 11), (139, 40, 10), (151, 54, 7)):
            ellipse(canvas, (x - radius, y - radius, radius * 2, radius * 2), bone + (240,))
            ellipse(canvas, (x - radius, y - radius, radius * 2, radius * 2), mid + (255,), 2)
        ellipse(canvas, (111, 55, 33, 33), ink + (255,))
        polygon(canvas, [(118, 82), (143, 78), (151, 108), (122, 115)], bone + (255,))
        for x in range(119, 145, 6):
            line(canvas, [(x, 84), (x + 2, 94)], ink + (255,), 2)
        line(canvas, [(156, 93), (174, 126), (168, 159)], bone + (210,), 3)
        rect(canvas, (160, 145, 18, 8), mid + (255,))
    elif kind == "guardian":
        polygon(canvas, [(98, 31), (112, 18), (143, 21), (159, 46), (154, 96),
                         (126, 111), (100, 94)], mid + (255,))
        # Iron lintel masks the face; the eye sits far back behind the bars.
        rect(canvas, (99, 48, 57, 15), ink + (255,))
        ellipse(canvas, (119, 51, 17, 8), bone + (255,))
        ellipse(canvas, (125, 52, 6, 6), ink + (255,))
        for x in (102, 117, 133, 149):
            line(canvas, [(x, 37), (x + 3, 107)], bone + (195,), 2)
        for x in (70, 165):
            line(canvas, [(x, 111), (x - 13, 140), (x + 8, 162)], bone + (180,), 4)
    elif kind == "warden":
        polygon(canvas, [(89, 75), (98, 31), (124, 14), (153, 28), (169, 72),
                         (157, 113), (127, 122), (99, 108)], ink + (255,))
        ellipse(canvas, (111, 43, 35, 49), mid + (255,))
        rect(canvas, (116, 51, 27, 36), ink + (255,))
        for y in (54, 65, 76, 87):
            line(canvas, [(117, y), (141, y)], bone + (235,), 2)
        # Paper strips and stapled record pages wrap the ribs.
        for y in (132, 151, 170, 189):
            polygon(canvas, [(85, y), (153, y - 5), (170, y + 5), (92, y + 11)], bone + (200,))
            for x in range(99, 153, 12):
                line(canvas, [(x, y + 2), (x + 5, y + 2)], ink + (255,), 1)
    elif kind == "secret_boss":
        rect(canvas, (91, 24, 77, 83), ink + (255,))
        rect(canvas, (98, 32, 63, 66), mid + (255,), 3)
        ellipse(canvas, (112, 42, 37, 37), ink + (255,))
        ellipse(canvas, (119, 49, 23, 22), bone + (255,))
        ellipse(canvas, (127, 51, 12, 20), ink + (255,))
        ellipse(canvas, (131, 55, 4, 9), bone + (255,))
        for y in (126, 145, 164, 183):
            line(canvas, [(89, y), (173, y - 7)], bone + (180,), 2)
        # Cabinet drawers become ribs and crooked legs.
        for x in (96, 164):
            line(canvas, [(x, 112), (x - 11, 204), (x - 5, 233)], mid + (255,), 4)
    elif kind == "porter":
        ellipse(canvas, (104, 28, 48, 70), mid + (255,))
        polygon(canvas, [(95, 50), (105, 29), (147, 27), (160, 50), (152, 70), (98, 70)], ink + (255,))
        ellipse(canvas, (114, 47, 22, 30), bone + (255,))
        ellipse(canvas, (121, 51, 9, 18), ink + (255,))
        # Old service keys are threaded through his shoulder and hang at different lengths.
        for i, (x, y) in enumerate(((83, 112), (105, 120), (159, 112), (176, 125))):
            line(canvas, [(x, y), (x + 3, y + 34 + i * 3)], bone + (215,), 2)
            ellipse(canvas, (x - 4, y - 6, 9, 10), bone + (220,), 2)
        line(canvas, [(91, 104), (81, 138), (58, 172), (46, 205)], mid + (255,), 7)
        line(canvas, [(157, 104), (169, 142), (179, 177), (188, 204)], mid + (255,), 7)
        rect(canvas, (106, 126, 42, 28), bone + (220,), 2)
        rect(canvas, (121, 134, 12, 12), ink + (255,))
    elif kind == "laundress":
        polygon(canvas, [(109, 25), (145, 31), (159, 73), (151, 119), (171, 247),
                         (140, 231), (129, 245), (109, 230), (77, 251), (97, 119),
                         (87, 69)], mid + (255,))
        ellipse(canvas, (107, 33, 45, 57), bone + (235,))
        # One sewn eye and one empty stitch line; loose threads trail off the veil.
        ellipse(canvas, (119, 49, 21, 15), ink + (255,))
        ellipse(canvas, (126, 52, 8, 9), bone + (255,))
        line(canvas, [(107, 79), (132, 91), (151, 78)], ink + (255,), 3)
        for i in range(7):
            x = 89 + i * 14
            line(canvas, [(x, 98), (x - 9 + rng.randint(-3, 3), 156),
                          (x + rng.randint(-13, 13), 222 + rng.randint(-12, 8))], bone + (200,), 1)
        for x in (102, 114, 127, 140, 153):
            ellipse(canvas, (x, 82 + (x % 3) * 3, 3, 3), ink + (240,))
    elif kind == "stoker":
        polygon(canvas, [(101, 53), (117, 31), (145, 36), (159, 64), (152, 110),
                         (164, 174), (151, 223), (128, 249), (103, 226), (88, 176), (99, 110)], mid + (255,))
        # Uneven vent-spines make a crown-like furnace silhouette, never a clean halo.
        for i, (x, tip) in enumerate(((102, 9), (113, 23), (126, 0), (139, 18), (153, 6), (165, 34))):
            line(canvas, [(x, 50), (x + rng.randint(-4, 4), tip), (x + 3, 53)], ink + (255,), 5)
            line(canvas, [(x, 45), (x + rng.randint(-3, 3), tip + 8)], bone + (165,), 1)
        ellipse(canvas, (104, 66, 48, 36), ink + (255,))
        ellipse(canvas, (116, 73, 25, 18), bone + (255,))
        ellipse(canvas, (125, 74, 10, 16), ink + (255,))
        # Cracked chest, hot core rendered in ash-white so it reads in monochrome.
        polygon(canvas, [(114, 124), (134, 115), (148, 134), (140, 165), (117, 169), (105, 148)], ink + (255,))
        ellipse(canvas, (117, 128, 28, 29), bone + (240,))
        ellipse(canvas, (125, 132, 13, 20), ink + (255,))
        for path in [[(101, 117), (116, 132), (105, 151), (120, 165)],
                     [(153, 118), (140, 139), (153, 154), (136, 172)]]:
            line(canvas, path, bone + (210,), 2)
    elif kind == "index_boss":
        rect(canvas, (94, 28, 69, 73), mid + (255,))
        rect(canvas, (100, 35, 57, 59), ink + (255,))
        for y in (43, 57, 71, 85):
            rect(canvas, (106, y, 45, 8), mid + (255,), 1)
            ellipse(canvas, (140, y + 1, 5, 5), bone + (255,))
        # File tabs rise like a damaged crown; long arms end in stamp-shaped palms.
        for i, h in enumerate((13, 28, 18, 34, 15)):
            x = 101 + i * 12
            rect(canvas, (x, 28 - h, 7, h + 6), ink + (255,))
            line(canvas, [(x + 2, 25 - h), (x + 4, 24)], bone + (200,), 1)
        for path in [[(98, 103), (75, 133), (68, 173), (52, 198)],
                     [(157, 102), (175, 131), (173, 171), (189, 198)]]:
            line(canvas, path, mid + (255,), 8)
        rect(canvas, (43, 192, 20, 18), bone + (235,))
        rect(canvas, (173, 192, 20, 18), bone + (235,))
    else:  # original
        # Three slightly displaced bodies occupy the same outline, like a bad generation copy.
        for dx, alpha in ((-12, 100), (12, 100)):
            polygon(canvas, [(x + dx, y) for x, y in torso], (mid[0], mid[1], mid[2], alpha), 1)
        polygon(canvas, [(96, 47), (109, 22), (145, 25), (162, 55), (150, 103),
                         (129, 113), (104, 100)], mid + (255,))
        ellipse(canvas, (105, 39, 47, 46), ink + (255,))
        ellipse(canvas, (114, 45, 31, 27), bone + (255,))
        ellipse(canvas, (124, 48, 12, 21), ink + (255,))
        ellipse(canvas, (128, 52, 5, 12), bone + (255,))
        for dx in (-22, -12, 12, 22):
            line(canvas, [(128 + dx, 113), (128 + dx - 8, 177), (128 + dx + 6, 233)],
                 bone + (180,), 2)
    # Silhouette wear: random pits and scratches, constrained to the inked form.
    mask = pygame.mask.from_surface(canvas)
    texture = pygame.Surface(canvas.get_size(), pygame.SRCALPHA, 32)
    for _ in range(15000):
        x, y = rng.randrange(WIDTH * SCALE), rng.randrange(HEIGHT * SCALE)
        if mask.get_at((x, y)):
            if rng.random() < 0.72:
                color = (230, 226, 211, rng.randrange(24, 118))
            else:
                color = (0, 0, 0, rng.randrange(45, 155))
            texture.set_at((x, y), color)
    # Varied hatch clusters and long film scratches create a hand-inked print surface.
    for _ in range(420):
        x = rng.randrange(WIDTH * SCALE)
        y = rng.randrange(HEIGHT * SCALE)
        length = rng.randrange(5, 34) * SCALE
        dy = rng.randrange(-9, 10) * SCALE
        start = (x, y)
        end = (max(0, min(WIDTH * SCALE - 1, x + length)),
               max(0, min(HEIGHT * SCALE - 1, y + dy)))
        if mask.get_at(start):
            pygame.draw.line(texture, (225, 222, 210, rng.randrange(35, 115)), start, end, 1)
    canvas.blit(texture, (0, 0))
    # White etched edge highlights fragment the figure instead of creating a clean outline.
    edge = pygame.mask.from_surface(canvas).outline(1)
    for start in range(0, len(edge) - 5, 7):
        if rng.random() < 0.82:
            pygame.draw.line(canvas, bone + (rng.randrange(85, 205),), edge[start], edge[start + 2], 1)
    return pygame.transform.smoothscale(canvas, (WIDTH, HEIGHT))


def main():
    pygame.init()
    os.makedirs(OUTPUT, exist_ok=True)
    for index, kind in enumerate(PALETTE):
        sprite = build_silhouette(kind, 4731 + index * 97)
        pygame.image.save(sprite, os.path.join(OUTPUT, kind + ".png"))
        print("Created", kind)
    pygame.quit()


if __name__ == "__main__":
    main()
