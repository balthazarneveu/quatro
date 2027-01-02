"""First screen of the adventure, for the touch screen: the full trip, or a single world.

Only pictures: the players can't read yet. The games for two people (fruits, painting...)
have their own section, at the bottom.
"""

import math
from typing import Dict, List, Optional, Sequence

import pygame

from quatro.games.worlds import WORLDS
from quatro.graphics.animation.train_sprites import draw_figure
from quatro.graphics.tunnel import LIGHT, create_star, rainbow

ADVENTURE = "adventure"
TILE_SIZE = 94  # Pixels
ROW_HEIGHT = 166
FIRST_ROW = 468
HONEYCOMB = 23  # Largest number of worlds. With more of them: a simple grid
GRID_ROW_HEIGHT, GRID_FIRST_ROW = 134, 386
LAST_ROW = 1056  # At most
DUO_Y, DUO_HEIGHT = 1192, 138  # Section of the games for two people
DUO_PANEL, DUO_BORDER = (255, 190, 90), (255, 246, 214)
DUO_COLORS = ((92, 76, 190), (226, 74, 130))
COLUMN_WIDTH, GRID_COLUMN_WIDTH = 0.195, 0.161  # Relative to the width of the screen
PORTAL_Y, PORTAL_RADIUS = 172, 130
PORTAL_COLORS = 7
LARGE_ROW, SMALL_ROW = 5, 4
GRID_ROW = 6
APPEAR_DURATION = 0.35  # seconds
APPEAR_DELAY = 0.035  # Between two tiles
HOME_RADIUS = 38
HOME_MARGIN = 54


def split_rows(names: Sequence[str]) -> List[Sequence[str]]:
    """Honeycomb: rows of 5 and 4 worlds, one after the other. Or a grid"""
    sizes = (LARGE_ROW, SMALL_ROW) if len(names) <= HONEYCOMB else (GRID_ROW,) * 2
    rows, start = [], 0
    while start < len(names):
        size = sizes[len(rows) % 2]
        rows.append(names[start : start + size])
        start += size
    return rows


