from __future__ import annotations

import math

import pygame

from aquarium_app import settings as cfg
from aquarium_app.helpers import clamp, fnt, lerp, rnd

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None


class WaterShader:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self._t = 0.0
        self._frame = 0
        self._cw = max(1, w // 6)
        self._ch = max(1, h // 6)
        if HAS_NUMPY:
            xs = np.linspace(0, 2 * np.pi, self._cw, dtype=np.float32)
            ys = np.linspace(0, 2 * np.pi, self._ch, dtype=np.float32)
            self._gx, self._gy = np.meshgrid(xs, ys)
        self._caustic_surf = None
        self._caustic_frame = -999

    def update(self, dt_sec: float):
        self._t += dt_sec
        self._frame += 1

    def _build_caustics(self):
        if self._frame - self._caustic_frame < 3 and self._caustic_surf is not None:
            return self._caustic_surf

        self._caustic_frame = self._frame
        t = self._t
        if HAS_NUMPY:
            field = (
                np.sin(self._gx * 1.1 + t * 1.3) * np.cos(self._gy * 1.4 - t * 0.8)
                + np.sin(self._gx * 2.0 - self._gy * 0.9 + t * 0.7) * 0.55
                + np.cos(self._gx * 0.7 + self._gy * 1.8 + t * 1.7) * 0.35
            )
            lo, hi = field.min(), field.max()
            norm = (field - lo) / (hi - lo + 1e-7)
            bright = np.clip((norm - 0.85) * 6.5, 0, 1).astype(np.float32)
            small = pygame.Surface((self._cw, self._ch), pygame.SRCALPHA)
            pixels = pygame.surfarray.pixels3d(small)
            pixels[:, :, 0] = np.clip(bright * 55, 0, 255).astype(np.uint8).T
            pixels[:, :, 1] = np.clip(bright * 75, 0, 255).astype(np.uint8).T
            pixels[:, :, 2] = np.clip(bright * 90, 0, 255).astype(np.uint8).T
            del pixels
            alpha = pygame.surfarray.pixels_alpha(small)
            alpha[:, :] = np.clip(bright * 22, 0, 255).astype(np.uint8).T
            del alpha
            surf = pygame.transform.scale(small, (self.w, self.h))
        else:
            surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
            for _ in range(8):
                pygame.draw.circle(
                    surf,
                    (80, 130, 180, 12),
                    (int(rnd(0, self.w)), int(rnd(0, self.h))),
                    int(rnd(30, 70)),
                )

        self._caustic_surf = surf
        return surf

    def _build_rays(self):
        surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        t = self._t
        for i in range(7):
            cx = self.w * (0.08 + (i / 7) * 0.84 + 0.018 * math.sin(t * 0.22 + i * 1.1))
            length = self.h * 0.9
            spread = 14 + 5 * math.sin(t * 0.18 + i)
            angle = math.radians(88 + 5 * math.sin(t * 0.14 + i * 0.9))
            dx = math.cos(angle) * length * 0.5
            dy = math.sin(angle) * length
            alpha = clamp(int(6 + 5 * math.sin(t * 0.4 + i)), 0, 255)
            pts = [
                (cx - spread * 0.5, 0),
                (cx + spread * 0.5, 0),
                (cx + dx + spread * 1.5, dy),
                (cx + dx - spread * 1.5, dy),
            ]
            pygame.draw.polygon(surf, (140, 195, 240, alpha), pts)
        return surf

    def render(self, surf, rect):
        surf.blit(self._build_caustics(), rect.topleft)
        surf.blit(self._build_rays(), rect.topleft)
        sy = rect.top + 5
        t = self._t * 2.2
        for x in range(rect.left, rect.right, 6):
            wy = sy + int(2.0 * math.sin(x * 0.048 + t))
            pygame.draw.circle(surf, (120, 185, 240), (x, wy), 1)


class Bubble:
    def __init__(self, x, y, radius=None):
        self.x = x
        self.y = y
        self.r = radius or rnd(2, 6)
        self.vx = rnd(-0.35, 0.35)
        self.vy = rnd(-0.75, -0.28)
        self.t = rnd(0, math.tau)
        self.life = rnd(70, 200)
        self.age = 0.0

    @property
    def alive(self):
        return self.age < self.life and self.y > cfg.TANK.top

    def update(self, dt):
        self.age += dt
        self.t += 0.055 * dt
        self.x += (self.vx + math.sin(self.t * 2.8) * 0.28) * dt
        self.y += self.vy * dt
        self.vx *= 0.992

    def draw(self, surf):
        alpha = int(190 * max(0, 1 - self.age / self.life))
        radius = max(1, int(self.r))
        tmp = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        cx, cy = radius + 2, radius + 2
        pygame.draw.circle(tmp, (*cfg.BUBBLE_C, alpha), (cx, cy), radius, 1)
        pygame.draw.circle(tmp, (255, 255, 255, alpha // 3), (cx - 1, cy - 1), max(1, radius - 1), 1)
        surf.blit(tmp, (int(self.x) - radius - 2, int(self.y) - radius - 2))


class FloatText:
    def __init__(self, text, x, y, color=cfg.COIN_C, size=17):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.vy = -0.72
        self.age = 0
        self.life = 95
        self.color = color
        self.size = size

    @property
    def alive(self):
        return self.age < self.life

    def update(self, dt):
        self.age += dt
        self.y += self.vy * dt
        self.vy *= 0.975

    def draw(self, surf):
        alpha = int(255 * max(0, 1 - self.age / self.life))
        shadow = fnt(self.size, bold=True).render(self.text, True, (0, 0, 0))
        shadow.set_alpha(alpha // 3)
        label = fnt(self.size, bold=True).render(self.text, True, self.color)
        label.set_alpha(alpha)
        pos = (int(self.x) - label.get_width() // 2, int(self.y))
        surf.blit(shadow, (pos[0] + 1, pos[1] + 1))
        surf.blit(label, pos)


def build_glass_bg() -> pygame.Surface:
    surf = pygame.Surface((cfg.SW, cfg.SH), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    for y in range(cfg.TANK.h):
        t = y / max(1, cfg.TANK.h - 1)
        r = int(lerp(18, 4, t))
        g = int(lerp(55, 16, t))
        b = int(lerp(115, 42, t))
        a = int(lerp(155, 185, t))
        pygame.draw.line(surf, (r, g, b, a), (cfg.TANK.left, cfg.TANK.top + y), (cfg.TANK.right, cfg.TANK.top + y))
    pygame.draw.rect(surf, (80, 160, 255, 140), cfg.TANK, 3, border_radius=6)
    pygame.draw.rect(surf, (4, 10, 22, 205), (0, 0, cfg.SW, 64))
    pygame.draw.line(surf, (*cfg.UI_BORDER, 190), (0, 63), (cfg.SW, 63), 1)
    pygame.draw.rect(surf, (4, 10, 22, 205), (0, cfg.SH - 54, cfg.SW, 54))
    pygame.draw.line(surf, (*cfg.UI_BORDER, 190), (0, cfg.SH - 54), (cfg.SW, cfg.SH - 54), 1)
    return surf
