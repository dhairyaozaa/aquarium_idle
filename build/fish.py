from __future__ import annotations

import math
import random
from typing import List, Optional, TYPE_CHECKING

import pygame

from aquarium_app import settings as cfg
from aquarium_app.data import FISH_SPECIES, HERBIVORE_SPECIES, PREDATOR_SPECIES, SCHOOLING_SPECIES
from aquarium_app.helpers import clamp, draw_rrect, draw_text, rnd, mix_color
from aquarium_app.ui import draw_meter

if TYPE_CHECKING:
    from aquarium_app.plants import Plant

NAME_COST = 25  # coins to name a fish


class Fish:
    _counter = 0

    def __init__(self, kind: str, x=None, y=None):
        Fish._counter += 1
        self.id = Fish._counter
        self.kind = kind
        self.data = FISH_SPECIES[kind]
        self.x = float(x or rnd(cfg.TANK.left + 70, cfg.TANK.right - 70))
        self.y = float(y or rnd(cfg.TANK.top + 80, cfg.SAND_Y - 70))
        self.tx = self.x
        self.ty = self.y
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.t = rnd(0, math.tau)
        self.tail_t = rnd(0, math.tau)
        self.target_cd = 0.0
        self.happiness = 1.0
        self.scale = 0.0
        self.selected = False
        self.accessory: Optional[str] = None
        self.name: Optional[str] = None  # custom name

        base_col = self.data.get("color")
        base_fin = self.data.get("fin_color")
        def _vary(col):
            return tuple(max(0, min(255, int(c * rnd(0.88, 1.12)))) for c in col)
        self.color = _vary(base_col)
        self.fin_color = _vary(base_fin)
        self.pattern_seed = rnd(0.0, 1.0)

        self.pregnant = False
        self.gestation = 0.0
        self.mate_colors = None
        self.mate_accessory = None

        self.nibble_cd = rnd(15 * cfg.FPS, 50 * cfg.FPS) if kind in HERBIVORE_SPECIES else 1e9
        self.nibble_target: Optional[Plant] = None
        self.nibbling = False
        self.hunger = rnd(0.0, 0.25)
        self.repro_cd = rnd(cfg.REPRO_INTERVAL_MIN_SEC * cfg.FPS, cfg.REPRO_INTERVAL_MAX_SEC * cfg.FPS)
        self.flee_cd = 0.0
        self.nibble_anim = 0.0

        # Predators hunt on short cooldown (3-8s)
        self.hunt_cd = rnd(3 * cfg.FPS, 8 * cfg.FPS) if kind in PREDATOR_SPECIES else 1e9
        self.hunt_target: Optional[Fish] = None

        # Low-O2 suffocation counter
        self.suffocate_t = 0.0

    @property
    def size(self):
        return self.data["size"]

    @property
    def income_rate(self):
        return self.data["income"] * self.happiness

    @property
    def dying(self) -> bool:
        """True when fish should be removed (suffocated)."""
        return self.suffocate_t >= 1.0

    def _new_wander_target(self):
        self.tx = rnd(cfg.TANK.left + 90, cfg.TANK.right - 90)
        self.ty = rnd(cfg.TANK.top + 55, cfg.SAND_Y - 55)
        self.target_cd = rnd(130, 320)

    def update(self, dt: float, o2: float, plants: List[Plant], all_fish: List[Fish]) -> Optional[Fish]:
        self.t += 0.028 * dt
        self.tail_t += 0.115 * dt
        self.scale = min(1.0, self.scale + 0.018 * dt)
        self.hunger = min(1.0, self.hunger + cfg.HUNGER_RATE * dt)

        # Happiness & suffocation
        if o2 < 0.10:
            self.happiness = max(0.0, self.happiness - 0.0012 * dt)
            self.suffocate_t += 0.0006 * dt  # ~28 min to die at critical O2
        elif o2 < 0.25:
            self.happiness = max(0.08, self.happiness - 0.00055 * dt)
            self.suffocate_t = max(0.0, self.suffocate_t - 0.0002 * dt)
        elif o2 < 0.55:
            self.happiness = max(0.45, self.happiness - 0.00010 * dt)
            self.suffocate_t = max(0.0, self.suffocate_t - 0.0003 * dt)
        else:
            self.happiness = min(1.0, self.happiness + 0.00018 * dt)
            self.suffocate_t = max(0.0, self.suffocate_t - 0.0005 * dt)

        self.target_cd -= dt
        if self.target_cd <= 0:
            self._new_wander_target()

        self.repro_cd = max(0.0, self.repro_cd - dt)
        self.flee_cd = max(0.0, self.flee_cd - dt)

        # --- Schooling behavior ---
        if self.kind in SCHOOLING_SPECIES:
            school = [f for f in all_fish if f is not self and f.kind == self.kind]
            nearby = [f for f in school if math.hypot(f.x - self.x, f.y - self.y) < 140]
            if len(nearby) >= 2:
                # Cohesion: steer toward centroid
                cx = sum(f.x for f in nearby) / len(nearby)
                cy = sum(f.y for f in nearby) / len(nearby)
                dx_c = cx - self.x
                dy_c = cy - self.y
                d = math.hypot(dx_c, dy_c) + 0.01
                self.vx += (dx_c / d) * 0.06
                self.vy += (dy_c / d) * 0.06
                # Alignment: match average velocity
                avg_vx = sum(f.vx for f in nearby) / len(nearby)
                avg_vy = sum(f.vy for f in nearby) / len(nearby)
                self.vx += (avg_vx - self.vx) * 0.04
                self.vy += (avg_vy - self.vy) * 0.04
            # Separation: avoid crowding
            too_close = [f for f in school if math.hypot(f.x - self.x, f.y - self.y) < 28]
            for f in too_close:
                dx_s = self.x - f.x
                dy_s = self.y - f.y
                d = math.hypot(dx_s, dy_s) + 0.01
                self.vx += (dx_s / d) * 0.12
                self.vy += (dy_s / d) * 0.12

        # --- Nibbling ---
        self.nibbling = False
        if self.kind in HERBIVORE_SPECIES and plants:
            self.nibble_cd -= dt
            if self.nibble_target and self.nibble_target not in plants:
                self.nibble_target = None
            if self.nibble_cd <= 0 and not self.nibble_target and self.hunger > cfg.HUNGRY_THRESHOLD:
                self.nibble_target = random.choice(plants)
                self.nibble_cd = rnd(25 * cfg.FPS, 70 * cfg.FPS)
            if self.nibble_target:
                self.tx = self.nibble_target.x + rnd(-12, 12)
                self.ty = self.nibble_target.floor_y - 20
                dx = self.nibble_target.x - self.x
                dy = (self.nibble_target.floor_y - 20) - self.y
                if math.hypot(dx, dy) < 22:
                    self.nibbling = True
                    self.nibble_target.being_nibbled = True
                    if self.hunger > cfg.HUNGRY_THRESHOLD and random.random() < 0.015 * dt:
                        damage_amt = 0.04 * max(0.5, self.hunger)
                        max_allowed = max(0.0, self.nibble_target.growth - cfg.MIN_PLANT_GROWTH)
                        damage_amt = min(damage_amt, max_allowed)
                        if damage_amt <= 0:
                            self.nibble_target = None
                            self.nibble_cd = rnd(40 * cfg.FPS, 90 * cfg.FPS)
                        else:
                            dead = self.nibble_target.damage(damage_amt)
                            self.nibble_anim = min(1.0, self.nibble_anim + 0.5)
                            self.hunger = max(0.0, self.hunger - 0.25)
                            if dead or self.nibble_target.growth <= cfg.MIN_PLANT_GROWTH + 0.001:
                                self.nibble_target = None
                                self.nibble_cd = rnd(40 * cfg.FPS, 90 * cfg.FPS)
                            elif self.hunger <= cfg.HUNGRY_THRESHOLD:
                                self.nibble_target = None
                                self.nibble_cd = rnd(40 * cfg.FPS, 90 * cfg.FPS)

        # --- Flee from predators ---
        predators = [f for f in all_fish if f is not self and f.kind in PREDATOR_SPECIES]
        if predators and self.flee_cd <= 0:
            nearest = min(predators, key=lambda p: math.hypot(p.x - self.x, p.y - self.y))
            dist_pred = math.hypot(nearest.x - self.x, nearest.y - self.y)
            if dist_pred < cfg.FLEE_RADIUS and random.random() < cfg.FLEE_CHANCE:
                away_x = self.x + (self.x - nearest.x) * 1.6 + rnd(-12, 12)
                away_y = self.y + (self.y - nearest.y) * 0.9 + rnd(-8, 8)
                self.tx = clamp(away_x, cfg.TANK.left + self.size, cfg.TANK.right - self.size)
                self.ty = clamp(away_y, cfg.TANK.top + self.size, cfg.SAND_Y - self.size)
                dx = self.tx - self.x
                dy = self.ty - self.y
                d = math.hypot(dx, dy) + 1e-4
                self.vx += (dx / d) * (self.data["speed"] * 0.22)
                self.vy += (dy / d) * (self.data["speed"] * 0.22)
                self.flee_cd = rnd(cfg.FLEE_COOLDOWN_MIN_SEC * cfg.FPS, cfg.FLEE_COOLDOWN_MAX_SEC * cfg.FPS)

        # --- Predator hunting — only when hungry ---
        eaten: Optional[Fish] = None
        if self.kind in PREDATOR_SPECIES:
            self.hunt_cd -= dt
            if self.hunt_target and self.hunt_target not in all_fish:
                self.hunt_target = None
            # Only actively hunt when hungry enough
            if self.hunger > cfg.HUNGRY_THRESHOLD:
                if self.hunt_cd <= 0 or not self.hunt_target:
                    prey = [f for f in all_fish if f is not self and f.kind not in PREDATOR_SPECIES]
                    self.hunt_target = random.choice(prey) if prey else None
                    self.hunt_cd = rnd(4 * cfg.FPS, 10 * cfg.FPS)
                if self.hunt_target:
                    self.tx = self.hunt_target.x
                    self.ty = self.hunt_target.y
                    dx = self.hunt_target.x - self.x
                    dy = self.hunt_target.y - self.y
                    dist_to_prey = math.hypot(dx, dy)
                    if dist_to_prey < 120:
                        boost = 1.0 + (1.0 - dist_to_prey / 120) * 1.5
                        self.vx += (dx / (dist_to_prey + 0.01)) * self.data["speed"] * 0.14 * boost
                        self.vy += (dy / (dist_to_prey + 0.01)) * self.data["speed"] * 0.14 * boost
                    # Eat on contact — hunger fully satisfied, long rest before next hunt
                    if dist_to_prey < self.size + self.hunt_target.size + 6:
                        eaten = self.hunt_target
                        self.hunger = 0.0   # completely full — won't hunt again until hungry
                        self.hunt_target = None
                        self.hunt_cd = rnd(20 * cfg.FPS, 40 * cfg.FPS)
            else:
                # Not hungry — wander, drop target
                self.hunt_target = None

        # --- Movement ---
        dx = self.tx - self.x
        dy = self.ty - self.y
        dist = math.hypot(dx, dy) + 1e-4
        speed = self.data["speed"] * (0.45 + 0.55 * self.happiness)
        if dist > 8:
            self.vx += (dx / dist) * speed * 0.09
            self.vy += (dy / dist) * speed * 0.09

        self.vx += math.sin(self.t * 1.55) * 0.048
        self.vy += math.cos(self.t * 1.22) * 0.032
        self.vx *= 0.91
        self.vy *= 0.91
        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.nibbling:
            self.nibble_anim = min(1.0, self.nibble_anim + 0.12 * dt)
        else:
            self.nibble_anim = max(0.0, self.nibble_anim - 0.06 * dt)

        if abs(self.vx) > 0.12:
            self.facing = 1 if self.vx > 0 else -1

        size = self.data["size"]
        self.x = clamp(self.x, cfg.TANK.left + size, cfg.TANK.right - size)
        self.y = clamp(self.y, cfg.TANK.top + size, cfg.SAND_Y - size)
        return eaten

    # ------------------------------------------------------------------ draw

    def draw(self, surf: pygame.Surface):
        scale = self.scale
        x = int(self.x)
        y = int(self.y)
        base_size = max(4, int(self.data["size"] * scale))
        size = int(base_size * (1.0 + 0.12 * self.nibble_anim))
        color = self.color
        fin_color = self.fin_color
        facing = self.facing
        tail_wave = math.sin(self.tail_t) * (0.28 + 0.12 * self.nibble_anim + 0.18 * min(1.0, abs(self.vx) * 4))

        # Suffocation tint (red flicker when dying)
        if self.suffocate_t > 0.3:
            flicker = abs(math.sin(self.t * 8))
            tint = int(min(1.0, self.suffocate_t * 1.5) * flicker * 120)
            color = (min(255, color[0] + tint), max(0, color[1] - tint // 2), max(0, color[2] - tint // 2))

        if self.selected:
            glow = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 255, 120, 45), (size * 2, size * 2), size * 2)
            pygame.draw.circle(glow, (255, 255, 160, 120), (size * 2, size * 2), size * 2, 2)
            surf.blit(glow, (x - size * 2, y - size * 2))

        if self.kind == "jellyfish":
            self._draw_jellyfish(surf, x, y, size, color, fin_color)
        elif self.kind == "shark":
            self._draw_shark(surf, x, y, size, color, fin_color, facing)
        elif self.kind == "pufferfish":
            self._draw_pufferfish(surf, x, y, size, color, fin_color, facing)
        elif self.kind == "seahorse":
            self._draw_seahorse(surf, x, y, size, color, fin_color, facing)
        elif self.kind == "lionfish":
            self._draw_lionfish(surf, x, y, size, color, fin_color, facing, tail_wave)
        elif self.kind == "manta":
            self._draw_manta(surf, x, y, size, color, fin_color, facing)
        elif self.kind == "discus":
            self._draw_discus(surf, x, y, size, color, fin_color, facing)
        elif self.kind == "betta":
            self._draw_betta(surf, x, y, size, color, fin_color, facing, tail_wave)
        else:
            self._draw_fish(surf, x, y, size, color, fin_color, facing, tail_wave)

        if self.accessory:
            self._draw_accessory(surf, x, y, size, facing)

        if self.nibbling and int(self.tail_t * 6) % 3 < 2:
            pygame.draw.circle(surf, (255, 220, 100), (x + facing * int(size * 0.55), y), max(2, size // 5), 1)

        if self.nibble_anim > 0.02:
            alpha = int(180 * self.nibble_anim)
            br = max(2, int(size * 0.4 * self.nibble_anim))
            tmp = pygame.Surface((br * 2 + 2, br * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (255, 230, 120, alpha), (br + 1, br + 1), br)
            surf.blit(tmp, (x + facing * int(size * 0.55) - br - 1, y - br - 1))

        if self.happiness < 0.35 and int(self.t * 12) % 20 < 10:
            draw_text(surf, "low O2", (x, y - size - 18), cfg.WARN_C, 12, anchor="midtop", bold=True)

        if self.suffocate_t > 0.5 and int(self.t * 10) % 12 < 6:
            draw_text(surf, "suffocating!", (x, y - size - 30), cfg.O2_RED, 13, anchor="midtop", bold=True)

        # Custom name tag
        display_name = self.name or None
        if display_name:
            tag_y = y - size - 14
            lbl = pygame.font.SysFont(None, 16).render(display_name, True, cfg.COIN_C)
            bg = pygame.Surface((lbl.get_width() + 8, lbl.get_height() + 4), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 100))
            surf.blit(bg, (x - lbl.get_width() // 2 - 4, tag_y - 2))
            surf.blit(lbl, (x - lbl.get_width() // 2, tag_y))

        ready = getattr(self, "repro_cd", 999999)
        if getattr(self, "pregnant", False):
            hx, hy = x, y - size - 18
            r = max(4, size // 4)
            pygame.draw.circle(surf, (255, 120, 160), (hx - r // 2, hy), r)
            pygame.draw.circle(surf, (255, 120, 160), (hx + r // 2, hy), r)
            pygame.draw.polygon(surf, (255, 80, 130), [(hx - r - 1, hy), (hx + r + 1, hy), (hx, hy + r + 3)])
        elif ready < cfg.REPRO_READY_DISPLAY_SEC * cfg.FPS:
            pygame.draw.circle(surf, (180, 220, 255), (x, y - size - 14), max(3, size // 4), 1)

        if self.selected:
            hunger_val = clamp(self.hunger, 0.0, 1.0)
            fullness = 1.0 - hunger_val
            hunger_color = cfg.O2_GREEN if hunger_val < 0.35 else cfg.WARN_C if hunger_val < 0.7 else cfg.O2_RED
            meter_w = max(40, size * 2)
            draw_meter(surf, pygame.Rect(x - meter_w // 2, y - size - 28, meter_w, 8), fullness, hunger_color)

        if self.kind in PREDATOR_SPECIES and self.hunt_target:
            pygame.draw.line(surf, (220, 60, 60), (x, y), (int(self.hunt_target.x), int(self.hunt_target.y)), 1)

    def _draw_fish(self, surf, x, y, sz, col, fcol, facing, tail_wave):
        pygame.draw.ellipse(surf, col, (x - sz, y - sz // 2, sz * 2, sz))
        tail_x = x - facing * sz
        pygame.draw.polygon(surf, fcol, [(tail_x, y), (tail_x - facing * int(sz * (0.58 + tail_wave)), y - sz // 2), (tail_x - facing * int(sz * (0.58 + tail_wave)), y + sz // 2)])
        pygame.draw.polygon(surf, fcol, [(x - facing * sz // 4, y - sz // 2), (x + facing * sz // 3, y - sz), (x + facing * sz // 2, y - sz // 2)])
        if self.kind == "clownfish":
            base_offsets = (-sz // 3, sz // 8)
            jitter = int((self.pattern_seed - 0.5) * sz * 0.6)
            for offset in base_offsets:
                pygame.draw.rect(surf, (255, 255, 255), (x + offset + jitter - 2, y - sz // 2 + 1, 5, sz - 2), border_radius=2)
        if self.kind == "angelfish":
            off = int((self.pattern_seed - 0.5) * 6)
            pygame.draw.polygon(surf, fcol, [(x, y - sz // 2), (x - facing * (5 + off), y - int(sz * 1.25)), (x + facing * (12 + off), y - sz // 2)])
            pygame.draw.polygon(surf, fcol, [(x, y + sz // 2), (x - facing * 5, y + int(sz * 1.18)), (x + facing * 12, y + sz // 2)])
        if self.kind == "neon_tetra":
            # glowing blue stripe
            pygame.draw.line(surf, (120, 255, 255), (x - sz + 2, y - 2), (x + sz - 4, y - 2), max(1, sz // 5))
        ex = x + facing * int(sz * 0.46)
        ey = y - sz // 7
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), max(2, sz // 5))
        pygame.draw.circle(surf, (15, 15, 25), (ex + facing, ey), max(1, sz // 7))
        pygame.draw.circle(surf, (255, 255, 255), (ex + facing - 1, ey - 1), max(1, sz // 14))

    def _draw_betta(self, surf, x, y, sz, col, fcol, facing, tail_wave):
        pygame.draw.ellipse(surf, col, (x - sz, y - sz // 2, sz * 2, sz))
        # Dramatic flowing tail
        tail_pts = [(x - facing * sz, y)]
        for i in range(5):
            t_frac = (i + 1) / 5
            tx_ = x - facing * (sz + int(sz * 1.2 * t_frac))
            ty_top = y - int(sz * 0.8 * t_frac) + int(sz * 0.4 * math.sin(self.tail_t + i))
            ty_bot = y + int(sz * 0.8 * t_frac) + int(sz * 0.3 * math.sin(self.tail_t * 1.3 + i))
            tail_pts = [(x - facing * sz, y - sz // 3), (tx_, ty_top), (tx_, ty_bot), (x - facing * sz, y + sz // 3)]
            pygame.draw.polygon(surf, (*fcol, 200) if len(fcol) == 3 else fcol, tail_pts)
        # Long ventral fins
        pygame.draw.polygon(surf, fcol, [(x, y + sz // 2), (x - facing * sz, y + sz), (x + facing * sz // 2, y + sz // 2)])
        ex = x + facing * int(sz * 0.46)
        ey = y - sz // 7
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), max(2, sz // 5))
        pygame.draw.circle(surf, (15, 15, 25), (ex + facing, ey), max(1, sz // 7))

    def _draw_discus(self, surf, x, y, sz, col, fcol, facing):
        # Wide circular disc shape
        pygame.draw.ellipse(surf, col, (x - sz, y - sz, sz * 2, sz * 2))
        pygame.draw.ellipse(surf, tuple(min(255, c + 30) for c in col), (x - sz + 4, y - sz + 4, sz * 2 - 8, sz * 2 - 8), 2)
        # Vertical stripes
        for i in range(4):
            sx_ = x - sz + sz // 2 + i * (sz // 2)
            pygame.draw.line(surf, fcol, (sx_, y - sz + 3), (sx_, y + sz - 3), max(1, sz // 8))
        # Tiny fins
        pygame.draw.polygon(surf, fcol, [(x - facing * sz, y), (x - facing * (sz + sz // 2), y - sz // 3), (x - facing * (sz + sz // 2), y + sz // 3)])
        ex = x + facing * int(sz * 0.55)
        ey = y - sz // 4
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), max(3, sz // 5))
        pygame.draw.circle(surf, (10, 10, 20), (ex + facing, ey), max(1, sz // 7))

    def _draw_lionfish(self, surf, x, y, sz, col, fcol, facing, tail_wave):
        pygame.draw.ellipse(surf, col, (x - sz, y - sz // 2, sz * 2, sz))
        # Spiny dorsal fins
        for i in range(7):
            sx_ = x - sz + i * (sz * 2 // 6)
            spine_h = sz // 2 + int(sz * 0.3 * math.sin(self.tail_t * 0.8 + i * 0.6))
            pygame.draw.line(surf, fcol, (sx_, y - sz // 2), (sx_, y - sz // 2 - spine_h), 2)
            pygame.draw.circle(surf, fcol, (sx_, y - sz // 2 - spine_h), 2)
        # Stripes
        for i in range(4):
            sx_ = x - sz + i * (sz // 2)
            pygame.draw.line(surf, (255, 255, 255), (sx_, y - sz // 2 + 2), (sx_, y + sz // 2 - 2), max(1, sz // 8))
        tail_x = x - facing * sz
        pygame.draw.polygon(surf, fcol, [(tail_x, y), (tail_x - facing * int(sz * 0.7), y - sz // 2), (tail_x - facing * int(sz * 0.7), y + sz // 2)])
        ex = x + facing * int(sz * 0.46)
        ey = y - sz // 7
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), max(2, sz // 5))
        pygame.draw.circle(surf, (10, 10, 20), (ex + facing, ey), max(1, sz // 7))

    def _draw_manta(self, surf, x, y, sz, col, fcol, facing):
        # Wide flat wings
        wing_flap = int(sz * 0.3 * math.sin(self.tail_t * 0.6))
        pts_top = [(x - sz, y), (x, y - sz // 2 - wing_flap), (x + sz, y)]
        pts_bot = [(x - sz, y), (x, y + sz // 3 + wing_flap // 2), (x + sz, y)]
        pygame.draw.polygon(surf, col, pts_top)
        pygame.draw.polygon(surf, col, pts_bot)
        pygame.draw.polygon(surf, tuple(min(255, c + 20) for c in col), pts_top, 2)
        # Body center
        pygame.draw.ellipse(surf, tuple(min(255, c + 15) for c in col), (x - sz // 4, y - sz // 6, sz // 2, sz // 3))
        # Tail
        pygame.draw.line(surf, fcol, (x - facing * sz // 4, y), (x - facing * (sz + sz // 2), y + sz // 4), max(2, sz // 8))
        ex = x + facing * int(sz * 0.18)
        pygame.draw.circle(surf, (255, 255, 255), (ex, y - sz // 8), max(3, sz // 6))
        pygame.draw.circle(surf, (10, 10, 20), (ex + facing, y - sz // 8), max(2, sz // 9))

    def _draw_shark(self, surf, x, y, sz, col, fcol, facing):
        pygame.draw.ellipse(surf, col, (x - sz, y - sz // 3, sz * 2, int(sz * 0.65)))
        pygame.draw.ellipse(surf, (200, 210, 215), (x - int(sz * 0.7), y - sz // 6, int(sz * 1.4), int(sz * 0.42)))
        pygame.draw.polygon(surf, fcol, [(x, y - sz // 3), (x + facing * sz // 2, y - sz), (x - facing * sz // 3, y - sz // 3)])
        pygame.draw.polygon(surf, fcol, [(x - facing * sz // 4, y), (x + facing * sz // 4, y + sz // 2), (x + facing * sz // 2, y)])
        tail_x = x - facing * sz
        pygame.draw.polygon(surf, fcol, [(tail_x, y), (tail_x - facing * sz // 2, y - sz // 2), (tail_x - facing * sz // 2, y + sz // 2)])
        ex = x + facing * int(sz * 0.56)
        ey = y - sz // 12
        pygame.draw.circle(surf, (10, 10, 10), (ex, ey), max(2, sz // 7))
        pygame.draw.circle(surf, (200, 200, 200), (ex + facing, ey - 1), max(1, sz // 12))
        pygame.draw.arc(surf, (200, 50, 50), (x + facing * int(sz * 0.55) - 9, y - 4, 14, 11), 0, math.pi, 2)

    def _draw_pufferfish(self, surf, x, y, sz, col, fcol, facing):
        pygame.draw.circle(surf, col, (x, y), sz)
        pygame.draw.circle(surf, tuple(min(255, c + 40) for c in col), (x - facing * 2, y + sz // 5), sz // 2)
        for i in range(10):
            ang = (i / 10) * math.tau
            pygame.draw.line(surf, fcol, (x + int(math.cos(ang) * sz), y + int(math.sin(ang) * sz)), (x + int(math.cos(ang) * (sz + 9)), y + int(math.sin(ang) * (sz + 9))), 2)
        pygame.draw.ellipse(surf, fcol, (x + facing * int(sz * 0.3), y + sz // 3, int(sz * 0.6), int(sz * 0.3)))
        ex = x + facing * int(sz * 0.48)
        ey = y - sz // 5
        pygame.draw.circle(surf, (255, 255, 255), (ex, ey), max(3, sz // 4))
        pygame.draw.circle(surf, (20, 20, 30), (ex + facing, ey), max(2, sz // 6))

    def _draw_seahorse(self, surf, x, y, sz, col, fcol, facing):
        for i in range(6):
            frac = i / 6
            ox = x + int(math.sin(frac * math.pi + self.tail_t * 0.3) * sz * 0.25)
            oy = y - int(sz * 0.8) + int(sz * 1.6 * frac)
            radius = max(2, int(sz * (0.45 - frac * 0.2)))
            pygame.draw.circle(surf, tuple(max(0, c - int(frac * 40)) for c in col), (ox, oy), radius)
        hx = x + facing * int(sz * 0.15)
        hy = y - int(sz * 0.85)
        pygame.draw.circle(surf, col, (hx, hy), max(3, int(sz * 0.4)))
        pygame.draw.line(surf, fcol, (hx, hy), (hx + facing * int(sz * 0.55), hy - int(sz * 0.1)), 3)
        pygame.draw.ellipse(surf, fcol, (x - 4, y - int(sz * 0.5), 8, int(sz * 0.45)))
        pygame.draw.circle(surf, (255, 255, 255), (hx + facing * 3, hy - 3), max(2, sz // 7))
        pygame.draw.circle(surf, (15, 15, 25), (hx + facing * 4, hy - 3), max(1, sz // 10))

    def _draw_jellyfish(self, surf, x, y, sz, col, fcol):
        pulse = int(3.5 * math.sin(self.tail_t * 0.45))
        bell_w = sz + pulse
        bell_h = int(sz * 0.62)
        tmp = pygame.Surface((bell_w * 2 + 4, bell_h + 4), pygame.SRCALPHA)
        pygame.draw.ellipse(tmp, (*col, 175), (2, 2, bell_w * 2, bell_h))
        inner_w = max(4, bell_w - 4)
        pygame.draw.ellipse(tmp, (*fcol, 90), (bell_w - inner_w // 2, 4, inner_w, bell_h // 2))
        surf.blit(tmp, (x - bell_w - 2, y - bell_h - 2))
        for i in range(7):
            ox = x - sz + i * (sz * 2 // 6)
            for j in range(9):
                t = self.tail_t + j * 0.28 + i * 0.52
                tx_ = ox + int(9 * math.sin(t))
                ty_ = y + j * 7
                if cfg.TANK.top < ty_ < cfg.SAND_Y:
                    pygame.draw.circle(surf, (*col, 115), (tx_, ty_), 2)

    def _draw_accessory(self, surf, x, y, sz, facing):
        acc = self.accessory
        top_y = y - sz // 2 - 3
        if acc == "tophat":
            pygame.draw.rect(surf, (25, 25, 25), (x - sz // 2 - 3, top_y + 1, sz + 6, 5), border_radius=2)
            pygame.draw.rect(surf, (18, 18, 18), (x - sz // 3, top_y - sz // 2, sz * 2 // 3, sz // 2 + 3))
            pygame.draw.rect(surf, (175, 118, 55), (x - sz // 3, top_y - 4, sz * 2 // 3, 4))
        elif acc == "crown":
            cw = sz + 6
            ch = sz // 2 + 2
            pts = []
            for i in range(6):
                bx_ = x - cw // 2 + i * (cw // 5)
                pts += [(bx_, top_y), (bx_ + cw // 10, top_y - (ch if i % 2 == 0 else ch // 2))]
            pygame.draw.polygon(surf, (255, 205, 0), pts)
            pygame.draw.polygon(surf, (215, 162, 0), pts, 2)
            for i in range(3):
                pygame.draw.circle(surf, (255, 80, 80), (x - cw // 4 + i * cw // 4, top_y - ch + 4), 3)
        elif acc == "bow":
            bx_, by_ = x, top_y + 1
            pygame.draw.polygon(surf, (215, 78, 78), [(bx_, by_), (bx_ - sz // 2, by_ - sz // 4), (bx_ - sz // 2, by_ + sz // 4)])
            pygame.draw.polygon(surf, (215, 78, 78), [(bx_, by_), (bx_ + sz // 2, by_ - sz // 4), (bx_ + sz // 2, by_ + sz // 4)])
            pygame.draw.circle(surf, (255, 118, 118), (bx_, by_), 4)
        elif acc == "shades":
            ey_ = y - sz // 7
            ex_ = x + facing * int(sz * 0.3)
            r = max(3, sz // 5)
            tmp = pygame.Surface((r * 6, r * 3), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (0, 0, 0, 155), (r, r), r)
            pygame.draw.circle(tmp, (0, 0, 0, 155), (r * 3 + 4, r), r)
            pygame.draw.line(tmp, (40, 40, 40), (0, r), (r * 4 + 4, r), 2)
            surf.blit(tmp, (min(ex_ - r, ex_ + r * 2 - r) - r, ey_ - r))
        elif acc == "halo":
            hw = sz + 6
            hh = max(4, sz // 4)
            halo = pygame.Surface((hw * 2 + 4, hh * 2 + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(halo, (255, 242, 100, 188), (2, 2, hw * 2, hh * 2), 3)
            surf.blit(halo, (x - hw - 2, top_y - hh - 2))
        elif acc == "scarf":
            sy_ = y - sz // 4
            draw_rrect(surf, (200, 60, 60), pygame.Rect(x - sz - 2, sy_ - 4, sz * 2 + 4, 9), r=4)
            for i in range(-sz, sz, 5):
                pygame.draw.line(surf, (180, 40, 40), (x + i, sy_ + 5), (x + i, sy_ + 11), 2)
        elif acc == "pirate_hat":
            pygame.draw.rect(surf, (10, 10, 10), (x - sz // 2 - 4, top_y, sz + 8, 4), border_radius=2)
            pygame.draw.polygon(surf, (20, 20, 20), [(x - sz // 2, top_y), (x, top_y - sz // 2 - 2), (x + sz // 2, top_y)])
            pygame.draw.circle(surf, (200, 200, 200), (x, top_y - sz // 4), max(2, sz // 6))
        elif acc == "monocle":
            ex_ = x + facing * int(sz * 0.35)
            ey_ = y - sz // 8
            r = max(4, sz // 4)
            pygame.draw.circle(surf, (180, 160, 100), (ex_, ey_), r, 2)
            pygame.draw.line(surf, (140, 120, 60), (ex_ + r, ey_), (ex_ + r + sz // 3, ey_ + sz // 3), 2)
        elif acc == "party_hat":
            pygame.draw.polygon(surf, (255, 80, 200), [(x - sz // 3, top_y), (x + sz // 3, top_y), (x, top_y - sz // 2 - 4)])
            pygame.draw.circle(surf, (255, 255, 50), (x, top_y - sz // 2 - 4), 3)
            for i, px_ in enumerate(range(x - sz // 3, x + sz // 3, max(1, sz // 5))):
                pygame.draw.circle(surf, [(255,80,80),(80,255,80),(80,80,255)][i%3], (px_, top_y - i * 2), 2)