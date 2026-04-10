from __future__ import annotations

import math
import random
from typing import List, Tuple

import pygame

from aquarium_app import settings as cfg
from aquarium_app.data import PLANT_TYPES
from aquarium_app.effects import Bubble
from aquarium_app.helpers import clamp, lerp, rnd

P = cfg.PIXEL_SZ


def _snap(v: float) -> int:
    return round(v / P) * P


def _branch_points(rs, x0, y0, angle_deg, length, depth, spread, lr, pts_out, shade=0.5):
    if depth == 0 or length < P:
        return

    rad = math.radians(angle_deg)
    x1 = x0 + math.cos(rad) * length
    y1 = y0 - math.sin(rad) * length
    dist = max(1.0, math.hypot(x1 - x0, y1 - y0))
    steps = max(1, int(dist / P))

    for i in range(steps + 1):
        t = i / steps
        px = _snap(x0 + (x1 - x0) * t)
        py = _snap(y0 + (y1 - y0) * t)
        pts_out.append((px, py, clamp(shade + rs.uniform(-0.18, 0.18), 0.0, 1.0)))

    jitter = rs.uniform(-6, 6)
    _branch_points(rs, x1, y1, angle_deg - spread + jitter, length * lr, depth - 1, spread * 0.88, lr, pts_out, shade - 0.12)
    _branch_points(rs, x1, y1, angle_deg + spread + jitter, length * lr, depth - 1, spread * 0.88, lr, pts_out, shade + 0.08)


