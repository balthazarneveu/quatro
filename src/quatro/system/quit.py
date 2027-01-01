import pygame

from quatro.sound.sound import stop_all_sounds

QUIT = "quit"


def handle_quit(keys, context: dict) -> bool:
    """Process the window events. Returns False if the user wants to quit (also stored in context)"""
    quit_requested = any(event.type == pygame.QUIT for event in pygame.event.get())
    quit_requested = quit_requested or keys[pygame.K_ESCAPE] or keys[pygame.K_q]
    context[QUIT] = quit_requested
    if quit_requested:
        stop_all_sounds()
    return not quit_requested
