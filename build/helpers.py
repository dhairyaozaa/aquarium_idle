import random
from typing import Dict, Tuple

import pygame

from aquarium_app import settings as cfg


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def rnd(lo, hi):
    return random.uniform(lo, hi)


def mix_color(a, b, t) -> Tuple[int, int, int]:
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


_font_cache: Dict[Tuple[int, bool], pygame.font.Font] = {}


def fnt(size: int, bold: bool = False) -> pygame.font.Font:
    key = (size, bold)
    if key not in _font_cache:
        for name in ("Bahnschrift", "Trebuchet MS", "Segoe UI", "Verdana", None):
            try:
                _font_cache[key] = pygame.font.SysFont(name, size, bold=bold)
                break
            except Exception:
                pass
        if key not in _font_cache:
            _font_cache[key] = pygame.font.Font(None, size)
            if bold:
                _font_cache[key].set_bold(True)
    return _font_cache[key]


def draw_rrect(surf, color, rect, r=8, alpha=None, border=0, border_color=None):
    rect = pygame.Rect(rect)
    if alpha is not None:
        tmp = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*color[:3], alpha), (0, 0, rect.w, rect.h), border_radius=r)
        if border and border_color:
            pygame.draw.rect(
                tmp,
                (*border_color[:3], min(alpha + 40, 255)),
                (0, 0, rect.w, rect.h),
                border,
                border_radius=r,
            )
        surf.blit(tmp, rect.topleft)
    else:
        pygame.draw.rect(surf, color, rect, border_radius=r)
        if border and border_color:
            pygame.draw.rect(surf, border_color, rect, border, border_radius=r)
    return rect


def draw_text(surf, text, pos, color=cfg.TXT, size=16, anchor="topleft", bold=False):
    rendered = fnt(size, bold=bold).render(str(text), True, color)
    rect = rendered.get_rect(**{anchor: pos})
    surf.blit(rendered, rect)
    return rect
