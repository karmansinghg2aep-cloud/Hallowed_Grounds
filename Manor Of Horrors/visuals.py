"""
HALLOWED GROUNDS - visuals.py
The ART of the game: animated backgrounds, characters and effects.

Character art is authored as antialiased shapes with layered shadows, material highlights,
and motion tied to each entity's state. Cached room textures and soft lights add depth; keep
gameplay collision shapes independent of the decorative silhouettes.

Put this file next to manor.py. What is inside:
    Particles          dust, sparkles, embers, debris
    Background         an animated background for each chapter style
    PlayerSprite        the player: idle breathing, walk cycle, squash and stretch, blinking
    draw_monster        the full mob and boss cast, animated
    draw_platform, draw_door, draw_key, draw_tape, draw_projectile
    menu_background, fade

Try a picture show without the game:   python3 visuals.py
"""
import math
import os
import random
import sys
from functools import lru_cache
import pygame
import pygame.gfxdraw

W, H = 800, 500
BEAM_SAFE_LANE = 128
_ROOM_TEXTURES = {}
BOSS_MODEL_KINDS = frozenset(("doorstalker", "beamer", "summoner", "guardian", "warden",
                              "secret_boss", "guide_boss", "porter", "laundress", "stoker", "index_boss", "original"))


def room_material_texture(material):
    """Load and cache the baked material art, if this build includes it."""
    if material not in _ROOM_TEXTURES:
        resource_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(resource_dir, "assets", "room_textures", material + ".png")
        try:
            texture = pygame.image.load(path)
            texture.set_alpha(144)
            _ROOM_TEXTURES[material] = texture
        except (pygame.error, OSError):
            _ROOM_TEXTURES[material] = None
    return _ROOM_TEXTURES[material]


# ------------------------------------------------------------------
# small helpers
# ------------------------------------------------------------------
def mix(c1, c2, t):
    """Blend two colors. t=0 gives c1, t=1 gives c2."""
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _visual_phase(entity):
    """Give a creature a stable animation offset; never derive gait from its moving x position."""
    phase = getattr(entity, "_visual_phase", None)
    if phase is None:
        kind = str(getattr(entity, "kind", "entity"))
        name_seed = sum((index + 1) * ord(char) for index, char in enumerate(kind))
        x_seed = int(round(float(getattr(entity, "x", 0.0)) * 13))
        y_seed = int(round(float(getattr(entity, "y", 0.0)) * 7))
        phase = ((name_seed + x_seed + y_seed) % 997) / 997.0 * math.tau
        entity._visual_phase = phase
    return phase