class Menu:
    def __init__(self, size: Sequence[int], pictures: Dict[str, pygame.Surface]):
        """
        Args:
            pictures: round ones, of TILE_SIZE * zoom pixels
        """
        self.width, self.height = size
        self.zoom = self.height / 1280
        self.pictures = pictures
        self.time = 0.0
        self.centers: Dict[str, pygame.Vector2] = {}
        self.duos = [name for name in pictures if WORLDS[name].duo]
        solos = [name for name in pictures if name not in self.duos]
        if not solos:  # A single section
            solos, self.duos = self.duos, []
        first, height, step = FIRST_ROW, ROW_HEIGHT, COLUMN_WIDTH
        rows = split_rows(solos)
        if len(solos) > HONEYCOMB:
            first, step = GRID_FIRST_ROW, GRID_COLUMN_WIDTH
            height = min(GRID_ROW_HEIGHT, (LAST_ROW - GRID_FIRST_ROW) / (len(rows) - 1))
        for row, names in enumerate(rows):
            for column, name in enumerate(names):
                x = 0.5 + (column - (len(names) - 1) / 2) * step
                y = (first + row * height) * self.zoom
                self.centers[name] = pygame.Vector2(x * self.width, y)
        for column, name in enumerate(self.duos):  # On the right of the two friends
            x = 0.5 + (column + 1 - len(self.duos) / 2) * 0.96 * GRID_COLUMN_WIDTH
            self.centers[name] = pygame.Vector2(x * self.width, DUO_Y * self.zoom)
        self.duo_panel = self._create_duo_panel() if self.duos else None
        self.portal = pygame.Vector2(self.width / 2, PORTAL_Y * self.zoom)
        # The sky is darker behind the pictures
        self.shade = pygame.Surface(size)
        self.shade.fill((24, 14, 66))
        self.shade.set_alpha(90)

    def _create_duo_panel(self) -> pygame.Surface:
        """Two friends painting together, then the place of their games"""
        scale = 2 * self.zoom  # Reduced at the end
        width = (len(self.duos) + 1) * GRID_COLUMN_WIDTH * self.width / self.zoom
        size = round(width * scale), round(DUO_HEIGHT * scale)
        image = pygame.Surface(size, pygame.SRCALPHA)
        rect = image.get_rect()
        pygame.draw.rect(image, DUO_BORDER, rect, border_radius=round(50 * scale))
        rect = rect.inflate(-10 * scale, -10 * scale)
        pygame.draw.rect(image, DUO_PANEL, rect, border_radius=round(45 * scale))

        def place(x, y) -> pygame.Vector2:
            return pygame.Vector2(x, y) * scale

        for spot, radius, color in (
            ((24, 42), 9, (90, 200, 220)),
            ((60, 24), 12, (110, 210, 120)),
            ((97, 40), 9, (255, 110, 120)),
            ((72, 40), 5, (255, 246, 214)),
        ):
            pygame.draw.circle(image, color, place(*spot), radius * scale)
        down, up = pygame.Vector2(0, 1), pygame.Vector2(0, -1)
        for x, side, color in ((38, 1, DUO_COLORS[0]), (82, -1, DUO_COLORS[1])):
            raised = [up.rotate(28 * side)] * 2
            other = [down.rotate(24 * side)] * 2
            arms = [other, raised] if side > 0 else [raised, other]
            draw_figure(image, place(x, 74), 0.3 * scale, arms, color)
        return pygame.transform.smoothscale_by(image, 0.5).convert_alpha()

    def restart(self) -> None:
        """The pictures appear again"""
        self.time = 0.0

    def update(self, dt: float) -> None:
        self.time += dt

    def find(self, position: Sequence[float]) -> Optional[str]:
        """ADVENTURE, or the name of the touched world"""
        if self.portal.distance_to(position) < (PORTAL_RADIUS + 25) * self.zoom:
            return ADVENTURE
        if not self.centers:
            return None
        name = min(self.centers, key=lambda n: self.centers[n].distance_to(position))
        close = self.centers[name].distance_to(position) < 0.6 * TILE_SIZE * self.zoom
        return name if close else None

    def draw(self, screen: pygame.Surface) -> None:
        screen.blit(self.shade, (0, 0))
        self._draw_portal(screen)
        if self.duo_panel is not None:
            center = self.width / 2, DUO_Y * self.zoom
            screen.blit(self.duo_panel, self.duo_panel.get_rect(center=center))
        for index, (name, center) in enumerate(self.centers.items()):
            ratio = (self.time - APPEAR_DELAY * index) / APPEAR_DURATION
            if ratio > 0:
                self._draw_tile(screen, name, center, min(ratio, 1.0), index)

    def _draw_tile(self, screen, name: str, center, ratio: float, index: int) -> None:
        image = self.pictures[name]
        if ratio < 1:
            # A bit too large, then the right size
            scale = ratio * (1 + 0.9 * (1 - ratio))
            size = max(2, round(image.get_width() * scale))
            image = pygame.transform.scale(image, (size, size))
        float_y = 4 * math.sin(2 * self.time + 0.9 * index) * self.zoom
        center = center + pygame.Vector2(0, float_y)
        radius = image.get_width() / 2
        color = WORLDS[name].color
        pygame.draw.circle(screen, color, center, radius + 9 * self.zoom)
        pygame.draw.circle(screen, LIGHT, center, radius + 4 * self.zoom)
        screen.blit(image, image.get_rect(center=center))

    def _draw_portal(self, screen: pygame.Surface) -> None:
        """The star waits in the middle of a rainbow, with small worlds turning around"""
        zoom = self.zoom
        pulse = 1 + 0.035 * math.sin(3.2 * self.time)
        pygame.draw.circle(
            screen, LIGHT, self.portal, (PORTAL_RADIUS + 8) * pulse * zoom
        )
        for index in range(PORTAL_COLORS):
            radius = (PORTAL_RADIUS - 10 * index) * pulse * zoom
            color = rainbow(index / PORTAL_COLORS)
            pygame.draw.circle(screen, color, self.portal, radius)
        radius = (PORTAL_RADIUS - 10 * PORTAL_COLORS) * pulse * zoom
        pygame.draw.circle(screen, (44, 28, 104), self.portal, radius)
        count = 12
        for index in range(count):  # Beads of light
            angle = 360 * index / count + 24 * self.time
            offset = pygame.Vector2(0, (PORTAL_RADIUS + 26) * zoom).rotate(angle)
            size = 6 + 2.5 * math.sin(5 * self.time + index)
            pygame.draw.circle(screen, LIGHT, self.portal + offset, size * zoom)
        angle = 4 * round(3 * math.sin(2.6 * self.time))
        image = create_star(round(80 * zoom), angle, True)
        screen.blit(image, image.get_rect(center=self.portal))


class HomeButton:
    """Small house in a corner, to go back to the menu"""

    def __init__(self, size: Sequence[int]):
        zoom = size[1] / 1280
        self.center = pygame.Vector2(HOME_MARGIN * zoom, size[1] - HOME_MARGIN * zoom)
        self.reach = 1.5 * HOME_RADIUS * zoom
        side = 2 * HOME_RADIUS + 4
        image = pygame.Surface((3 * side, 3 * side), pygame.SRCALPHA)

        def points(*positions) -> list:
            return [(3 * (side / 2 + x), 3 * (side / 2 + y)) for x, y in positions]

        middle = points((0, 0))[0]
        pygame.draw.circle(image, (30, 24, 80), middle, 3 * HOME_RADIUS)
        white = (255, 255, 255)
        pygame.draw.polygon(image, white, points((0, -24), (25, 0), (-25, 0)))
        walls = points((-17, -2), (17, -2), (17, 20), (-17, 20))
        pygame.draw.polygon(image, white, walls)
        door = points((-6, 4), (6, 4), (6, 20), (-6, 20))
        pygame.draw.polygon(image, (30, 24, 80), door)
        size = max(4, round(side * zoom))
        self.image = pygame.transform.smoothscale(image, (size, size)).convert_alpha()
        self.image.set_alpha(150)

    def contains(self, position: Sequence[float]) -> bool:
        return self.center.distance_to(position) < self.reach

    def draw(self, screen: pygame.Surface) -> None:
        screen.blit(self.image, self.image.get_rect(center=self.center))
