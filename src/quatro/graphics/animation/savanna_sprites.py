"""Pictures of the savanna, see script/create_savanna_sprites.py"""

import json
from functools import lru_cache
from typing import List, Sequence, Tuple

import pygame

from quatro.sound.assets.sound_assets import ASSET_FOLDER

FOLDER = ASSET_FOLDER / "sprites" / "savanna"
INDEX = FOLDER / "index.json"


@lru_cache(maxsize=None)
def read_index() -> dict:
    return json.loads(INDEX.read_text())


def load_set(name: str) -> Tuple[List[pygame.Surface], float, Sequence[float]]:
    """Pictures, width in world units, position of the origin from 0 to 1"""
    entry = read_index()[name]
    sheet = pygame.image.load(FOLDER / f"{name}.webp").convert_alpha()
    width, height = entry["size"]
    per_row = sheet.get_width() // width
    images = []
    for index in range(entry["count"]):
        row, column = divmod(index, per_row)
        rect = column * width, row * height, width, height
        images.append(sheet.subsurface(rect).copy())
    return images, entry["width"], entry["anchor"]


def create_glow(color: Sequence[int], size: int = 64) -> pygame.Surface:
    """Soft light"""
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    image.fill((*color, 0))
    for radius in range(size // 2, 0, -1):
        alpha = int(235 * (1 - 2 * radius / size) ** 1.8)
        center = size // 2, size // 2
        pygame.draw.circle(image, (*color, alpha), center, radius)
    return image


def create_shadow(width: int) -> pygame.Surface:
    """Soft ellipse under the lion"""
    glow = create_glow((62, 34, 40), 128)
    glow.fill((255, 255, 255, 150), special_flags=pygame.BLEND_RGBA_MULT)
    image = pygame.transform.smoothscale(glow, (width, round(0.5 * width)))
    image.set_alpha(255, pygame.RLEACCEL)
    return image


def create_puffs(color: Sequence[int]) -> List[pygame.Surface]:
    """Dust, more and more transparent"""
    images = []
    for alpha in (150, 125, 92, 58, 26):
        image = create_glow(color, 96)
        image.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
        images.append(image)
    return images


def create_rings(zoom: float, count: int = 16) -> List[pygame.Surface]:
    """Wave in the air, which grows and fades"""
    images = []
    for index in range(count):
        ratio = (index + 1) / count
        side = round((60 + 620 * ratio) * zoom)
        image = pygame.Surface((side, side), pygame.SRCALPHA)
        image.fill((255, 244, 206, 0))
        alpha = int(165 * (1 - ratio) ** 1.3)
        thick = max(2, round((5 + 13 * ratio) * zoom))
        for step in range(3):  # Soft edges
            color = 255, 244, 206, alpha * (step + 1) // 3
            radius = side / 2 - 1 - step * thick / 6
            width = max(1, round(thick * (1 - step / 3)))
            pygame.draw.circle(image, color, (side / 2, side / 2), radius, width)
        image.set_alpha(255, pygame.RLEACCEL)
        images.append(image)
    return images


def whiten(images: Sequence[pygame.Surface]) -> List[pygame.Surface]:
    """White birds from the pink ones"""
    result = []
    for image in images:
        image = pygame.transform.grayscale(image)
        image.fill((70, 66, 60, 0), special_flags=pygame.BLEND_RGBA_ADD)
        result.append(image)
    return result
