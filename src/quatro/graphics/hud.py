"""Text and gauges displayed on top of the games."""

from functools import lru_cache
from typing import Sequence, Tuple

import pygame

WHITE = (255, 255, 255)


@lru_cache(maxsize=None)
def get_font(size: int) -> pygame.font.Font:
    return pygame.font.SysFont(None, size)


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


def draw_banner(screen: pygame.Surface, text: str, size: int = 110) -> None:
    """Big outlined text in the upper part of the screen, one line after the other."""
    font = get_font(size)
    y = screen.get_height() // 4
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
