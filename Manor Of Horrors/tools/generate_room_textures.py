"""Generate small, tileable material textures for Hallowed Grounds.

Run from the game folder with: python3 tools/generate_room_textures.py
Only the Python standard library and pygame are required.
"""
import math
import os
import random

import pygame


SIZE = 768
OUTPUT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "room_textures")

PALETTES = {
    "wood": (53, 37, 34),
    "plaster": (47, 42, 45),
    "stone": (39, 34, 34),
    "earth": (28, 25, 22),
    "tile": (40, 43, 48),
}


def smooth_noise(rng, size):
    """A repeating coarse noise field used for stains and uneven aging."""
    grid_size = 22
    grid = [[rng.uniform(-1.0, 1.0) for _ in range(grid_size)] for _ in range(grid_size)]
    field = []
    for y in range(size):
        gy = y * grid_size / size
        y0 = int(gy) % grid_size
        fy = gy - int(gy)
        row = []
        for x in range(size):
            gx = x * grid_size / size
            x0 = int(gx) % grid_size
            fx = gx - int(gx)
            a, b = grid[y0][x0], grid[y0][(x0 + 1) % grid_size]
            c, d = grid[(y0 + 1) % grid_size][x0], grid[(y0 + 1) % grid_size][(x0 + 1) % grid_size]
            top = a + (b - a) * fx
            bottom = c + (d - c) * fx
            row.append(top + (bottom - top) * fy)
        field.append(row)
    return field


def make_texture(material, seed):
    rng = random.Random(seed)
    base = PALETTES[material]
    broad = smooth_noise(rng, SIZE)
    surface = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA, 32)

    for y in range(SIZE):
        for x in range(SIZE):
            n = broad[y][x]
            grit = rng.randint(-9, 9)
            if material == "wood":
                grain = (math.sin(y * 0.17 + math.sin(x * 0.018 + n) * 1.4) * 3
                         + math.sin(y * 0.43 + n * 3) * 1.2)
                board = -19 if y % 64 < 2 else 0
                knot = 0
                for kx, ky in ((30, 35), (94, 102)):
                    dx = ((x - kx + SIZE // 2) % SIZE) - SIZE // 2
                    dy = ((y - ky + SIZE // 2) % SIZE) - SIZE // 2
                    ring = math.hypot(dx * 0.7, dy)
                    if ring < 9:
                        knot -= int((9 - ring) * 1.4)
                amount = n * 8 + grit + grain + board + knot
            elif material == "plaster":
                damp = max(0, 0.5 - y / SIZE) * 15
                amount = n * 13 + grit - damp
            elif material == "stone":
                mortar = -27 if y % 32 < 2 or (x + (32 if (y // 32) % 2 else 0)) % 64 < 2 else 0
                amount = n * 10 + grit + mortar
            elif material == "earth":
                grain = math.sin((x + y * 0.7) * 0.13 + math.sin(y * 0.08) * 2) * 7
                amount = n * 19 + grit + grain
            else:  # cracked ceramic tile
                grout = -31 if x % 32 < 2 or y % 32 < 2 else 0
                edge_wear = -7 if x % 32 in (2, 3, 29, 30) or y % 32 in (2, 3, 29, 30) else 0
                amount = n * 11 + grit + grout + edge_wear
            color = tuple(max(0, min(255, int(channel + amount))) for channel in base)
            surface.set_at((x, y), (*color, 255))

    # Fine scratches and defects are baked into the image rather than redrawn as
    # clean vector lines every frame.
    detail = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
    if material in ("wood", "plaster", "stone"):
        for _ in range(18):
            x, y = rng.randrange(SIZE), rng.randrange(SIZE)
            length = rng.randrange(4, 23)
            if material == "wood":
                pygame.draw.line(detail, (12, 8, 8, rng.randrange(9, 30)), (x, y), ((x + length) % SIZE, y), 1)
            else:
                drift = rng.randrange(-4, 5)
                pygame.draw.lines(detail, (8, 7, 8, rng.randrange(15, 40)), False,
                                  [(x, y), ((x + drift) % SIZE, (y + length // 2) % SIZE),
                                   ((x + drift + 2) % SIZE, (y + length) % SIZE)], 1)
    elif material == "earth":
        for _ in range(13):
            x, y = rng.randrange(SIZE), rng.randrange(SIZE)
            pygame.draw.lines(detail, (8, 7, 5, rng.randrange(18, 45)), False,
                              [(x, y), ((x + rng.randrange(-5, 6)) % SIZE, (y + 15) % SIZE),
                               ((x + rng.randrange(-10, 11)) % SIZE, (y + 30) % SIZE)], 2)
    else:
        for _ in range(20):
            x, y = rng.randrange(SIZE), rng.randrange(SIZE)
            pygame.draw.circle(detail, (10, 11, 13, rng.randrange(10, 35)), (x, y), rng.randrange(1, 3))
    surface.blit(detail, (0, 0))
    return surface


def main():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    os.makedirs(OUTPUT, exist_ok=True)
    for index, material in enumerate(PALETTES):
        path = os.path.join(OUTPUT, material + ".png")
        pygame.image.save(make_texture(material, 9301 + index * 97), path)
        print("Wrote", path)
    pygame.quit()


if __name__ == "__main__":
    main()
