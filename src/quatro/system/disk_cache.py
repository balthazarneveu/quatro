"""Keep on the disk what is slow to prepare: painted lands, prerendered sprites.

Everything is forgotten as soon as the code changes. script/prepare_worlds.py fills it.
"""

import hashlib
import io
import os
import pickle
import shutil
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

import pygame

FOLDER = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "quatro"
SOURCES = Path(__file__).parent.parent
ASSETS = ("graphics", "games")  # Folders of the code which creates the images
saving = False  # Only when somebody really plays, not in the tests


@lru_cache(maxsize=1)
def get_version() -> str:
    """Depends on the code"""
    digest = hashlib.sha1(pygame.version.ver.encode())
    for folder in ASSETS:
        for path in sorted((SOURCES / folder).rglob("*.py")):
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _create_surface(pixels: bytes, size, has_alpha: bool, flags: int, alpha, colorkey):
    image = pygame.image.frombytes(pixels, size, "RGBA" if has_alpha else "RGB")
    image = image.convert_alpha() if has_alpha else image.convert()
    fast = flags & pygame.RLEACCEL
    if colorkey is not None:
        image.set_colorkey(colorkey, fast)
    if alpha is not None:
        image.set_alpha(alpha, fast)
    return image


class _Pickler(pickle.Pickler):
    def reducer_override(self, item):
        if not isinstance(item, pygame.Surface):
            return NotImplemented
        has_alpha = (
            bool(item.get_flags() & pygame.SRCALPHA) and item.get_bitsize() == 32
        )
        pixels = pygame.image.tobytes(item, "RGBA" if has_alpha else "RGB")
        flags = item.get_flags()
        state = pixels, item.get_size(), has_alpha, flags, item.get_alpha()
        return _create_surface, (*state, item.get_colorkey())


def cached(name: str, create: Callable[[], Any]) -> Any:
    """Result of `create`, which must always be the same for this name"""
    path = FOLDER / get_version() / f"{name}.pickle"
    try:
        return pickle.loads(zlib.decompress(path.read_bytes()))
    except FileNotFoundError:
        pass
    except Exception as error:  # Damaged: create it again
        print(f"{path} can't be read: {error}")
    result = create()
    if not saving:
        return result
    try:
        _save(path, result)
    except (OSError, pickle.PicklingError, TypeError, AttributeError) as error:
        print(f"{name} can't be kept on the disk: {error}")
    return result


def _save(path: Path, result: Any) -> None:
    buffer = io.BytesIO()
    _Pickler(buffer, pickle.HIGHEST_PROTOCOL).dump(result)
    if not path.parent.exists():
        path.parent.mkdir(parents=True)
        forget_old_versions()
    temporary = path.with_suffix(f".{os.getpid()}")
    # Fast, and the memory card is slower than the decompression
    temporary.write_bytes(zlib.compress(buffer.getbuffer(), 1))
    temporary.replace(path)


def remember(owner: Any, load: Callable[[], None], *parameters) -> None:
    """Call owner.load(), which only adds attributes to its owner, or find them again.

    Args:
        parameters: everything the images depend on, such as the zoom
    """

    def create() -> dict:
        before = set(vars(owner))
        load()
        return {k: v for k, v in vars(owner).items() if k not in before}

    words = [type(owner).__name__, load.__name__.strip("_"), *map(str, parameters)]
    vars(owner).update(cached("-".join(words), create))


def forget_old_versions() -> None:
    if FOLDER.exists():
        for path in FOLDER.iterdir():
            if path.is_dir() and path.name != get_version():
                shutil.rmtree(path, ignore_errors=True)