def _gen_kelp_pattern(rs, h) -> List[Tuple]:
    pts = []
    stems = rs.randint(2, 4)
    for stem_idx in range(stems):
        cx = (stem_idx - stems // 2) * P * 2 + rs.randint(-P, P)
        rows = int(h / P) + 2
        for row in range(rows):
            if rs.random() < 0.25:
                cx = clamp(cx + rs.choice([-P, P]), -P * 6, P * 6)
            shade = rs.uniform(0.25, 0.85)
            pts.append((cx, -row * P, shade, 0))
            if rs.random() < 0.45:
                leaf_x = cx + rs.choice([-P, P]) * (1 + int(rs.random() < 0.3))
                pts.append((leaf_x, -row * P, shade * 0.65, 1))
            if rs.random() < 0.12:
                pts.append((cx + P, -row * P, shade * 0.78, 0))
    return pts


def _gen_coral_red_pattern(rs, h) -> List[Tuple]:
    raw: List[Tuple[float, float, float]] = []
    _branch_points(rs, 0, 0, 90, h * 0.90, 5, 24, 0.66, raw)
    return [(x, y, s, 0) for x, y, s in raw]


def _gen_coral_blue_pattern(rs, h) -> List[Tuple]:
    raw: List[Tuple[float, float, float]] = []
    _branch_points(rs, 0, 0, 90, h * 0.70, 4, 58, 0.58, raw)
    for _ in range(3):
        side_raw: List[Tuple[float, float, float]] = []
        ang = (rs.uniform(15, 65) + 90) * rs.choice([-1, 1])
        _branch_points(rs, 0, -int(h * 0.28), ang, h * 0.48, 3, 48, 0.55, side_raw)
        raw.extend([(x, y - int(h * 0.28), s) for x, y, s in side_raw])
    return [(x, y, s, 0) for x, y, s in raw]


def _gen_anemone_pattern(rs, h) -> List[Tuple]:
    pts = []
    tentacles = rs.randint(6, 10)
    for i in range(tentacles):
        ang = 90 + rs.uniform(-70, 70)
        tlen = h * rs.uniform(0.55, 1.0)
        raw: List[Tuple[float, float, float]] = []
        _branch_points(rs, 0, 0, ang, tlen, 1, 0, 1.0, raw, shade=0.5 + i * 0.05)
        pts.extend([(x, y, s, i % 2) for x, y, s in raw])
        rad = math.radians(ang)
        tx = _snap(math.cos(rad) * tlen)
        ty = _snap(-math.sin(rad) * tlen)
        for ddx in (0, P):
            for ddy in (0, P):
                pts.append((tx + ddx - P // 2, ty + ddy - P // 2, 0.85, 0))
    return pts


def _gen_mushroom_pattern(rs, h) -> List[Tuple]:
    pts = []
    stalk_h = int(h * 0.42 / P) * P
    cx = 0
    for row in range(int(stalk_h / P) + 1):
        if rs.random() < 0.18:
            cx = clamp(cx + rs.choice([-P, P]), -P, P)
        pts.append((cx, -row * P, rs.uniform(0.4, 0.8), 0))

    dome_rx = int(h * 0.58)
    dome_ry = int(h * 0.32)
    cap_y = -stalk_h
    for dx in range(-dome_rx, dome_rx + P, P):
        for dy in range(-dome_ry, dome_ry + P, P):
            nx = dx / max(1, dome_rx)
            ny = dy / max(1, dome_ry)
            if nx * nx + ny * ny <= 1.08:
                shade = rs.uniform(0.3, 0.9)
                variant = 1 if ny < -0.3 else 0
                pts.append((_snap(dx), _snap(cap_y + dy), shade, variant))
    return pts


def _gen_tube_worms_pattern(rs, h) -> List[Tuple]:
    """Cluster of vertical tubes with feathery tops."""
    pts = []
    tubes = rs.randint(4, 8)
    for i in range(tubes):
        cx = (i - tubes // 2) * P * 2 + rs.randint(-P, P)
        tube_h = int(h * rs.uniform(0.55, 1.0) / P) * P
        for row in range(int(tube_h / P) + 1):
            shade = rs.uniform(0.3, 0.75)
            pts.append((cx, -row * P, shade, 0))
        # Feathery crown
        for f in range(6):
            ang = math.radians(-90 + f * 30 + rs.uniform(-8, 8))
            fl = int(h * 0.22)
            for step in range(int(fl / P)):
                fx = cx + int(math.cos(ang) * step * P)
                fy = -tube_h - step * P
                pts.append((fx, fy, rs.uniform(0.6, 0.95), 1))
    return pts


def _gen_brain_coral_pattern(rs, h) -> List[Tuple]:
    """Dome with ridge-like grooves."""
    pts = []
    r_x = int(h * 0.80)
    r_y = int(h * 0.55)
    for dx in range(-r_x, r_x + P, P):
        for dy in range(-r_y, r_y + P, P):
            nx = dx / max(1, r_x)
            ny = dy / max(1, r_y)
            if nx * nx + ny * ny <= 1.04:
                # Ridge pattern using sine
                ridge = math.sin(dx * 0.22 + dy * 0.08) > 0.2
                shade = rs.uniform(0.35, 0.85)
                variant = 1 if ridge else 0
                pts.append((_snap(dx), _snap(dy), shade, variant))
    return pts


def _gen_bubble_coral_pattern(rs, h) -> List[Tuple]:
    """Short stalk with inflated bubble clusters on top."""
    pts = []
    # Stalk
    stalk_h = int(h * 0.35 / P) * P
    for row in range(int(stalk_h / P) + 1):
        pts.append((0, -row * P, rs.uniform(0.4, 0.7), 0))
    # Bubble clusters
    bubbles_count = rs.randint(5, 9)
    for i in range(bubbles_count):
        bx = rs.randint(-int(h * 0.6), int(h * 0.6))
        by = -stalk_h - rs.randint(P, int(h * 0.5))
        br = rs.randint(int(h * 0.12), int(h * 0.22))
        for dx in range(-br, br + P, P):
            for dy in range(-br, br + P, P):
                if dx * dx + dy * dy <= br * br:
                    shade = 0.85 if math.hypot(dx - br // 3, dy - br // 3) < br * 0.35 else rs.uniform(0.4, 0.75)
                    pts.append((_snap(bx + dx), _snap(by + dy), shade, i % 2))
    return pts


def _gen_sea_fan_pattern(rs, h) -> List[Tuple]:
    """Wide spreading fan with many thin branches."""
    raw: List[Tuple[float, float, float]] = []
    # Central stalk
    for row in range(int(h * 0.25 / P)):
        raw.append((0, -row * P, rs.uniform(0.4, 0.7)))
    # Fan branches — spread wide
    _branch_points(rs, 0, -int(h * 0.2), 90, h * 0.85, 5, 68, 0.62, raw)
    for side in [-1, 1]:
        side_raw: List[Tuple[float, float, float]] = []
        _branch_points(rs, 0, -int(h * 0.35), 90 + side * 38, h * 0.55, 3, 44, 0.58, side_raw)
        raw.extend(side_raw)
    return [(x, y, s, 0) for x, y, s in raw]


class Plant:
    def __init__(self, kind: str, x: float, floor_y: int):
        self.kind = kind
        self.data = PLANT_TYPES[kind]
        self.x = x
        self.floor_y = floor_y
        self.t = rnd(0, math.tau)
        self.sway_speed = rnd(0.018, 0.038)
        self.sway_amp = rnd(3.5, 8.0)
        # Start plants at a small positive growth so newly placed plants
        # don't immediately trigger the "wither" removal check (threshold 0.015).
        self.growth = 0.05
        # Make plants grow to full size in 5 minutes (fast rate)
        self.grow_speed = cfg.GROW_FAST
        self.bubbles: List[Bubble] = []
        self.bubble_cd = rnd(60, 130)
        self.seed = random.randint(0, 2**30)
        self.being_nibbled = False
        # visual shake when being nibbled
        self._nibble_shake = 0.0
        self._pixel_pattern: List[Tuple] = []
        self._build_pattern()

    def _build_pattern(self):
        rs = random.Random(self.seed)
        height = self.data["height"]
        if self.kind in {"seagrass", "kelp"}:
            raw = _gen_kelp_pattern(rs, height)
        elif self.kind == "coral_red":
            raw = _gen_coral_red_pattern(rs, height)
        elif self.kind == "coral_blue":
            raw = _gen_coral_blue_pattern(rs, height)
        elif self.kind == "anemone":
            raw = _gen_anemone_pattern(rs, height)
        elif self.kind == "mushroom_coral":
            raw = _gen_mushroom_pattern(rs, height)
        elif self.kind == "tube_worms":
            raw = _gen_tube_worms_pattern(rs, height)
        elif self.kind == "brain_coral":
            raw = _gen_brain_coral_pattern(rs, height)
        elif self.kind == "bubble_coral":
            raw = _gen_bubble_coral_pattern(rs, height)
        elif self.kind == "sea_fan":
            raw = _gen_sea_fan_pattern(rs, height)
        else:
            raw = _gen_kelp_pattern(rs, height)
        self._pixel_pattern = [point if len(point) == 4 else (*point, 0) for point in raw]

    @property
    def o2_rate(self):
        return self.data["o2"] * max(0.05, self.growth)

    def damage(self, amount: float) -> bool:
        self.growth = max(0.0, self.growth - amount)
        # Switch to slow recovery after being nibbled
        self.grow_speed = cfg.GROW_SLOW
        return self.growth < 0.015

    def update(self, dt: float):
        self.t += self.sway_speed * dt
        self.growth = min(1.0, self.growth + self.grow_speed * dt)
        self.bubble_cd -= dt
        if self.bubble_cd <= 0:
            self.bubble_cd = rnd(90, 160)
            height = self.data["height"] * max(0.05, self.growth)
            self.bubbles.append(Bubble(self.x + rnd(-6, 6), self.floor_y - height - 4, rnd(1.2, 2.8)))

        for bubble in self.bubbles:
            bubble.update(dt)
        self.bubbles = [bubble for bubble in self.bubbles if bubble.alive]
        # update nibble shake visual (increased when being eaten)
        if self.being_nibbled:
            self._nibble_shake = min(6.0, self._nibble_shake + 0.6 * dt)
        else:
            self._nibble_shake = max(0.0, self._nibble_shake - 0.3 * dt)
        # reset flag (fish will re-set it next frame if still nibbling)
        self.being_nibbled = False

    def draw(self, surf: pygame.Surface):
        # apply a small horizontal shake while being nibbled for better feedback
        shake_offset = int(math.sin(self.t * 12 + (self.seed % 100) * 0.12) * self._nibble_shake)
        base_x = int(self.x + shake_offset)
        base_y = self.floor_y
        growth = max(0.015, self.growth)
        max_h = self.data["height"] * growth
        sway = math.sin(self.t) * self.sway_amp * growth
        color_a = self.data["color"]
        color_b = self.data["color2"]

        if self.being_nibbled and int(self.t * 22) % 4 < 2:
            color_a = tuple(min(255, c + 38) for c in color_a)
            color_b = tuple(min(255, c + 28) for c in color_b)

        for rx, ry, shade, variant in self._pixel_pattern:
            if -ry > max_h:
                continue
            h_frac = min(1.0, -ry / max(1.0, max_h))
            sx = int(sway * h_frac)
            px = base_x + int(rx) + sx
            py = base_y + int(ry)
            base_color = color_a if variant == 0 else color_b
            if shade > 0.72:
                color = tuple(min(255, v + 16) for v in base_color)
            elif shade < 0.28:
                color = tuple(max(0, v - 16) for v in base_color)
            else:
                color = base_color

            half = cfg.PIXEL_SZ // 2
            if cfg.TANK.left + 2 <= px <= cfg.TANK.right - 2 and cfg.TANK.top + 2 <= py <= cfg.SAND_Y:
                pygame.draw.rect(surf, color, (px - half, py - half, cfg.PIXEL_SZ, cfg.PIXEL_SZ))

        if 0.02 < growth < 0.98:
            bar_w = 30
            bar_h = 3
            bar_x = base_x - bar_w // 2
            bar_y = base_y - int(max_h) - 10
            if cfg.TANK.top + 20 < bar_y < cfg.SAND_Y - 4:
                pygame.draw.rect(surf, (25, 25, 25), (bar_x, bar_y, bar_w, bar_h), border_radius=2)
                fill_w = int(bar_w * growth)
                if fill_w > 0:
                    bar_color = tuple(int(lerp(cfg.WARN_C[i], cfg.O2_GREEN[i], growth)) for i in range(3))
                    pygame.draw.rect(surf, bar_color, (bar_x, bar_y, fill_w, bar_h), border_radius=2)

        for bubble in self.bubbles:
            bubble.draw(surf)