@lru_cache(maxsize=48)
def _soft_glow_sprite(radius, color, steps):
    """Cache a high-resolution, translucent radial glow for painterly light falloff."""
    scale = 3
    extent = max(1, int(radius))
    diameter = extent * 2
    large = pygame.Surface((diameter * scale, diameter * scale), pygame.SRCALPHA, 32)
    center = (diameter * scale // 2, diameter * scale // 2)
    bands = max(16, int(steps) * 6)
    for i in range(bands, 0, -1):
        t = i / bands
        alpha = int(2 + (1 - t) ** 1.7 * 52)
        pygame.draw.circle(large, (*color, alpha), center, max(1, int(extent * scale * t)))
    return pygame.transform.smoothscale(large, (diameter, diameter))


def add_glow(surface, x, y, radius, color, steps=5):
    """Draw a cached soft-edged glow instead of hard concentric color bands."""
    x, y, radius = int(x), int(y), int(radius)
    if radius <= 0:
        return
    glow = _soft_glow_sprite(radius, tuple(color[:3]), int(steps))
    surface.blit(glow, (x - radius, y - radius))


def smooth_polygon(surface, color, points, width=0):
    """Draw anti-aliased vector contours while retaining the game's authored shapes."""
    pts = [(int(round(x)), int(round(y))) for x, y in points]
    if len(pts) < 3:
        return
    if width:
        pygame.draw.polygon(surface, color, pts, width)
    else:
        pygame.gfxdraw.filled_polygon(surface, pts, color)
    pygame.gfxdraw.aapolygon(surface, pts, color)


def smooth_ellipse(surface, color, rect, width=0):
    """Draw a softly antialiased ellipse for faces, eyes, lamps, and rounded forms."""
    r = pygame.Rect(rect)
    if r.w <= 0 or r.h <= 0:
        return
    if width:
        pygame.draw.ellipse(surface, color, r, width)
        pygame.gfxdraw.aaellipse(surface, r.centerx, r.centery, r.w // 2, r.h // 2, color)
    else:
        pygame.gfxdraw.filled_ellipse(surface, r.centerx, r.centery,
                                       max(1, r.w // 2), max(1, r.h // 2), color)
        pygame.gfxdraw.aaellipse(surface, r.centerx, r.centery,
                                 max(1, r.w // 2), max(1, r.h // 2), color)


def flame(surface, x, y, frame, seed=0.0, scale=1.0, color=(255, 170, 60)):
    """A flickering flame with a warm glow. (x, y) is the base of the flame."""
    f = math.sin(frame * 0.31 + seed) * 3 + math.sin(frame * 0.17 + seed * 2) * 2
    h = (26 + f) * scale
    w = 15 * scale
    add_glow(surface, x, y - h * 0.5, int(30 * scale + f * 2), (70, 46, 18))
    pygame.draw.ellipse(surface, color, (x - w / 2, y - h, w, h))
    pygame.draw.ellipse(surface, (255, 235, 150), (x - w / 4, y - h * 0.7, w / 2, h * 0.6))


def h_gradient(surface, top, bottom, y0, y1, bands=500):
    """A smooth vertical gradient, without visible horizontal color banding."""
    step = max(1, (y1 - y0) // bands)
    y = y0
    while y < y1:
        t = (y - y0) / max(1, y1 - y0 - 1)
        pygame.draw.rect(surface, mix(top, bottom, t), (0, y, W, step + 1))
        y += step


# ------------------------------------------------------------------
# particles (already direct draws, nothing to change)
# ------------------------------------------------------------------
class Particles:
    """Little bits that fly around and fade: dust, sparkles, embers, debris."""
    MAX = 400

    def __init__(self):
        self.items = []

    def emit(self, x, y, vx=0.0, vy=0.0, life=30, size=2.0, color=(200, 200, 200), gravity=0.0, shrink=True):
        if len(self.items) < self.MAX:
            self.items.append([x, y, vx, vy, life, life, size, color, gravity, shrink])

    def burst(self, x, y, n, color, speed=2.0, life=24, size=3.0, gravity=0.08, up=0.0):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            self.emit(x, y, math.cos(a) * s, math.sin(a) * s - up, life + random.randint(-6, 6), size, color, gravity)

    def update(self):
        for p in self.items:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += p[8]
            p[4] -= 1
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, surface):
        for x, y, vx, vy, life, total, size, color, g, shrink in self.items:
            t = life / total
            s = size * t if shrink else size
            if s < 0.6:
                continue
            pygame.draw.circle(surface, mix((0, 0, 0), color, min(1.0, t * 1.4)), (int(x), int(y)), max(1, int(s)))


# ------------------------------------------------------------------
# backgrounds
# ------------------------------------------------------------------
class Background:
    """
    An animated background. __init__ only picks positions (a list of numbers) for things like
    stars, windows and bricks. draw() is called every frame and paints all of it straight onto
    the room, fresh each time -- nothing is pre-painted onto a separate picture.
    """

    def __init__(self, chapter, chap_no, room_index, room_pos, chapter_len, room=None, world_x=0):
        self.chapter = chapter
        self.chap_no = chap_no
        self.room_index = room_index
        self.room = room or {}
        self.world_x = int(world_x)
        self.style = chapter.get("style", "")
        self.material = self.room.get("material", {
            "moonlit": "wood", "cobweb": "plaster", "torchlit": "wood",
            "roots": "plaster", "tiles": "wood",
        }.get(self.style, "plaster"))
        self.sky = tuple(chapter.get("sky", (20, 20, 30)))
        self.accent = tuple(chapter.get("accent", (120, 120, 120)))
        self.camera_x = 0.0
        self.progress = room_pos / max(1, chapter_len - 1)          # 0 at the start of a tape, 1 at its end
        self.rng = random.Random(room_index * 7919 + 13)
        texture_rng = random.Random(room_index * 104729 + 37)
        # Texture marks are generated once per room, so walls do not shimmer or
        # rearrange themselves while the player moves.
        self.texture_marks = [(texture_rng.randrange(18, W - 18), texture_rng.randrange(78, 448),
                               texture_rng.randrange(2, 9), texture_rng.randrange(1, 4))
                              for _ in range(92)]
        self.surface_scuffs = [(texture_rng.randrange(24, W - 24), texture_rng.randrange(88, 438),
                                texture_rng.randrange(10, 38), texture_rng.randrange(5, 17))
                               for _ in range(7)]
        self.motes = [[self.rng.uniform(0, W), self.rng.uniform(0, 450), self.rng.uniform(0.1, 0.5),
                       self.rng.uniform(0, 6.28), 1] for _ in range(20)]
        self._layout_mansion()

    # ---------- shared ----------
    def _layout_plain(self):
        pass

    def _mote_color(self):
        return mix(self.sky, (255, 255, 255), 0.35)

    # ---------- Tape 1: the west wing (moonlit) ----------
    def _layout_mansion(self):
        rng = self.rng
        self.stars = [(rng.randint(0, W), rng.randint(95, 205), rng.uniform(0, 6.28)) for _ in range(24)]
        self.tall_windows = [base + rng.choice((-18, 0, 16)) for base in (74, 354, 634)]
        self.portraits = [(rng.randint(220, 270), rng.randint(112, 132)),
                          (rng.randint(488, 548), rng.randint(104, 126))]
        self.cameras = [(rng.randint(718, 772), 38)]
        self.wall_stains = [(rng.randint(30, W - 30), rng.randint(88, 300),
                             rng.randint(22, 58), rng.randint(13, 33),
                             rng.uniform(0, math.tau)) for _ in range(11)]
        self.wall_cracks = []
        for _ in range(8):
            x, y = rng.randint(36, W - 36), rng.randint(108, 300)
            pts = [(x, y)]
            for _ in range(rng.randint(3, 6)):
                x += rng.randint(-8, 8)
                y += rng.randint(5, 15)
                pts.append((x, y))
            self.wall_cracks.append(pts)

    def _draw_mansion(self, surface, frame):
        # One mansion across the whole floor; later tapes show the same rooms
        # progressively damaged, watched, and overgrown rather than new biomes.
        decay = self.chap_no / 4
        wall = mix(self.sky, (82, 68, 68), 0.26 - 0.08 * decay)
        surface.fill(wall)
        h_gradient(surface, mix(wall, (0, 0, 0), 0.12), mix(wall, (22, 17, 20), 0.42 + 0.12 * decay), 0, 318)
        self._draw_depth_planes(surface, frame)
        self._draw_material_texture(surface)
        for sx, sy, sw, sh, phase in self.wall_stains:
            stain_points = []
            for step in range(12):
                angle = math.tau * step / 12
                roughness = 0.78 + 0.18 * math.sin(angle * 3 + phase) + 0.08 * math.sin(angle * 5)
                stain_points.append((sx + int(math.cos(angle) * sw * roughness),
                                     sy + int(math.sin(angle) * sh * roughness)))
            stain = mix(wall, (13, 10, 13), 0.07)
            pygame.draw.lines(surface, stain, True, stain_points, 1)
            if sy + sh < 315 and (sx + int(phase * 9)) % 2 == 0:
                for drip in (-8, 0, 9):
                    dx = sx + drip
                    pygame.draw.lines(surface, mix(stain, (5, 4, 6), 0.08), False,
                                      [(dx, sy + sh // 2), (dx + 2, sy + sh + 4),
                                       (dx + 1, min(316, sy + sh + 12))], 1)
        # Faded wallpaper motifs and cracks make the walls feel aged rather
        # than like clean, flat panels. Their contrast remains low behind play.
        motif = mix(wall, (130, 95, 79), 0.12)
        for x in range(27, W, 64):
            for y in (132, 220, 292):
                pygame.draw.line(surface, motif, (x - 6, y), (x, y - 9), 1)
                pygame.draw.line(surface, motif, (x, y - 9), (x + 6, y), 1)
                pygame.draw.line(surface, motif, (x + 6, y), (x, y + 9), 1)
                pygame.draw.line(surface, motif, (x, y + 9), (x - 6, y), 1)
                pygame.draw.circle(surface, mix(motif, wall, 0.28), (x, y), 2, 1)
        crack_col = mix(wall, (10, 8, 10), 0.38)
        for pts in self.wall_cracks:
            if self.chap_no >= 1:
                pygame.draw.lines(surface, crack_col, False, pts, 1)
                if self.chap_no >= 3 and len(pts) > 3:
                    branch = pts[2]
                    pygame.draw.lines(surface, crack_col, False,
                                      [branch, (branch[0] + 5, branch[1] + 8),
                                       (branch[0] + 3, branch[1] + 15)], 1)
        if self.chap_no >= 5:
            # The second floor is inside the same mansion, below its public rooms:
            # service corridors replace the windows and family portraits.
            pygame.draw.rect(surface, (31, 27, 27), (0, 322, W, 138))
            pygame.draw.line(surface, (101, 75, 58), (0, 318), (W, 318), 4)
            for x in range(18, W, 54):
                pygame.draw.line(surface, (43, 35, 34), (x, 338), (x, 458), 2)
            for x in range(35, W, 150):
                pygame.draw.rect(surface, (15, 15, 17), (x, 74, 112, 214), 2)
            if self.style == "service":
                for y in (105, 126, 147):
                    pygame.draw.line(surface, (75, 65, 57), (0, y), (W, y), 6)
                    pygame.draw.line(surface, (126, 101, 73), (0, y - 2), (W, y - 2), 1)
                for x in (165, 500, 710):
                    pygame.draw.circle(surface, (105, 85, 65), (x, 147), 11, 2)
                    pygame.draw.line(surface, (132, 101, 69), (x, 147), (x + 10, 140), 2)
            elif self.style == "laundry":
                for x in range(70, W, 230):
                    pygame.draw.line(surface, (91, 72, 62), (x, 83), (x + 120, 83), 2)
                    for dx in (18, 60, 102):
                        sheet = [(x + dx - 18, 86), (x + dx + 18, 86),
                                 (x + dx + 15, 260), (x + dx - 12, 251)]
                        pygame.draw.polygon(surface, (67, 59, 58), sheet)
                        pygame.draw.line(surface, (118, 99, 89), sheet[0], sheet[3], 1)
            elif self.style == "boiler":
                for x in (118, 286, 514, 686):
                    pygame.draw.rect(surface, (44, 39, 35), (x, 115, 58, 170), border_radius=16)
                    pygame.draw.rect(surface, (126, 87, 56), (x, 115, 58, 170), 2, border_radius=16)
                    pygame.draw.circle(surface, (140, 83, 48), (x + 29, 156), 12, 2)
                    pygame.draw.line(surface, (153, 104, 64), (x + 29, 156), (x + 35, 149), 2)
                pygame.draw.line(surface, (111, 72, 49), (0, 296), (W, 296), 8)
            elif self.style == "records":
                for x in range(54, W, 164):
                    pygame.draw.rect(surface, (34, 35, 37), (x, 105, 88, 190))
                    pygame.draw.rect(surface, (111, 91, 68), (x, 105, 88, 190), 2)
                    for y in range(124, 280, 25):
                        pygame.draw.line(surface, (97, 85, 69), (x + 8, y), (x + 80, y), 1)
                        pygame.draw.rect(surface, (124, 102, 76), (x + 35, y + 6, 18, 3))
            else:
                for x in range(45, W, 110):
                    pygame.draw.line(surface, (98, 67, 58), (x, 90), (x + 18, 309), 2)
                    pygame.draw.line(surface, (98, 67, 58), (x + 18, 309), (x + 2, 318), 2)
            for x in (190, 610):
                pygame.draw.rect(surface, (18, 17, 17), (x - 15, 48, 30, 12))
                pygame.draw.rect(surface, (152, 120, 79), (x - 11, 59, 22, 2))
            return
        if self.chap_no >= 4:
            # A torn patch exposes the old lath beneath the family's wallpaper.
            patch = [(500, 270), (511, 251), (532, 257), (547, 246),
                     (564, 271), (552, 289), (559, 308), (526, 314),
                     (509, 301), (494, 292)]
            exposed = mix(wall, (16, 12, 12), 0.44)
            pygame.draw.polygon(surface, exposed, patch)
            pygame.draw.lines(surface, mix(wall, (119, 77, 54), 0.24), True, patch, 2)
            for y in (269, 278, 287, 296, 305):
                pygame.draw.line(surface, mix(exposed, (118, 77, 54), 0.24),
                                 (505, y), (551, y - 5), 1)
        pygame.draw.rect(surface, (34, 28, 30), (0, 322, W, 138))
        pygame.draw.line(surface, (102, 76, 65), (0, 318), (W, 318), 4)
        pygame.draw.line(surface, (18, 16, 20), (0, 329), (W, 329), 2)
        for x in range(18, W, 54):
            pygame.draw.line(surface, (48, 37, 38), (x, 338), (x, 458), 2)
            pygame.draw.line(surface, (25, 22, 25), (x + 4, 338), (x + 4, 458), 1)
        for i, wx in enumerate(self.tall_windows):
            outer = pygame.Rect(wx, 86, 88, 190)
            inner = pygame.Rect(wx + 8, 100, 72, 160)
            pygame.draw.rect(surface, (10, 16, 25), inner)
            for yy in range(inner.y, inner.bottom, 12):
                t = (yy - inner.y) / inner.h
                pygame.draw.rect(surface, mix((13, 22, 37), (22, 31, 39), t),
                                 (inner.x, yy, inner.w, min(12, inner.bottom - yy)))
            # Forest silhouettes sit behind the glass and drift at a slower rate
            # than the room, creating depth while the window frame stays fixed.
            old_clip = surface.get_clip()
            surface.set_clip(old_clip.clip(inner))
            drift = int(self.camera_x * 0.10) % 34
            for layer, spacing in ((0, 19), (1, 14)):
                for tree_x in range(inner.x - 35 - drift + layer * 7,
                                    inner.right + 35, spacing):
                    seed_x = tree_x + drift
                    height = 45 + ((seed_x * 7 + i * 13 + layer * 17) % 53)
                    base_y = inner.bottom - 4
                    tree_col = (17, 25, 35) if layer == 0 else (10, 17, 26)
                    half_width = 8 if layer == 0 else 11
                    pygame.draw.polygon(surface, tree_col,
                                        [(tree_x - half_width, base_y),
                                         (tree_x, base_y - height),
                                         (tree_x + half_width, base_y)])
                    if layer == 1:
                        trunk_col = mix(tree_col, (41, 48, 54), 0.24)
                        pygame.draw.line(surface, trunk_col, (tree_x, base_y - height + 12),
                                         (tree_x, base_y), 1)
            # The low, distant tree line makes the grounds feel enclosed.
            pygame.draw.polygon(surface, (8, 14, 21),
                                [(inner.x, inner.bottom - 10), (inner.x + 18, inner.bottom - 29),
                                 (inner.x + 34, inner.bottom - 13), (inner.x + 53, inner.bottom - 35),
                                 (inner.right, inner.bottom - 8), (inner.right, inner.bottom),
                                 (inner.x, inner.bottom)])
            surface.set_clip(old_clip)
            # Rain is visible only against the dark glass.
            for drop in range(9):
                rx = inner.x + 4 + ((drop * 19 + frame * (1 + drop % 2)) % (inner.w - 8))
                ry = inner.y + ((drop * 31 + frame * (2 + drop % 3)) % (inner.h - 12))
                pygame.draw.line(surface, (49, 65, 78), (rx, ry), (rx - 1, ry + 6), 1)
            if self.chap_no >= 2 and i == 1:
                # One window has been boarded from inside; the house remains
                # recognizable even as the recordings get less reliable.
                board = mix(wall, (91, 57, 43), 0.34)
                for offset in (-24, 0, 25):
                    pygame.draw.line(surface, board, (inner.x + 5, inner.y + 72 + offset),
                                     (inner.right - 5, inner.y + 43 + offset), 5)
                    pygame.draw.line(surface, mix(board, (0, 0, 0), 0.38),
                                     (inner.x + 5, inner.y + 74 + offset),
                                     (inner.right - 5, inner.y + 45 + offset), 1)
            if self.chap_no >= 3 and i == 2:
                # Roots breach the window frame rather than replacing the room.
                root_col = mix(wall, (93, 65, 48), 0.38)
                for root_offset in (-16, 12):
                    root_x = inner.x + 3 + root_offset
                    pygame.draw.lines(surface, root_col, False,
                                      [(root_x, inner.y + 18), (root_x + 7, inner.y + 55),
                                       (root_x - 2, inner.y + 92), (root_x + 10, inner.bottom - 5)], 2)
            if i == 2:
                mx, my = inner.right - 18, inner.y + 31
                pygame.draw.circle(surface, (139, 145, 151), (mx, my), 12)
                pygame.draw.circle(surface, (19, 28, 39), (mx + 7, my - 5), 11)
            for x, y, ph in self.stars:
                if inner.x + 2 < x < inner.right - 2 and inner.y + 2 < y < inner.y + 55:
                    c = 116 + int(48 * math.sin(frame * 0.035 + ph))
                    surface.fill((c, c, c), (x, y, 1, 1))
            # Heavy old-house drapes soften the windows. Later sections have
            # split hems and exposed lining, but the mansion silhouette stays.
            cloth = (37, 20, 25) if self.chap_no < 3 else (30, 19, 22)
            lining = mix(cloth, (116, 76, 61), 0.18)
            for side in (-1, 1):
                if side < 0:
                    curtain = [(inner.x + 1, inner.y), (inner.x + 19, inner.y + 2),
                               (inner.x + 15, inner.y + 70), (inner.x + 21, inner.bottom - 5),
                               (inner.x + 1, inner.bottom)]
                    folds = (inner.x + 6, inner.x + 13, inner.x + 17)
                else:
                    curtain = [(inner.right - 19, inner.y + 2), (inner.right - 1, inner.y),
                               (inner.right - 1, inner.bottom), (inner.right - 20, inner.bottom - 5),
                               (inner.right - 15, inner.y + 70)]
                    folds = (inner.right - 6, inner.right - 13, inner.right - 17)
                if self.chap_no >= 3:
                    curtain.insert(-1, (curtain[-2][0] + side * 5, inner.bottom - 12))
                pygame.draw.polygon(surface, cloth, curtain)
                pygame.draw.lines(surface, lining, False, curtain, 1)
                for fold_x in folds:
                    pygame.draw.line(surface, mix(cloth, (7, 7, 9), 0.18),
                                     (fold_x, inner.y + 8),
                                     (fold_x + side, inner.bottom - 10), 1)
            arch = [(outer.x, outer.y + 24), (outer.x + 12, outer.y + 6),
                    (outer.centerx, outer.y - 5), (outer.right - 12, outer.y + 6),
                    (outer.right, outer.y + 24), (outer.right, outer.bottom), (outer.x, outer.bottom)]
            pygame.draw.polygon(surface, (48, 34, 31), arch, 7)
            pygame.draw.line(surface, (25, 22, 24), (outer.centerx, outer.y + 8), (outer.centerx, outer.bottom), 3)
            pygame.draw.line(surface, (25, 22, 24), (inner.x, inner.y + 78), (inner.right, inner.y + 78), 3)
            pygame.draw.line(surface, (105, 77, 61), (outer.x - 5, outer.bottom), (outer.right + 5, outer.bottom), 5)
        # Small sconces cast local warmth rather than broad grey cones.
        for i, lx in enumerate((213, 565)):
            ly = 221
            flicker = (frame // 6 + i * 9) % 53 not in (0, 1, 2, 3)
            if flicker:
                add_glow(surface, lx, ly, 16, (48, 31, 18), steps=3)
            pygame.draw.rect(surface, (34, 29, 30), (lx - 10, ly - 14, 20, 31), border_radius=3)
            pygame.draw.rect(surface, (91, 65, 48), (lx - 7, ly - 11, 14, 23), 1, border_radius=2)
            pygame.draw.line(surface, (112, 83, 59), (lx, ly + 12), (lx, ly + 20), 2)
            if flicker:
                pygame.draw.ellipse(surface, (152, 114, 70), (lx - 3, ly - 8, 6, 11))
            else:
                pygame.draw.ellipse(surface, (43, 36, 33), (lx - 3, ly - 8, 6, 11))
        for portrait_index, (fx, fy) in enumerate(self.portraits):
            if self.chap_no >= 4 and portrait_index == 1:
                continue
            frame_rect = pygame.Rect(fx, fy, 42, 64)
            pygame.draw.rect(surface, (34, 25, 25), frame_rect.inflate(6, 6))
            pygame.draw.rect(surface, (112, 80, 58), frame_rect, 3)
            pygame.draw.rect(surface, (27, 24, 28), frame_rect.inflate(-8, -8))
            pygame.draw.ellipse(surface, (19, 18, 22), (fx + 13, fy + 11, 16, 22))
            pygame.draw.polygon(surface, (19, 18, 22), [(fx + 9, fy + 57), (fx + 12, fy + 36), (fx + 30, fy + 36), (fx + 35, fy + 57)])
            if (frame // 130 + fx) % 9 == 0:
                pygame.draw.line(surface, (111, 49, 44), (fx + 17, fy + 21), (fx + 24, fy + 21), 1)
            pygame.draw.line(surface, (75, 63, 58), (fx + 4, fy + 9), (fx + 10, fy + 4), 1)
        if self.chap_no >= 4:
            # The last tape is still in the same hall. A television has been
            # fitted over a family portrait and left tuned to the house feed.
            tv_x, tv_y = 493, 111
            pygame.draw.rect(surface, (16, 14, 16), (tv_x - 5, tv_y - 4, 59, 47), border_radius=5)
            pygame.draw.rect(surface, (86, 65, 51), (tv_x - 2, tv_y - 1, 53, 40), 2, border_radius=4)
            pygame.draw.rect(surface, (4, 9, 12), (tv_x + 3, tv_y + 3, 40, 30), border_radius=7)
            signal = (46, 68, 73) if frame % 90 < 75 else (92, 41, 39)
            pygame.draw.lines(surface, signal, False,
                              [(tv_x + 5, tv_y + 25), (tv_x + 13, tv_y + 18),
                               (tv_x + 20, tv_y + 26), (tv_x + 29, tv_y + 12),
                               (tv_x + 39, tv_y + 20)], 1)
            pygame.draw.circle(surface, (150, 38, 37) if frame % 40 < 22 else (45, 26, 25),
                               (tv_x + 47, tv_y + 31), 2)
            pygame.draw.line(surface, (65, 50, 43), (tv_x + 12, tv_y + 43),
                             (tv_x + 8, tv_y + 48), 2)
            pygame.draw.line(surface, (65, 50, 43), (tv_x + 39, tv_y + 43),
                             (tv_x + 43, tv_y + 48), 2)
        # One small security camera is tucked into the ceiling trim.
        for i, (cx, cy) in enumerate(self.cameras):
            pygame.draw.rect(surface, (39, 35, 37), (cx - 10, cy - 3, 20, 9), border_radius=3)
            pygame.draw.polygon(surface, (22, 20, 23), [(cx - 4, cy + 4), (cx + 8, cy + 4), (cx + 11, cy + 12)])
            blink = (frame // 24 + i) % 4 == 0
            pygame.draw.circle(surface, (173, 37, 38) if blink else (49, 25, 27), (cx + 7, cy + 2), 2)

    def _draw_material_texture(self, surface):
        """Lay baked, tiled surface art beneath the room's architectural details."""
        texture = room_material_texture(self.material)
        if texture is not None:
            old_clip = surface.get_clip()
            surface.set_clip(old_clip.clip(pygame.Rect(0, 62, W, H - 62)))
            for y in range(62, H, texture.get_height()):
                for x in range(0, W, texture.get_width()):
                    surface.blit(texture, (x, y))
            surface.set_clip(old_clip)
            return

        # If a texture file is missing, retain the lighter vector wear as a fallback.
        if self.material == "wood":
            seam = mix(self.sky, (96, 65, 45), 0.38)
            highlight = mix(self.sky, (151, 111, 76), 0.20)
            offset = (self.room_index * 29) % 38
            for x in range(offset, W, 92):
                pygame.draw.line(surface, seam, (x, 66), (x, 316), 2)
                pygame.draw.line(surface, highlight, (x + 3, 68), (x + 3, 314), 1)
            for x, y, length, _ in self.texture_marks:
                if y < 316 and (x + self.room_index) % 3:
                    pygame.draw.line(surface, seam, (x, y), (min(W - 2, x + length * 2), y + 1), 1)
        elif self.material == "stone":
            mortar = mix(self.sky, (138, 122, 108), 0.18)
            for row, y in enumerate(range(94, 320, 38)):
                shift = 28 if row % 2 else 0
                pygame.draw.line(surface, mortar, (0, y), (W, y), 1)
                for x in range(-shift, W, 76):
                    pygame.draw.line(surface, mortar, (x, y - 38), (x, y), 1)
            for x, y, width, height in self.surface_scuffs:
                if y < 315:
                    pygame.draw.line(surface, mix(self.sky, (0, 0, 0), 0.16),
                                     (x, y), (x + width, y + height), 1)
        elif self.material == "tile":
            worn = mix(self.sky, (163, 168, 174), 0.20)
            for x, y, width, height in self.surface_scuffs:
                pygame.draw.line(surface, worn, (x, y), (x + width, y + height), 1)
                pygame.draw.line(surface, mix(self.sky, (0, 0, 0), 0.18),
                                 (x + 3, y + height), (x + width - 2, y + 2), 1)
        elif self.material == "earth":
            root_col = mix(self.sky, self.accent, 0.28)
            for x, y, length, _ in self.texture_marks[::4]:
                if y < 330:
                    bend = (x + self.room_index * 7) % 13 - 6
                    pygame.draw.lines(surface, root_col, False,
                                      [(x, y), (x + bend, y + 8), (x + bend - 3, y + length)], 1)
        else:  # painted plaster: water stains, hairline cracks, and flaked paint
            stain = mix(self.sky, (103, 88, 78), 0.18)
            flake = mix(self.sky, (170, 160, 145), 0.12)
            for x, y, width, height in self.surface_scuffs:
                if y < 315:
                    pygame.draw.ellipse(surface, stain, (x, y, max(5, width // 2), height), 1)
                    pygame.draw.line(surface, stain, (x + width // 4, y + height),
                                     (x + width // 4 + 1, min(318, y + height + 12)), 1)
            for x, y, length, _ in self.texture_marks:
                if y < 315 and (x + y + self.room_index) % 4 == 0:
                    pygame.draw.line(surface, flake, (x, y), (x + length, y + length // 2), 1)

    def _draw_depth_planes(self, surface, frame):
        """Paint distant and mid-depth mansion forms with independent camera drift."""
        wall = mix(self.sky, (82, 68, 68), 0.26 - 0.08 * (self.chap_no / 4))
        far_edge = mix(wall, (8, 9, 15), 0.34)
        far_inset = mix(wall, (24, 25, 33), 0.24)
        mid_edge = mix(wall, (7, 7, 10), 0.50)
        mid_inset = mix(wall, (27, 22, 25), 0.32)
        room_seed = self.room_index % 100
        for layer, spacing, factor, width, height, top, edge, inset in (
                (0, 254, 0.22, 72, 170, 126, far_edge, far_inset),
                (1, 332, 0.58, 116, 224, 86, mid_edge, mid_inset)):
            phase = (room_seed * (37 + layer * 19)) % spacing
            shift = self.camera_x * (1.0 - factor)
            x0 = ((phase - self.world_x + shift) % spacing) - spacing
            for left in range(int(x0), W + spacing, spacing):
                pattern_index = round((left + self.world_x - shift - phase) / spacing)
                width_jitter = ((room_seed + pattern_index * 7 + layer * 11) % 17) - 8
                w = width + width_jitter
                arch = pygame.Rect(left, top, w, height)
                # A recessed opening, a curved crown, then a narrow reflected inner edge.
                pygame.draw.rect(surface, edge, (arch.x, arch.y + 30, arch.w, arch.h - 30))
                smooth_ellipse(surface, edge, (arch.x, arch.y, arch.w, 74))
                inner = arch.inflate(-12, -12)
                pygame.draw.rect(surface, inset, (inner.x, inner.y + 30, inner.w, inner.h - 30))
                smooth_ellipse(surface, inset, (inner.x, inner.y, inner.w, 66))
                highlight = mix(inset, self.accent, 0.10 if layer == 0 else 0.16)
                pygame.draw.line(surface, highlight, (arch.x + 5, arch.y + 42),
                                 (arch.x + 5, arch.bottom - 8), 1)
                if layer == 1:
                    # Subtle ribs and a broken transom add scale without cluttering play space.
                    rib_x = arch.centerx + int(math.sin(frame * 0.012 + left) * 2)
                    pygame.draw.line(surface, edge, (rib_x, arch.y + 44),
                                     (rib_x, arch.bottom - 8), 2)
                    pygame.draw.line(surface, edge, (arch.x + 10, arch.y + 76),
                                     (arch.right - 10, arch.y + 73), 1)

    # ---------- drawing ----------
    def draw(self, surface, frame, player_x=400, flicker_timer=0, camera_x=0):
        self.camera_x = camera_x
        self._draw_mansion(surface, frame)
        self._draw_chandelier(surface, frame, flicker_timer)
        self._draw_recurring_portrait(surface, frame)
        self._draw_tape_wear(surface, frame)
        for m in self.motes:
            if m[4] == 9:
                m[1] += m[2] * (-1.2 if self.style == "torchlit" else 1.5)
            else:
                m[1] += math.sin(frame * 0.01 + m[3]) * 0.15 + 0.05
            m[0] += math.sin(frame * 0.02 + m[3]) * 0.3
        self.motes = [m for m in self.motes if -20 < m[1] < H + 20 and -20 < m[0] < W + 20]
        while sum(1 for m in self.motes if m[4] != 9) < 20:
            self.motes.append([random.uniform(0, W), random.uniform(0, 450), random.uniform(0.1, 0.5), random.uniform(0, 6.28), 1])
        dust = self._mote_color()
        for x, y, sp, ph, kind in self.motes:
            if kind == 9:
                pygame.draw.circle(surface, (255, 150, 60) if self.style == "torchlit" else mix(self.sky, self.accent, 0.5), (int(x), int(y)), 1)
            else:
                surface.fill(dust, (int(x), int(y), 1, 1))

    def _draw_chandelier(self, surface, frame, flicker_timer):
        """The same old iron chandelier recurs in every room, though its bulbs do not behave."""
        cx = 200 if self.room_index % 2 == 0 else 480
        cy = 54
        pygame.draw.line(surface, (44, 39, 39), (cx, 0), (cx, cy - 8), 3)
        pygame.draw.circle(surface, (91, 73, 59), (cx, cy - 7), 5, 2)
        pygame.draw.circle(surface, (35, 31, 34), (cx, cy), 7)
        pygame.draw.circle(surface, (103, 82, 62), (cx, cy), 7, 1)
        for side in (-1, 1):
            pts = [(cx, cy), (cx + side * 13, cy - 5), (cx + side * 27, cy - 2),
                   (cx + side * 34, cy + 6), (cx + side * 34, cy + 13)]
            pygame.draw.lines(surface, (88, 72, 57), False, pts, 2)
            pygame.draw.circle(surface, (94, 76, 60), (cx + side * 34, cy + 12), 4, 1)
        pygame.draw.line(surface, (87, 70, 57), (cx, cy + 3), (cx, cy + 17), 2)
        bulbs = [(cx - 34, cy + 19), (cx - 17, cy + 11), (cx, cy + 20),
                 (cx + 17, cy + 11), (cx + 34, cy + 19)]
        for i, (bx, by) in enumerate(bulbs):
            # Normally they glow unevenly. A threat makes them snap and flutter together.
            if flicker_timer:
                lit = (flicker_timer + i * 3) % 11 not in (0, 1, 4, 5, 8)
            else:
                lit = (frame + i * 17 + self.room_index * 5) % 173 > 5
            pygame.draw.line(surface, (96, 76, 59), (bx, by - 4), (bx, by + 1), 2)
            if lit:
                add_glow(surface, bx, by + 3, 10, (36, 25, 15), steps=2)
            pygame.draw.ellipse(surface, (168, 137, 91) if lit else (41, 37, 36),
                                (bx - 3, by, 6, 9))

    def _draw_recurring_portrait(self, surface, frame):
        """A family portrait follows the recordings and becomes less trustworthy each tape."""
        x, y = 19, 177
        pygame.draw.rect(surface, (22, 18, 20), (x - 4, y - 4, 35, 49))
        pygame.draw.rect(surface, (102, 72, 54), (x, y, 27, 41), 2)
        pygame.draw.rect(surface, (17, 19, 23), (x + 4, y + 4, 19, 33))
        shift = 1 if self.chap_no >= 2 else 0
        pygame.draw.ellipse(surface, (45, 44, 49), (x + 8 + shift, y + 9, 8, 10))
        pygame.draw.polygon(surface, (39, 39, 44), [(x + 5 + shift, y + 34), (x + 7 + shift, y + 20),
                                                     (x + 17 + shift, y + 20), (x + 20 + shift, y + 34)])
        if self.chap_no >= 1:
            pygame.draw.line(surface, (112, 35, 39), (x + 11 + shift, y + 15), (x + 14 + shift, y + 15), 1)
        if self.chap_no >= 2:
            pygame.draw.line(surface, (74, 111, 61), (x + 3, y + 25), (x + 9, y + 21), 2)
            pygame.draw.line(surface, (74, 111, 61), (x + 3, y + 25), (x + 7, y + 31), 1)
        if self.chap_no >= 3:
            pygame.draw.rect(surface, (17, 19, 23), (x + 4, y + 4, 19, 33))
        misplaced = self.chap_no >= 4 and frame % 210 < 38
        dot = (x + 13, y + 14) if misplaced else (x + 23, y + 2)
        lit = (frame // 18) % 2 == 0
        pygame.draw.circle(surface, (196, 30, 34) if lit else (53, 25, 28), dot, 2)
        if misplaced and lit:
            pygame.draw.circle(surface, (76, 8, 12), dot, 5, 1)

    def _draw_tape_wear(self, surface, frame):
        """Add mild image dropouts without obscuring platforms or enemies."""
        if frame % 173 in (0, 1):
            y = 125 + (frame * 7) % 270
            pygame.draw.line(surface, mix(self.sky, (200, 205, 210), 0.45), (0, y), (W, y - 1), 1)
            pygame.draw.line(surface, mix(self.sky, (120, 42, 48), 0.30), (0, y + 2), (W, y + 1), 1)
        for i in range(5):
            x = (i * 173 + frame * (i + 1)) % W
            y = (i * 89 + frame * 2) % 440
            surface.fill(mix(self.sky, (205, 205, 198), 0.44), (x, y, 1, 1))


def monitor_line(surface, frame, sky, strength):
    """A hospital-monitor line. The blip crosses the wall every time the steady beep sounds (every 300 frames)."""
    t = (frame - 150) % 300
    bx = t * 6
    pts = []
    for x in range(0, W, 4):
        d = x - bx
        y = 66
        if -30 < d < -20:
            y -= 4
        elif -20 <= d < -14:
            y -= 26
        elif -14 <= d < -8:
            y += 12
        elif -8 <= d < -2:
            y -= 4
        pts.append((x, y))
    col = mix(sky, (90, 200, 130), strength)
    pygame.draw.lines(surface, col, False, pts, 2)
    if 0 < bx < W:
        add_glow(surface, bx, 66, 12, (int(50 * strength), int(120 * strength), int(80 * strength)))


_fog_bits = [(random.uniform(0, W * 2), random.uniform(20, 130), random.uniform(30, 60), random.uniform(20, 45)) for _ in range(18)]


def menu_background(surface, frame):
    """The slow, foggy backdrop behind the menus."""
    h_gradient(surface, (10, 7, 14), (34, 22, 40), 0, H)
    add_glow(surface, 560, 120, 140, (34, 30, 24))
    pygame.draw.circle(surface, (150, 146, 120), (560, 120), 30)
    pygame.draw.circle(surface, (20, 14, 26), (572, 112), 27)
    off = int(frame * 0.4) % (W * 2)
    for fx, fy, fw, fh in _fog_bits:
        x = (fx - off) % (W * 2) - W
        if -260 < x < W + 60:
            pygame.draw.ellipse(surface, (44, 38, 46), (x, fy + 300, fw, fh))
    for i in range(30):
        x = (i * 97 + frame * (0.2 + (i % 5) * 0.05)) % W
        y = (i * 53 + math.sin(frame * 0.01 + i) * 20) % 460
        surface.fill((90, 82, 96), (int(x), int(y), 1, 1))


def fade(surface, alpha):
    """Cover the picture toward black as alpha rises from 0 (nothing) to 255 (fully black).
    Drawn as plain stripes (no separate picture, no alpha blending) so it works everywhere."""
    a = clamp(alpha, 0, 255)
    if a <= 4:
        return
    if a >= 250:
        pygame.draw.rect(surface, (0, 0, 0), (0, 0, W, H))
        return
    step = max(1, int(6 - a / 50))
    for y in range(0, H, step):
        pygame.draw.rect(surface, (0, 0, 0), (0, y, W, max(1, step - 1)))


# ------------------------------------------------------------------
# platforms, doors, keys, tapes  (already direct draws; unchanged)
# ------------------------------------------------------------------
def draw_platform(surface, rect, chapter, frame=0):
    # Every floor-one platform belongs to the same house: dark, aged timber
    # over plaster/stone. Chapter accents stay subtle so the route never
    # changes into a different biome.
    accent = tuple(chapter.get("accent", (120, 120, 120)))
    base = mix((58, 43, 38), accent, 0.12)
    big = rect.height >= 30
    pygame.draw.rect(surface, base, rect)
    dark = mix(base, (8, 7, 10), 0.58)
    # Boards and fine grain read as old mansion flooring at every chapter.
    step = 40 if big else 24
    for x in range(rect.x + step, rect.right - 4, step):
        pygame.draw.line(surface, dark, (x, rect.y + 3), (x, rect.bottom - 3), 1)
    if big:
        for y in range(rect.y + 13, rect.bottom - 5, 19):
            pygame.draw.line(surface, mix(base, (15, 12, 12), 0.45),
                             (rect.x + 3, y), (rect.right - 4, y), 1)
    pygame.draw.line(surface, mix(base, (190, 164, 130), 0.28),
                     rect.topleft, rect.topright, 2)
    pygame.draw.rect(surface, dark, rect, 1)
    if rect.width > 75 and rect.height > 12:
        # Small iron nail heads sell the aged interior construction without
        # adding bright decorative clutter to the playable route.
        for x in (rect.x + 7, rect.right - 8):
            pygame.draw.circle(surface, (91, 77, 69), (x, rect.y + 5), 1)


def draw_door(surface, rect, unlocked, frame, open_t=0.0):
    """open_t goes from 0 to 1 while the door swings open."""
    pygame.draw.rect(surface, (50, 32, 24), rect.inflate(8, 8))
    if unlocked:
        pulse = 0.5 + 0.5 * math.sin(frame * 0.08)
        add_glow(surface, rect.centerx, rect.centery, 55, (int(20 + 16 * pulse), int(44 + 24 * pulse), int(22 + 8 * pulse)))
    if open_t > 0:
        pygame.draw.rect(surface, (230, 240, 210), rect)
        add_glow(surface, rect.centerx, rect.centery, int(60 + 50 * open_t), (95, 100, 78))
    leaf_w = max(4, int(rect.w * (1 - 0.85 * open_t)))
    leaf = pygame.Rect(rect.x, rect.y, leaf_w, rect.h)
    pygame.draw.rect(surface, (95, 60, 38), leaf)
    if leaf_w > 20:
        pygame.draw.rect(surface, (60, 38, 26), leaf.inflate(-16, -16), 2)
        pygame.draw.circle(surface, (210, 180, 90), (leaf.right - 10, leaf.centery), 3)
    light = (70, 220, 90) if unlocked else (200, 40, 40)
    pygame.draw.circle(surface, light, (rect.centerx, rect.top - 10), 4)
    add_glow(surface, rect.centerx, rect.top - 10, 12, tuple(int(c * 0.35) for c in light))


def draw_key(surface, rect, frame):
    bob = int(math.sin(frame * 0.1) * 3)
    cx, cy = rect.centerx, rect.centery + bob
    add_glow(surface, cx, cy, 22, (55, 46, 12))
    gold = (240, 205, 75)
    pygame.draw.circle(surface, gold, (cx - 7, cy), 6, 3)
    pygame.draw.line(surface, gold, (cx - 1, cy), (cx + 11, cy), 3)
    pygame.draw.line(surface, gold, (cx + 8, cy), (cx + 8, cy + 6), 3)
    pygame.draw.line(surface, gold, (cx + 11, cy), (cx + 11, cy + 4), 3)
    a = frame * 0.06
    for k in range(2):
        sx, sy = cx + math.cos(a + k * math.pi) * 17, cy + math.sin(a + k * math.pi) * 10
        pygame.draw.line(surface, (255, 245, 190), (sx - 2, sy), (sx + 2, sy), 1)
        pygame.draw.line(surface, (255, 245, 190), (sx, sy - 2), (sx, sy + 2), 1)


def draw_tape(surface, rect, frame):
    """A little cassette. It pulses red so you notice it, and its reels turn."""
    pulse = 0.5 + 0.5 * math.sin(frame * 0.08)
    add_glow(surface, rect.centerx, rect.centery, 22, (int(45 * pulse), 5, 6))
    pygame.draw.rect(surface, (35, 35, 40), rect, border_radius=2)
    pygame.draw.rect(surface, mix((60, 60, 60), (200, 60, 60), pulse), rect.inflate(8, 8), 2, border_radius=3)
    pygame.draw.rect(surface, (200, 200, 205), (rect.x + 3, rect.y + 3, rect.w - 6, 6))
    for cx in (rect.x + 8, rect.right - 8):
        cy = rect.y + 14
        pygame.draw.circle(surface, (230, 230, 230), (cx, cy), 3)
        a = frame * 0.2
        pygame.draw.line(surface, (40, 40, 44), (cx, cy), (cx + math.cos(a) * 3, cy + math.sin(a) * 3), 1)


def draw_projectile(surface, pr, frame):
    cx, cy = int(pr["x"]) + pr["size"] // 2, int(pr["y"]) + pr["size"] // 2
    if pr.get("paper"):
        velocity = math.hypot(pr["vx"], pr.get("vy", 0.0)) or 1.0
        ux, uy = pr["vx"] / velocity, pr.get("vy", 0.0) / velocity
        px, py = -uy, ux
        tip = (int(cx + ux * 9), int(cy + uy * 9))
        tail = (int(cx - ux * 7), int(cy - uy * 7))
        points = [tip, (int(cx + px * 4), int(cy + py * 4)), tail,
                  (int(cx - px * 4), int(cy - py * 4))]
        add_glow(surface, cx, cy, 15, (88, 54, 34))
        pygame.draw.polygon(surface, (206, 187, 146), points)
        pygame.draw.lines(surface, (72, 49, 39), True, points, 1)
        pygame.draw.line(surface, (112, 48, 43), (cx - int(ux * 4), cy - int(uy * 4)),
                         (cx + int(ux * 4), cy + int(uy * 4)), 1)
        return
    if pr.get("wave"):
        direction = 1 if pr["vx"] > 0 else -1
        wave = pygame.Rect(int(pr["x"]), int(pr["y"] + 9), pr["size"], pr["size"] - 9)
        add_glow(surface, cx, wave.centery, 27, (101, 50, 28))
        points = [(wave.left, wave.bottom), (wave.left + 6, wave.top + 5),
                  (wave.left + 13, wave.centery), (wave.left + 21, wave.top),
                  (wave.right, wave.bottom)]
        pygame.draw.polygon(surface, (93, 70, 53), points)
        pygame.draw.lines(surface, (224, 170, 103), False, points[1:-1], 3)
        for trail in range(3):
            tx = cx - direction * (11 + trail * 7)
            pygame.draw.line(surface, (112, 74, 52), (tx, wave.top + 8 + trail * 2),
                             (tx - direction * 7, wave.bottom - 2), 2)
        return
    velocity = math.hypot(pr["vx"], pr.get("vy", 0.0)) or 1.0
    trail_x, trail_y = -pr["vx"] / velocity, -pr.get("vy", 0.0) / velocity
    for k in range(1, 5):
        tail = (int(cx + trail_x * k * 5), int(cy + trail_y * k * 5))
        pygame.draw.line(surface, mix((0, 0, 0), (70, 140, 80), 1 - k * 0.2),
                         (cx, cy), tail, max(1, pr["size"] // 2 - k))
    add_glow(surface, cx, cy, 16, (25, 75, 34))
    pulse = 1 if frame % 8 < 4 else 0
    pygame.draw.circle(surface, (70, 120, 70), (cx, cy), pr["size"] // 2 + 3)
    pygame.draw.circle(surface, (180, 250, 180) if pulse else (130, 205, 155), (cx, cy), pr["size"] // 2)


# ------------------------------------------------------------------
# the player -- drawn straight onto the room, no separate picture
# ------------------------------------------------------------------
class PlayerSprite:
    """The Recorder: a compact, hooded archivist with a grounded, readable motion cycle."""

    def __init__(self):
        self.squash = 0.0
        self.walk = 0.0
        self.prev_ground = False
        self.prev_vy = 0.0
        self.moving = False
        self.in_air = False
        self.stretch = 0.0
        self.hurt = 0
        self.prev_invincible = 0
        self.running = False
        self.lean = 0.0

    def update(self, rect, vel_y, on_ground, move, facing, invincible, frame, particles, running=False):
        feet_x, feet_y = rect.centerx, rect.bottom
        if on_ground and not self.prev_ground and self.prev_vy > 3:          # landed
            self.squash = min(1.0, self.prev_vy / 10)
            particles.burst(feet_x, feet_y - 2, 6, (150, 145, 160), speed=1.6, life=18, size=2.5, gravity=-0.02)
        if self.prev_ground and not on_ground and vel_y < -5:                # jumped
            particles.burst(feet_x, feet_y - 2, 4, (150, 145, 160), speed=1.2, life=14, size=2, gravity=-0.02)
        self.moving = bool(move) and on_ground
        self.running = self.moving and running
        if self.moving:
            self.walk += 0.42 if self.running else 0.29
            target_lean = facing * (2.4 if self.running else 0.8)
            self.lean += (target_lean - self.lean) * 0.32
            if frame % 7 == 0:
                particles.emit(feet_x - facing * 8, feet_y - 2, -facing * 0.4, -0.2, 14, 2.2, (140, 135, 150))
        else:
            self.lean *= 0.82
        self.in_air = not on_ground
        self.stretch = clamp(-vel_y / 40, -0.10, 0.16) if not on_ground else 0.0
        self.squash = max(0.0, self.squash - 0.11)
        if invincible > self.prev_invincible:
            self.hurt = 8
        self.hurt = max(0, self.hurt - 1)
        self.prev_invincible = invincible
        self.prev_ground = on_ground
        self.prev_vy = vel_y

    def draw(self, surface, rect, facing, invincible, frame):
        # Keep the whole silhouette close to the 28x40 collision body. The old
        # 61px coat stretched well above it and made the Recorder look lanky.
        scale = clamp(rect.h / 40.0, 0.75, 1.6)
        sx = scale * (1.0 + 0.10 * self.squash)
        sy = scale * (1.0 - 0.10 * self.squash + self.stretch * 0.28)
        cx = int(round(rect.centerx + self.lean * 0.55))
        ground = rect.bottom - 1
        bob = abs(math.sin(self.walk * 2.0)) * (1.1 if self.running else 0.45) if self.moving else 0.0
        breathe = math.sin(frame * 0.045) * 0.45 if not self.moving and not self.in_air else 0.0
        top = ground - 39 * sy - bob + breathe
        coat = (88, 38, 42) if self.hurt else (34, 39, 44)
        coat_edge = (146, 76, 68) if self.hurt else (76, 82, 84)
        coat_shadow = (17, 20, 25)
        cloth_light = (60, 67, 70)
        leather = (73, 54, 39)
        metal = (177, 154, 111)
        stride = math.sin(self.walk)
        leg_y = ground - 8 * sy
        leg_swing = stride * (4.0 if self.running else 2.7) * sx if self.moving else 0.0

        # Draw the subtle hit/invulnerability halo behind the figure, never over it.
        if invincible > 0:
            pulse = 0.5 + 0.5 * math.sin(frame * 0.16)
            if pulse > 0.32:
                add_glow(surface, cx, round(top + 19 * sy), 12,
                         (104, 39, 47) if self.hurt else (77, 70, 59), steps=3)

        # Compact boots and legs remain visible under the short, heavy coat.
        for side, swing in ((-1, leg_swing), (1, -leg_swing)):
            hip = (cx + side * 4 * sx, leg_y)
            knee = (cx + side * 4 * sx + swing * 0.38, ground - 4 * sy)
            foot = (cx + side * 4 * sx + swing, ground - (4.5 * sy if self.in_air else 1))
            if self.in_air:
                knee = (knee[0], knee[1] - 2 * sy)
            pygame.draw.lines(surface, (23, 25, 29), False, [hip, knee, foot], max(2, round(3 * sx)))
            boot = pygame.Rect(round(foot[0] - 4 * sx), round(foot[1] - 2 * sy),
                               max(6, round(8 * sx)), max(3, round(4 * sy)))
            pygame.draw.ellipse(surface, (13, 15, 18), boot)
            pygame.draw.line(surface, (92, 82, 69), boot.topleft, (boot.right - 2, boot.top), 1)

        if not self.in_air:
            pygame.draw.ellipse(surface, (15, 13, 18),
                                (cx - 13 * sx, ground - 3, 26 * sx, 6 * sy))

        coat_shape = [(cx - 6 * sx, top + 15 * sy), (cx - 10 * sx, top + 18 * sy),
                      (cx - 9 * sx, ground - 4 * sy), (cx - 4 * sx, ground - 2 * sy),
                      (cx, ground - 5 * sy), (cx + 5 * sx, ground - 2 * sy),
                      (cx + 10 * sx, ground - 5 * sy), (cx + 9 * sx, top + 18 * sy),
                      (cx + 5 * sx, top + 14 * sy)]
        smooth_polygon(surface, coat_shadow, [(x + 2 * sx, y + 1) for x, y in coat_shape])
        smooth_polygon(surface, coat, coat_shape)
        smooth_polygon(surface, cloth_light, [(cx - 5 * sx, top + 17 * sy),
                                               (cx - 1 * sx, top + 19 * sy),
                                               (cx - 2 * sx, ground - 7 * sy),
                                               (cx - 6 * sx, ground - 4 * sy)])
        pygame.draw.lines(surface, coat_edge, False,
                          [(cx - 9 * sx, top + 19 * sy), (cx - 8 * sx, ground - 5 * sy),
                           (cx - 4 * sx, ground - 3 * sy)], 1)
        pygame.draw.line(surface, (18, 21, 25), (cx + 2 * sx, top + 20 * sy),
                         (cx + 1 * sx, ground - 6 * sy), 1)

        # The silhouette is broad through the shoulders, with a short mantle and a deep hood.
        mantle = [(cx - 9 * sx, top + 15 * sy), (cx - 5 * sx, top + 12 * sy),
                  (cx + 5 * sx, top + 13 * sy), (cx + 10 * sx, top + 18 * sy),
                  (cx + 4 * sx, top + 21 * sy), (cx - 6 * sx, top + 20 * sy)]
        smooth_polygon(surface, (48, 53, 57), mantle)
        pygame.draw.lines(surface, (97, 88, 74), False, mantle[1:5], 1)

        # Arms counter-swing; in the air they lift protectively instead of dangling.
        arm = leg_swing * -0.55 if self.moving else math.sin(frame * 0.035) * 0.35
        lift = 4 * sy if self.in_air else 0
        for side in (-1, 1):
            shoulder = (cx + side * 7 * sx, top + 18 * sy)
            elbow = (cx + side * (9 * sx + arm * 0.35), top + 25 * sy - lift * 0.55)
            hand = (cx + side * (8 * sx + arm), top + 30 * sy - lift)
            pygame.draw.lines(surface, coat_shadow, False, [shoulder, elbow, hand], max(4, round(5 * sx)))
            pygame.draw.lines(surface, coat_edge, False, [shoulder, elbow, hand], max(2, round(3 * sx)))
            smooth_ellipse(surface, (28, 29, 31), (hand[0] - 2 * sx, hand[1] - 2 * sy,
                                                     5 * sx, 5 * sy))

        # Hood: a readable, compact shape with no face or eyes.
        hood = [(cx - 7 * sx, top + 18 * sy), (cx - 8 * sx, top + 9 * sy),
                (cx - 5 * sx, top + 3 * sy), (cx, top), (cx + 6 * sx, top + 3 * sy),
                (cx + 8 * sx, top + 10 * sy), (cx + 6 * sx, top + 18 * sy)]
        smooth_polygon(surface, (15, 18, 23), hood)
        pygame.draw.lines(surface, (81, 84, 84), False, hood[1:6], 1)
        face = [(cx - 5 * sx, top + 7 * sy), (cx, top + 5 * sy),
                (cx + 5 * sx, top + 8 * sy), (cx + 4 * sx, top + 16 * sy),
                (cx, top + 19 * sy), (cx - 4 * sx, top + 16 * sy)]
        smooth_polygon(surface, (2, 3, 6), face)
        smooth_polygon(surface, (25, 28, 32), [(cx - 5 * sx, top + 8 * sy),
                                               (cx - 3 * sx, top + 7 * sy),
                                               (cx - 4 * sx, top + 15 * sy)])

        # Visible field kit: one worn strap, an analog recorder, and a hip satchel.
        strap = [(cx + 5 * sx, top + 16 * sy), (cx + 7 * sx, top + 17 * sy),
                 (cx - 4 * sx, top + 29 * sy), (cx - 6 * sx, top + 28 * sy)]
        smooth_polygon(surface, leather, strap)
        recorder = pygame.Rect(round(cx - 2 * sx), round(top + 23 * sy),
                               max(6, round(7 * sx)), max(7, round(8 * sy)))
        pygame.draw.rect(surface, (20, 23, 25), recorder, border_radius=2)
        pygame.draw.rect(surface, metal, recorder, 1, border_radius=2)
        pygame.draw.circle(surface, (195, 57, 47) if self.hurt else (203, 164, 91),
                           (recorder.centerx, recorder.y + 2), 1)
        satchel = pygame.Rect(round(cx + 5 * sx), round(top + 27 * sy),
                              max(5, round(7 * sx)), max(7, round(9 * sy)))
        pygame.draw.rect(surface, (48, 39, 32), satchel, border_radius=2)
        pygame.draw.rect(surface, (112, 88, 61), satchel, 1, border_radius=2)
        pygame.draw.line(surface, (166, 137, 91), satchel.midtop, satchel.midbottom, 1)



# ------------------------------------------------------------------
# monsters
# ------------------------------------------------------------------
def draw_boss_domain(surface, kind, frame, display_name=""):
    """Give each boss a restrained architectural signature without crowding play space."""
    # Every arena uses the same near-monochrome mansion palette. Subtle accent changes
    # distinguish rooms, while the bright attack telegraphs remain the strongest signal.
    accents = {
        "doorstalker": (139, 91, 84), "beamer": (104, 128, 133),
        "summoner": (139, 123, 98), "guardian": (131, 119, 96),
        "warden": (132, 91, 101), "secret_boss": (145, 132, 105),
        "guide_boss": (110, 105, 117), "porter": (135, 116, 91),
        "laundress": (137, 129, 125), "stoker": (145, 105, 84),
        "index_boss": (109, 125, 128), "original": (126, 102, 119),
    }
    accent = accents.get(kind, (124, 106, 103))
    layer = pygame.Surface((W, H), pygame.SRCALPHA)
    layer.fill((11, 10, 13, 58))

    # A quiet perimeter frame anchors the scene while leaving the central combat lane clear.
    pygame.draw.line(layer, (*accent, 70), (18, 78), (782, 78), 1)
    pygame.draw.line(layer, (150, 143, 132, 42), (18, 451), (782, 451), 1)

    if kind == "doorstalker":
        # One looming doorway: the boss's silhouette completes the missing center.
        pygame.draw.rect(layer, (5, 5, 7, 145), (292, 88, 216, 350))
        pygame.draw.rect(layer, (*accent, 110), (278, 76, 244, 374), 3)
        pygame.draw.line(layer, (168, 155, 137, 60), (296, 105), (296, 420), 1)
        pygame.draw.circle(layer, (*accent, 90), (492, 262), 4)
    elif kind == "beamer":
        # A single projector housing and one dim beam axis establish the surveillance room.
        pygame.draw.rect(layer, (19, 20, 22, 150), (342, 82, 116, 34), border_radius=4)
        pygame.draw.rect(layer, (*accent, 100), (342, 82, 116, 34), 1, border_radius=4)
        pygame.draw.circle(layer, (*accent, 95), (400, 99), 8, 2)
        pygame.draw.line(layer, (140, 151, 148, 35), (400, 117), (400, 434), 1)
    elif kind == "summoner":
        # Empty courtroom: a raised, broad bench and only two severe side columns.
        for x in (128, 656):
            pygame.draw.rect(layer, (30, 28, 28, 130), (x, 98, 16, 282))
            pygame.draw.rect(layer, (*accent, 65), (x - 5, 95, 26, 5))
        pygame.draw.rect(layer, (33, 29, 27, 150), (285, 314, 230, 58))
        pygame.draw.line(layer, (*accent, 90), (285, 314), (515, 314), 2)
        pygame.draw.rect(layer, (18, 17, 18, 100), (385, 372, 30, 62))
    elif kind == "guardian":
        # A stone arch with one closed gate; the bars stay behind the playable floor.
        pygame.draw.arc(layer, (*accent, 100), (285, 92, 230, 305), math.pi, math.tau, 3)
        pygame.draw.line(layer, (*accent, 95), (285, 245), (515, 245), 2)
        for x in (310, 400, 490):
            pygame.draw.line(layer, (139, 135, 127, 72), (x, 250), (x, 425), 2)
    elif kind == "warden":
        # A sparse ledger perspective: only two converging lines and a broken time bar.
        pygame.draw.line(layer, (*accent, 65), (306, 86), (120, 438), 1)
        pygame.draw.line(layer, (*accent, 65), (494, 86), (680, 438), 1)
        pygame.draw.line(layer, (156, 145, 139, 48), (323, 167), (477, 167), 1)
        pygame.draw.line(layer, (156, 145, 139, 48), (345, 256), (455, 256), 1)
    elif kind == "secret_boss":
        # Evidence vault: one sealed cabinet with a narrow viewing slit.
        pygame.draw.rect(layer, (24, 24, 23, 150), (306, 107, 188, 322), border_radius=5)
        pygame.draw.rect(layer, (*accent, 105), (306, 107, 188, 322), 2, border_radius=5)
        pygame.draw.rect(layer, (4, 5, 7, 175), (365, 228, 70, 18))
        pygame.draw.circle(layer, (*accent, 100), (400, 237), 3)
    elif kind == "guide_boss":
        # The Guide's abandoned instruction room: a plain lectern beneath a narrow lamp.
        pygame.draw.line(layer, (146, 140, 132, 70), (400, 80), (400, 154), 1)
        pygame.draw.polygon(layer, (152, 143, 123, 42), [(375, 154), (425, 154), (451, 218), (349, 218)])
        pygame.draw.rect(layer, (28, 27, 29, 150), (333, 317, 134, 22))
        pygame.draw.polygon(layer, (25, 24, 26, 140), [(356, 339), (444, 339), (458, 432), (342, 432)])
    elif kind == "porter":
        # A service passage reduced to one central door and two shallow side recesses.
        for x in (134, 666):
            pygame.draw.rect(layer, (15, 14, 15, 100), (x - 40, 142, 80, 250))
            pygame.draw.rect(layer, (112, 105, 96, 55), (x - 40, 142, 80, 250), 1)
        pygame.draw.rect(layer, (24, 22, 21, 145), (336, 103, 128, 333))
        pygame.draw.rect(layer, (*accent, 105), (326, 94, 148, 350), 3)
        pygame.draw.circle(layer, (*accent, 95), (448, 269), 4)
    elif kind == "laundress":
        # A single hanging shroud creates a recognizable silhouette without blocking lanes.
        pygame.draw.line(layer, (146, 140, 134, 75), (238, 105), (562, 105), 3)
        sheet = [(346, 108), (454, 108), (448, 391), (427, 380), (400, 401), (373, 380), (352, 391)]
        pygame.draw.polygon(layer, (55, 52, 53, 105), sheet)
        pygame.draw.lines(layer, (*accent, 75), True, sheet, 1)
        pygame.draw.line(layer, (148, 143, 137, 45), (369, 143), (432, 143), 1)
    elif kind == "stoker":
        # One cold furnace mouth at the back wall; no animated flames compete with hazards.
        pygame.draw.rect(layer, (24, 20, 19, 150), (328, 339, 144, 89))
        pygame.draw.rect(layer, (*accent, 90), (328, 339, 144, 89), 2)
        pygame.draw.rect(layer, (7, 7, 8, 170), (348, 357, 104, 70))
        pygame.draw.line(layer, (*accent, 65), (356, 378), (444, 378), 1)
    elif kind == "index_boss":
        # A pair of tall file stacks frame the boss, leaving the center mostly empty.
        for x in (112, 626):
            pygame.draw.rect(layer, (21, 24, 25, 140), (x, 112, 62, 300))
            pygame.draw.rect(layer, (*accent, 75), (x, 112, 62, 300), 1)
            for y in (184, 256, 328):
                pygame.draw.line(layer, (130, 139, 137, 50), (x + 8, y), (x + 54, y), 1)
    elif kind == "original":
        # A single offset frame suggests a copied room without multiplying outlines.
        pygame.draw.rect(layer, (*accent, 65), (56, 100, W - 112, 330), 1)
        offset = int(math.sin(frame * 0.018) * 3)
        pygame.draw.line(layer, (*accent, 38), (62 + offset, 112), (62 + offset, 418), 1)

    surface.blit(layer, (0, 0))


def _lurker(surface, m, frame, player):
    """A wardrobe-shaped mimic; the scratched seam widens as its lunge warning advances."""
    if m.defeated:
        return
    r = m.rect
    phase = _visual_phase(m)
    pulse = int(20 + 7 * (0.5 + 0.5 * math.sin(frame * 0.12 + phase)))
    outer = [(r.left + 2, r.bottom), (r.left, r.top + 10), (r.left + 5, r.top + 3),
             (r.centerx, r.top), (r.right - 5, r.top + 3), (r.right, r.top + 10),
             (r.right - 2, r.bottom)]
    smooth_polygon(surface, (19, 17, 19), [(x + 3, y + 2) for x, y in outer])
    smooth_polygon(surface, (60, 43, 35), outer)
    smooth_polygon(surface, (91, 65, 47), [(r.left + 3, r.bottom - 2), (r.left + 5, r.top + 10),
                                              (r.centerx - 2, r.top + 5), (r.centerx - 3, r.bottom - 5)])
    pygame.draw.lines(surface, (143, 105, 71), True, outer, 1)
    pygame.draw.line(surface, (26, 20, 20), (r.centerx, r.top + 4), (r.centerx, r.bottom - 3), 2)
    # Three old gouges make the wrong cabinet identifiable before it becomes active.
    for scratch in range(3):
        sy = r.top + 12 + scratch * 6
        pygame.draw.line(surface, (31, 22, 21), (r.left + 5, sy), (r.left + 13, sy - 4), 1)
    smooth_ellipse(surface, (193, 157, 83), (r.centerx - 6, r.centery - 1, 3, 5))
    opening = 2 + int(max(0, 72 - m.attack_warning) / 8) if m.state == "warning" else 2
    seam_x = r.centerx + 1 + round(math.sin(frame * 0.035 + phase) * 1.2)
    pygame.draw.line(surface, (5, 4, 7), (seam_x, r.top + 7),
                     (seam_x + opening, r.bottom - 7), 1 + opening // 3)
    if m.state == "warning":
        split = [(seam_x, r.centery - 7), (seam_x + opening + 4, r.centery),
                 (seam_x, r.centery + 8)]
        smooth_polygon(surface, (12, 7, 10), split)
        smooth_ellipse(surface, (pulse + 65, 34, 40), (seam_x - 2, r.centery - 2, 4, 4))
    if m.state in ("warning", "lunging"):
        pygame.draw.circle(surface, (pulse + 70, 31, 35), (r.centerx, r.top + 8), 2)


def _crawler(surface, m, frame, player):
    """A human test subject folded into a ceiling crawler; six hooked limbs make it asymmetric."""
    if m.defeated:
        return
    r = m.rect
    cx, cy = r.centerx, r.centery
    phase_offset = _visual_phase(m)
    shade = (84, 83, 84) if m.look_frozen else (25, 24, 31)
    # A bent human trunk is visible inside the silhouette: shoulder cage, spine,
    # hanging head, and torn cloth beneath an irregular shell of scarred tissue.
    trunk = [(cx - 7, r.y + 9), (cx - 3, r.y + 4), (cx + 4, r.y + 6),
             (cx + 8, r.y + 14), (cx + 4, r.y + 22), (cx + 6, r.bottom - 4),
             (cx - 5, r.bottom - 2), (cx - 3, r.y + 21), (cx - 9, r.y + 16)]
    smooth_polygon(surface, (10, 10, 15), [(x + 2, y + 2) for x, y in trunk])
    smooth_polygon(surface, shade, trunk)
    smooth_polygon(surface, mix(shade, (106, 97, 94), 0.28),
                   [(cx - 5, r.y + 10), (cx - 1, r.y + 8), (cx + 3, r.y + 14),
                    (cx, r.y + 20), (cx - 4, r.y + 18)])
    pygame.draw.line(surface, (112, 100, 97), (cx, r.y + 10), (cx + 1, r.bottom - 6), 1)
    for rib in range(3):
        yy = r.y + 14 + rib * 4
        pygame.draw.arc(surface, (68, 62, 64), (cx - 6, yy - 2, 12, 6), math.pi * 0.1, math.pi * 0.9, 1)
    # The face hangs below its shoulders, almost hidden in the torso's shadow.
    smooth_ellipse(surface, (8, 7, 12), (cx - 5, r.y + 18, 10, 10))
    face_glint = (209, 72, 57) if m.state == "warning" else (170, 148, 130) if m.look_frozen else (104, 40, 42)
    smooth_ellipse(surface, face_glint, (cx - 3, r.y + 21, 2, 2))
    smooth_ellipse(surface, face_glint, (cx + 2, r.y + 21, 2, 2))
    filament_x = cx + round(math.sin(frame * 0.032 + phase_offset) * 2)
    pygame.draw.line(surface, (106, 98, 93), (filament_x, 0), (cx, r.top + 8), 1)
    # Six bent limbs move in staggered pairs, rather than the old eight identical legs.
    limb_specs = ((-1, 10, 0, 14), (1, 12, 1, 11), (-1, 17, 2, 17),
                  (1, 19, 3, 15), (-1, 24, 4, 11), (1, 25, 5, 18))
    for side, anchor_offset, limb_index, reach in limb_specs:
        cycle = frame * 0.045 + phase_offset + limb_index * 1.35
        flex = math.sin(cycle) * 2.0
        anchor = (cx + side * 4, r.y + anchor_offset)
        elbow = (cx + side * (r.w // 2 + 2) + flex, r.y + anchor_offset - 3 + flex * 0.35)
        wrist = (cx + side * (r.w // 2 + reach // 2) + flex * 0.6,
                 r.y + anchor_offset - reach * 0.72 + flex)
        hook = (wrist[0] - side * 3, wrist[1] - 4)
        limb = [anchor, elbow, wrist, hook]
        pygame.draw.lines(surface, (10, 10, 14), False, limb, 4)
        pygame.draw.lines(surface, (shade[0] + 16, shade[1] + 15, shade[2] + 13), False, limb, 2)
        smooth_ellipse(surface, (115, 99, 91), (elbow[0] - 2, elbow[1] - 2, 4, 4))
    if m.state == "warning":
        # A floor marker makes the locked drop lane readable before the Crawler falls.
        tx = int(m.drop_target_x)
        pulse = 0.5 + 0.5 * math.sin(frame * 0.25)
        marker = (int(115 + 75 * pulse), 36, 43)
        pygame.draw.line(surface, marker, (tx, H - 53), (tx, H - 35), 2)
        pygame.draw.circle(surface, marker, (tx, H - 28), 8, 1)
        pygame.draw.line(surface, marker, (tx - 12, H - 28), (tx + 12, H - 28), 1)


def _collector(surface, m, frame, player):
    """An old linen cart that steals loose tokens and can be stopped with a stomp."""
    if m.defeated:
        return
    r = m.rect
    phase = _visual_phase(m)
    body = r
    pygame.draw.ellipse(surface, (11, 10, 11), (r.x - 5, r.bottom - 5, r.w + 10, 10))
    for wx in (r.x + 10, r.right - 10):
        pygame.draw.circle(surface, (19, 17, 18), (wx, r.bottom - 2), 7)
        pygame.draw.circle(surface, (112, 92, 68), (wx, r.bottom - 2), 3, 1)
    cx = body.centerx
    canvas = [(body.left + 4, body.bottom - 7), (body.left + 2, body.top + 13),
              (body.left + 8, body.top + 5), (cx - 3, body.top + 2),
              (body.right - 6, body.top + 7), (body.right - 2, body.top + 17),
              (body.right - 4, body.bottom - 7), (cx + 7, body.bottom - 4),
              (cx, body.bottom - 8), (cx - 7, body.bottom - 4)]
    smooth_polygon(surface, (26, 24, 23), [(x + 2, y + 2) for x, y in canvas])
    smooth_polygon(surface, (57, 48, 42), canvas)
    smooth_polygon(surface, (91, 72, 56), [(body.left + 6, body.top + 12), (cx - 2, body.top + 8),
                                             (cx - 5, body.bottom - 9), (body.left + 5, body.bottom - 8)])
    pygame.draw.lines(surface, (133, 105, 78), True, canvas, 1)
    # The canvas seam gapes over a dark mouth, while arms reach from below the hem.
    mouth_open = 8 + round(math.sin(frame * 0.045 + phase) * 1.5)
    smooth_ellipse(surface, (12, 10, 11), (cx - mouth_open, body.centery - 1,
                                            mouth_open * 2, max(8, body.h // 3)))
    pygame.draw.arc(surface, (136, 102, 70), (cx - mouth_open, body.centery - 2,
                                                mouth_open * 2, max(8, body.h // 3)), 0, math.pi, 1)
    for offset in (8, 18, 28):
        reach = math.sin(frame * .06 + phase + offset * 0.13) * 3.5
        hand = (body.left + offset, body.bottom - 8)
        elbow = (int(hand[0] + reach), body.bottom - 1)
        pygame.draw.lines(surface, (49, 40, 35), False, [hand, elbow], 3)
        pygame.draw.line(surface, (125, 92, 68), elbow, (elbow[0] + 2, elbow[1] + 4), 1)
    if m.carrying_coin:
        smooth_ellipse(surface, (226, 191, 94), (cx - 4, body.centery - 7, 8, 8), 1)
        add_glow(surface, cx, body.centery - 4, 13, (124, 87, 36))
    if m.stunned_timer > 0:
        pygame.draw.arc(surface, (216, 187, 127), (r.x - 4, r.y - 7, r.w + 8, 18), 0.2, 2.9, 2)


def _seamstress(surface, m, frame, player):
    if m.defeated:
        return
    r = m.rect
    pygame.draw.ellipse(surface, (10, 9, 11), (r.x - 6, r.bottom - 5, r.w + 12, 9))
    phase = _visual_phase(m)
    sway = math.sin(frame * 0.038 + phase) * 2.4
    cx = r.centerx
    shroud = [(cx - 3, r.y + 9), (cx + 7, r.y + 12), (cx + 13, r.y + 25),
              (cx + 23 + sway, r.bottom - 2), (cx + 6, r.bottom - 6),
              (cx - 4, r.bottom), (cx - 18, r.bottom - 3), (cx - 10, r.y + 25)]
    smooth_polygon(surface, (25, 24, 29), [(x + 2, y + 1) for x, y in shroud])
    smooth_polygon(surface, (58, 49, 52), shroud)
    smooth_polygon(surface, (81, 67, 69), [(cx + 1, r.y + 15), (cx + 7, r.y + 16),
                                             (cx + 13 + sway, r.bottom - 6), (cx + 2, r.bottom - 10)])
    smooth_ellipse(surface, (26, 24, 27), (cx - 10, r.y - 3, 19, 26))
    smooth_ellipse(surface, (10, 9, 13), (cx - 6, r.y + 2, 11, 18))
    pygame.draw.arc(surface, (143, 119, 109), (cx - 9, r.y - 1, 17, 21), 0.2, math.pi - 0.2, 1)
    for side in (-1, 1):
        drag = math.sin(frame * 0.052 + phase + side * 0.8) * 3.2
        shoulder = (cx + side * 8, r.y + 16)
        elbow = (cx + side * (16 + drag), r.y + 27)
        hand = (cx + side * (22 + drag), r.bottom - 2)
        pygame.draw.lines(surface, (31, 27, 30), False, [shoulder, elbow, hand], 4)
        pygame.draw.lines(surface, (116, 99, 92), False, [shoulder, elbow, hand], 1)
        pygame.draw.lines(surface, (143, 48, 56), False,
                          [(cx + side * 10, r.y + 20), (cx + side * (20 + drag), r.y + 31),
                           (cx + side * (28 + drag), r.bottom - 5)], 1)
        for finger in (-1, 0, 1):
            pygame.draw.line(surface, (121, 94, 84), hand,
                             (hand[0] + side * (finger + 1) * 3, hand[1] + 4 + abs(finger)), 1)
    if m.state == "warning":
        left, right = int(m.attack_x - m.attack_width // 2), int(m.attack_x + m.attack_width // 2)
        color = mix((108, 42, 48), (178, 54, 62), 0.48 + 0.28 * math.sin(frame * 0.075 + phase))
        pygame.draw.line(surface, color, (left, H - 50), (right, H - 50), 2)
        for x in range(left + 8, right, 16):
            pygame.draw.line(surface, (126, 79, 75), (x, H - 48), (x - 8, H - 39), 1)
    elif m.state == "sweep":
        hazard = m.attack_rect
        pygame.draw.rect(surface, (60, 53, 54), hazard)
        pygame.draw.line(surface, (152, 50, 58), hazard.topleft, hazard.topright, 3)


def _pressureman(surface, m, frame, player):
    if m.defeated:
        return
    r = m.rect
    phase = _visual_phase(m)
    pygame.draw.ellipse(surface, (10, 9, 10), (r.x - 6, r.bottom - 5, r.w + 12, 9))
    cx = r.centerx
    body = [(cx - 8, r.bottom), (cx - 13, r.bottom - 5), (cx - 10, r.y + 19),
            (cx - 7, r.y + 11), (cx - 4, r.y + 4), (cx + 5, r.y + 2),
            (cx + 10, r.y + 11), (cx + 12, r.y + 29), (cx + 8, r.bottom - 3)]
    smooth_polygon(surface, (28, 27, 29), [(x + 2, y + 1) for x, y in body])
    smooth_polygon(surface, (67, 56, 47), body)
    smooth_polygon(surface, (102, 76, 54), [(cx - 6, r.y + 15), (cx - 2, r.y + 9),
                                               (cx + 4, r.y + 11), (cx + 2, r.bottom - 7),
                                               (cx - 7, r.bottom - 5)])
    for side in (-1, 1):
        pygame.draw.line(surface, (42, 36, 33), (cx + side * 11, r.y + 26),
                         (cx + side * 15, r.bottom - 5), 3)
        pygame.draw.circle(surface, (144, 105, 67), (cx + side * 13, r.bottom - 5), 2)
    gauge = pygame.Rect(cx - 9, r.y + 13, 18, 18)
    smooth_ellipse(surface, (19, 18, 19), gauge)
    smooth_ellipse(surface, (157, 118, 70), gauge.inflate(-2, -2), 1)
    angle = (frame * 0.032 + phase * 0.15) % math.tau if m.state == "warning" else 1.5
    pygame.draw.line(surface, (225, 179, 96), gauge.center,
                     (gauge.centerx + int(math.cos(angle) * 6), gauge.centery + int(math.sin(angle) * 6)), 2)
    for x in (r.centerx - 5, r.centerx + 5):
        eye = mix((107, 44, 36), (208, 76, 50), 0.5 + 0.5 * math.sin(frame * 0.08 + phase))
        smooth_ellipse(surface, eye,
                       (x - 2, r.y + 38, 4, 4))
    if m.state == "warning":
        pygame.draw.rect(surface, (174, 88, 46), (m.attack_x - 35, 440, 70, 5))
        pygame.draw.line(surface, (192, 125, 70), (m.attack_x, 430), (m.attack_x, 450), 2)
    elif m.state == "vent":
        pygame.draw.rect(surface, (129, 124, 115), m.attack_rect)
        for offset in (-18, 0, 18):
            pygame.draw.line(surface, (205, 195, 177), (m.attack_x + offset, 430),
                             (m.attack_x + offset + round(math.sin(frame * .12 + phase + offset) * 4), 190), 4)


def _index(surface, m, frame, player):
    if m.defeated:
        return
    r = m.rect
    phase_offset = _visual_phase(m)
    bob = math.sin(frame * .05 + phase_offset) * 1.2
    cx = r.centerx
    ytop = r.y + 3 + bob
    body = [(cx - 8, r.bottom - 1), (cx - 14, r.bottom - 4), (cx - 11, ytop + 23),
            (cx - 13, ytop + 11), (cx - 7, ytop + 2), (cx + 7, ytop + 2),
            (cx + 13, ytop + 11), (cx + 10, ytop + 22), (cx + 14, r.bottom - 4),
            (cx + 7, r.bottom - 1)]
    pygame.draw.ellipse(surface, (12, 11, 13), (r.x - 7, r.bottom - 3, r.w + 14, 8))
    smooth_polygon(surface, (19, 27, 31), [(x + 2, y + 1) for x, y in body])
    smooth_polygon(surface, (48, 59, 62), body)
    smooth_polygon(surface, (78, 100, 98), [(cx - 6, ytop + 5), (cx + 3, ytop + 7),
                                               (cx + 1, r.bottom - 8), (cx - 7, r.bottom - 10)])
    pygame.draw.lines(surface, (145, 163, 148), True, body, 1)
    # Its face is a dark index window; labels drift as if they are being rewritten.
    smooth_ellipse(surface, (8, 13, 16), (cx - 7, ytop + 4, 14, 16))
    for i, yy in enumerate((ytop + 8, ytop + 13, ytop + 18)):
        shift = round(math.sin(frame * 0.045 + phase_offset + i * 2) * 1.1)
        pygame.draw.line(surface, (147, 166, 155), (cx - 4 + shift, yy), (cx + 3, yy - 1), 1)
    for side in (-1, 1):
        phase = math.sin(frame * 0.06 + phase_offset + side) * 1.5
        leg = [(cx + side * 6, r.bottom - 8), (cx + side * 10, r.bottom - 3),
               (cx + side * (15 + phase), r.bottom + 4)]
        pygame.draw.lines(surface, (34, 42, 43), False, leg, 4)
        pygame.draw.lines(surface, (112, 133, 126), False, leg, 1)
    if m.state == "warning":
        x = int(m.recorded_x)
        color = mix((111, 42, 40), (193, 57, 51), 0.5 + 0.32 * math.sin(frame * 0.08 + phase_offset))
        pygame.draw.line(surface, color, (x - 24, H - 52), (x + 24, H - 52), 2)
        pygame.draw.line(surface, color, (x, H - 64), (x, H - 40), 1)
    elif m.state == "stamp":
        pygame.draw.rect(surface, (132, 42, 42), m.attack_rect, 2)
        pygame.draw.line(surface, (178, 63, 55), (m.attack_x - 16, 409), (m.attack_x + 16, 437), 3)
        pygame.draw.line(surface, (178, 63, 55), (m.attack_x + 16, 409), (m.attack_x - 16, 437), 3)


def _floor2_boss(surface, m, frame, player):
    """Five distinct Floor 2 silhouettes, each drawn around its own attack language."""
    if m.defeated:
        return
    r = m.rect
    cx, by = r.centerx, r.bottom
    pulse = 0.5 + 0.5 * math.sin(frame * 0.16)
    if m.kind == "porter":
        # A hunched bellhop fused to a key rack; its broad shoulders read as a moving door.
        add_glow(surface, cx, r.top + 20, 34, (105, 60, 26))
        smooth_polygon(surface, (33, 29, 27), [(cx - 22, by), (cx - 18, r.top + 18),
                           (cx - 11, r.top + 5), (cx + 11, r.top + 5),
                           (cx + 20, r.top + 18), (cx + 25, by)])
        pygame.draw.rect(surface, (105, 78, 49), (cx - 22, r.top + 24, 44, 30), 2)
        pygame.draw.ellipse(surface, (8, 8, 10), (cx - 11, r.top + 5, 22, 25))
        pygame.draw.line(surface, (184, 146, 84), (cx - 19, r.top + 16), (cx + 17, r.top + 16), 3)
        for i in range(3):
            ky = r.top + 36 + i * 8
            pygame.draw.line(surface, (193, 158, 91), (cx + 14, ky), (cx + 27, ky), 2)
            pygame.draw.circle(surface, (193, 158, 91), (cx + 27, ky), 3, 1)
        if m.state == "door_warning":
            pygame.draw.rect(surface, (230, 169, 80), (m.attack_lane - 54, 392, 108, 6), 2)
        elif m.state == "slam":
            pygame.draw.rect(surface, (177, 53, 42), m.attack_rect, 2)
            pygame.draw.line(surface, (224, 187, 119), (m.attack_lane - 40, 400),
                             (m.attack_lane + 40, 400), 5)
    elif m.kind == "laundress":
        # A tall sheet shroud with seam-like ribs and a blind porcelain face.
        add_glow(surface, cx, r.top + 12, 30, (88, 65, 68))
        smooth_polygon(surface, (50, 43, 44), [(cx - 10, r.top + 2), (cx + 10, r.top + 2),
                           (cx + 27, r.top + 25), (cx + 22, by), (cx - 23, by), (cx - 27, r.top + 25)])
        smooth_polygon(surface, (146, 130, 123), [(cx - 10, r.top + 2), (cx + 10, r.top + 2),
                           (cx + 27, r.top + 25), (cx + 22, by), (cx - 23, by), (cx - 27, r.top + 25)], 2)
        smooth_ellipse(surface, (185, 174, 161), (cx - 11, r.top + 7, 22, 28))
        pygame.draw.line(surface, (37, 31, 33), (cx, r.top + 10), (cx, r.top + 31), 2)
        for side in (-1, 1):
            pygame.draw.line(surface, (116, 99, 96), (cx + side * 14, r.top + 31),
                             (cx + side * 18, by - 4), 2)
        if m.state == "linen_warning":
            for x in (m.attack_lane, m.attack_lane2):
                pygame.draw.line(surface, (190, 156, 145), (x - 49, 104), (x - 44, 386), 2)
                pygame.draw.line(surface, (190, 156, 145), (x + 49, 104), (x + 44, 386), 2)
        elif m.state == "sweep":
            pygame.draw.rect(surface, (184, 147, 139), m.attack_rect, 2)
            pygame.draw.line(surface, (213, 199, 188), (m.attack_lane, 104), (m.attack_lane, 390), 3)
    elif m.kind == "stoker":
        # An original boiler apparition: a charred, elongated body with an uneven vent crown.
        # The heat is suggested through cracks and steam, rather than copying another character.
        add_glow(surface, cx, r.top + 28, 45, (174, 51, 22))
        body = [(cx - 18, r.top + 10), (cx + 16, r.top + 7), (cx + 25, r.top + 34),
                (cx + 20, by), (cx - 19, by), (cx - 25, r.top + 34)]
        smooth_polygon(surface, (35, 27, 26), body)
        pygame.draw.polygon(surface, (100, 54, 38), body, 2)
        for i, height in enumerate((17, 31, 22, 36, 15)):
            vx = cx - 18 + i * 9
            pygame.draw.line(surface, (31, 24, 24), (vx, r.top + 15), (vx - 2, r.top - height), 4)
            pygame.draw.line(surface, (137, 60, 37), (vx + 1, r.top + 20), (vx, r.top + 10), 1)
        # A recessed furnace slit, with a hot core that pulses during its pressure tell.
        smooth_ellipse(surface, (8, 7, 8), (cx - 12, r.top + 23, 24, 23))
        pygame.draw.ellipse(surface, (213, 85, 38) if m.state in ("pressure_warning", "vent") else (111, 52, 35),
                            (cx - 6, r.top + 29, 12, 10), 2)
        for side in (-1, 1):
            pygame.draw.line(surface, (47, 35, 32), (cx + side * 14, r.top + 34),
                             (cx + side * 30, by - 6), 5)
        if m.state == "pressure_warning":
            pygame.draw.rect(surface, (227, 119, 57), (m.attack_lane - 40, 417, 80, 28), 2)
            pygame.draw.line(surface, (246, 151, 79), (m.attack_lane, 408),
                             (m.attack_lane, 365), 3)
        elif m.state == "vent":
            pygame.draw.rect(surface, (245, 111, 53), m.attack_rect, 2)
            for dx in (-18, 0, 18):
                pygame.draw.line(surface, (255, 176, 93), (m.attack_lane + dx, 438),
                                 (m.attack_lane + dx - 5, 190), 3)
    elif m.kind == "index_boss":
        # A filing cabinet that has grown a clerk's limbs and a numbered seal for a head.
        add_glow(surface, cx, r.top + 18, 34, (39, 93, 105))
        pygame.draw.rect(surface, (35, 45, 48), (cx - 24, r.top + 8, 48, 50), border_radius=2)
        pygame.draw.rect(surface, (114, 148, 148), (cx - 24, r.top + 8, 48, 50), 2)
        for row in range(3):
            yy = r.top + 19 + row * 13
            pygame.draw.line(surface, (133, 163, 155), (cx - 16, yy), (cx + 16, yy), 1)
            pygame.draw.circle(surface, (204, 194, 154), (cx + 16, yy), 2)
        pygame.draw.line(surface, (87, 111, 108), (cx - 14, r.top + 58), (cx - 20, by + 8), 4)
        pygame.draw.line(surface, (87, 111, 108), (cx + 14, r.top + 58), (cx + 20, by + 8), 4)
        if m.state in ("record_warning", "second_warning"):
            x = m.attack_lane
            pygame.draw.line(surface, (190, 63, 58), (x - 28, 428), (x + 28, 428), 2)
            pygame.draw.rect(surface, (190, 63, 58), (x - 54, 390, 108, 66), 1)
        elif m.state == "stamp":
            pygame.draw.rect(surface, (215, 65, 60), m.attack_rect, 2)
            pygame.draw.line(surface, (235, 84, 68), (m.attack_lane - 23, 398), (m.attack_lane + 23, 444), 3)
            pygame.draw.line(surface, (235, 84, 68), (m.attack_lane + 23, 398), (m.attack_lane - 23, 444), 3)
    else:  # original
        # A faceless negative silhouette framed by repeated film cells; its echo marks are its attack.
        add_glow(surface, cx, r.top + 20, 48, (103, 37, 73))
        pygame.draw.polygon(surface, (16, 13, 20), [(cx - 17, r.top + 2), (cx + 17, r.top + 2),
                           (cx + 29, r.top + 28), (cx + 25, by), (cx - 25, by), (cx - 29, r.top + 28)])
        pygame.draw.polygon(surface, (126, 65, 99), [(cx - 17, r.top + 2), (cx + 17, r.top + 2),
                           (cx + 29, r.top + 28), (cx + 25, by), (cx - 25, by), (cx - 29, r.top + 28)], 2)
        pygame.draw.ellipse(surface, (5, 5, 8), (cx - 13, r.top + 7, 26, 31))
        for side in (-1, 1):
            pygame.draw.line(surface, (157, 75, 114), (cx + side * 14, r.top + 29),
                             (cx + side * 24, by - 8), 2)
        if m.state in ("record", "echo_warning"):
            for idx, x in enumerate(m.echo_positions):
                alpha = (idx + 1) * 40
                pygame.draw.line(surface, (min(255, 125 + alpha), 68, 115),
                                 (x - 42, 430), (x + 42, 430), 2)
        elif m.state == "replay":
            pygame.draw.rect(surface, (206, 69, 121), m.attack_rect, 2)
            for offset in (-36, -18, 0, 18, 36):
                pygame.draw.line(surface, (184, 59, 104), (m.attack_lane + offset, 412),
                                 (m.attack_lane + offset + 12, 450), 2)


def _draw_boss_ink(surface, m, frame):
    """Compatibility wrapper for the animated, hand-drawn boss model."""
    if m.defeated or (m.kind == "doorstalker" and m.state not in ("manifest", "exposed")):
        return
    r = m.rect
    height = clamp(int(max(m.size, r.height) * 2.65), 230, 345)
    width = max(1, int(height * 0.58))
    model = pygame.Rect(r.centerx - width // 2, r.bottom - height, width, height)
    _draw_animated_boss_model(surface, m.kind, model, frame, m.state)


def _draw_boss_telegraph(surface, m, frame, player):
    """Keep boss attack tells visible while the old geometric character drawings are retired."""
    if m.defeated or (m.kind == "doorstalker" and m.state in ("hidden", "cooldown")):
        return
    r = m.rect
    red = (157, 53, 50)
    bone = (197, 186, 161)
    dim = (94, 75, 72)

    def lane(x, color=red, y0=392, y1=454):
        x = int(x)
        pygame.draw.line(surface, color, (x, y0), (x, y1), 2)
        for yy in range(y0 + 8, y1, 13):
            half = 4 if (yy // 13) % 2 else 7
            pygame.draw.line(surface, dim, (x - half, yy), (x + half, yy + 2), 1)
        pygame.draw.line(surface, color, (x - 9, y1), (x + 9, y1), 2)

    def hazard(rect, color=red):
        if rect is None:
            return
        box = pygame.Rect(rect)
        pygame.draw.rect(surface, (37, 22, 26), box)
        pygame.draw.rect(surface, color, box, 2)
        old_clip = surface.get_clip()
        surface.set_clip(box.clip(old_clip))
        for offset in range(box.left - box.height, box.right, 16):
            pygame.draw.line(surface, (91, 48, 49), (offset, box.bottom),
                             (offset + box.height, box.top), 1)
        surface.set_clip(old_clip)

    if m.kind == "beamer":
        if m.state == "telegraph":
            y = int(clamp(m.beam_y, 24, H - 24))
            for x in range(BEAM_SAFE_LANE, W - BEAM_SAFE_LANE, 24):
                pygame.draw.line(surface, red, (x, y), (x + 12, y), 2)
            pygame.draw.circle(surface, bone, (int(m.x + m.size / 2), y), 5, 1)
        elif m.state == "beam":
            beam = m.beam_rect
            if beam is not None:
                hazard(beam, bone)
                pygame.draw.line(surface, (220, 209, 181), (beam.left, beam.centery),
                                 (beam.right, beam.centery), 1)
    elif m.kind == "summoner" and m.state in ("warning", "appeal_warning", "sentence"):
        if m.state == "appeal_warning":
            aim = math.atan2(player.centery - r.centery, player.centerx - r.centerx)
            for offset in (-0.32, 0.0, 0.32):
                angle = aim + offset
                end = (r.centerx + int(math.cos(angle) * 64),
                       r.centery + int(math.sin(angle) * 64))
                pygame.draw.line(surface, dim, r.center, end, 1)
        else:
            x = int(getattr(m, "verdict_x", player.centerx))
            y = int(getattr(m, "verdict_y", player.bottom))
            pulse = 1 + int(2 * (0.5 + 0.5 * math.sin(frame * 0.65)))
            pygame.draw.ellipse(surface, red, (x - 50, y - 8, 100, 16), pulse)
            pygame.draw.line(surface, dim, (x - 40, y), (x + 40, y), 1)
            pygame.draw.line(surface, red, (x, y - 13), (x, y + 13), 1)
            if m.state == "sentence":
                hazard(m.attack_rect, red)
    elif m.kind in ("guardian", "secret_boss") and m.state in ("windup", "slam", "recoil"):
        pulse = 0.5 + 0.5 * math.sin(frame * 0.7)
        span = int(35 + pulse * 16)
        pygame.draw.arc(surface, bone if m.state == "slam" else dim,
                        (r.centerx - span, r.bottom - 12, span * 2, 22), math.pi, math.tau, 2)
        if m.state == "slam":
            for side in (-1, 1):
                pygame.draw.line(surface, red, (r.centerx + side * 20, r.bottom - 9),
                                 (r.centerx + side * 54, r.bottom - 1), 2)
    elif m.kind in ("porter", "laundress", "stoker"):
        if m.state == "door_warning":
            lane(m.attack_lane, bone)
            pygame.draw.line(surface, dim, (m.attack_lane - 43, 430), (m.attack_lane + 43, 430), 1)
        elif m.state == "linen_warning":
            for x in (m.attack_lane, m.attack_lane2):
                pygame.draw.line(surface, dim, (x - 42, 104), (x - 35, 390), 2)
                pygame.draw.line(surface, bone, (x, 104), (x, 390), 1)
                pygame.draw.line(surface, dim, (x + 42, 104), (x + 35, 390), 2)
        elif m.state == "pressure_warning":
            lane(m.attack_lane, (184, 100, 66))
        elif m.state in ("slam", "sweep", "vent"):
            hazard(m.attack_rect, bone if m.state == "sweep" else red)
            if m.state == "vent":
                for dx in (-17, 0, 17):
                    pygame.draw.line(surface, (190, 111, 70), (m.attack_lane + dx, 440),
                                     (m.attack_lane + dx - 3, 330), 1)
    elif m.kind == "index_boss":
        if m.state in ("record_warning", "second_warning"):
            lane(m.attack_lane if m.state == "record_warning" else m.attack_lane2)
        elif m.state == "stamp":
            hazard(m.attack_rect)
    elif m.kind == "original":
        if m.state in ("record", "echo_warning"):
            for index, x in enumerate(m.echo_positions):
                lane(x, (132 + index * 18, 57, 79), y0=421, y1=452)
        elif m.state == "replay":
            hazard(m.attack_rect, (172, 67, 113))
    elif m.kind == "warden" and m.phase == 2 and m.aligned and m.cooldown < 20:
        pulse = 7 + int(3 * (0.5 + 0.5 * math.sin(frame * 0.55)))
        pygame.draw.circle(surface, red, (r.centerx, r.top + 22), pulse, 1)
        pygame.draw.line(surface, bone, (r.centerx - 4, r.top + 22),
                         (r.centerx + 4, r.top + 22), 1)


def draw_monster(surface, m, frame, player):
    if not getattr(m, "defeated", False):
        _draw_character_atmosphere(surface, m, frame)
    if m.kind in BOSS_MODEL_KINDS:
        _draw_boss_telegraph(surface, m, frame, player)
        art_h = clamp(int(max(m.size, m.rect.height) * 3.25), 220, 360)
        art_w = int(art_h * 0.58)
        art_rect = pygame.Rect(m.rect.centerx - art_w // 2, m.rect.bottom - art_h, art_w, art_h)
        _draw_animated_boss_model(surface, m.kind, art_rect, frame, getattr(m, "state", "idle"),
                                  _visual_phase(m))
    else:
        {"patroller": _patroller, "flyer": _flyer, "chaser": _chaser, "shooter": _shooter,
     "lurker": _lurker, "crawler": _crawler,
     "collector": _collector,
         "seamstress": _seamstress, "pressureman": _pressureman, "index": _index,
         "statue": _unmoored}.get(m.kind, _patroller)(surface, m, frame, player)
        _draw_mob_analog_finish(surface, m, frame, player)
    if getattr(m, "is_copy", False) and not m.defeated:
        # Designation 05 carries a steady registration echo; it no longer flashes every few frames.
        r = m.rect
        phase = _visual_phase(m)
        dx = 1 if math.sin(phase) >= 0 else -1
        pygame.draw.rect(surface, (75, 34, 39), r.inflate(3, 3).move(dx, 0), 1)
        pygame.draw.rect(surface, (35, 72, 77), r.inflate(1, 1).move(-dx, 0), 1)
        pygame.draw.line(surface, (190, 206, 214), (r.left - 2, r.centery), (r.left + 3, r.centery), 1)


def _draw_character_atmosphere(surface, m, frame):
    """Low-contrast bounced light anchors each hand-drawn character in the room."""
    r = m.rect
    colors = {
        "patroller": (116, 110, 129), "flyer": (83, 71, 108), "chaser": (104, 38, 48),
        "shooter": (54, 87, 72), "lurker": (115, 77, 48), "crawler": (91, 61, 57),
        "collector": (126, 91, 53), "seamstress": (115, 62, 68),
        "pressureman": (166, 89, 46), "index": (59, 112, 123),
        "statue": (123, 125, 119), "doorstalker": (117, 65, 45),
        "beamer": (52, 109, 127), "summoner": (132, 86, 67),
        "guardian": (128, 110, 75), "warden": (142, 39, 57),
        "secret_boss": (127, 105, 69), "guide_boss": (105, 43, 61),
        "porter": (142, 96, 43), "laundress": (120, 92, 98),
        "stoker": (179, 63, 31), "index_boss": (53, 120, 136), "original": (146, 45, 108),
    }
    color = colors.get(m.kind, (91, 65, 72))
    pulse = 0.5 + 0.5 * math.sin(frame * 0.035 + _visual_phase(m))
    radius = int(clamp(max(r.w, r.h) * (0.58 + pulse * 0.08), 16, 78))
    if getattr(m, "state", "") in ("warning", "windup", "telegraph", "appeal_warning", "record_warning",
                                     "door_warning", "linen_warning", "pressure_warning", "attack", "slam",
                                     "vent", "beam", "sentence", "replay"):
        color = mix(color, (207, 52, 48), 0.22)
        radius += 5
    add_glow(surface, r.centerx, r.centery, radius, color)
    if m.kind not in ("flyer", "shooter", "crawler"):
        shadow_w = max(14, int(r.w * 0.85))
        smooth_ellipse(surface, (5, 4, 7),
                       (r.centerx - shadow_w // 2, r.bottom - 3, shadow_w, max(4, r.h // 8)))


def _draw_animated_boss_model(surface, kind, rect, frame, state="idle", phase_offset=None):
    """Draw a tall, hand-built boss model with an animated silhouette and material details."""
    r = pygame.Rect(rect)
    if r.w <= 0 or r.h <= 0:
        return
    palettes = {
        "doorstalker": ((25, 17, 17), (113, 73, 48), (190, 145, 80)),
        "beamer": ((30, 31, 35), (102, 98, 85), (191, 57, 50)),
        "summoner": ((24, 20, 24), (101, 84, 66), (195, 160, 107)),
        "guardian": ((28, 27, 30), (109, 99, 80), (208, 182, 123)),
        "warden": ((27, 15, 23), (106, 45, 60), (205, 73, 84)),
        "secret_boss": ((18, 18, 22), (87, 83, 75), (177, 151, 104)),
        "guide_boss": ((17, 15, 20), (52, 45, 55), (191, 49, 69)),
        "porter": ((28, 24, 20), (112, 84, 52), (190, 152, 88)),
        "laundress": ((35, 30, 31), (130, 112, 108), (202, 182, 169)),
        "stoker": ((31, 20, 18), (116, 54, 39), (239, 112, 54)),
        "index_boss": ((21, 31, 34), (75, 106, 108), (163, 193, 184)),
        "original": ((17, 13, 22), (89, 45, 73), (206, 82, 139)),
    }
    shadow, hide, accent = palettes.get(kind, ((20, 18, 22), (90, 74, 68), (175, 130, 95)))
    if phase_offset is None:
        phase_offset = (sum((index + 1) * ord(char) for index, char in enumerate(kind)) % 997) / 997.0 * math.tau
    sx, sy = r.w / 100.0, r.h / 300.0
    settled = state in ("slam", "sentence", "replay", "vent", "strike")
    breath = math.sin(frame * 0.052 + phase_offset)
    bob = breath * (0.8 if settled else 2.0)
    sway = math.sin(frame * 0.038 + phase_offset) * (1.8 if settled else 3.2)

    def p(x, y):
        return int(r.centerx + x * sx), int(r.bottom - y * sy + bob)

    def poly(points, color, width=0):
        pts = [p(x, y) for x, y in points]
        smooth_polygon(surface, color, pts, max(1, int(width * min(sx, sy))) if width else 0)

    def line(points, color, width=2):
        pygame.draw.lines(surface, color, False, [p(x, y) for x, y in points],
                          max(1, int(width * min(sx, sy))))

    # A distinct silhouette per boss, with a low contact shadow to anchor its scale.
    pygame.draw.ellipse(surface, (5, 4, 7), (r.centerx - r.w // 3, r.bottom - 5, r.w * 2 // 3, 10))
    if kind == "doorstalker":
        body = [(-29, 0), (-25, 230), (-19, 283), (17, 283), (25, 230), (30, 0)]
        head = pygame.Rect(*p(-18, 286), max(2, int(36*sx)), max(2, int(50*sy)))
        seam_color = (77, 48, 39)
    elif kind == "beamer":
        body = [(-29, 0), (-25, 176), (-22, 230), (-33, 249), (-18, 263), (19, 263), (34, 245), (24, 225), (29, 0)]
        head = pygame.Rect(*p(-22, 270), max(2, int(44*sx)), max(2, int(45*sy)))
        seam_color = (131, 121, 100)
    elif kind == "summoner":
        body = [(-43, 0), (-34, 72), (-28, 191), (-18, 236), (-13, 264), (13, 264), (19, 236), (29, 191), (39, 0)]
        head = pygame.Rect(*p(-15, 269), max(2, int(30*sx)), max(2, int(42*sy)))
        seam_color = (162, 138, 98)
    elif kind == "guardian":
        body = [(-37, 0), (-31, 211), (-24, 260), (-28, 278), (0, 295), (28, 278), (24, 260), (31, 211), (37, 0)]
        head = pygame.Rect(*p(-25, 278), max(2, int(50*sx)), max(2, int(55*sy)))
        seam_color = (148, 132, 102)
    elif kind == "warden":
        body = [(-37, 0), (-25, 204), (-14, 252), (0, 273), (18, 253), (29, 204), (38, 0)]
        head = pygame.Rect(*p(-17, 276), max(2, int(34*sx)), max(2, int(48*sy)))
        seam_color = (155, 55, 72)
    elif kind == "secret_boss":
        body = [(-36, 0), (-30, 226), (-27, 261), (-18, 283), (18, 283), (27, 261), (30, 226), (36, 0)]
        head = pygame.Rect(*p(-25, 285), max(2, int(50*sx)), max(2, int(48*sy)))
        seam_color = (151, 134, 104)
    elif kind == "porter":
        body = [(-43, 0), (-40, 194), (-34, 233), (-24, 259), (24, 259), (34, 233), (40, 194), (43, 0)]
        head = pygame.Rect(*p(-17, 269), max(2, int(34*sx)), max(2, int(42*sy)))
        seam_color = (169, 129, 71)
    elif kind == "laundress":
        body = [(-22, 0), (-31, 97), (-27, 208), (-18, 249), (-10, 286), (10, 286), (18, 249), (28, 208), (31, 97), (21, 0)]
        head = pygame.Rect(*p(-14, 290), max(2, int(28*sx)), max(2, int(43*sy)))
        seam_color = (176, 158, 149)
    elif kind == "stoker":
        body = [(-29, 0), (-28, 179), (-23, 222), (-32, 252), (-20, 277), (-12, 252), (-4, 292), (4, 258), (17, 281), (21, 245), (31, 219), (27, 0)]
        head = pygame.Rect(*p(-14, 274), max(2, int(28*sx)), max(2, int(37*sy)))
        seam_color = (207, 83, 43)
    elif kind == "index_boss":
        body = [(-32, 0), (-26, 207), (-30, 230), (-24, 270), (24, 270), (30, 230), (25, 207), (32, 0)]
        head = pygame.Rect(*p(-27, 276), max(2, int(54*sx)), max(2, int(57*sy)))
        seam_color = (130, 169, 164)
    elif kind == "guide_boss":
        body = [(-27, 0), (-24, 185), (-20, 241), (-26, 267), (-18, 282), (0, 296),
                (18, 282), (26, 267), (20, 241), (24, 185), (28, 0)]
        head = pygame.Rect(*p(-20, 280), max(2, int(40*sx)), max(2, int(50*sy)))
        seam_color = (153, 52, 70)
    else:  # original
        body = [(-28, 0), (-25, 226), (-19, 259), (-23, 281), (0, 300), (23, 281), (19, 259), (25, 226), (29, 0)]
        head = pygame.Rect(*p(-20, 282), max(2, int(40*sx)), max(2, int(50*sy)))
        seam_color = (183, 65, 123)
    body = [(x + (sway if abs(x) < 25 else 0), y) for x, y in body]
    poly(body, shadow)
    poly(body, hide, 2.5)
    # Inset planes create shoulder, rib cage, and coat volume instead of a flat cutout.
    inner = [(-19, 222), (-13, 252), (-8, 263), (8, 263), (14, 250), (19, 222),
             (16, 131), (12, 75), (0, 57), (-13, 76), (-17, 136)]
    poly(inner, mix(hide, shadow, 0.34))
    line([(-18, 220), (-10, 209), (0, 215), (11, 207), (18, 219)], seam_color, 2)
    line([(-9, 203), (-3, 184), (2, 161), (-3, 135), (4, 109), (0, 76)],
         mix(seam_color, shadow, 0.25), 2)
    # Worn seams and broken stitch marks catch the room light as the body sways.
    for seam_y in (186, 154, 121, 88):
        offset = math.sin(frame * .04 + phase_offset + seam_y * 0.01) * 1.3
        line([(-14, seam_y), (-7 + offset, seam_y - 3), (2, seam_y), (13, seam_y - 4)],
             mix(seam_color, shadow, 0.45), 1)
    smooth_ellipse(surface, shadow, head)
    smooth_ellipse(surface, seam_color, head, max(1, int(3 * min(sx, sy))))

    # Shoulder and arm joints change pose during attack states instead of freezing as a portrait.
    anticipation = state in ("warning", "telegraph", "windup", "appeal_warning", "record_warning",
                             "door_warning", "linen_warning", "pressure_warning", "echo_warning")
    committed = state in ("slam", "sentence", "replay", "beam", "vent", "strike", "lunging", "dash")
    recoil = state in ("exposed", "stunned", "recoil", "recovery")
    lift = 20 if anticipation else -7 if recoil else 0
    strike = 30 if committed else 0
    for side in (-1, 1):
        shoulder = (side * 19, 225)
        elbow = (side * (31 + lift // 3 + (6 if committed else 0)),
                 170 + math.sin(frame * .055 + phase_offset + side * 1.4) * (7 if not settled else 2.5) + lift)
        wrist = (side * (25 + strike // 2 + (9 if committed and side == 1 else 0)), 78 + strike)
        line([shoulder, elbow, wrist], shadow, 9)
        line([shoulder, elbow, wrist], mix(hide, shadow, 0.32), 5)
        line([shoulder, elbow], mix(seam_color, hide, 0.25), 1)
        for finger in (-1, 0, 1):
            line([wrist, (wrist[0] + side * (7 + finger * 3), wrist[1] - 13 - abs(finger) * 3)], hide, 2)
        pygame.draw.circle(surface, seam_color, p(*elbow), max(2, int(4*sx)))

    # Uneven, jointed legs make the towering bodies feel able to advance, recoil, and lunge.
    gait = math.sin(frame * 0.095 + phase_offset) * 5 if state not in ("slam", "sentence", "replay") else 0
    for side in (-1, 1):
        hip = (side * 10, 54)
        knee = (side * (12 + gait * side), 27 + abs(gait) // 3)
        ankle = (side * (14 - gait * side), 7)
        line([hip, knee, ankle], shadow, 10)
        line([hip, knee, ankle], seam_color, 1)
        line([(ankle[0] - side * 7, 5), (ankle[0] + side * 6, 5)], hide, 3)

    # Face details, surface seams and hanging artifacts make the silhouette readable in darkness.
    head_c = head.center
    if kind == "beamer":
        pygame.draw.circle(surface, (8, 8, 10), head.center, max(3, int(14*sx)))
        pygame.draw.circle(surface, accent if state in ("telegraph", "beam") else seam_color,
                           head.center, max(2, int(8*sx)), max(1, int(2*sx)))
        for side, rot in ((-1, 1), (1, -1)):
            reel = p(side * 27, 286)
            pygame.draw.circle(surface, seam_color, reel, max(3, int(8*sx)), max(1, int(2*sx)))
            angle = frame * .08 * rot
            pygame.draw.line(surface, seam_color, reel,
                             (reel[0] + int(math.cos(angle)*6*sx), reel[1] + int(math.sin(angle)*6*sy)), 1)
    elif kind == "summoner":
        # The Counsel wears a ruined barrister's collar; the wig is a mass of tight curls,
        # while one sleeve ends in a hanging, gavel-shaped arm.
        smooth_ellipse(surface, (8, 6, 9), head.inflate(-int(8*sx), -int(10*sy)))
        for side in (-1, 1):
            for curl in range(3):
                cp = p(side * (18 + curl * 2), 293 - curl * 7)
                smooth_ellipse(surface, mix(hide, (162, 150, 135), 0.25),
                               (cp[0] - max(2, int(4*sx)), cp[1] - max(2, int(4*sy)),
                                max(4, int(8*sx)), max(4, int(8*sy))))
            smooth_ellipse(surface, accent, (p(side * 7 - 1, 291)[0], p(0, 291)[1],
                                               max(2, int(4*sx)), max(2, int(3*sy))))
        # Split lapels and a torn neck tab distinguish a court robe from the other long coats.
        poly([(-18, 246), (-8, 225), (0, 237), (-2, 201)], seam_color)
        poly([(18, 246), (8, 225), (0, 237), (2, 201)], mix(seam_color, hide, 0.25))
        line([(-5, 231), (0, 210), (5, 231)], (177, 165, 139), 2)
        # Gavel arm raises on a ruling and drops on the sentence.
        gavel_y = 92 + (18 if anticipation else -22 if committed else math.sin(frame * 0.052 + phase_offset) * 3)
        line([(20, 204), (31, 148), (34, gavel_y + 13)], shadow, 8)
        line([(20, 204), (31, 148), (34, gavel_y + 13)], seam_color, 3)
        line([(24, gavel_y + 13), (44, gavel_y + 13)], accent, 5)
        line([(39, gavel_y + 7), (39, gavel_y + 19)], accent, 3)
    elif kind == "guardian":
        for x in (-17, -7, 7, 17):
            line([(x, 274), (x, 233)], seam_color, 4)
        for y in (249, 263):
            line([(-22, y), (22, y)], seam_color, 2)
        for y in (285, 296, 307):
            pygame.draw.circle(surface, accent, p(0, y), max(1, int(2*sx)))
    elif kind == "warden":
        pygame.draw.ellipse(surface, (6, 4, 8), head.inflate(-int(8*sx), -int(8*sy)))
        eye_y = head.centery
        pygame.draw.line(surface, accent, (head.left + 4, eye_y), (head.right - 4, eye_y), max(1, int(3*sx)))
        for side in (-1, 1):
            line([(side*10, 280), (side*21, 298), (side*30, 286)], seam_color, 2)
        for y in (50, 82, 114):
            line([(-20, y), (0, y - 7), (20, y)], (68, 33, 45), 1)
    elif kind == "secret_boss":
        pygame.draw.rect(surface, (7, 8, 9), head.inflate(-int(8*sx), -int(8*sy)))
        pygame.draw.circle(surface, accent, head.center, max(2, int(5*sx)), 1)
        for y in (220, 184, 148):
            line([(-20, y), (19, y)], seam_color, 1)
        for side in (-1, 1):
            line([(side*27, 252), (side*37, 279), (side*28, 294)], seam_color, 2)
    elif kind == "porter":
        pygame.draw.ellipse(surface, (5, 5, 6), head.inflate(-int(8*sx), -int(10*sy)))
        line([(-21, 248), (0, 232), (21, 248)], accent, 3)
        for i in range(4):
            line([(27, 213 - i*13), (40 + (i%2)*3, 213 - i*13)], accent, 2)
            pygame.draw.circle(surface, accent, p(40 + (i%2)*3, 213 - i*13), max(1, int(3*sx)), 1)
    elif kind == "laundress":
        pygame.draw.ellipse(surface, (8, 7, 8), head.inflate(-int(9*sx), -int(9*sy)))
        line([(0, 286), (0, 247)], shadow, 4)
        for side in (-1, 1):
            line([(side*8, 219), (side*17, 104), (side*19, 23)], seam_color, 2)
        for y in (78, 129, 180):
            line([(-23, y), (23, y-4)], (77, 64, 65), 1)
    elif kind == "stoker":
        pygame.draw.ellipse(surface, (7, 5, 5), head.inflate(-int(7*sx), -int(9*sy)))
        core = accent if state in ("pressure_warning", "vent") else seam_color
        pygame.draw.ellipse(surface, core, pygame.Rect(head.centerx-int(5*sx), head.centery-int(11*sy),
                                                         max(2,int(10*sx)), max(2,int(20*sy))), 2)
        for i in range(5):
            x = -25 + i*12
            flame_y = 295 + math.sin(frame * .10 + phase_offset + i) * 3
            line([(x, 270), (x - 2, flame_y)], accent, 2)
    elif kind == "index_boss":
        for y in (286, 300, 314):
            line([(-19, y), (19, y)], seam_color, 2)
            pygame.draw.circle(surface, accent, p(17, y), max(1, int(2*sx)))
        pygame.draw.rect(surface, (7, 9, 11), head.inflate(-int(8*sx), -int(10*sy)), 1)
    elif kind == "original":
        pygame.draw.ellipse(surface, (4, 3, 7), head.inflate(-int(8*sx), -int(8*sy)))
        pygame.draw.line(surface, accent, (head.left+5, head.centery), (head.right-5, head.centery), max(1,int(3*sx)))
        for offset in (-16, -8, 8, 16):
            dx = math.sin(frame * .11 + phase_offset + offset) * 2
            pygame.draw.line(surface, (min(255, accent[0]+20), accent[1], accent[2]),
                             p(offset+dx, 212), p(offset-dx, 38), 1)
    elif kind == "guide_boss":
        # Familiar Guide: a closed hood and layered coat; the red fissures appear only
        # once the cutscene corruption begins or the fight reaches its attack pose.
        pygame.draw.ellipse(surface, (4, 4, 7), head.inflate(-int(7*sx), -int(8*sy)))
        hood_edge = (132, 116, 112) if state not in ("attack", "corrupted") else accent
        pygame.draw.arc(surface, hood_edge, head.inflate(-int(2*sx), -int(2*sy)), 0.15, math.pi - 0.15,
                        max(1, int(3*sx)))
        line([(-14, 238), (0, 214), (15, 238)], (107, 99, 100), 2)
        line([(-15, 177), (-4, 126), (-10, 64)], (71, 64, 72), 2)
        line([(15, 177), (4, 126), (10, 64)], (71, 64, 72), 2)
        for side in (-1, 1):
            line([(side*18, 224), (side*31, 171), (side*23, 102)], seam_color, 2)
        if state in ("attack", "corrupted"):
            for side in (-1, 1):
                line([(side*3, 281), (side*8, 265), (side*2, 247)], accent, 2)
            pygame.draw.line(surface, accent, (head.left + 6, head.centery),
                             (head.right - 5, head.centery + 2), max(1, int(2*sx)))
    else:  # doorstalker
        pygame.draw.ellipse(surface, (4, 4, 5), head.inflate(-int(8*sx), -int(11*sy)))
        pygame.draw.circle(surface, accent if state == "exposed" else seam_color,
                           (head.centerx, head.centery), max(2, int(3*sx)))
        for y in (195, 164, 133, 102, 71):
            line([(-20, y), (20, y + (y%2)*2)], (58, 39, 34), 1)

    # Sparse scratches, pinholes, and tape tears keep the clean geometry from reading as a toy.
    for i in range(7):
        sx0 = -18 + ((i * 13 + int(frame * .3)) % 37)
        sy0 = 72 + ((i * 31) % 145)
        scratch = mix(seam_color, hide, 0.62 if i % 2 else 0.28)
        line([(sx0, sy0), (sx0 + (i % 3) - 1, sy0 - 7 - i % 4)], scratch, 1)
    if frame % 17 < 2:
        tear_y = 98 + (frame * 7) % 145
        pygame.draw.line(surface, accent, p(-27, tear_y), p(25, tear_y + 2), 1)

    if state in ("slam", "sentence", "replay", "vent", "beam") and frame % 5 < 2:
        pygame.draw.line(surface, accent, p(-42, 222), p(42, 216), 2)


def _draw_mob_analog_finish(surface, m, frame, player):
    """Add restrained anatomy, material wear, and unnatural motion cues to regular mobs."""
    if m.defeated:
        return
    r = m.rect
    cx, cy = r.center
    visual_phase = _visual_phase(m)
    phase = (frame + int(visual_phase * 19)) % 36
    # Each common enemy gets a signature contour detail so the roster reads at a glance.
    if m.kind == "patroller":
        # The uniform seams are pulled off-register, like the body's old route is wearing through.
        pygame.draw.line(surface, (104, 99, 101), (cx - 8, r.y + 15), (cx, r.y + 20), 1)
        pygame.draw.line(surface, (104, 99, 101), (cx + 8, r.y + 15), (cx, r.y + 20), 1)
        pygame.draw.line(surface, (28, 27, 33), (cx - 5, r.y + 21), (cx - 7, r.bottom - 7), 1)
        pygame.draw.line(surface, (28, 27, 33), (cx + 4, r.y + 21), (cx + 7, r.bottom - 7), 1)
        if phase < 2:
            pygame.draw.line(surface, (222, 216, 208), (cx - 7, r.y + 7), (cx - 4, r.y + 8), 1)
    elif m.kind == "flyer":
        # A hanging body has a too-long spinal thread and thin, uneven arm silhouettes.
        sway = round(math.sin(frame * 0.04 + visual_phase) * 2.5)
        pygame.draw.line(surface, (75, 72, 86), (cx + sway, r.top + 1), (cx - sway, cy - 13), 1)
        for side in (-1, 1):
            pygame.draw.lines(surface, (66, 64, 77), False,
                              [(cx + side * 5, cy - 2), (cx + side * 14, cy + 5),
                               (cx + side * (19 + sway), cy + 16)], 1)
        if phase < 2:
            pygame.draw.line(surface, (175, 171, 183), (cx - 2, cy - 8), (cx + 2, cy - 8), 1)
    elif m.kind == "chaser":
        # Fine bone seams catch just enough light to make the folded posture legible.
        for offset in (-5, 0, 5):
            pygame.draw.line(surface, (61, 57, 66), (cx + offset, r.y + 18),
                             (cx + offset * 0.6, r.y + 29), 1)
        pygame.draw.line(surface, (73, 67, 76), (cx - 8, r.bottom - 4),
                         (cx - 12, r.bottom), 1)
    elif m.kind == "shooter":
        # Give the camera a battered casing, dented lens hood, and dangling cable.
        pygame.draw.rect(surface, (104, 98, 87), (r.x + 2, cy - 11, r.w - 4, 22), 1)
        pygame.draw.arc(surface, (139, 117, 91), (r.x + 3, cy - 12, r.w - 6, 24), 3.2, 6.1, 1)
        cable_x = cx + round(math.sin(frame * .04 + visual_phase) * 1.5)
        pygame.draw.lines(surface, (49, 45, 44), False,
                          [(r.right - 3, cy + 9), (r.right + 2, cy + 16),
                           (r.right - 1, cy + 20)], 1)
        pygame.draw.circle(surface, (158, 39, 37) if phase < 6 else (84, 30, 31),
                           (cable_x, cy - 10), 1)
    elif m.kind == "lurker":
        # Its door face catches a narrow strip of reflected light while the seam breathes.
        pygame.draw.line(surface, (133, 100, 70), (r.left + 4, r.top + 4),
                         (r.left + 4, r.bottom - 4), 1)
        pygame.draw.line(surface, (18, 13, 16), (r.centerx + 3, r.top + 8),
                         (r.centerx + 3, r.bottom - 8), 1)
    elif m.kind == "crawler":
        # Extra angular joints and a taut hanging filament make the spider silhouette clearer.
        for side in (-1, 1):
            pygame.draw.circle(surface, (93, 80, 79), (cx + side * 14, cy + 7), 2)
        filament_x = cx + round(math.sin(frame * .032 + visual_phase) * 2)
        pygame.draw.line(surface, (91, 82, 79), (filament_x, 0), (filament_x, r.top + 3), 1)
    elif m.kind == "collector":
        # Torn canvas stitches and reaching fingers separate it from a cute little cart.
        pygame.draw.line(surface, (151, 130, 108), (r.left + 7, r.top + 8),
                         (r.right - 8, r.top + 8), 1)
        for x in (r.left + 7, r.right - 8):
            pygame.draw.line(surface, (135, 106, 89), (x, r.bottom - 13),
                             (x - 2, r.bottom + 2), 1)
    elif m.kind == "seamstress":
        # Crooked shoulder silhouette and hand-like stitch marks on the dragging hem.
        sway = round(math.sin(frame * .04 + visual_phase) * 1.5)
        pygame.draw.line(surface, (114, 95, 94), (cx - 12, r.y + 17),
                         (cx - 19 + sway, r.y + 30), 2)
        pygame.draw.line(surface, (114, 95, 94), (cx + 12, r.y + 17),
                         (cx + 18 - sway, r.y + 31), 2)
        for x in (cx - 8, cx, cx + 8):
            pygame.draw.line(surface, (104, 49, 54), (x, r.bottom - 7), (x - 2, r.bottom - 2), 1)
    elif m.kind == "pressureman":
        # A brittle gauge-glass reflection that sharpens as its vent attack approaches.
        glow = (185, 106, 62) if m.state in ("warning", "vent") else (108, 84, 64)
        pygame.draw.line(surface, glow, (cx - 10, r.y + 8), (cx - 7, r.y + 30), 1)
        pygame.draw.line(surface, (45, 39, 36), (cx + 9, r.y + 13), (cx + 6, r.bottom - 3), 1)
    elif m.kind == "index":
        # Add a few misaligned drawer labels and a shadow seam to the filing-box creature.
        for i, yy in enumerate((r.y + 11, r.y + 21, r.y + 31)):
            pygame.draw.line(surface, (145, 125, 91), (cx - 3, yy), (cx + 2 + (i % 2), yy), 1)
        pygame.draw.line(surface, (18, 16, 18), (cx, r.y + 4), (cx + 1, r.bottom - 4), 1)
    elif m.kind == "statue":
        # Hairline cracks split its stone body and change contrast as the stare locks on.
        crack = (79, 79, 76) if not m.stare_frames else (205, 194, 164)
        pygame.draw.lines(surface, crack, False,
                          [(cx - 2, r.y + 10), (cx + 2, r.y + 16),
                           (cx - 1, r.y + 22), (cx + 3, r.y + 29)], 1)
    _draw_mob_attack_pose(surface, m, frame, player)


def _draw_mob_attack_pose(surface, m, frame, player):
    """Animate the threat itself: anticipation, committed attack, and recovery cues."""
    r = m.rect
    if r.w <= 0 or r.h <= 0:
        return
    cx, cy = r.center
    phase = _visual_phase(m)
    face = getattr(m, "direction", 1)
    if m.kind in ("chaser", "shooter", "lurker", "patroller"):
        face = 1 if player.centerx >= cx else -1
    danger = (174, 47, 48)
    bone = (155, 145, 132)

    def limb(points, color, width=2):
        pygame.draw.lines(surface, color, False, points, max(1, width))

    def pulse_radius(base=3, span=3):
        return round(base + (1 + math.sin(frame * 0.28 + phase)) * span / 2)

    kind = m.kind
    if kind == "patroller":
        # Its lunge is a short, readable shoulder-first reach when it gets close.
        close = abs(player.centerx - cx) < max(54, r.w + 18)
        if close:
            reach = 8 + round((1 + math.sin(frame * 0.24 + phase)) * 6)
            limb([(cx, cy - 2), (cx + face * 9, cy + 2),
                  (cx + face * (r.w // 2 + reach), cy + 7)], bone, 3)
            pygame.draw.circle(surface, danger, (cx + face * (r.w // 2 + reach), cy + 7), 2)
    elif kind == "chaser":
        if getattr(m, "awake", False):
            reach = 10 + round((1 + math.sin(frame * 0.32 + phase)) * 7)
            for side in (-1, 1):
                limb([(cx + side * 4, cy), (cx + face * 8, cy + side * 5),
                      (cx + face * (r.w // 2 + reach), cy + side * 8)],
                     danger if side == 1 else bone, 2)
            if abs(player.centerx - cx) < 54:
                pygame.draw.line(surface, danger, (cx + face * 8, cy - 2),
                                 (cx + face * (r.w // 2 + reach + 4), cy - 5), 1)
    elif kind == "shooter":
        cooldown = max(0, getattr(m, "cooldown", 0))
        interval = max(1, getattr(m, "fire_interval", 1))
        if getattr(m, "aligned", False):
            # Lens contracts during the final frames before a shot; the flash marks recoil.
            ready = max(0.0, min(1.0, 1.0 - cooldown / interval))
            radius = 2 + int(ready * 4)
            eye = (cx, cy - 2)
            pygame.draw.circle(surface, danger, eye, radius, 1)
            if cooldown < 10:
                charge = 0.42 + 0.58 * (0.5 + 0.5 * math.sin(frame * 0.35 + phase))
                pygame.draw.line(surface, mix((120, 80, 69), (239, 201, 158), charge), (cx + face * 8, cy - 2),
                                 (cx + face * (r.w // 2 + 9), cy - 2), 2)
        if getattr(m, "attack_flash", 0) > 0:
            pygame.draw.circle(surface, (238, 180, 112), (cx, cy - 2), 7, 2)
            pygame.draw.line(surface, (240, 194, 137), (cx + face * 8, cy - 2),
                             (cx + face * (r.w // 2 + 13), cy - 2), 2)
    elif kind == "flyer":
        state = getattr(m, "dive_state", "idle")
        if state == "warning":
            span = max(1, getattr(m, "dive_warning", 1))
            tuck = int(7 * (1 - min(1, span / 54)))
            for side in (-1, 1):
                limb([(cx + side * 5, cy), (cx + side * (r.w // 2 + 8), cy - 10 + tuck)],
                     bone, 2)
            warning_color = mix((106, 38, 43), danger, 0.42 + 0.3 * math.sin(frame * 0.22 + phase))
            pygame.draw.line(surface, warning_color, (cx - 8, r.bottom + 5),
                             (cx + 8, r.bottom + 5), 2)
        elif state == "diving":
            for side in (-1, 1):
                limb([(cx + side * 4, cy - 2), (cx + side * 12, cy + 10),
                      (cx + side * 17, cy + 17)], danger, 2)
    elif kind == "lurker":
        state = getattr(m, "state", "idle")
        if state in ("warning", "lunging"):
            width = 2 if state == "warning" else 4
            color = danger if state == "lunging" else bone
            seam_x = cx + face * (r.w // 2 - 2)
            spread = 4 + round((1 + math.sin(frame * 0.32 + phase)) * 4)
            pygame.draw.line(surface, color, (seam_x, cy - 10),
                             (seam_x + face * spread, cy), width)
            pygame.draw.line(surface, color, (seam_x, cy + 10),
                             (seam_x + face * spread, cy), width)
            if state == "lunging":
                pygame.draw.line(surface, danger, (seam_x, cy),
                                 (seam_x + face * 16, cy), 2)
    elif kind == "crawler":
        state = getattr(m, "state", "idle")
        if state == "warning":
            lift = round((1 + math.sin(frame * 0.29 + phase)) * 4)
            for side in (-1, 1):
                limb([(cx + side * 4, cy - 2), (cx + side * 12, cy - 10 - lift),
                      (cx + side * 20, cy - 18 - lift)], danger, 2)
            pygame.draw.line(surface, danger, (cx - 5, r.bottom + 3),
                             (cx + 5, r.bottom + 3), 2)
        elif state == "dropping":
            for side in (-1, 1):
                limb([(cx, cy - 4), (cx + side * 13, cy + 2),
                      (cx + side * 18, cy + 13)], danger, 2)
    elif kind in ("seamstress", "pressureman", "index"):
        state = getattr(m, "state", "idle")
        timer = max(0, getattr(m, "timer", 0))
        if state in ("warning", "sweep", "vent", "stamp"):
            windup = state == "warning"
            extension = 5 + round((1 + math.sin(frame * (0.24 if windup else 0.42) + phase)) * (5 if windup else 10))
            color = bone if windup else danger
            shoulder_y = r.y + 10
            if kind == "pressureman":
                # The pressure creature braces around its valve before venting.
                pygame.draw.circle(surface, color, (cx, cy), pulse_radius(4, 4), 1)
                pygame.draw.line(surface, danger if not windup else bone,
                                 (cx - 4, cy), (cx + 4, cy - extension), 2)
            elif kind == "index":
                # Drawer jaws open and stamp down over the remembered lane.
                mouth = extension + (8 if state == "stamp" else 0)
                pygame.draw.line(surface, color, (cx - 8, cy - 5), (cx + 8, cy - 5 - mouth), 2)
                pygame.draw.line(surface, color, (cx - 8, cy + 5), (cx + 8, cy + 5 + mouth), 2)
            else:
                target_x = int(getattr(m, "attack_x", player.centerx))
                drift = max(-14, min(14, target_x - cx))
                for side in (-1, 1):
                    limb([(cx + side * 5, shoulder_y),
                          (cx + drift // 2 + side * 10, cy + 2),
                          (cx + drift + side * extension, r.bottom - 2)], color, 2)
            if state != "warning":
                pygame.draw.line(surface, danger, (r.left - 6, r.bottom + 2),
                                 (r.right + 6, r.bottom + 2), 2)
    elif kind == "statue":
        if getattr(m, "stare_frames", 0) > 0:
            intensity = min(255, 90 + getattr(m, "stare_frames", 0) * 2)
            eye_color = (intensity, max(35, intensity // 4), max(35, intensity // 4))
            pygame.draw.line(surface, eye_color, (cx - 5, cy - 3), (cx + 5, cy - 3), 2)
            if math.sin(frame * 0.18 + phase) > -0.15:
                pygame.draw.line(surface, eye_color, (cx - 7, cy + 3), (cx + 7, cy + 3), 1)
    elif kind == "collector" and getattr(m, "carrying_coin", False):
        # The stolen coin is visibly clutched to its chest while it retreats.
        pygame.draw.circle(surface, (212, 173, 78), (cx, cy - 3), pulse_radius(2, 2))
        limb([(cx - 7, cy + 3), (cx - 2, cy - 1), (cx + 2, cy + 3)], bone, 2)


def draw_journal_model(surface, kind, rect, frame=0):
    """Draw a character model for the field journal, scaled to its portrait panel."""
    box = pygame.Rect(rect)
    cx, floor = box.centerx, box.bottom - 8
    scale = min(box.w / 220, box.h / 340)
    if kind in BOSS_MODEL_KINDS:
        h = max(1, int(box.h * .96))
        w = max(1, int(h * .58))
        model = pygame.Rect(cx - w // 2, floor - h, w, h)
        _draw_animated_boss_model(surface, kind, model, frame)
        return

    def p(dx, dy):
        return int(cx + dx * scale), int(floor - dy * scale)

    def line(points, color, width=2):
        pygame.draw.lines(surface, color, False, [p(x, y) for x, y in points], max(1, int(width * scale)))

    if kind == "guide":
        # A journal reconstruction of a voice assembled from many residents: one coat,
        # several misaligned neck and shoulder seams, and an erased listening face.
        silhouette = [p(-53, 0), p(-47, 214), p(-34, 274), p(-22, 316), p(24, 316),
                      p(43, 272), p(51, 0)]
        add_glow(surface, cx, floor - int(180 * scale), max(16, int(55 * scale)), (75, 34, 49))
        smooth_polygon(surface, (20, 18, 23), silhouette)
        smooth_polygon(surface, (114, 104, 101), silhouette, max(1, int(2 * scale)))
        smooth_ellipse(surface, (12, 11, 15), (*p(-20, 304), int(40 * scale), int(58 * scale)))
        face = pygame.Rect(p(-15, 289), (max(1, int(30 * scale)), max(1, int(44 * scale))))
        pygame.draw.rect(surface, (139, 130, 117), face, 1)
        for dy in (282, 263, 244, 225, 206, 187, 168, 149, 130):
            offset = int(math.sin(frame * .08 + dy) * 3)
            line([(-35 + offset, dy), (33 - offset, dy - 2)], (69, 65, 71), 1)
        for side in (-1, 1):
            line([(side * 17, 298), (side * 22, 264), (side * 15, 230),
                  (side * 27, 195), (side * 19, 162)], (152, 139, 124), 1)
        # A thin tape ribbon loops once around the torso, with no identifiable source face.
        wave = [(int(math.sin(i * .65 + frame * .04) * 30), 220 - i * 9) for i in range(12)]
        line(wave, (172, 69, 68), 1)
        for dx in (-8, 8):
            line([(dx, 278), (dx * 0.6, 273), (dx, 269)], (178, 170, 152), 1)
        return

    palettes = {
        "patroller": ((43, 41, 48), (176, 169, 158)), "flyer": ((25, 24, 35), (147, 141, 160)),
        "chaser": ((33, 29, 38), (164, 55, 56)), "shooter": ((45, 43, 42), (157, 47, 43)),
        "lurker": ((48, 37, 29), (173, 129, 80)), "crawler": ((29, 26, 34), (171, 62, 55)),
        "collector": ((47, 41, 35), (162, 127, 81)), "seamstress": ((51, 43, 45), (163, 130, 124)),
        "pressureman": ((48, 41, 35), (180, 116, 69)), "index": ((37, 41, 43), (146, 130, 96)),
        "statue": ((104, 102, 95), (194, 185, 160)),
    }
    dark, accent = palettes.get(kind, ((44, 38, 40), (155, 106, 94)))
    add_glow(surface, cx, floor - int(178 * scale), max(14, int(45 * scale)), accent)
    if kind == "lurker":
        cabinet = pygame.Rect(p(-52, 312), (int(104 * scale), int(290 * scale)))
        pygame.draw.rect(surface, dark, cabinet)
        pygame.draw.rect(surface, accent, cabinet, max(1, int(3 * scale)))
        pygame.draw.line(surface, (8, 7, 9), p(0, 308), p(0, 22), max(1, int(3 * scale)))
        pygame.draw.circle(surface, accent, p(-9, 164), max(1, int(4 * scale)), 1)
    elif kind == "crawler":
        smooth_ellipse(surface, dark, (p(-20, 180)[0], p(0, 180)[1], int(40 * scale), int(85 * scale)))
        smooth_ellipse(surface, dark, (p(-13, 256)[0], p(0, 256)[1], int(26 * scale), int(40 * scale)))
        for side in (-1, 1):
            for dy in (130, 158, 187, 215):
                line([(side * 13, dy), (side * 42, dy + 25), (side * 58, dy - 8)], accent, 2)
        for dx in (-6, 6):
            pygame.draw.circle(surface, accent, p(dx, 235), max(1, int(3 * scale)))
    elif kind == "shooter":
        pygame.draw.rect(surface, dark, pygame.Rect(p(-50, 255), (int(100 * scale), int(82 * scale))))
        pygame.draw.rect(surface, accent, pygame.Rect(p(-50, 255), (int(100 * scale), int(82 * scale))), 2)
        smooth_ellipse(surface, (10, 9, 12), (p(-25, 241)[0], p(0, 241)[1], int(50 * scale), int(50 * scale)))
        smooth_ellipse(surface, accent, (p(-18, 234)[0], p(0, 234)[1], int(36 * scale), int(36 * scale)), 2)
        for dx in (-38, 0, 38):
            line([(dx, 174), (dx * 1.3, 6)], dark, 4)
    elif kind == "collector":
        cart = pygame.Rect(p(-57, 180), (int(114 * scale), int(112 * scale)))
        pygame.draw.rect(surface, dark, cart, border_radius=max(1, int(5 * scale)))
        pygame.draw.rect(surface, accent, cart, max(1, int(2 * scale)), border_radius=max(1, int(5 * scale)))
        for dx in (-35, -12, 12, 35):
            line([(dx, 74), (dx + 5, 42), (dx + 1, 18)], accent, 2)
        for dx in (-38, 38):
            pygame.draw.circle(surface, (14, 13, 15), p(dx, 8), max(2, int(9 * scale)))
    elif kind == "flyer":
        for i in range(19):
            dy = 112 + i * 8
            half = int((6 + math.sin(i * .8) * 4) * scale)
            pygame.draw.line(surface, mix(dark, accent, (i % 5) / 9),
                             p(-half / scale, dy), p(half / scale, dy + (i % 3 - 1) * 3),
                             max(1, int(2 * scale)))
        line([(-8, 145), (-27, 94), (-16, 52)], accent, 2)
        line([(8, 145), (29, 88), (19, 45)], accent, 2)
    else:
        # Humanlike forms use bent limbs, a narrow torso, and a head offset from the spine.
        crouch = kind == "chaser"
        head_y = 254 if not crouch else 210
        smooth_ellipse(surface, dark, (*p(-18, head_y + 18), int(36 * scale), int(48 * scale)))
        body_points = [p(-30, 210), p(-23, 150), p(19, 156), p(32, 60), p(-31, 60)]
        smooth_polygon(surface, dark, body_points)
        smooth_polygon(surface, accent, body_points, max(1, int(scale)))
        if kind == "patroller":
            pygame.draw.line(surface, (9, 8, 11), p(-7, head_y + 37), p(8, head_y + 37), max(1, int(2 * scale)))
            line([(-18, 193), (-25, 138), (-20, 72)], accent, 1)
            line([(18, 193), (24, 131), (20, 72)], accent, 1)
        elif kind == "chaser":
            line([(-23, 163), (-41, 105), (-54, 51)], accent, 3)
            line([(21, 160), (42, 96), (55, 44)], dark, 4)
            pygame.draw.line(surface, accent, p(-8, head_y + 23), p(8, head_y + 23), max(1, int(3 * scale)))
        elif kind == "seamstress":
            for dx in (-20, -8, 8, 20):
                line([(dx, 185), (dx + (3 if dx < 0 else -3), 5)], accent, 1)
        elif kind == "pressureman":
            gauge = p(0, 208)
            pygame.draw.circle(surface, (12, 11, 13), gauge, max(3, int(16 * scale)))
            pygame.draw.circle(surface, accent, gauge, max(3, int(13 * scale)), 1)
            line([(0, 208), (10, 216)], accent, 2)
        elif kind == "index":
            for dy in (184, 153, 122):
                line([(-19, dy), (19, dy)], accent, 2)
        elif kind == "statue":
            for dx, dy in [(-10, 245), (8, 211), (-4, 177), (9, 142), (-7, 104)]:
                pygame.draw.circle(surface, (58, 57, 55), p(dx, dy), max(1, int(3 * scale)))
            line([(-8, 240), (5, 212), (-5, 180), (9, 150), (-4, 120)], (58, 57, 55), 2)
        else:
            line([(-17, 186), (-32, 111), (-36, 48)], dark, 4)
            line([(17, 186), (32, 111), (36, 48)], dark, 4)


def draw_charge_item(surface, rect, frame):
    """The charge: a small glowing cell with a bolt on it. Pick it up, then touch the presence."""
    pulse = 0.5 + 0.5 * math.sin(frame * 0.12)
    cx, cy = rect.centerx, rect.centery + int(math.sin(frame * 0.09) * 3)
    add_glow(surface, cx, cy, int(26 + 6 * pulse), (18, 40, 70))
    body = pygame.Rect(0, 0, 16, 22)
    body.center = (cx, cy)
    pygame.draw.rect(surface, (30, 60, 100), body, border_radius=3)
    pygame.draw.rect(surface, (140, 200, 255), body, 2, border_radius=3)
    pygame.draw.rect(surface, (140, 200, 255), (cx - 3, body.top - 3, 6, 3))
    bolt = [(cx + 2, cy - 8), (cx - 3, cy + 1), (cx, cy + 1), (cx - 2, cy + 8), (cx + 4, cy - 2), (cx + 1, cy - 2)]
    pygame.draw.polygon(surface, mix((200, 230, 255), (255, 255, 255), pulse), bolt)


def _unmoored(surface, m, frame, player):
    """THE UNMOORED: a stretched experimental body trapped inside a splitting stone shell."""
    if m.defeated:
        return
    r = m.rect
    cx, by = r.centerx, r.bottom
    phase_offset = _visual_phase(m)
    light = (152, 151, 143) if m.stare_frames == 0 else (187, 184, 169)
    stone = (79, 81, 83)
    shade = (35, 37, 41)
    tilt = math.sin(frame * 0.022 + phase_offset) * 0.8
    head = [(cx - 6 + tilt, by - 47), (cx - 4 + tilt, by - 53),
            (cx + 3 + tilt, by - 53), (cx + 7 + tilt, by - 47),
            (cx + 5 + tilt, by - 39), (cx - 3 + tilt, by - 38)]
    torso = [(cx - 3, by - 40), (cx + 5, by - 41), (cx + 7, by - 31),
             (cx + 6, by - 20), (cx + 9, by - 7), (cx + 5, by - 3),
             (cx - 7, by - 4), (cx - 10, by - 9), (cx - 6, by - 22), (cx - 8, by - 33)]
    smooth_polygon(surface, (21, 22, 25), [(x + 2, y + 1) for x, y in torso])
    smooth_polygon(surface, stone, torso)
    smooth_polygon(surface, light, [(cx - 4, by - 38), (cx + 1, by - 36),
                                     (cx + 1, by - 20), (cx - 4, by - 13), (cx - 7, by - 23)])
    smooth_polygon(surface, stone, head)
    smooth_polygon(surface, (37, 39, 42), [(cx + 1 + tilt, by - 51), (cx + 4 + tilt, by - 49),
                                            (cx + 3 + tilt, by - 43), (cx, by - 42)])
    # Arms hang past the knees with chipped, jointed hands.
    for side in (-1, 1):
        phase = math.sin(frame * 0.03 + phase_offset + side) * (1.1 if m.stare_frames == 0 else 0.3)
        shoulder = (cx + side * 5, by - 35)
        elbow = (cx + side * (9 + phase), by - 21)
        wrist = (cx + side * (11 + phase), by - 7)
        pygame.draw.lines(surface, shade, False, [shoulder, elbow, wrist], 5)
        pygame.draw.lines(surface, light, False, [shoulder, elbow, wrist], 2)
        for finger in (-1, 0, 1):
            pygame.draw.line(surface, stone, wrist,
                             (wrist[0] + side * finger * 2, wrist[1] + 5 + abs(finger)), 1)
        hip = (cx + side * 3, by - 9)
        knee = (cx + side * (5 + phase), by - 4)
        foot = (cx + side * (9 + phase), by)
        pygame.draw.lines(surface, shade, False, [hip, knee, foot], 4)
        pygame.draw.lines(surface, stone, False, [hip, knee, foot], 2)
    # A long branching fracture glows faintly when the statue is being watched down.
    crack = (105, 104, 98) if not m.stare_frames else (201, 194, 166)
    pygame.draw.lines(surface, crack, False,
                      [(cx - 2, by - 39), (cx + 2, by - 31), (cx - 1, by - 25),
                       (cx + 3, by - 18), (cx, by - 11)], 1)
    pygame.draw.line(surface, (21, 21, 24), (cx - 2, by - 49), (cx + 4, by - 48), 1)
    if m.stare_frames:
        pct = min(1.0, m.stare_frames / 180.0)
        bar = pygame.Rect(cx - 15, by - 52, 30, 4)
        pygame.draw.rect(surface, (24, 22, 25), bar)
        pygame.draw.rect(surface, (226, 220, 184), (bar.x, bar.y, int(bar.w * pct), bar.h))
        pygame.draw.rect(surface, (118, 111, 97), bar, 1)


def _beamer(surface, m, frame, player):
    """THE SIGNAL: a projector whose bright sweep marks the danger lane."""
    if m.defeated:
        return
    r = m.rect
    cx, cy = r.centerx, r.centery
    face = 1 if player.centerx >= cx else -1
    lit = m.state in ("telegraph", "beam", "exposed")
    pulse = 0.5 + 0.5 * math.sin(frame * (0.7 if m.state == "telegraph" else 0.22))
    add_glow(surface, cx + face * 18, cy, 48 if lit else 26,
             (72, 21, 23) if lit else (30, 31, 44))
    # Heavy tripod feet; the machine has a clear silhouette unlike a floating television.
    pygame.draw.line(surface, (54, 49, 48), (cx - 10, r.bottom - 5), (cx - 22, r.bottom + 12), 4)
    pygame.draw.line(surface, (54, 49, 48), (cx + 10, r.bottom - 5), (cx + 22, r.bottom + 12), 4)
    pygame.draw.line(surface, (69, 61, 54), (cx, r.bottom - 5), (cx, r.bottom + 15), 4)
    pygame.draw.line(surface, (23, 22, 25), (cx - 20, r.bottom + 13), (cx + 20, r.bottom + 13), 3)
    # Two exposed reels turn at different rates, as though one is winding the room backward.
    for side, radius in ((-1, 12), (1, 10)):
        rx, ry = cx + side * 17, r.top + 4
        pygame.draw.circle(surface, (58, 54, 53), (rx, ry), radius + 3)
        pygame.draw.circle(surface, (151, 134, 111), (rx, ry), radius, 2)
        pygame.draw.circle(surface, (15, 14, 18), (rx, ry), 3)
        for spoke in range(3):
            a = frame * (0.035 if side < 0 else -0.052) + spoke * math.tau / 3
            pygame.draw.line(surface, (118, 105, 91), (rx, ry),
                             (int(rx + math.cos(a) * (radius - 2)), int(ry + math.sin(a) * (radius - 2))), 1)
    pygame.draw.line(surface, (187, 164, 120), (cx - 7, r.top + 4), (cx + 8, r.top + 4), 2)
    pygame.draw.line(surface, (42, 39, 42), (cx - 17, r.top + 15), (cx + 15, r.top + 15), 5)
    casing = pygame.Rect(r.x - 5, r.y + 13, r.w + 10, r.h - 9)
    pygame.draw.polygon(surface, (71, 65, 62), [(casing.left + 5, casing.top), (casing.right - 5, casing.top),
                                                (casing.right, casing.bottom - 5), (casing.left, casing.bottom - 5)])
    pygame.draw.polygon(surface, (137, 123, 100), [(casing.left + 5, casing.top), (casing.right - 5, casing.top),
                                                   (casing.right, casing.bottom - 5), (casing.left, casing.bottom - 5)], 2)
    # Case screws, an embossed model number, and the square heat vents of an old projector.
    for bx in (casing.left + 5, casing.right - 5):
        for by in (casing.top + 5, casing.bottom - 8):
            pygame.draw.circle(surface, (192, 169, 125), (bx, by), 2)
            pygame.draw.line(surface, (38, 35, 36), (bx - 1, by), (bx + 1, by), 1)
    for vent in range(4):
        vx = cx - 12 + vent * 8
        pygame.draw.line(surface, (38, 36, 39), (vx, casing.bottom - 5), (vx + 3, casing.bottom - 2), 1)
    pygame.draw.rect(surface, (37, 34, 37), (cx - 8, casing.top + 24, 16, 5))
    for digit in range(3):
        pygame.draw.line(surface, (176, 55, 51), (cx - 5 + digit * 5, casing.top + 25),
                         (cx - 3 + digit * 5, casing.top + 27), 1)
    pygame.draw.rect(surface, (24, 22, 25), (cx - 13, casing.top + 6, 26, 15), border_radius=3)
    lens_x, lens_y = cx + face * 9, casing.top + 13
    lens_color = (236, 223, 180) if m.state == "exposed" else (184, 48, 50) if lit else (83, 93, 101)
    pygame.draw.circle(surface, (8, 8, 11), (lens_x, lens_y), 8)
    pygame.draw.circle(surface, lens_color, (lens_x, lens_y), 5, 2)
    pygame.draw.circle(surface, (235, 229, 204), (lens_x, lens_y), 2 if lit else 1)
    # Shutter leaves iris open in three uneven blades; the outer glass catches a cold highlight.
    for blade in range(3):
        a = frame * 0.025 + blade * math.tau / 3
        inner = (int(lens_x + math.cos(a) * 3), int(lens_y + math.sin(a) * 3))
        outer = (int(lens_x + math.cos(a + 0.7) * 7), int(lens_y + math.sin(a + 0.7) * 7))
        pygame.draw.line(surface, (52, 53, 59), inner, outer, 1)
    # A strip of celluloid leaks from the housing and winds around one leg.
    ribbon_y = casing.bottom - 5 + int(math.sin(frame * 0.08) * 3)
    pygame.draw.lines(surface, (153, 133, 94), False,
                      [(cx - 8, ribbon_y), (cx - 18, ribbon_y + 5), (cx - 14, r.bottom + 6),
                       (cx - 4, r.bottom + 11)], 2)
    for k in range(3):
        pygame.draw.circle(surface, (24, 22, 25), (cx - 14 + k * 3, ribbon_y + 4 + k * 2), 1)
    if m.state == "telegraph":
        target_y = max(24, min(H - 24, int(m.beam_y)))
        pygame.draw.line(surface, (170, 37, 39), (BEAM_SAFE_LANE, target_y),
                         (W - BEAM_SAFE_LANE, target_y), 2)
        pygame.draw.circle(surface, (225, 68, 61), (player.centerx, target_y), int(5 + pulse * 5), 1)
    elif m.state == "exposed":
        pygame.draw.circle(surface, (225, 220, 184), (lens_x, lens_y), 11 + int(pulse * 3), 1)
    beam = m.beam_rect
    if beam is not None:
        pygame.draw.rect(surface, (223, 219, 205), beam)
        for stripe in range(beam.left, beam.right, 17):
            offset = int((frame * 11 + stripe * 3) % 23)
            pygame.draw.line(surface, (62, 66, 71), (stripe + offset, beam.top),
                             (stripe + offset - 8, beam.bottom), 2)
        pygame.draw.line(surface, (255, 245, 220), (beam.left, beam.centery), (beam.right, beam.centery), 1)


def _summoner(surface, m, frame, player):
    """THE COUNSEL: a dead attorney whose verdict is aimed at the last place you stood."""
    if m.defeated:
        return
    r = m.rect
    cx, by = r.centerx, r.bottom
    edge = (156, 131, 92)
    pulse = 0.5 + 0.5 * math.sin(frame * 0.18)
    calling = m.state in ("warning", "appeal_warning")
    sentencing = m.state == "sentence"
    opened = m.state == "open"
    sway = int(math.sin(frame * 0.045) * 3)
    add_glow(surface, cx, r.top + 19, 34 if calling or opened else 23,
             (76, 25, 27) if calling else (46, 35, 45))
    # A court robe flares into a ragged hem; its collar and lapels frame a hollow face.
    pygame.draw.polygon(surface, (36, 32, 34), [(cx - 8 + sway, r.top + 16),
                                                (cx + 8 + sway, r.top + 16),
                                                (cx + 19, r.top + 36), (cx + 24, by - 5),
                                                (cx + 16, by), (cx - 16, by),
                                                (cx - 24, by - 5), (cx - 19, r.top + 36)])
    pygame.draw.lines(surface, edge, False,
                      [(cx - 18, by - 5), (cx - 13, r.top + 34), (cx - 6, r.top + 21),
                       (cx + 6, r.top + 21), (cx + 13, r.top + 34), (cx + 18, by - 5)], 2)
    pygame.draw.arc(surface, (24, 21, 24), (cx - 15, r.top + 24, 30, 34), 0, math.pi, 4)
    # Powdered wig curls, stiff collar points, and robe seams establish the dead lawyer silhouette.
    for side in (-1, 0, 1):
        pygame.draw.circle(surface, (187, 181, 165), (cx + side * 7, r.top + 1), 4)
        pygame.draw.circle(surface, (77, 72, 70), (cx + side * 7, r.top + 1), 4, 1)
    pygame.draw.polygon(surface, (210, 201, 181), [(cx - 10, r.top + 16), (cx, r.top + 22),
                                                   (cx - 4, r.top + 29), (cx - 15, r.top + 20)])
    pygame.draw.polygon(surface, (210, 201, 181), [(cx + 10, r.top + 16), (cx, r.top + 22),
                                                   (cx + 4, r.top + 29), (cx + 15, r.top + 20)])
    pygame.draw.line(surface, (115, 97, 80), (cx - 11, r.top + 29), (cx - 4, by - 7), 2)
    pygame.draw.line(surface, (115, 97, 80), (cx + 11, r.top + 29), (cx + 4, by - 7), 2)
    # Torn legal pages are stitched into the hem in place of the old bell ribs.
    for band_y in (r.top + 37, r.top + 47, r.top + 57):
        pygame.draw.line(surface, (101, 83, 67), (cx - 16, band_y), (cx + 16, band_y - 2), 1)
    for mark in range(5):
        mx = cx - 13 + mark * 6
        pygame.draw.line(surface, (163, 133, 94), (mx, r.top + 41), (mx + 2, r.top + 45), 1)
    # A shredded legal ribbon trails from the robe.
    cord_sway = int(math.sin(frame * 0.07) * 4)
    pygame.draw.lines(surface, (49, 39, 38), False,
                      [(cx + 20, r.top + 34), (cx + 28, r.top + 42 + cord_sway),
                       (cx + 25, r.top + 54), (cx + 33, r.top + 61 + cord_sway)], 2)
    pygame.draw.circle(surface, (164, 131, 87), (cx + 33, r.top + 61 + cord_sway), 3, 1)
    # The face is a black void beneath the wig; the red pinhole appears during recovery.
    mouth_r = 11 + int(pulse * 2) if calling else 8
    mouth_color = (193, 149, 98) if opened else edge
    pygame.draw.ellipse(surface, (23, 19, 21), (cx - mouth_r, r.top + 3, mouth_r * 2, 20))
    pygame.draw.ellipse(surface, mouth_color, (cx - mouth_r, r.top + 3, mouth_r * 2, 20), 2)
    pygame.draw.ellipse(surface, (7, 6, 9), (cx - mouth_r + 4, r.top + 8, mouth_r * 2 - 8, 10))
    if opened:
        pygame.draw.ellipse(surface, (225, 204, 165), (cx - 5, r.top + 10, 10, 7))
        pygame.draw.circle(surface, (15, 11, 13), (cx, r.top + 13), 2)
    else:
        for tooth in (-5, 0, 5):
            pygame.draw.line(surface, (153, 125, 94), (cx + tooth, r.top + 8), (cx + tooth, r.top + 12), 1)
    # The left arm holds cracked scales; the right arm lifts a judge's gavel to strike.
    for side in (-1, 1):
        shoulder = (cx + side * 13, r.top + 31)
        elbow = (cx + side * (28 + int(pulse * 3)), r.top + 15 + int(math.sin(frame * 0.18) * 3))
        pygame.draw.lines(surface, (40, 35, 37), False, [shoulder, elbow], 4)
        pygame.draw.circle(surface, edge, elbow, 4, 1)
    pygame.draw.line(surface, (182, 152, 103), (cx - 25, r.top + 8), (cx + 22, r.top + 8), 2)
    pygame.draw.line(surface, (182, 152, 103), (cx - 1, r.top + 5), (cx - 1, r.top + 18), 2)
    for side in (-1, 1):
        sx = cx + side * 18
        pygame.draw.line(surface, (156, 131, 92), (sx, r.top + 8), (sx, r.top + 17), 1)
        pygame.draw.arc(surface, (201, 174, 127), (sx - 7, r.top + 15, 14, 7), 0, math.pi, 1)
    gavel_x = int(m.verdict_x) if sentencing else cx + 23
    gavel_y = r.top + 19 if not sentencing else int(m.verdict_y - 55 + (14 - max(0, m.timer)) * 4)
    pygame.draw.line(surface, (104, 66, 43), (gavel_x - 11, gavel_y + 9), (gavel_x + 7, gavel_y - 9), 4)
    pygame.draw.rect(surface, (174, 138, 91), (gavel_x - 9, gavel_y - 14, 16, 8), border_radius=2)
    pygame.draw.rect(surface, (72, 51, 43), (gavel_x - 9, gavel_y - 14, 16, 8), 1, border_radius=2)
    # The red court seal marks your feet; its flash means the gavel is falling now.
    if m.state in ("warning", "sentence"):
        tx = int(m.verdict_x)
        ty = int(m.verdict_y)
        seal = pygame.Rect(tx - 54, ty - 8, 108, 16)
        seal_color = (238, 54, 50) if calling else (245, 220, 188)
        pygame.draw.ellipse(surface, (48, 12, 15), seal.inflate(8, 6))
        pygame.draw.ellipse(surface, seal_color, seal, 2 if calling else 4)
        pygame.draw.line(surface, seal_color, (tx - 33, ty), (tx + 33, ty), 1)
        pygame.draw.line(surface, seal_color, (tx, ty - 7), (tx, ty + 7), 1)
        if sentencing:
            pygame.draw.ellipse(surface, (242, 229, 198), seal.inflate(15, 12), 1)
    if m.state == "appeal_warning":
        dx, dy = player.centerx - cx, player.centery - (r.top + 18)
        distance = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / distance, dy / distance
        for offset in (-0.32, 0.0, 0.32):
            angle = math.atan2(uy, ux) + offset
            end = (int(cx + math.cos(angle) * 170),
                   int(r.top + 18 + math.sin(angle) * 170))
            pygame.draw.line(surface, (151, 48, 47), (cx, r.top + 18), end, 1)
            pygame.draw.circle(surface, (211, 73, 59), end, 4, 1)
    if opened:
        add_glow(surface, cx, r.top + 14, 27, (126, 97, 54))
        pygame.draw.ellipse(surface, (239, 218, 173), (cx - 7, r.top + 8, 14, 14), 2)


def _guardian(surface, m, frame, player):
    """THE GATE: a walking iron exit that slams down, sends waves, and opens."""
    if m.defeated:
        return
    r = m.rect
    cx = r.centerx
    charging = m.state == "windup"
    slamming = m.state == "slam"
    recoiling = m.state == "recoil"
    stunned = m.state == "stunned"
    shake = int(math.sin(frame * 1.4) * 3) if slamming else 0
    lift = 3 if m.state == "windup" and m.timer < 22 else 0
    top_y = r.top - lift + (7 if slamming else 0) + shake
    add_glow(surface, cx, r.centery, 36 if slamming or recoiling else 20,
             (91, 24, 22) if slamming or recoiling else (41, 40, 47))
    # Crown bars make it look like a gate first, creature second.
    pygame.draw.rect(surface, (28, 27, 31), (cx - 21, top_y + 8, 42, 42))
    pygame.draw.rect(surface, (111, 101, 91), (cx - 21, top_y + 8, 42, 42), 3)
    for bx in range(cx - 15, cx + 16, 8):
        pygame.draw.line(surface, (89, 84, 80), (bx, top_y + 10), (bx, top_y + 47), 3)
        pygame.draw.line(surface, (27, 25, 27), (bx + 2, top_y + 10), (bx + 2, top_y + 47), 1)
    lintel = [(cx - 25, top_y + 12), (cx - 18, top_y - 7), (cx - 8, top_y + 2),
              (cx, top_y - 12), (cx + 8, top_y + 2), (cx + 18, top_y - 7),
              (cx + 25, top_y + 12)]
    pygame.draw.lines(surface, (147, 132, 107), False, lintel, 4)
    pygame.draw.line(surface, (39, 35, 35), (cx - 25, top_y + 12), (cx + 25, top_y + 12), 5)
    # Three keyholes glow like a row of watching windows. Their direction follows the player.
    for i, yy in enumerate((top_y + 21, top_y + 32, top_y + 42)):
        color = (211, 56, 45) if (charging or slamming) and i == 1 else (180, 153, 104) if stunned else (88, 60, 52)
        pygame.draw.circle(surface, (7, 6, 8), (cx + (player.centerx > cx and 1 or -1) * (8 if i == 1 else 0), yy), 4)
        pygame.draw.circle(surface, color, (cx, yy - 1), 2)
        pygame.draw.polygon(surface, color, [(cx - 2, yy), (cx + 2, yy), (cx + 1, yy + 5), (cx - 1, yy + 5)])
    # The body is carried on six iron struts. They brace outward before the slam.
    for side in (-1, 1):
        shoulder = (cx + side * 17, top_y + 18)
        knee = (cx + side * (26 if slamming else 21), r.bottom - 9 + (shake if side < 0 else -shake))
        foot = (cx + side * (31 if slamming else 25), r.bottom - 2)
        pygame.draw.lines(surface, (37, 34, 35), False, [shoulder, knee, foot], 4)
        pygame.draw.circle(surface, (134, 112, 83), knee, 3)
        for spike in range(2):
            sx = cx + side * (20 + spike * 4)
            sy = top_y + 19 + spike * 12
            pygame.draw.polygon(surface, (158, 147, 125), [(sx, sy), (sx + side * 10, sy + 4), (sx, sy + 8)])
    # A top plate visibly springs open after the floor impact: that is the stomp window.
    seam = (222, 203, 159) if stunned else (57, 49, 43)
    pygame.draw.line(surface, seam, (cx - 17, top_y + 8), (cx - 12, top_y - (3 if stunned else 0)), 3)
    pygame.draw.line(surface, seam, (cx + 17, top_y + 8), (cx + 12, top_y - (3 if stunned else 0)), 3)
    # A numbered service plate, rivets, and the reserve spring distinguish its final assault.
    plate = pygame.Rect(cx - 12, top_y + 51, 24, 10)
    pygame.draw.rect(surface, (67, 59, 51), plate)
    pygame.draw.rect(surface, (154, 132, 99), plate, 1)
    for i in range(4):
        pygame.draw.line(surface, (196, 177, 139), (plate.left + 4 + i * 4, plate.top + 3),
                         (plate.left + 4 + i * 4, plate.bottom - 3), 1)
    for side in (-1, 1):
        pygame.draw.circle(surface, (174, 147, 103), (cx + side * 18, top_y + 31), 2)
    if getattr(m, "special_mode", False):
        spring = (226, 114, 65) if recoiling else (182, 134, 87)
        for coil in range(4):
            yy = top_y - 13 + coil * 4
            pygame.draw.line(surface, spring, (cx - 5 + (coil % 2) * 10, yy),
                             (cx + 5 - (coil % 2) * 10, yy + 3), 2)
        if recoiling:
            for arc in range(3):
                pygame.draw.arc(surface, (174, 71, 54),
                                pygame.Rect(cx - 35 - arc * 7, top_y - 18 - arc * 4,
                                            70 + arc * 14, 56 + arc * 8), 0.15, 2.95, 1)
    if charging:
        for n in range(3):
            pygame.draw.line(surface, (114, 46, 42), (cx - 32 - n * 8, r.bottom - 8),
                             (cx - 25 - n * 8, r.bottom - 8), 2)
    if stunned:
        add_glow(surface, cx, top_y + 2, 24, (76, 54, 34))
        pygame.draw.line(surface, (231, 211, 165), (cx - 10, top_y + 2), (cx + 10, top_y + 2), 2)


def _witness(surface, m, frame, player):
    """A sealed personnel file that learned to stand, stalk, and strike."""
    if m.defeated:
        return
    r = m.rect
    cx = r.centerx
    slam = m.state == "slam"
    open_state = m.state == "stunned"
    sway = int(math.sin(frame * 0.09) * 2)
    add_glow(surface, cx, r.centery, 38 if slam else 23, (63, 28, 34) if slam else (34, 38, 43))
    # A tall black coat hangs from a rectangular file cover, with loose paper edges for shoulders.
    coat = [(cx - 17, r.top + 20), (cx + 17, r.top + 20), (cx + 25, r.bottom - 4),
            (cx, r.bottom - 10), (cx - 25, r.bottom - 4)]
    pygame.draw.polygon(surface, (19, 18, 22), coat)
    pygame.draw.lines(surface, (112, 91, 76), True, coat, 2)
    pygame.draw.polygon(surface, (42, 39, 42), [(cx - 15, r.top + 5), (cx + 15, r.top + 5),
                                                (cx + 12, r.top + 31), (cx - 12, r.top + 31)])
    pygame.draw.rect(surface, (151, 128, 94), (cx - 18, r.top + 2, 36, 31), 2)
    # The face is a camera aperture; the shutter narrows when it winds up.
    eye_y = r.top + 17
    pygame.draw.circle(surface, (7, 8, 10), (cx, eye_y), 8)
    lens = (187, 47, 54) if slam else (116, 147, 154) if open_state else (84, 108, 111)
    pygame.draw.circle(surface, lens, (cx, eye_y), 4)
    pygame.draw.circle(surface, (9, 9, 12), (cx, eye_y), 2)
    if m.boss_hp > 4:
        pygame.draw.line(surface, (198, 172, 114), (cx - 11, eye_y - 11), (cx + 11, eye_y - 11), 2)
    if m.boss_hp > 2:
        pygame.draw.rect(surface, (134, 105, 74), (cx - 13, r.top + 39, 26, 17), 1)
    for side in (-1, 1):
        points = [(cx + side * 16, r.top + 24), (cx + side * 31, r.top + 16 + sway),
                  (cx + side * 22, r.top + 41), (cx + side * 34, r.top + 47),
                  (cx + side * 14, r.top + 48)]
        pygame.draw.polygon(surface, (174, 164, 143) if open_state else (91, 83, 77), points)
        pygame.draw.lines(surface, (184, 160, 117), True, points, 1)
    for side in (-1, 1):
        foot_y = r.bottom - 2 + (5 if slam else 0)
        pygame.draw.line(surface, (38, 35, 38), (cx + side * 8, r.bottom - 19),
                         (cx + side * 16, foot_y), 4)
        pygame.draw.circle(surface, (158, 54, 58) if slam else (125, 107, 82),
                           (cx + side * 16, foot_y), 3)


def _warden(surface, m, frame, player):
    """THE RECORD: a living index card that files each escape attempt as another face."""
    r = m.rect
    cx, cy = r.centerx, r.centery
    phase_offset = _visual_phase(m)
    # A rare, timed tape tear replaces the old coordinate-driven random jitter.
    glitch = math.sin(frame * 0.028 + phase_offset) > 0.985
    body = (16, 14, 20)
    # A broken timecode halo and sprocket holes mark it as the tape's clerk, not another humanoid.
    halo = pygame.Rect(cx - 33, cy - 36, 66, 66)
    halo_color = (174, 43, 50) if m.phase >= 3 else (88, 75, 90)
    for segment in range(4):
        start = frame * 0.008 + segment * math.pi / 2
        pygame.draw.arc(surface, halo_color, halo, start, start + 0.72, 2)
    for side in (-1, 1):
        for hole in range(4):
            hy = r.top + 22 + hole * 11
            pygame.draw.rect(surface, (91, 81, 91), (cx + side * 24 - 2, hy, 4, 3))
    # The coat is a stacked file: color tabs, paper edges, and a stamped case number.
    for tab, color in enumerate(((114, 74, 61), (95, 91, 112), (132, 103, 71))):
        ty = r.top + 24 + tab * 11
        pygame.draw.rect(surface, color, (r.left + 3, ty, 5, 7))
        pygame.draw.line(surface, (35, 29, 36), (r.left + 5, ty + 2), (r.left + 5, ty + 5), 1)
    pygame.draw.rect(surface, (74, 64, 71), (r.right - 8, r.top + 9, 5, 30), 1)
    for tick in range(4):
        pygame.draw.line(surface, (146, 67, 72), (r.right - 7, r.top + 14 + tick * 6),
                         (r.right - 4, r.top + 14 + tick * 6), 1)

    if m.phase == 1:
        face = 1 if m.direction >= 0 else -1
        sway = math.sin(frame * 0.1) * 3
        add_glow(surface, cx + face * 3, r.top + 8, 16, (30, 10, 10))
        coat_points = [(cx - 20, r.bottom), (cx - 17, r.top + 25), (cx - 16 + sway, r.top + 18),
                       (cx - 8 + sway, r.top + 12), (cx + 1 + sway, r.top + 19),
                       (cx + 14 + sway, r.top + 14), (cx + 17 + sway, r.top + 24), (cx + 20, r.bottom)]
        pygame.draw.polygon(surface, body, coat_points)
        pygame.draw.lines(surface, (57, 51, 61), False, coat_points[1:-1], 2)
        pygame.draw.line(surface, (73, 67, 74), (cx + sway, r.top + 23), (cx + sway, r.bottom - 5), 1)
        pygame.draw.rect(surface, (63, 57, 67), (cx - 15, r.top - 5, 30, 23))
        pygame.draw.rect(surface, (160, 143, 118), (cx - 15, r.top - 5, 30, 23), 1)
        pygame.draw.line(surface, (9, 8, 12), (cx - 10, r.top + 1), (cx + 10, r.top + 1), 2)
        pygame.draw.line(surface, (9, 8, 12), (cx - 10, r.top + 6), (cx + 10, r.top + 6), 2)
        pygame.draw.rect(surface, (137, 35, 41), (cx - 3, r.top + 9, 6, 2))
        scan = int(frame * 1.3) % 26
        pygame.draw.line(surface, mix(body, (0, 0, 0), 0.3), (cx - 13, r.top - 4 + scan), (cx + 13, r.top - 4 + scan), 1)
        pygame.draw.circle(surface, (220, 42, 42), (cx + face * 2, r.top + 10), 2)

    elif m.phase == 2:
        charging = m.aligned and m.cooldown < 20
        add_glow(surface, cx, cy, 38 if charging else 25, (70, 14, 14) if charging else (30, 20, 50))
        # The outline remains visible even when the rest of the body breaks into tape lines.
        silhouette = [(cx - 20, r.bottom), (cx - 15, r.top + 20), (cx - 9, r.top + 11),
                      (cx + 8, r.top + 11), (cx + 17, r.top + 23), (cx + 20, r.bottom)]
        pygame.draw.lines(surface, (78, 67, 85), False, silhouette, 2)
        rows = 15
        for i in range(rows):
            t = i / (rows - 1)
            y = r.top + t * r.h
            tear = math.sin(frame * 0.2 + i * 1.1) * 4
            w = (22 - abs(t - 0.5) * 24)
            col = mix(body, (210, 115, 125) if m.aligned else (175, 170, 205),
                      0.48 + 0.28 * math.sin(frame * 0.1 + i))
            pygame.draw.line(surface, col, (cx - w + tear, y), (cx + w + tear, y), 3 if i % 4 == 0 else 2)
        for side in (-1, 1):
            shoulder = (cx + side * 15, r.top + 22)
            hand = (cx + side * 27 + int(math.sin(frame * 0.13) * 3), r.top + 38)
            pygame.draw.line(surface, (112, 99, 128), shoulder, hand, 2)
            pygame.draw.line(surface, (112, 99, 128), hand, (hand[0] + side * 5, hand[1] + 7), 1)
        lens = (230, 60, 60) if charging else (150, 150, 200)
        pygame.draw.circle(surface, (34, 31, 43), (cx, cy), 13, 2)
        pygame.draw.circle(surface, lens, (cx, cy), 8, 2)
        pygame.draw.circle(surface, (8, 7, 12), (cx, cy), 4)
        for side in (-1, 1):
            pygame.draw.line(surface, lens, (cx + side * 12, cy), (cx + side * 18, cy), 1)
        # A few separated fragments orbit its lens instead of a plain static oval.
        for bit in range(4):
            a = frame * 0.035 + bit * math.pi / 2
            bx = cx + math.cos(a) * 25
            by = cy + math.sin(a) * 25
            pygame.draw.rect(surface, (109, 92, 130), (int(bx), int(by), 3, 2))

    else:  # phase 3: chasing
        face = getattr(m, "face", 1)
        lean = face * 10
        add_glow(surface, cx + lean, cy, 25, (60, 10, 10))
        pygame.draw.polygon(surface, body, [(cx - 22, r.bottom), (cx + 22, r.bottom), (cx + 18 + lean, r.top + 14), (cx - 18 + lean, r.top + 14)])
        pygame.draw.polygon(surface, (25, 21, 28), [(cx - 22, r.top + 19), (cx - 11 + lean, r.top + 9),
                                                      (cx + 6 + lean, r.top + 13), (cx + 20 + lean, r.top + 25),
                                                      (cx + 17, r.bottom - 4), (cx - 20, r.bottom - 1)])
        pygame.draw.line(surface, (93, 45, 52), (cx + lean, r.top + 20), (cx + lean, r.bottom - 7), 2)
        for i in range(5):
            tx = cx - face * (14 + i * 7)
            pygame.draw.line(surface, mix(body, (190, 40, 40), 0.5 - i * 0.08), (tx, r.top + 10), (tx + lean * 0.3, r.bottom - 6), 3)
        pygame.draw.ellipse(surface, mix(body, (40, 10, 10), 0.5), (cx - 14 + lean, r.top - 6, 28, 26))
        pygame.draw.polygon(surface, (5, 5, 8), [(cx - 9 + lean, r.top + 1), (cx + 8 + lean, r.top),
                                                  (cx + 10 + lean, r.top + 12), (cx - 8 + lean, r.top + 12)])
        pygame.draw.rect(surface, (5, 4, 8), (cx - 13 + lean, r.top - 3, 26, 19))
        pygame.draw.rect(surface, (124, 106, 121), (cx - 13 + lean, r.top - 3, 26, 19), 1)
        for code in range(3):
            pygame.draw.line(surface, (197, 174, 151), (cx - 9 + lean, r.top + code * 5),
                             (cx + 9 + lean, r.top + code * 5), 1)
        pygame.draw.circle(surface, (235, 40, 40), (cx + face * 5 + lean, r.top + 6), 3)
        if m.exposed_timer > 0:
            pygame.draw.ellipse(surface, (218, 224, 214),
                                (cx + lean - 13, cy - 8, 26, 17), 1)
        # Pursuit tears loose strips of signed paper from its coat.
        if m.phase_timer < 50:
            for strip in range(3):
                sx = cx - face * (20 + strip * 6)
                flutter = int(math.sin(frame * 0.23 + strip) * 4)
                pygame.draw.polygon(surface, (164, 143, 127),
                                    [(sx, r.bottom - 17), (sx + 5, r.bottom - 14),
                                     (sx + 2 + flutter, r.bottom + 3), (sx - 3, r.bottom - 1)])
                pygame.draw.line(surface, (91, 53, 60), (sx, r.bottom - 10), (sx + 2, r.bottom - 7), 1)

    if glitch:
        dx = -2 if math.sin(phase_offset * 3) < 0 else 2
        pygame.draw.line(surface, (220, 50, 50), (r.left + dx, cy), (r.right + dx, cy), 1)
        pygame.draw.line(surface, (50, 190, 230), (r.left - dx, cy + 4), (r.right - dx, cy + 4), 1)


def draw_boss_door(surface, rect, state, frame):
    """A plain door-frame set into the wall. state: 'idle', 'telegraph' (about to activate) or 'manifest'
    (the figure has just stepped through). Purely scenery -- the game handles collisions separately."""
    pygame.draw.rect(surface, (20, 18, 24), rect.inflate(10, 10))
    if state == "telegraph":
        pulse = 0.5 + 0.5 * math.sin(frame * 0.6)
        pygame.draw.rect(surface, mix((60, 20, 20), (200, 40, 40), pulse), rect.inflate(10, 10), 3)
        add_glow(surface, rect.centerx, rect.centery, int(30 + 20 * pulse), (55, 10, 10))
    elif state == "manifest":
        add_glow(surface, rect.centerx, rect.centery, 50, (70, 65, 60))
        pygame.draw.rect(surface, (235, 230, 220), rect)
    pygame.draw.rect(surface, (7, 6, 9), rect)
    pygame.draw.rect(surface, (40, 36, 44), rect, 2)
    pygame.draw.line(surface, (40, 36, 44), (rect.centerx, rect.top), (rect.centerx, rect.bottom), 1)


def _doorstalker(surface, m, frame, player):
    """THE GLITCH: a door panel that reappears for a second targeted rush."""
    r = m.rect
    if m.state not in ("manifest", "exposed"):
        return
    cx, top, bot = r.centerx, r.top, r.bottom
    moving = m.state == "manifest"
    lean = int(m.dash_dir * (7 + 2 * math.sin(frame * 0.8))) if moving else 0
    body = (24, 17, 18)
    # A broken doorframe hangs behind its body, so the silhouette reads as architecture.
    pygame.draw.lines(surface, (74, 56, 51), False,
                      [(cx - 18, bot), (cx - 18, top + 7), (cx - 11, top - 8),
                       (cx + 11, top - 8), (cx + 18, top + 7), (cx + 18, bot)], 3)
    pygame.draw.polygon(surface, body, [(cx - 11 + lean, bot), (cx + 11 + lean, bot),
                                        (cx + 9 + lean, top + 10), (cx + 7 + lean, top),
                                        (cx - 8 + lean, top + 2)])
    # Scored timber grain, a splintered repair seam, and mismatched old varnish.
    for i in range(5):
        gy = top + 38 + i * 5
        pygame.draw.line(surface, (47, 32, 31), (cx - 7 + lean, gy), (cx + 7 + lean, gy + (i % 2)), 1)
    pygame.draw.line(surface, (91, 62, 49), (cx - 3 + lean, top + 31), (cx - 1 + lean, bot - 8), 1)
    pygame.draw.polygon(surface, (58, 42, 38), [(cx + 4 + lean, top + 25), (cx + 8 + lean, top + 28),
                                                (cx + 6 + lean, top + 37)], 1)
    for bolt_y in (top + 7, bot - 9):
        pygame.draw.circle(surface, (173, 133, 78), (cx + lean, bolt_y), 2)
        pygame.draw.line(surface, (45, 32, 29), (cx + lean - 1, bolt_y), (cx + lean + 1, bolt_y), 1)
    pygame.draw.polygon(surface, (54, 35, 33), [(cx - 7 + lean, top + 15),
                                                (cx + 7 + lean, top + 15),
                                                (cx + 8 + lean, bot - 7), (cx - 8 + lean, bot - 7)], 1)
    # The keyhole is vertical and much too deep; a little brass glint is the only eye.
    pygame.draw.circle(surface, (4, 4, 6), (cx + lean, top + 15), 5)
    pygame.draw.polygon(surface, (4, 4, 6), [(cx + lean - 3, top + 17),
                                             (cx + lean + 3, top + 17),
                                             (cx + lean + 2, top + 28),
                                             (cx + lean - 2, top + 28)])
    pygame.draw.circle(surface, (181, 139, 79) if m.state == "exposed" else (111, 66, 53),
                       (cx + lean, top + 14), 2)
    # Hinges work like elbows. During the dash the arms lag behind; on a miss they hang open.
    lag = -m.dash_dir * 8 if moving else 0
    for side in (-1, 1):
        shoulder = (cx + side * 8 + lean, top + 25)
        elbow = (cx + side * 15 + lag, top + 34 + int(math.sin(frame * 0.18 + side) * 2))
        wrist = (cx + side * 10 + lag, bot - 2)
        pygame.draw.lines(surface, (38, 29, 29), False, [shoulder, elbow, wrist], 4)
        pygame.draw.circle(surface, (135, 103, 76), elbow, 3)
        pygame.draw.rect(surface, (134, 94, 66), (elbow[0] - 3, elbow[1] - 2, 6, 4))
        for finger in (-1, 0, 1):
            pygame.draw.line(surface, (42, 31, 31), wrist,
                             (wrist[0] + side * (5 + finger * 2), wrist[1] + 5 + abs(finger) * 2), 1)
    for i in range(3):
        pygame.draw.circle(surface, (122, 99, 75), (cx - 7 + lean, top + 35 + i * 11), 1)
    if moving:
        for i in range(1, 4):
            tx = cx - m.dash_dir * (i * 10)
            pygame.draw.line(surface, (47, 38, 39), (tx, top + 6), (tx, bot - 4), max(1, 4 - i))
    if m.state == "exposed":
        pulse = int(110 + 80 * (0.5 + 0.5 * math.sin(frame * 0.3)))
        pygame.draw.line(surface, (pulse, 174, 125), (cx + lean, top + 30), (cx + lean, bot - 7), 2)


def _glitch_offset(surface, poly, frame, seed, color, chance=0.10):
    """Keep the copy-registration detail stable instead of blinking on and off."""
    dx = 1 if math.sin(seed) >= 0 else -1
    pygame.draw.polygon(surface, mix(color, (167, 65, 64), 0.23),
                        [(x + dx, y) for x, y in poly], 1)
    pygame.draw.polygon(surface, mix(color, (68, 119, 129), 0.18),
                        [(x - dx, y) for x, y in poly], 1)


def _patroller(surface, m, frame, player):
    """THE REPEATER: a compact uniformed figure whose limbs follow a steady, human gait."""
    r = m.rect
    face = 1 if m.direction >= 0 else -1
    phase = _visual_phase(m)
    step = math.sin(frame * 0.105 + phase)
    cx = r.centerx
    top_y = r.y - 5 + math.sin(frame * 0.055 + phase) * 0.7
    body = (49, 49, 57)
    hem = step * 2.0
    # Broad, slumped shoulders and a boxy service coat give this shape a different
    # read from the player's tapered field coat, even at small gameplay scale.
    torso = [(cx - 4, r.bottom - 2), (cx - 13, r.bottom - 1),
             (cx - 14 + hem, top_y + 23), (cx - 12, top_y + 15),
             (cx - 6, top_y + 11), (cx + 6, top_y + 12),
             (cx + 13 - hem, top_y + 19), (cx + 12, top_y + 26),
             (cx + 8, r.bottom - 1), (cx + 3, r.bottom - 2),
             (cx + 2, r.bottom - 9), (cx - 2, r.bottom - 9)]
    smooth_polygon(surface, (24, 25, 31), [(x + 2, y + 1) for x, y in torso])
    smooth_polygon(surface, body, torso)
    smooth_polygon(surface, (77, 78, 84), [(cx - 9, top_y + 17), (cx - 4, top_y + 14),
                                             (cx - 5, r.bottom - 10), (cx - 10 + hem, r.bottom - 4)])
    _glitch_offset(surface, torso, frame, phase, body)
    pygame.draw.lines(surface, (27, 28, 34), False,
                      [(cx - 9, top_y + 24), (cx - 8 + step * 3, top_y + 31),
                       (cx - 8 + step * 5, r.bottom - 3)], 3)
    pygame.draw.lines(surface, (27, 28, 34), False,
                      [(cx + 8, top_y + 25), (cx + 7 - step * 3, top_y + 32),
                       (cx + 8 - step * 5, r.bottom - 3)], 3)
    # The blank face is a narrow, chalk-pale mask under the collar, not a round head.
    head_c = (181, 179, 174)
    smooth_polygon(surface, (27, 27, 33), [(cx - 6, top_y + 7), (cx - 5, top_y - 1),
                                             (cx + 3, top_y - 5), (cx + 7, top_y + 2),
                                             (cx + 5, top_y + 11), (cx - 2, top_y + 12)])
    smooth_polygon(surface, head_c, [(cx - 4, top_y + 5), (cx - 3, top_y),
                                      (cx + 3, top_y - 2), (cx + 5, top_y + 3),
                                      (cx + 3, top_y + 9), (cx - 2, top_y + 10)])
    pygame.draw.line(surface, (93, 89, 91), (cx - 2, top_y + 2), (cx + 3, top_y + 7), 1)
    distance = math.hypot(player.centerx - cx, player.centery - (top_y + 6)) if player else 999
    if distance < 190 or (frame // 5 + int(phase * 13)) % 120 < 4:
        gaze = -1 if player and player.centerx < cx else 1
        pygame.draw.line(surface, (17, 16, 21), (cx - 2, top_y + 4), (cx + 2, top_y + 4), 2)
        pygame.draw.circle(surface, (222, 210, 188), (cx + gaze, top_y + 4), 1)
    pygame.draw.lines(surface, (105, 99, 94), False,
                      [(cx - 11, top_y + 16), (cx, top_y + 20), (cx + 10, top_y + 17)], 1)
    pygame.draw.line(surface, (112, 94, 71), (cx + face * 5, top_y + 25),
                     (cx + face * 7, top_y + 29), 2)


def _flyer(surface, m, frame, player):
    """THE FALL: a drowned figure suspended by an impossibly thin strip of film."""
    r = m.rect
    cx, cy = r.centerx, r.centery
    phase = _visual_phase(m)
    wail_level = clamp((getattr(m, "wail_cooldown", 0) - 560) / 40.0, 0.0, 1.0)
    if getattr(m, "dive_state", "idle") == "warning":
        wail_level = max(wail_level, 0.7)
    sway = math.sin(frame * 0.042 + phase) * (1.25 + 1.15 * wail_level)
    add_glow(surface, cx, cy, 21 + round(8 * wail_level), (43, 32, 48))
    pygame.draw.line(surface, (104, 97, 105), (cx, r.top - 28), (cx + sway, cy - 18), 1)
    outer = [(cx - 4 + sway, cy - 19), (cx + 5 + sway, cy - 17),
             (cx + 11 + sway, cy - 8), (cx + 8 + sway, cy + 5),
             (cx + 15 + sway, cy + 28), (cx + 5 + sway, cy + 22),
             (cx + 1 + sway, cy + 12), (cx - 5 + sway, cy + 30),
             (cx - 12 + sway, cy + 34), (cx - 7 + sway, cy + 8),
             (cx - 13 + sway, cy - 3), (cx - 8 + sway, cy - 15)]
    smooth_polygon(surface, (19, 18, 27), [(x + 2, y + 2) for x, y in outer])
    smooth_polygon(surface, (51, 49, 61), outer)
    smooth_polygon(surface, (115, 109, 117), [(cx - 3 + sway, cy - 16),
                      (cx + 3 + sway, cy - 14), (cx + 7 + sway, cy - 6),
                      (cx + 2 + sway, cy + 3), (cx - 4 + sway, cy - 2)])
    # Water-heavy veil and arm tendrils drift independently of the torso.
    for side in (-1, 1):
        drag = math.sin(frame * 0.065 + phase + side * 0.8) * 3
        pygame.draw.lines(surface, (34, 32, 42), False,
                          [(cx + side * 7 + sway, cy - 3), (cx + side * 15 + drag, cy + 7),
                           (cx + side * 11 + drag, cy + 19), (cx + side * 19 + drag, cy + 31)], 3)
        pygame.draw.lines(surface, (87, 82, 93), False,
                          [(cx + side * 7 + sway, cy + 1), (cx + side * 13 + drag, cy + 10),
                           (cx + side * 10 + drag, cy + 18)], 1)
    smooth_ellipse(surface, (7, 7, 12), (cx - 5 + int(sway), cy - 11, 11, 13))
    eye = mix((145, 139, 148), (207, 76, 73), wail_level)
    smooth_ellipse(surface, eye, (cx - 2 + int(sway), cy - 5, 2, 3))
    # Two quiet, stable tape scars keep its broadcast identity without strobing.
    tear = mix((73, 65, 78), (133, 63, 71), 0.42 + 0.16 * math.sin(frame * 0.045 + phase))
    pygame.draw.line(surface, tear, (cx - 11, cy - 9), (cx + 8, cy - 8), 1)
    pygame.draw.line(surface, tear, (cx - 8, cy + 13), (cx + 12, cy + 12), 1)
    if getattr(m, "dive_state", "idle") == "warning":
        progress = 1.0 - clamp(getattr(m, "dive_warning", 54) / 54.0, 0.0, 1.0)
        red = int(105 + 140 * progress)
        for i in range(1 + int(progress * 4)):
            yy = cy + 21 + i * 4
            half = 10 + i * 3 + int(progress * 7)
            pygame.draw.line(surface, (red, 25, 42), (cx - half, yy), (cx + half, yy), 1 + int(progress * 2))
        for side in (-1, 1):
            length = 5 + int(progress * 9)
            pygame.draw.line(surface, (red, 45, 55), (cx + side * 25, cy + 43),
                             (cx + side * (25 - length), cy + 43 - length), 2)


def _chaser(surface, m, frame, player):
    """DESIGNATION 03. A crouched human test subject that unfolds through a continuous pose blend."""
    r = m.rect
    face = getattr(m, "face", 1)
    phase = _visual_phase(m)
    cx, by = r.centerx, r.bottom
    col = (31, 29, 37)
    edge = (91, 86, 99)
    progress = clamp(getattr(m, "wake_progress", 1.0 if m.awake else 0.0), 0.0, 1.0)
    eased = progress * progress * (3.0 - 2.0 * progress)
    twitch = 0.65 if (frame // 130 + int(phase * 9)) % 55 == 0 else 0.0

    def blend(a, b):
        return a + (b - a) * eased

    # Matching vertices let the collapsed silhouette unfold continuously instead
    # of popping from a curled drawing to an unrelated standing drawing.
    folded = [(cx - 14, by - 3), (cx - 16, r.y + 24 - twitch),
              (cx - 10, r.y + 14 - twitch), (cx - 2, r.y + 11 - twitch),
              (cx + 10, r.y + 19 - twitch), (cx + 15, r.y + 32),
              (cx + 9, by - 2), (cx + 1, by - 8)]
    upright = [(cx - 9, by - 2), (cx - 8, r.y + 20), (cx - 7, r.y + 8),
               (cx - 2, r.y + 3), (cx + 5, r.y + 5), (cx + 9, r.y + 18),
               (cx + 10, by - 2), (cx + 2, by - 5)]
    body = [(blend(a[0], b[0]), blend(a[1], b[1])) for a, b in zip(folded, upright)]
    pygame.draw.ellipse(surface, (12, 11, 16), (cx - 18, by - 5, 36, 8))
    smooth_polygon(surface, (20, 19, 25), [(x + 2, y + 1) for x, y in body])
    smooth_polygon(surface, col, body)
    pygame.draw.lines(surface, edge, False,
                      [(round(blend(cx - 12, cx - 7)), round(blend(r.y + 23 - twitch, r.y + 9))),
                       (round(blend(cx - 1, cx - 4)), round(blend(r.y + 19 - twitch, r.y + 16))),
                       (round(blend(cx + 11, cx + 3)), round(blend(r.y + 28, r.y + 25))),
                       (round(blend(cx + 7, cx + 4)), round(blend(by - 7, by - 6)))], 1)

    # Head rises and shifts sideways while the neck stretches; the red seam appears late.
    head_y = round(blend(r.y + 15, r.y - 24))
    head_x = round(blend(cx, cx - face * 8))
    neck_end = (head_x, head_y + 7)
    neck_start = (round(blend(cx, cx + face * 2)), round(blend(r.y + 18, r.y + 5)))
    pygame.draw.line(surface, edge, neck_start, neck_end, max(1, round(2 + eased)))
    head_w = round(blend(15, 18))
    head_h = round(blend(19, 18))
    head_box = pygame.Rect(head_x - head_w // 2, head_y - head_h // 2, head_w, head_h)
    smooth_ellipse(surface, (24, 21, 28), head_box)
    smooth_ellipse(surface, (6, 5, 8), head_box.inflate(-head_w // 3, -head_h // 2))
    eye_strength = int(48 + 158 * eased)
    pygame.draw.line(surface, (eye_strength, 27, 31), (head_x - 4, head_y), (head_x + 4, head_y), 2)

    # Arms begin wrapped around the knees and slowly drag open as it stands.
    for side, near in ((-1, True), (1, False)):
        shoulder = (round(blend(cx + side * 8, cx + side * 5)),
                    round(blend(r.y + 19, r.y + 7)))
        elbow = (round(blend(cx + side * 5, cx + side * (17 if near else 13))),
                 round(blend(r.y + 28, r.y + (13 if near else 18))))
        wrist = (round(blend(cx + side * 11, cx + side * (24 if near else 20))),
                 round(blend(by - 7, by - (1 if near else 6))))
        arm_width = max(2, round(4 - eased))
        pygame.draw.lines(surface, (18, 17, 23), False, [shoulder, elbow, wrist], arm_width + 2)
        pygame.draw.lines(surface, col, False, [shoulder, elbow, wrist], arm_width)
        pygame.draw.circle(surface, edge, wrist, 2)

    # Bent legs settle into a planted stance; the adjustment remains small and readable.
    for side in (-1, 1):
        hip = (round(blend(cx + side * 5, cx + side * 3)), round(blend(by - 8, by - 9)))
        knee = (round(blend(cx + side * 10, cx + side * 6)), round(blend(by - 4, by - 4)))
        foot = (round(blend(cx + side * 14, cx + side * 10)), by - 1)
        pygame.draw.lines(surface, (19, 18, 24), False, [hip, knee, foot], 4)
        pygame.draw.line(surface, edge, knee, foot, 1)

    for k in range(3):
        t = (frame * 0.012 + k * 0.33) % 1.0
        zx, zy = cx + 12 + t * 10, r.y - 6 - t * 22
        smooth_ellipse(surface, mix((0, 0, 0), (140, 130, 150), 1 - t),
                       (int(zx), int(zy), 3, 3))
    if eased > 0.45:
        add_glow(surface, head_x, head_y, 10 + int(4 * eased), (55, 6, 6))


def _shooter(surface, m, frame, player):
    """DESIGNATION 04. A camera on a tripod. Its monitor shows a live, slightly delayed feed of
    whoever is standing in front of it. The red light means it is recording. It always means that."""
    r = m.rect
    cx, cy = r.centerx, r.centery - 2
    phase = _visual_phase(m)
    tremor = math.sin(frame * 0.032 + phase) * (1.15 if m.aligned else 0.35)
    pygame.draw.lines(surface, (17, 18, 21), False,
                      [(cx, cy + 10), (cx - 3, cy + 20), (cx - 10, r.bottom)], 4)
    pygame.draw.lines(surface, (58, 57, 57), False,
                      [(cx, cy + 10), (cx - 3, cy + 20), (cx - 10, r.bottom)], 1)
    pygame.draw.lines(surface, (17, 18, 21), False,
                      [(cx, cy + 10), (cx + 3, cy + 20), (cx + 10, r.bottom)], 4)
    pygame.draw.lines(surface, (58, 57, 57), False,
                      [(cx, cy + 10), (cx + 3, cy + 20), (cx + 10, r.bottom)], 1)
    pygame.draw.line(surface, (35, 34, 37), (cx, cy + 10), (cx + tremor, r.bottom), 2)
    charging = m.aligned and m.cooldown < 25
    if m.aligned:
        add_glow(surface, cx, cy, 30 if charging else 20, (60, 8, 8) if charging else (10, 10, 10))
    case = [(r.x + 3, cy - 13), (r.x + r.w - 8, cy - 15), (r.right, cy - 8),
            (r.right - 2, cy + 10), (r.x + 7, cy + 14), (r.x, cy + 7), (r.x + 1, cy - 7)]
    smooth_polygon(surface, (15, 17, 20), [(x + 2, y + 2) for x, y in case])
    smooth_polygon(surface, (48, 48, 52), case)
    pygame.draw.lines(surface, (114, 105, 91), True, case, 1)
    screen_r = pygame.Rect(r.x + 4, cy - 9, r.w - 8, 18)
    pygame.draw.rect(surface, (7, 21, 17), screen_r)
    pygame.draw.rect(surface, (88, 91, 80), screen_r, 1)
    px = player.centerx - r.x
    silh = clamp(px * screen_r.w / 800, 2, screen_r.w - 2)
    sy = clamp((player.centery / 500) * screen_r.h, 2, screen_r.h - 2)
    # Its tiny green monitor shows the player's live position, not a generic scan bar.
    pygame.draw.line(surface, (28, 94, 56), (screen_r.x + 2, screen_r.y + sy), (screen_r.right - 2, screen_r.y + sy), 1)
    smooth_ellipse(surface, (72, 205, 115), (screen_r.x + silh - 2, screen_r.y + sy - 3, 4, 6))
    pygame.draw.circle(surface, (12, 20, 15), (screen_r.centerx, screen_r.centery), 2, 1)
    if (frame + int(phase * 41)) % 48 < 3:
        ny = screen_r.y + ((frame * 3 + int(phase * 23)) % max(1, screen_r.h - 2)) + 1
        pygame.draw.line(surface, (140, 255, 170), (screen_r.x, ny), (screen_r.right, ny), 1)
    rec_on = (frame // 15) % 2 == 0
    if charging or rec_on:
        pygame.draw.circle(surface, (230, 30, 30), (r.right - 3, cy - 10), 3)
    if (frame + int(phase * 37)) % 280 < 3:                     # a slow mechanical blink of the lens cover
        pygame.draw.rect(surface, (30, 30, 34), screen_r)


# ------------------------------------------------------------------
# jumpscares
# ------------------------------------------------------------------
def _draw_boss_cutscene(surface, kind, frame, big=True):
    """A short, boss-specific reveal: establish the room motif, unveil the towering figure,
    then finish on its attack language instead of freezing on a stock face."""
    surface.fill((4, 4, 7))
    frame = max(0, int(frame))
    if kind == "guide_boss":
        _draw_guide_boss_cutscene(surface, frame)
        return
    colors = {
        "doorstalker": ((83, 53, 42), (174, 126, 78)), "beamer": ((35, 58, 70), (103, 178, 195)),
        "summoner": ((71, 49, 43), (183, 143, 92)), "guardian": ((51, 48, 44), (159, 135, 92)),
        "warden": ((56, 28, 41), (179, 62, 78)), "secret_boss": ((57, 50, 43), (188, 158, 102)),
        "guide_boss": ((27, 21, 28), (190, 51, 71)),
        "porter": ((63, 47, 31), (181, 136, 73)), "laundress": ((68, 60, 59), (177, 158, 149)),
        "stoker": ((76, 31, 19), (224, 95, 48)), "index_boss": ((31, 54, 61), (122, 181, 191)),
        "original": ((67, 28, 53), (195, 79, 132)),
    }
    dark, accent = colors.get(kind, ((50, 35, 39), (155, 91, 79)))
    # Brief room-specific framing before the portrait enters, rather than a hard cut to a face.
    pulse = 0.5 + 0.5 * math.sin(frame * 0.62)
    if kind == "doorstalker":
        gap = max(2, 92 - frame * 5)
        for side in (-1, 1):
            x = 400 + side * (gap // 2)
            pygame.draw.rect(surface, (15, 12, 13), (x - 104, 26, 208, H - 26))
            pygame.draw.line(surface, accent, (x, 26), (x, H), 2)
    elif kind == "beamer":
        y = 84 + (frame * 19) % 330
        pygame.draw.line(surface, accent, (0, y), (W, y), 2 + (frame % 3 == 0))
        for x in range(-40, W + 40, 55):
            pygame.draw.line(surface, (29, 64, 76), (400, 60), (x, H), 1)
    elif kind == "summoner":
        for i in range(8):
            x = (i * 113 + frame * (i % 3 - 1) * 3) % W
            y = (i * 67 + frame * 7) % H
            pygame.draw.rect(surface, (154, 129, 99), (x, y, 30, 2), 1)
        pygame.draw.line(surface, accent, (90, 106), (710, 106), 2)
    elif kind in ("guardian", "secret_boss"):
        for x in range(95, W, 42):
            pygame.draw.line(surface, (91, 81, 66), (x, 30), (x, H), 2)
        pygame.draw.arc(surface, accent, (165, 28, 470, 440), 0, math.pi, 2)
    elif kind == "warden":
        for y in range(65, H, 48):
            shift = int(math.sin(frame * .13 + y) * 18)
            pygame.draw.line(surface, (91, 40, 58), (20 + shift, y), (780 - shift, y), 1)
        pygame.draw.rect(surface, accent, (400 - int(pulse * 18), 55, 2, H - 55))
    elif kind in ("porter", "laundress"):
        for i, x in enumerate((120, 400, 680)):
            shift = int(math.sin(frame * .3 + i) * 8)
            pygame.draw.rect(surface, (22, 18, 19), (x - 63 + shift, 44, 126, H - 44))
            pygame.draw.rect(surface, accent, (x - 63 + shift, 44, 126, H - 44), 2)
            if kind == "laundress":
                pygame.draw.line(surface, (136, 118, 112), (x - 45, 60), (x - 50 + shift, H), 2)
    elif kind == "stoker":
        for x in (155, 400, 645):
            pygame.draw.rect(surface, (43, 22, 19), (x - 50, H - 52, 100, 30))
            for dx in range(-35, 36, 14):
                h = 14 + int(9 * pulse)
                pygame.draw.line(surface, accent, (x + dx, H - 22), (x + dx - 3, H - 22 - h), 2)
    elif kind == "index_boss":
        for x in (75, 220, 365, 510, 655):
            pygame.draw.rect(surface, (20, 35, 39), (x, 44, 70, H - 44))
            pygame.draw.rect(surface, (67, 106, 114), (x, 44, 70, H - 44), 1)
    else:  # original: the image is repeatedly a few pixels out of register.
        for dx in (-18, -8, 8, 18):
            pygame.draw.rect(surface, (dark[0] + 23, dark[1], dark[2] + 16),
                             (18 + dx, 45, W - 36, H - 70), 1)

    # Reveal as a full body looming up from below, then let its signature attack cut across it.
    h = 492 if big else 330
    w = int(h * .70)
    travel = min(1.0, frame / (12 if big else 9))
    y = int(H + 26 - travel * (h + 26))
    x = (W - w) // 2 + int(math.sin(frame * .8) * (8 if frame > 10 else 2))
    if frame < 5:
        pygame.draw.polygon(surface, (4, 3, 5),
                            [(W // 2 - 80, H), (W // 2 - 18, 55), (W // 2 + 15, 48),
                             (W // 2 + 82, H)])
        if frame % 2 == 0:
            pygame.draw.line(surface, accent, (W // 2 - 80, H - 36), (W // 2 + 80, H - 36), 2)
    model = pygame.Rect(x, y, w, h)
    pose = "attack" if frame >= 13 else "idle"
    _draw_animated_boss_model(surface, kind, model, frame, pose)
    if frame % 6 in (0, 1):
        pygame.draw.rect(surface, mix(dark, accent, 0.35), model.move(-5, 0), 1)

    if frame >= 13:
        strength = min(1.0, (frame - 12) / 5)
        if kind in ("beamer", "warden"):
            yy = 116 + (frame * 23) % 284
            pygame.draw.line(surface, accent, (0, yy), (W, yy), 1 + int(strength * 3))
        elif kind in ("doorstalker", "porter"):
            pygame.draw.rect(surface, accent, (0, H - 76, W, 2))
            pygame.draw.rect(surface, (23, 14, 15), (int(pulse * 18), 0, W - int(pulse * 36), H), 2)
        elif kind in ("summoner", "index_boss"):
            for i in range(5):
                yy = (frame * 13 + i * 91) % H
                pygame.draw.line(surface, accent, (0, yy), (W, yy), 1)
        elif kind in ("guardian", "secret_boss"):
            for side in (-1, 1):
                pygame.draw.line(surface, accent, (W // 2, H - 5),
                                 (W // 2 + side * (100 + frame * 7), H - 5), 2)
        elif kind == "laundress":
            for xx in (140, 660):
                pygame.draw.line(surface, accent, (xx, 0), (xx + int(math.sin(frame) * 14), H), 2)
        elif kind == "stoker":
            add_glow(surface, W // 2, H - 65, 48 + int(18 * pulse), accent)
        elif kind == "original":
            pygame.draw.rect(surface, accent, (0, H // 2 + int(math.sin(frame) * 15), W, 2))
    for i in range(2 + (frame % 3)):
        yy = (frame * (i + 3) * 7 + i * 83) % H
        pygame.draw.line(surface, (dark[0] + 34, dark[1] + 18, dark[2] + 15),
                         (0, yy), (W, yy), 1)


def _draw_guide_boss_cutscene(surface, frame):
    """A short animated archive confrontation: the Original breaks the Guide, then the Guide turns."""
    surface.fill((5, 4, 8))
    # A record chamber recedes in stacked shelves, all drawn from lines rather than a still.
    for y in (66, 150, 238, 326, 414):
        pygame.draw.line(surface, (47, 37, 42), (0, y), (W, y), 2)
        for x in range(28, W, 68):
            shift = int(math.sin(frame * .04 + x) * 2)
            pygame.draw.rect(surface, (18, 15, 20), (x + shift, y - 48, 45, 45))
            pygame.draw.rect(surface, (62, 47, 51), (x + shift, y - 48, 45, 45), 1)
    pygame.draw.rect(surface, (15, 12, 16), (0, 446, W, 54))
    pygame.draw.line(surface, (104, 70, 62), (0, 446), (W, 446), 2)
    phase = min(4, frame // 42)
    guide_x = 590 - min(90, frame // 3) if frame > 44 else 590
    original_x = 190 + min(165, max(0, frame - 28) * 2) if frame < 120 else 355
    original_h, guide_h = 350, 380
    original_rect = pygame.Rect(original_x - 92, 446 - original_h, 184, original_h)
    guide_rect = pygame.Rect(guide_x - 94, 446 - guide_h, 188, guide_h)
    if frame < 154:
        _draw_animated_boss_model(surface, "original", original_rect, frame, "attack" if phase >= 1 else "idle")
        _draw_animated_boss_model(surface, "guide_boss", guide_rect, frame, "idle")
        if 48 <= frame < 112:
            beam_y = 218 + int(math.sin(frame * .24) * 18)
            col = (170, 54, 100) if frame % 4 else (239, 198, 174)
            pygame.draw.line(surface, col, (original_x + 25, beam_y), (guide_x - 55, beam_y - 26), 4)
            for i in range(4):
                x = original_x + 35 + i * 48
                y = beam_y - 4 - i * 6
                pygame.draw.line(surface, (119, 55, 79), (x, y - 13), (x + 18, y + 13), 2)
        if 112 <= frame < 154:
            pygame.draw.line(surface, (194, 57, 76), (guide_x - 40, 220), (guide_x + 35, 282), 4)
            pygame.draw.line(surface, (194, 57, 76), (guide_x + 35, 220), (guide_x - 40, 282), 4)
    else:
        # Guide buckles, then rises with the same hood but a broken voice-line glowing through it.
        fall = max(0, 206 - (frame - 154) * 3) if frame < 191 else 0
        guide_rect.y += fall
        if frame < 193:
            _draw_animated_boss_model(surface, "guide_boss", guide_rect, frame, "idle")
        else:
            corrupt = frame - 193
            guide_rect = pygame.Rect(305, 446 - min(420, 230 + corrupt * 7), 190, min(420, 230 + corrupt * 7))
            _draw_animated_boss_model(surface, "guide_boss", guide_rect, frame, "corrupted")
            for idx in range(5):
                y = (frame * 17 + idx * 83) % H
                pygame.draw.line(surface, (133, 28, 50), (0, y), (W, y + int(math.sin(frame*.3+idx)*3)), 1)
        if frame < 193:
            _draw_animated_boss_model(surface, "original", original_rect, frame, "attack")
        else:
            # The Original is erased from the scene as the corrupted Guide turns toward us.
            for dx in range(0, 170, 18):
                y = 110 + ((frame * 11 + dx * 3) % 270)
                pygame.draw.line(surface, (99, 45, 73), (original_x - 80 + dx, y),
                                 (original_x - 45 + dx, y), 2)
    if frame > 212:
        pulse = (frame - 212) * 5
        edge = min(90, pulse)
        pygame.draw.rect(surface, (55, 7, 15), (0, 0, edge, H))
        pygame.draw.rect(surface, (55, 7, 15), (W - edge, 0, edge, H))
        pygame.draw.line(surface, (166, 30, 48), (0, 28 + frame % 90), (W, 24 + frame % 90), 1)


def _draw_mob_cutscene(surface, kind, frame, big=True):
    """Short, motif-led first reveal for each ordinary enemy."""
    surface.fill((4, 4, 7))
    frame = max(0, int(frame))
    palette = {
        "patroller": ((58, 56, 64), (188, 180, 164)), "flyer": ((20, 20, 32), (145, 141, 161)),
        "chaser": ((26, 23, 32), (156, 57, 59)), "shooter": ((31, 32, 35), (160, 49, 42)),
        "lurker": ((45, 34, 27), (173, 129, 80)), "crawler": ((22, 21, 27), (177, 58, 51)),
        "collector": ((44, 39, 35), (173, 134, 81)), "seamstress": ((48, 40, 43), (166, 133, 128)),
        "pressureman": ((46, 39, 33), (194, 125, 71)), "index": ((33, 37, 39), (153, 132, 91)),
        "statue": ((75, 75, 72), (202, 194, 167)),
    }
    dark, accent = palette.get(kind, ((35, 30, 34), (170, 117, 92)))
    pulse = 0.5 + 0.5 * math.sin(frame * .65)
    if kind in ("patroller", "chaser", "statue", "seamstress"):
        pygame.draw.rect(surface, (16, 13, 16), (250, 34, 300, H - 34))
        pygame.draw.rect(surface, accent, (250, 34, 300, H - 34), 2)
        if kind == "statue":
            for x in (268, 532):
                pygame.draw.line(surface, (92, 91, 83), (x, 50), (x, H), 3)
    elif kind in ("flyer", "crawler"):
        pygame.draw.line(surface, (73, 67, 75), (400, 0), (400, 107), 1)
        for side in (-1, 1):
            pygame.draw.line(surface, (67, 61, 69), (400, 94), (400 + side * (250 + frame * 3), 154), 1)
    else:
        for x in (105, 400, 695):
            pygame.draw.rect(surface, (23, 19, 20), (x - 47, 80, 94, H - 80))
            pygame.draw.rect(surface, accent, (x - 47, 80, 94, H - 80), 1)
    amount = min(1.0, frame / 10)
    cx = 400 + int(math.sin(frame * .8) * (16 if frame > 11 else 3))
    top, bottom = int(236 - 205 * amount), H + 12
    pygame.draw.ellipse(surface, (2, 2, 4), (cx - 104, bottom - 14, 208, 19))
    pygame.draw.polygon(surface, dark, [(cx - 27, bottom), (cx - 22, top + 52),
                     (cx - 12, top + 27), (cx + 14, top + 22), (cx + 30, top + 58), (cx + 36, bottom)])
    pygame.draw.ellipse(surface, dark, (cx - 18, top, 36, 54))
    if kind in ("flyer", "crawler", "seamstress"):
        for side in (-1, 1):
            bend = int(math.sin(frame * .45 + side) * 12)
            pygame.draw.lines(surface, dark, False,
                              [(cx + side * 22, top + 70), (cx + side * 50, top + 128 + bend),
                               (cx + side * 68, bottom - 22)], 5)
    else:
        for side in (-1, 1):
            pygame.draw.line(surface, dark, (cx + side * 22, top + 70),
                             (cx + side * (35 + int(pulse * 12)), bottom - 24), 4)
    if kind == "flyer":
        for i in range(8):
            yy = top + 50 + i * 13
            pygame.draw.line(surface, (80 + i * 4, 77 + i * 3, 94),
                             (cx - 22 + i % 3 * 3, yy), (cx + 22 - i % 4 * 2, yy), 1)
    elif kind == "shooter":
        pygame.draw.circle(surface, accent, (cx + 1, top + 29), 12, 2)
        pygame.draw.circle(surface, (7, 7, 8), (cx + 1, top + 29), 5)
    elif kind == "lurker":
        pygame.draw.rect(surface, accent, (cx - 56, top + 68, 112, 172), 2)
        pygame.draw.line(surface, accent, (cx, top + 75), (cx, top + 232), 1)
    elif kind == "crawler":
        for side in (-1, 1):
            for dy in (8, 22, 36):
                pygame.draw.lines(surface, accent, False,
                                  [(cx + side * 13, top + 62), (cx + side * 42, top + 70 + dy),
                                   (cx + side * 72, top + 55 + dy)], 2)
    elif kind in ("collector", "index"):
        for yy in (top + 94, top + 128, top + 162):
            pygame.draw.line(surface, accent, (cx - 32, yy), (cx + 31, yy), 2)
    elif kind == "seamstress":
        for dx in (-13, 0, 13):
            pygame.draw.line(surface, accent, (cx + dx, top + 68), (cx + dx - 5, bottom - 26), 1)
    elif kind == "pressureman":
        pygame.draw.circle(surface, accent, (cx, top + 30), 11, 1)
        pygame.draw.line(surface, accent, (cx, top + 30), (cx + int(math.sin(frame * .4) * 8), top + 24), 2)
    elif kind == "statue":
        pygame.draw.lines(surface, accent, False,
                          [(cx - 6, top + 71), (cx + 4, top + 94), (cx - 3, top + 119),
                           (cx + 5, top + 145)], 2)
    else:
        pygame.draw.line(surface, accent, (cx - 5, top + 20), (cx + 5, top + 20), 2)
    if frame % 4 in (0, 1):
        y = (frame * 21) % H
        pygame.draw.line(surface, accent, (0, y), (W, y), 1)


def draw_jumpscare(surface, frame, big=True, boss_kind=None):
    """A distorted, too-wide face that fills most of the screen for a moment. Drawn straight onto
    the picture, no separate picture -- safe to call mid-frame at any point."""
    surface.fill((6, 5, 8))
    cx, cy = W // 2, H // 2
    jitter = random.randint(-10, 10) if big else random.randint(-4, 4)
    scale = 1.0 if big else 0.6
    if boss_kind in BOSS_MODEL_KINDS:
        _draw_boss_cutscene(surface, boss_kind, frame, big)
        return
    if boss_kind in {"patroller", "flyer", "chaser", "shooter", "lurker", "crawler",
                     "collector", "seamstress", "pressureman", "index", "statue"}:
        _draw_mob_cutscene(surface, boss_kind, frame, big)
        return
    add_glow(surface, cx, cy, int(280 * scale), (60, 15, 15))         # ambient light BEHIND the face, drawn first
    w, h = int(260 * scale), int(300 * scale)
    face = pygame.Rect(cx - w // 2 + jitter, cy - h // 2, w, h)
    palette = {"doorstalker": (143, 126, 112), "beamer": (123, 137, 151),
               "summoner": (160, 133, 115), "guardian": (139, 126, 99),
               "warden": (153, 126, 139), "secret_boss": (125, 112, 96),
               "porter": (121, 91, 58), "laundress": (163, 146, 139),
               "stoker": (171, 70, 42), "index_boss": (106, 148, 153),
               "original": (151, 68, 105)}
    skin = palette.get(boss_kind, (205, 195, 190))
    # An entity bust replaces the stock floating face: narrow shoulders, a collapsed neck,
    # and a jaw that hangs out of alignment make the silhouette read before its details.
    torso = [(cx - int(65 * scale), face.bottom - int(34 * scale)),
             (cx - int(37 * scale), face.top + int(108 * scale)),
             (cx, face.top + int(132 * scale)),
             (cx + int(37 * scale), face.top + int(108 * scale)),
             (cx + int(65 * scale), face.bottom - int(34 * scale)),
             (cx + int(94 * scale), H), (cx - int(94 * scale), H)]
    pygame.draw.polygon(surface, mix(skin, (12, 10, 14), 0.68), torso)
    head_color = skin if boss_kind is None else mix(skin, (7, 6, 9), 0.58)
    pygame.draw.ellipse(surface, head_color, face)
    pygame.draw.arc(surface, mix(skin, (18, 12, 15), .55),
                    (face.left - 8, face.top + int(170 * scale), face.w + 16, int(90 * scale)),
                    0, math.pi, max(2, int(5 * scale)))
    for _ in range(6 if big else 3):                             # torn scanlines across the face
        y = random.randint(face.top, face.bottom)
        dx = random.randint(-30, 30)
        pygame.draw.rect(surface, mix(skin, (0, 0, 0), 0.4), (face.left, y, face.w, random.randint(2, 6)))
        pygame.draw.line(surface, (230, 50, 50), (face.left + dx, y), (face.right + dx, y), 1)
        pygame.draw.line(surface, (50, 200, 230), (face.left - dx, y + 2), (face.right - dx, y + 2), 1)
    if boss_kind is None:
        eye_w, eye_h = int(34 * scale), int(50 * scale)
        for ex in (cx - w // 4, cx + w // 4):
            pygame.draw.ellipse(surface, (5, 5, 6), (ex - eye_w // 2 + jitter, cy - int(30 * scale), eye_w, eye_h))
        mouth = pygame.Rect(cx - int(70 * scale) + jitter, cy + int(50 * scale), int(140 * scale), int(70 * scale))
        pygame.draw.ellipse(surface, (10, 6, 8), mouth)
        for i in range(9 if big else 5):
            tx = mouth.left + i * mouth.w / (9 if big else 5)
            pygame.draw.line(surface, (235, 230, 220), (tx, mouth.top), (tx, mouth.top + int(14 * scale)), 2)
    for _ in range(3 if big else 1):                              # a couple of extra glitch bars, direct draws only
        y = random.randint(0, H - 10)
        pygame.draw.rect(surface, mix(skin, (0, 0, 0), 0.5), (0, y, W, random.randint(3, 8)))
    # Each boss reveal carries a visual cue from its room design.
    if boss_kind == "doorstalker":
        pygame.draw.line(surface, (35, 22, 22), (cx, face.top), (cx, face.bottom), 9)
        pygame.draw.ellipse(surface, (4, 4, 6), (cx - 24, cy - 92, 48, 185))
        pygame.draw.circle(surface, (223, 176, 92), (cx, cy - 27), 13, 3)
        pygame.draw.line(surface, (223, 176, 92), (cx, cy - 15), (cx, cy + 17), 4)
        for y in (cy - 110, cy + 116):
            pygame.draw.circle(surface, (46, 35, 31), (cx - 82, y), 8)
            pygame.draw.circle(surface, (46, 35, 31), (cx + 82, y), 8)
    elif boss_kind == "beamer":
        pygame.draw.rect(surface, (18, 22, 30), (cx - 94, cy - 112, 188, 186), 12)
        pygame.draw.circle(surface, (220, 50, 47), (cx, cy - 16), 52, 9)
        pygame.draw.circle(surface, (242, 229, 199), (cx, cy - 16), 9)
        pygame.draw.line(surface, (210, 48, 48), (0, cy - 16), (W, cy - 16), 3)
    elif boss_kind == "summoner":
        for dx in range(-72, 73, 24):
            pygame.draw.circle(surface, (222, 214, 196), (cx + dx, face.top + 27), 15)
            pygame.draw.circle(surface, (39, 31, 32), (cx + dx, face.top + 27), 15, 3)
        pygame.draw.line(surface, (181, 148, 99), (cx - 90, cy - 7), (cx + 90, cy - 7), 5)
        pygame.draw.line(surface, (181, 148, 99), (cx, cy - 9), (cx, cy + 26), 4)
        for dx in (-60, 60):
            pygame.draw.line(surface, (181, 148, 99), (cx + dx, cy - 7), (cx + dx, cy + 39), 2)
            pygame.draw.arc(surface, (226, 205, 163), (cx + dx - 33, cy + 28, 66, 25), 0, math.pi, 4)
        pygame.draw.line(surface, (130, 78, 49), (cx + 62, cy - 5), (cx + 112, cy - 60), 13)
        pygame.draw.rect(surface, (189, 148, 102), (cx + 91, cy - 82, 43, 20), border_radius=5)
        pygame.draw.ellipse(surface, (226, 43, 44), (cx - 34, cy + 66, 68, 20), 4)
    elif boss_kind == "guardian":
        for dx in (-92, -48, 48, 92):
            pygame.draw.line(surface, (40, 34, 28), (cx + dx, cy - 30), (cx + int(dx * 1.35), face.bottom), 13)
        pygame.draw.rect(surface, (38, 32, 28), (cx - 112, cy - 40, 224, 82), 10)
        pygame.draw.ellipse(surface, (8, 8, 10), (cx - 36, cy - 58, 72, 103))
        pygame.draw.line(surface, (186, 158, 103), (cx - 22, cy - 13), (cx + 22, cy - 13), 3)
    elif boss_kind == "warden":
        for dx in (-115, 115):
            for dy in range(-105, 106, 28):
                pygame.draw.circle(surface, (31, 25, 34), (cx + dx, cy + dy), 6)
        pygame.draw.rect(surface, (225, 218, 202), (cx - 46, cy - 64, 92, 128), 3)
        for dy in (-30, 0):
            pygame.draw.line(surface, (182, 37, 45), (cx - 34, cy + dy), (cx + 34, cy + dy), 4)
    elif boss_kind == "secret_boss":
        pygame.draw.rect(surface, (23, 21, 24), (cx - 92, cy - 104, 184, 218), 8)
        pygame.draw.rect(surface, (178, 147, 102), (cx - 92, cy - 104, 184, 218), 3)
        pygame.draw.circle(surface, (8, 8, 10), (cx, cy - 29), 38)
        pygame.draw.circle(surface, (183, 49, 55), (cx, cy - 29), 22, 6)
        pygame.draw.circle(surface, (240, 225, 191), (cx, cy - 29), 5)
        for dy in (31, 60, 89):
            pygame.draw.line(surface, (182, 156, 111), (cx - 60, cy + dy), (cx + 60, cy + dy), 3)
            pygame.draw.line(surface, (45, 37, 34), (cx - 60, cy + dy + 8), (cx + 42, cy + dy + 8), 2)
    elif boss_kind == "porter":
        pygame.draw.rect(surface, (66, 49, 34), (cx - 112, face.top + 22, 224, 210), 4)
        for dx in (-60, 0, 60):
            pygame.draw.line(surface, (190, 145, 76), (cx + dx, face.top + 72),
                             (cx + dx + 15, face.bottom - 8), 3)
            pygame.draw.circle(surface, (210, 169, 91), (cx + dx, face.top + 72), 8, 2)
        pygame.draw.ellipse(surface, (8, 7, 8), (cx - 39, cy - 32, 78, 106))
        pygame.draw.rect(surface, (190, 145, 76), (cx - 28, cy + 4, 56, 34), 3)
    elif boss_kind == "laundress":
        for dx in (-100, -48, 48, 100):
            pygame.draw.line(surface, (181, 160, 150), (cx + dx, face.top + 80),
                             (cx + dx - 12, H), 4)
        pygame.draw.line(surface, (224, 205, 193), (cx - 130, face.bottom - 52),
                         (cx + 130, face.bottom - 52), 3)
        pygame.draw.ellipse(surface, (197, 184, 173), (cx - 54, cy - 91, 108, 126))
        pygame.draw.line(surface, (58, 42, 45), (cx - 28, cy - 44), (cx - 4, cy - 26), 5)
        pygame.draw.line(surface, (58, 42, 45), (cx + 28, cy - 44), (cx + 4, cy - 26), 5)
        pygame.draw.line(surface, (58, 42, 45), (cx - 22, cy + 15), (cx + 25, cy + 4), 4)
    elif boss_kind == "stoker":
        for i, height in enumerate((75, 120, 82, 145, 67)):
            x = cx - 42 + i * 21
            pygame.draw.line(surface, (30, 22, 22), (x, face.top + 54),
                             (x - 5, max(0, face.top - height)), 9)
        pygame.draw.ellipse(surface, (250, 111, 49),
                            (cx - 50, cy + 40, 100, 90), 5)
        for side in (-1, 1):
            pygame.draw.line(surface, (204, 82, 47), (cx + side * 84, cy - 10),
                             (cx + side * 150, H - 25), 10)
        pygame.draw.ellipse(surface, (3, 3, 5), (cx - 50, cy - 18, 100, 114))
        pygame.draw.ellipse(surface, (255, 123, 52), (cx - 26, cy + 8, 52, 43), 5)
        for crack in (-1, 1):
            pygame.draw.lines(surface, (234, 103, 52), False,
                              [(cx + crack * 56, cy - 18), (cx + crack * 35, cy + 8),
                               (cx + crack * 54, cy + 31)], 4)
    elif boss_kind == "index_boss":
        for dx in (-104, 0, 104):
            pygame.draw.rect(surface, (57, 82, 86), (cx + dx - 30, face.top + 34, 60, 198), 3)
            for dy in range(62, 210, 24):
                pygame.draw.line(surface, (150, 190, 184), (cx + dx - 20, face.top + dy),
                                 (cx + dx + 18, face.top + dy), 2)
        pygame.draw.rect(surface, (24, 34, 38), (cx - 59, cy - 52, 118, 108), 5)
        pygame.draw.line(surface, (211, 68, 57), (cx - 42, cy + 6), (cx + 42, cy + 6), 7)
        pygame.draw.line(surface, (211, 68, 57), (cx, cy - 29), (cx, cy + 43), 5)
    elif boss_kind == "original":
        for offset in (-20, -8, 8, 20):
            pygame.draw.ellipse(surface, (194, 72, 129),
                                face.inflate(-abs(offset) * 2, -abs(offset)), 2)
        pygame.draw.rect(surface, (238, 82, 136), (0, cy - 8, W, 3))
        pygame.draw.ellipse(surface, (2, 2, 5), (cx - 42, cy - 69, 84, 151))
        pygame.draw.ellipse(surface, (229, 98, 163), (cx - 24, cy - 29, 48, 40), 4)
        pygame.draw.circle(surface, (251, 223, 239), (cx, cy - 9), 7)
    elif boss_kind is None:
        # The Floor 1 death apparition: a black hood around an overexposed, split face,
        # with arms reaching in from beyond the picture edge.
        hood = [(cx - 114, cy + 145), (cx - 92, cy - 95), (cx - 35, cy - 171),
                (cx + 47, cy - 155), (cx + 101, cy - 71), (cx + 121, cy + 145)]
        pygame.draw.polygon(surface, (14, 11, 17), hood)
        pygame.draw.polygon(surface, (92, 54, 61), hood, 3)
        pygame.draw.line(surface, (21, 15, 20), (cx - 165, cy + 6), (cx - 62, cy + 46), 18)
        pygame.draw.line(surface, (21, 15, 20), (cx + 165, cy + 6), (cx + 58, cy + 46), 18)
        pygame.draw.line(surface, (211, 189, 164), (cx - 31, cy - 15), (cx - 9, cy + 18), 4)
        pygame.draw.line(surface, (17, 12, 17), (cx + 3, cy - 25), (cx - 9, cy + 96), 7)
        for side in (-1, 1):
            for finger in range(3):
                fx = cx + side * (115 + finger * 12)
                pygame.draw.line(surface, (55, 43, 48), (cx + side * 125, cy + 8),
                                 (fx, H - 10 - finger * 13), 5)


def jumpscare_sequence(screen, clock, frames=16, big=True, boss_kind=None, present_frame=None):
    """Play a brief reveal animation, keeping each boss portrait moving and identifiable."""
    for frame in range(frames):
        pygame.event.pump()
        draw_jumpscare(screen, frame, big, boss_kind)
        if present_frame is None:
            pygame.display.flip()
        else:
            present_frame(screen)
        clock.tick(60)


def draw_surveillance_overlay(surface, frame, boss_kind, phase=1):
    """CCTV framing makes boss rooms feel like watched footage."""
    w, h = surface.get_size()
    edge = (104, 40, 43) if phase >= 3 else (72, 70, 75)
    pygame.draw.rect(surface, edge, (8, 8, w - 16, h - 16), 2)
    for x, sx in ((14, 1), (w - 14, -1)):
        for y, sy in ((14, 1), (h - 14, -1)):
            pygame.draw.line(surface, edge, (x, y), (x + sx * 19, y), 3)
            pygame.draw.line(surface, edge, (x, y), (x, y + sy * 19), 3)
    if frame % 60 < 42:
        pygame.draw.circle(surface, (205, 38, 38), (w - 34, 28), 5)


# ------------------------------------------------------------------
# Run this file by itself to see the pictures:  python3 visuals.py   (Left/Right = chapter, Esc quits)
# ------------------------------------------------------------------
if __name__ == "__main__":
    import json, os
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    here = os.path.dirname(os.path.abspath(__file__))
    chapters = json.load(open(os.path.join(here, "data", "chapters.json")))
    names = list(chapters)
    ch, frame = 0, 0
    bg = Background(chapters[names[0]], 0, 1, 0, 8)
    particles, sprite = Particles(), PlayerSprite()
    px = 400
    running = True
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_LEFT, pygame.K_RIGHT):
                ch = (ch + (1 if e.key == pygame.K_RIGHT else -1)) % len(names)
                bg = Background(chapters[names[ch]], ch, ch * 9 + 3, 4, 8)
        keys = pygame.key.get_pressed()
        move = (keys[pygame.K_d] or keys[pygame.K_a]) and 1
        px = clamp(px + (keys[pygame.K_d] - keys[pygame.K_a]) * 4, 30, 770)
        frame += 1
        screen.fill((0, 0, 0))
        bg.draw(screen, frame, px)
        draw_platform(screen, pygame.Rect(0, 460, 800, 40), chapters[names[ch]], frame)
        rect = pygame.Rect(int(px) - 14, 420, 28, 40)
        sprite.update(rect, 0, True, move, 1, 0, frame, particles)
        sprite.draw(screen, rect, 1, 0, frame)
        particles.update()
        particles.draw(screen)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()
