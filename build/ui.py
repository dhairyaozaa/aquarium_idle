import pygame

from aquarium_app import settings as cfg
from aquarium_app.helpers import clamp, draw_rrect, draw_text, mix_color


def draw_panel(
    surf,
    rect,
    *,
    fill=None,
    fill2=None,
    border=None,
    radius=12,
    alpha=220,
    shadow=True,
):
    rect = pygame.Rect(rect)
    fill = fill or cfg.CARD_BG
    fill2 = fill2 or fill
    border = border or cfg.CARD_EDGE_SOFT

    if shadow:
        # Subtler shadow for a cleaner look
        draw_rrect(surf, (0, 0, 0), rect.inflate(8, 10).move(0, 4), r=radius + 4, alpha=30)

    tmp = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    for y in range(rect.h):
        t = y / max(1, rect.h - 1)
        color = mix_color(fill, fill2, t)
        pygame.draw.line(tmp, (*color, alpha), (0, y), (rect.w, y))

    pygame.draw.rect(tmp, (*border, min(255, alpha + 8)), tmp.get_rect(), 1, border_radius=radius)
    # small top sheen removed for minimalism
    if rect.h > 28 and rect.w > radius * 2:
        pygame.draw.line(tmp, (255, 255, 255, 12), (radius, 1), (rect.w - radius, 1))
    surf.blit(tmp, rect.topleft)
    return rect


def draw_meter(surf, rect, value, fill_color, *, bg_color=(10, 18, 32), border_color=None):
    rect = pygame.Rect(rect)
    border_color = border_color or cfg.CARD_EDGE_SOFT
    radius = max(6, rect.h // 2)

    draw_rrect(surf, bg_color, rect, r=radius, alpha=225)
    inner = rect.inflate(-4, -4)
    value = clamp(value, 0.0, 1.0)

    if value > 0 and inner.w > 0:
        fill_rect = inner.copy()
        fill_rect.width = max(6, int(inner.w * value))
        fill_rect.width = min(fill_rect.width, inner.w)
        tmp = pygame.Surface((fill_rect.w, fill_rect.h), pygame.SRCALPHA)
        top = mix_color(fill_color, (255, 255, 255), 0.18)
        bottom = mix_color(fill_color, (0, 0, 0), 0.16)
        for y in range(fill_rect.h):
            t = y / max(1, fill_rect.h - 1)
            color = mix_color(top, bottom, t)
            pygame.draw.line(tmp, (*color, 255), (0, y), (fill_rect.w, y))
        pygame.draw.rect(tmp, (*mix_color(fill_color, (255, 255, 255), 0.35), 255), tmp.get_rect(), 1, border_radius=radius)
        surf.blit(tmp, fill_rect.topleft)

    pygame.draw.rect(surf, border_color, rect, 1, border_radius=radius)
    return rect


def draw_chip(surf, rect, label, fill, *, text_color=cfg.TXT, border=None, bold=False):
    draw_panel(
        surf,
        rect,
        fill=fill,
        fill2=mix_color(fill, (0, 0, 0), 0.15),
        border=border or mix_color(fill, (255, 255, 255), 0.25),
        radius=max(8, pygame.Rect(rect).h // 2),
        alpha=228,
        shadow=False,
    )
    draw_text(surf, label, pygame.Rect(rect).center, text_color, 12, anchor="center", bold=bold)


def draw_button(surf, rect, label, mouse_pos, *, active=False, emphasis=False, disabled=False, size=14):
    rect = pygame.Rect(rect)
    hovered = rect.collidepoint(mouse_pos)

    if disabled:
        fill = (36, 44, 60)
        fill2 = (26, 32, 44)
        border = (70, 82, 104)
        text_color = cfg.TXT_DIM
    elif active or emphasis:
        fill = mix_color(cfg.BTN_BLUE, cfg.BTN_HOV, 0.36 if hovered else 0.18)
        fill2 = mix_color(fill, (0, 0, 0), 0.18)
        border = cfg.CARD_EDGE
        text_color = cfg.TXT
    else:
        fill = cfg.CARD_HOVER if hovered else cfg.CARD_BG
        fill2 = mix_color(fill, cfg.CARD_BG_ALT, 0.35)
        border = cfg.CARD_EDGE if hovered else cfg.CARD_EDGE_SOFT
        text_color = cfg.TXT if hovered else cfg.TXT_DIM

    # Slightly flatter buttons and less pronounced shadow
    draw_panel(surf, rect, fill=fill, fill2=fill2, border=border, radius=10, alpha=230, shadow=False)
    draw_text(surf, label, rect.center, text_color, size, anchor="center", bold=True)
    return hovered


def draw_scrollbar(surf, rect, max_scroll, current_scroll):
    if max_scroll <= 0:
        return

    rect = pygame.Rect(rect)
    draw_panel(surf, rect, fill=(10, 18, 32), fill2=(14, 24, 42), border=cfg.CARD_EDGE_SOFT, radius=999, alpha=215, shadow=False)

    thumb_h = max(34, int(rect.h * min(1.0, rect.h / (rect.h + max_scroll))))
    travel = max(0, rect.h - thumb_h)
    frac = 0.0 if max_scroll <= 0 else clamp(current_scroll / max_scroll, 0.0, 1.0)
    thumb = pygame.Rect(rect.left + 2, rect.top + 2 + int(travel * frac), rect.w - 4, thumb_h - 4)
    draw_panel(
        surf,
        thumb,
        fill=cfg.CARD_EDGE,
        fill2=cfg.BTN_HOV,
        border=(220, 240, 255),
        radius=999,
        alpha=238,
        shadow=False,
    )
