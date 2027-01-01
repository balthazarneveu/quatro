"""Text and gauges displayed on top of the games."""

from functools import lru_cache
from typing import Sequence, Tuple

import pygame

WHITE = (255, 255, 255)


@lru_cache(maxsize=None)
def get_font(size: int) -> pygame.font.Font:
    return pygame.font.SysFont(None, size)


@lru_cache(maxsize=400)
def render_text(text: str, size: int, color) -> pygame.Surface:
    """Outlined text"""
    font = get_font(size)
    border = max(2, size // 22)
    shadow = font.render(text, True, (40, 30, 60))
    width, height = shadow.get_size()
    image = pygame.Surface((width + 2 * border, height + 3 * border), pygame.SRCALPHA)
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 3), (0, 0), (2, 0), (0, 2), (2, 2)):
        image.blit(shadow, (dx * border, dy * border))
    image.blit(font.render(text, True, color), (border, border))
    return image


def draw_text(screen: pygame.Surface, text: str) -> None:
    """Draw text at the center of the screen."""
    txt = get_font(72).render(text, True, WHITE)
    screen.blit(txt, txt.get_rect(center=screen.get_rect().center))


def draw_gauge(
    screen: pygame.Surface,
    score: float,
    max_score: float,
    fill_color: Sequence[int],
    border_color: Sequence[int],
    position: Tuple[int, int] = (10, 10),
    size: Tuple[int, int] = (200, 30),
    text: str = "",
) -> None:
    """Draw a gauge bar, filled proportionally to score / max_score."""
    x, y = position
    width, height = size
    filled_width = width * min(score / max_score, 1)
    pygame.draw.rect(screen, fill_color, (x, y, filled_width, height))
    pygame.draw.rect(screen, border_color, (x, y, width, height), 1)
    if text:
        txt = get_font(36).render(text, True, WHITE)
        screen.blit(txt, (x + width // 2 - 10, y + 2))


def draw_banner(
    screen: pygame.Surface, text: str, size: int = 110, top: float = 0.25
) -> None:
    """Big outlined text, one line after the other.

    The center of the first line is at `top`, relative to the height of the screen.
    """
    font = get_font(size)
    y = int(screen.get_height() * top)
    for line in text.split("\n"):
        outline = font.render(line, True, (40, 30, 60))
        rect = outline.get_rect(center=(screen.get_width() // 2, y))
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (3, 3), (-3, 3), (4, 7)):
            screen.blit(outline, rect.move(dx, dy))
        screen.blit(font.render(line, True, (255, 236, 170)), rect)
        y += rect.height


def draw_icons_gauge(
    screen: pygame.Surface,
    icon: pygame.Surface,
    empty_icon: pygame.Surface,
    score: int,
    max_score: int,
) -> None:
    """One icon for each point to collect, on top of the screen."""
    step = min(icon.get_width() + 6, (screen.get_width() - 20) // max(max_score, 1))
    left = (screen.get_width() - step * max_score) // 2
    for index in range(max_score):
        screen.blit(icon if index < score else empty_icon, (left + index * step, 14))


def format_time(duration: float) -> str:
    minutes, seconds = divmod(int(duration), 60)
    return f"{minutes}:{seconds:02d}"


def draw_victory(screen: pygame.Surface, stars: int, text: str) -> None:
    """Winning message, with up to 3 stars"""
    zoom = screen.get_height() / 1280
    draw_banner(screen, "GAGNÉ !", round(150 * zoom))
    center = pygame.Vector2(screen.get_width() / 2, screen.get_height() * 0.36)
    for index in range(3):
        points = []
        for step in range(10):
            radius = (62 if step % 2 == 0 else 27) * zoom
            point = pygame.Vector2(0, -radius).rotate(step * 36)
            points.append(center + point + ((index - 1) * 140 * zoom, 0))
        color = (255, 214, 70) if index < stars else (90, 110, 140)
        pygame.draw.polygon(screen, color, points)
        pygame.draw.polygon(screen, (120, 70, 20), points, max(2, round(5 * zoom)))
    image = get_font(round(80 * zoom)).render(text, True, (40, 34, 70))
    screen.blit(image, image.get_rect(center=center + (0, 110 * zoom)))


def draw_marker_status(screen: pygame.Surface, angle: float) -> None:
    """Small handlebars in the corner: the marker held by the player is detected."""
    zoom = screen.get_height() / 1280
    center = pygame.Vector2(80 * zoom, screen.get_height() - 80 * zoom)
    pygame.draw.circle(screen, (40, 34, 70), center, 62 * zoom)
    pygame.draw.circle(screen, (110, 220, 140), center, 62 * zoom, round(6 * zoom) or 1)

    def turn(x, y):
        return center + pygame.Vector2(x, y).rotate(angle) * zoom

    pygame.draw.line(screen, WHITE, turn(-46, 0), turn(46, 0), round(10 * zoom) or 1)
    for color, half in ((WHITE, 22), ((40, 34, 70), 16), (WHITE, 7)):
        corners = ((-half, -half), (half, -half), (half, half), (-half, half))
        pygame.draw.polygon(screen, color, [turn(x, y) for x, y in corners])
