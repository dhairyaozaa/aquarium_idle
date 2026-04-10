from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import pygame

# Ensure the project root (parent of aquarium_app/) is on sys.path so that
# 'from aquarium_app import ...' works whether this file is run directly,
# imported as part of the package, or frozen by PyInstaller.
_pkg_root = str(Path(__file__).resolve().parent.parent)
if _pkg_root not in sys.path:
    sys.path.insert(0, _pkg_root)

from aquarium_app import settings as cfg
from aquarium_app.data import PLANT_TYPES, PREDATOR_SPECIES
from aquarium_app.effects import Bubble, FloatText, WaterShader, build_glass_bg
from aquarium_app.fish import Fish
from aquarium_app.helpers import clamp, draw_text, fnt, lerp, mix_color, rnd
from aquarium_app.platform import clear_window_alpha_win32, get_hwnd, set_window_alpha_win32
from aquarium_app.plants import Plant
from aquarium_app.shop import Shop
from aquarium_app.ui import draw_button, draw_chip, draw_meter, draw_panel


class Game:
    def __init__(self):
        self.glass_mode = False
        self.screen = pygame.display.set_mode((cfg.SW, cfg.SH), pygame.RESIZABLE)
        pygame.display.set_caption("Aquarium Simulator")
        self.clock = pygame.time.Clock()
        self._hwnd = get_hwnd()

        self._bg = self._build_bg()
        self._sand = self._build_sand()
        self._glass_bg = build_glass_bg()
        self.shader = WaterShader(cfg.TANK.w, cfg.TANK.h)

        self.coins = 180.0
        self.o2_level = 0.55
        self.fish: List[Fish] = []
        self.plants: List[Plant] = []
        self.bubbles: List[Bubble] = []
        self.float_texts: List[FloatText] = []
        self.shop = Shop()
        self.paused = False
        self.frame = 0
        self.coin_acc = 0.0
        self.bubble_cd = 0.0
        self.tutorial_alpha = 255
        self.pending_plant: Optional[Tuple[str, dict]] = None

        self.current_x = 0.0
        self.current_y = 0.0

        self._save_timer = 0.0
        self._naming_fish = None
        self._name_input = ""

        if not self._load():
            self.fish.append(Fish("goldfish", cfg.TANK.centerx - 60, cfg.TANK.centery + 20))
            for px in (cfg.TANK.left + 90, cfg.TANK.left + 180, cfg.TANK.right - 125):
                self.plants.append(Plant("seagrass", px, cfg.SAND_Y))

    def _build_bg(self) -> pygame.Surface:
        surf = pygame.Surface((cfg.SW, cfg.SH))
        surf.fill(cfg.UI_BG)
        for y in range(cfg.TANK.h):
            t = y / max(1, cfg.TANK.h - 1)
            color = tuple(int(lerp(cfg.SURF_GLOW[i], cfg.DEEP[i], t**0.82)) for i in range(3))
            pygame.draw.line(surf, color, (cfg.TANK.left, cfg.TANK.top + y), (cfg.TANK.right, cfg.TANK.top + y))

        glow = pygame.Surface((cfg.TANK.w, cfg.TANK.h), pygame.SRCALPHA)
        for i in range(5):
            beam_x = int(cfg.TANK.w * (0.15 + i * 0.18))
            pygame.draw.polygon(
                glow,
                (180, 220, 255, 18),
                [(beam_x - 12, 0), (beam_x + 12, 0), (beam_x + 90, cfg.TANK.h), (beam_x + 46, cfg.TANK.h)],
            )
        surf.blit(glow, cfg.TANK.topleft)
        pygame.draw.rect(surf, cfg.UI_BORDER, cfg.TANK, 3, border_radius=6)
        return surf

    def _build_sand(self) -> pygame.Surface:
        surf = pygame.Surface((cfg.TANK.w, cfg.SAND_H + 6), pygame.SRCALPHA)
        for y in range(cfg.SAND_H):
            t = y / max(1, cfg.SAND_H - 1)
            color = tuple(int(lerp(cfg.SAND_LT[i], cfg.SAND_DK[i], t)) for i in range(3))
            pygame.draw.line(surf, color, (0, y), (cfg.TANK.w, y))
        for bx in range(0, cfg.TANK.w, 4):
            bump = int(2.8 * math.sin(bx * 0.07))
            pygame.draw.circle(surf, tuple(min(255, c + 18) for c in cfg.SAND_LT), (bx, bump + 2), 2)
        seed = random.Random(7)
        for _ in range(55):
            px = seed.randint(8, cfg.TANK.w - 8)
            py = seed.randint(8, cfg.SAND_H - 6)
            pr = seed.randint(2, 6)
            pygame.draw.ellipse(
                surf,
                (seed.randint(138, 175), seed.randint(118, 155), seed.randint(78, 108)),
                (px - pr, py - pr // 2, pr * 2, pr),
            )
        return surf

    def _bottom_controls(self):
        by = cfg.SH - 54
        shop = pygame.Rect(cfg.SW // 2 - 88, by + 8, 176, 36)
        pause = pygame.Rect(shop.right + 16, by + 10, 96, 32)
        glass = pygame.Rect(cfg.SW - 154, by + 10, 142, 32)
        return by, shop, pause, glass

    def compute_o2(self) -> Tuple[float, float]:
        return (sum(plant.o2_rate for plant in self.plants), sum(fish.data["o2_use"] for fish in self.fish))

    def update(self, dt: float):
        if self.paused:
            return

        self.frame += 1
        dt_sec = dt / cfg.FPS
        self.shader.update(dt_sec)

        t = self.frame / float(cfg.FPS)
        self.current_x = math.sin(t * 0.6) * 0.45 + math.sin(t * 0.13) * 0.18
        self.current_y = math.cos(t * 0.32) * 0.09

        prod, cons = self.compute_o2()
        self.o2_level = clamp(self.o2_level + (prod - cons) * dt / cfg.FPS, 0.0, 1.0)

        eaten_fish: List[Fish] = []
        for fish in self.fish:
            result = fish.update(dt, self.o2_level, self.plants, self.fish)
            if result and result not in eaten_fish:
                eaten_fish.append(result)
            fish.x += self.current_x * 0.5 * dt
            fish.y += self.current_y * 0.22 * dt

        for eaten in eaten_fish:
            if eaten in self.fish:
                self.fish.remove(eaten)
                for _ in range(8):
                    self.bubbles.append(Bubble(eaten.x + rnd(-15, 15), eaten.y + rnd(-15, 5), rnd(2, 5)))
                self.float_texts.append(FloatText("Eaten!", eaten.x, eaten.y - 28, cfg.O2_RED, 17))

        # O2 death — suffocated fish
        suffocated = [f for f in self.fish if f.dying]
        for f in suffocated:
            self.fish.remove(f)
            for _ in range(6):
                self.bubbles.append(Bubble(f.x + rnd(-12, 12), f.y + rnd(-10, 4), rnd(1.5, 4)))
            self.float_texts.append(FloatText("Suffocated", f.x, f.y - 28, (200, 80, 80), 16))

        dead_plants: List[Plant] = []
        for plant in self.plants:
            plant.update(dt)
            if plant.growth < 0.015:
                dead_plants.append(plant)
        for plant in dead_plants:
            if plant in self.plants:
                self.plants.remove(plant)
                for _ in range(5):
                    self.bubbles.append(Bubble(plant.x + rnd(-10, 10), plant.floor_y - 20, rnd(1, 3)))
                self.float_texts.append(FloatText("Plant withered", plant.x, plant.floor_y - 40, cfg.WARN_C, 14))

        # Reproduction: some fish reproduce when their repro_cd reached 0
        # Mating: try to find nearby same-kind mate; if found, create offspring mixing parents' traits
        new_fish: List[Fish] = []
        for fish in list(self.fish):
            if getattr(fish, "repro_cd", 0) <= 0 and len(self.fish) + len(new_fish) < cfg.MAX_FISH:
                # try to find mate in radius where both are ready
                mate = None
                for other in self.fish:
                    if other is fish or other.kind != fish.kind:
                        continue
                    dist = math.hypot(other.x - fish.x, other.y - fish.y)
                    if dist <= cfg.REPRO_MATE_RADIUS and other.repro_cd <= cfg.REPRO_READY_WINDOW_SEC * cfg.FPS:
                        mate = other
                        break

                if mate and random.random() < cfg.REPRO_CHANCE and fish.happiness > 0.35 and mate.happiness > 0.35:
                    # begin a short gestation on this parent; baby will appear after gestation
                    fish.pregnant = True
                    fish.gestation = rnd(cfg.REPRO_GESTATION_MIN_SEC * cfg.FPS, cfg.REPRO_GESTATION_MAX_SEC * cfg.FPS)
                    fish.mate_colors = (fish.color, mate.color)
                    fish.mate_fin_colors = (fish.fin_color, mate.fin_color)
                    fish.mate_pattern_seed = (getattr(fish, 'pattern_seed', rnd(0.0,1.0)) + getattr(mate, 'pattern_seed', rnd(0.0,1.0))) * 0.5
                    # choose accessory from parents (random pick or none)
                    fish.mate_accessory = random.choice([fish.accessory, mate.accessory, None])
                    self.float_texts.append(FloatText("Mating...", fish.x, fish.y - 26, cfg.TXT, 13))
                    # reset both parents cooldowns
                    fish.repro_cd = rnd(cfg.REPRO_INTERVAL_MIN_SEC * cfg.FPS, cfg.REPRO_INTERVAL_MAX_SEC * cfg.FPS)
                    mate.repro_cd = rnd(cfg.REPRO_INTERVAL_MIN_SEC * cfg.FPS, cfg.REPRO_INTERVAL_MAX_SEC * cfg.FPS)
                else:
                    # fallback: single-parent birth (asexual) with same behavior as before
                    if random.random() < cfg.REPRO_CHANCE and fish.happiness > 0.35:
                        baby = Fish(fish.kind, fish.x + rnd(-12, 12), fish.y + rnd(-8, 8))
                        baby.scale = 0.15
                        baby.happiness = fish.happiness * 0.8
                        baby.hunger = 0.25
                        # inherit parent's color and pattern with small variation
                        baby.color = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in fish.color)
                        baby.fin_color = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in fish.fin_color)
                        baby.pattern_seed = max(0.0, min(1.0, getattr(fish, 'pattern_seed', rnd(0.0,1.0)) + rnd(-0.06, 0.06)))
                        # 25% chance to inherit an accessory from the parent
                        if fish.accessory and random.random() < 0.25:
                            baby.accessory = fish.accessory
                        new_fish.append(baby)
                    fish.repro_cd = rnd(cfg.REPRO_INTERVAL_MIN_SEC * cfg.FPS, cfg.REPRO_INTERVAL_MAX_SEC * cfg.FPS)

        # handle gestation countdowns and births
        for fish in list(self.fish):
            if getattr(fish, "pregnant", False):
                fish.gestation = max(0.0, fish.gestation - dt)
                if fish.gestation <= 0:
                    # give birth
                    if fish.mate_colors:
                        c1, c2 = fish.mate_colors
                        mixed = mix_color(c1, c2, 0.5)
                        # small random variation on mixed color
                        child_col = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in mixed)
                    else:
                        child_col = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in fish.color)
                    baby = Fish(fish.kind, fish.x + rnd(-12, 12), fish.y + rnd(-8, 8))
                    baby.scale = 0.15
                    baby.happiness = fish.happiness * 0.8
                    baby.hunger = 0.25
                    baby.color = child_col
                    # fin color: mix parents' fin colors if available, else vary parent fin color
                    if getattr(fish, 'mate_fin_colors', None):
                        f1, f2 = fish.mate_fin_colors
                        mixed_fin = mix_color(f1, f2, 0.5)
                        baby.fin_color = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in mixed_fin)
                    else:
                        baby.fin_color = tuple(max(0, min(255, int(c * rnd(0.94, 1.06)))) for c in fish.fin_color)
                    # pattern inheritance
                    if getattr(fish, 'mate_pattern_seed', None) is not None:
                        baby.pattern_seed = max(0.0, min(1.0, fish.mate_pattern_seed + rnd(-0.04, 0.04)))
                    else:
                        baby.pattern_seed = max(0.0, min(1.0, getattr(fish, 'pattern_seed', rnd(0.0,1.0)) + rnd(-0.06, 0.06)))
                    # accessory inheritance
                    if getattr(fish, "mate_accessory", None) and random.random() < 0.75:
                        baby.accessory = fish.mate_accessory
                    new_fish.append(baby)
                    fish.pregnant = False
                    fish.mate_colors = None
                    fish.mate_accessory = None
                    self.float_texts.append(FloatText(f"{baby.data['label']} born", baby.x, baby.y - 18, cfg.SUCCESS_C, 14))

        # Actually add new babies to the tank
        self.fish.extend(new_fish)

        self.coin_acc += dt_sec
        if self.coin_acc >= 1.0:
            self.coin_acc -= 1.0
            income = sum(fish.income_rate for fish in self.fish)
            if income > 0:
                self.coins += income
                if self.fish and (self.frame % (cfg.FPS * 4)) < cfg.FPS:
                    fish = random.choice(self.fish)
                    self.float_texts.append(FloatText(f"+{income:.1f}", fish.x + rnd(-18, 18), fish.y - 22, cfg.COIN_C, 12))

        self.bubble_cd -= dt
        if self.bubble_cd <= 0:
            self.bubble_cd = rnd(22, 45)
            self.bubbles.append(Bubble(rnd(cfg.TANK.left + 20, cfg.TANK.right - 20), cfg.SAND_Y - 4, rnd(2, 5)))

        for bubble in self.bubbles:
            bubble.update(dt)
            bubble.x += self.current_x * 0.8 * dt
            bubble.y += self.current_y * 0.35 * dt
        for label in self.float_texts:
            label.update(dt)

        self.bubbles = [bubble for bubble in self.bubbles if bubble.alive]
        self.float_texts = [label for label in self.float_texts if label.alive]

        if self.frame > cfg.FPS * 6:
            self.tutorial_alpha = max(0, self.tutorial_alpha - 3)

        self._save_timer += dt / cfg.FPS
        if self._save_timer >= cfg.SAVE_INTERVAL_SEC:
            self._save_timer = 0.0
            self.save()

    def draw(self):
        surf = self.screen
        if self.glass_mode:
            surf.fill((0, 0, 0))
            tmp = pygame.Surface((cfg.SW, cfg.SH), pygame.SRCALPHA)
            tmp.fill((0, 0, 0, 0))
            self._draw_scene(tmp)
            surf.blit(tmp, (0, 0))
        else:
            surf.blit(self._bg, (0, 0))
            self._draw_scene(surf)
        pygame.display.flip()

    def _draw_scene(self, surf: pygame.Surface):
        if self.glass_mode:
            surf.blit(self._glass_bg, (0, 0))
        for plant in self.plants:
            plant.draw(surf)
        surf.blit(self._sand, (cfg.TANK.left, cfg.SAND_Y))
        for fish in self.fish:
            fish.draw(surf)
        for bubble in self.bubbles:
            bubble.draw(surf)
        self.shader.render(surf, cfg.TANK)
        self._draw_hud(surf)
        self._draw_placement_cursor(surf)
        for label in self.float_texts:
            label.draw(surf)
        self.shop.draw(surf, self)
        if self.tutorial_alpha > 0:
            self._draw_tutorial(surf)

    def _draw_placement_cursor(self, surf: pygame.Surface):
        if not self.pending_plant:
            return

        mouse_x, mouse_y = pygame.mouse.get_pos()
        key, data = self.pending_plant
        color = PLANT_TYPES[key]["color"]
        in_tank = cfg.TANK.collidepoint(mouse_x, mouse_y) and mouse_y < cfg.SAND_Y - 8

        banner = pygame.Rect(cfg.TANK.left + 18, cfg.TANK.top + 12, cfg.TANK.w - 36, 34)
        banner_fill = mix_color(color, cfg.CARD_BG_ALT, 0.72)
        draw_panel(surf, banner, fill=banner_fill, fill2=cfg.CARD_BG, border=color, radius=12, alpha=235, shadow=False)
        draw_text(surf, f"Place {data['label']} in the tank", (banner.left + 14, banner.centery), cfg.TXT, 14, anchor="midleft", bold=True)
        draw_chip(surf, pygame.Rect(banner.right - 114, banner.top + 6, 98, 22), f"{data['cost']} coins", color, text_color=cfg.UI_BG, bold=True)

        if in_tank:
            for row in range(5):
                shade = 0.5 + row * 0.08
                ghost = tuple(int(v * shade) for v in color)
                pygame.draw.rect(
                    surf,
                    ghost,
                    (mouse_x - cfg.PIXEL_SZ // 2, cfg.SAND_Y - row * cfg.PIXEL_SZ - cfg.PIXEL_SZ, cfg.PIXEL_SZ, cfg.PIXEL_SZ),
                )
            pygame.draw.line(surf, (*color, 120), (mouse_x, mouse_y), (mouse_x, cfg.SAND_Y - cfg.PIXEL_SZ), 1)
            pygame.draw.circle(surf, color, (mouse_x, cfg.SAND_Y - 3), 6, 2)
        else:
            pygame.draw.rect(surf, (80, 80, 80, 60), cfg.TANK, 2, border_radius=6)

    def _draw_hud(self, surf: pygame.Surface):
        if not self.glass_mode:
            top_bar = pygame.Rect(0, 0, cfg.SW, 64)
            draw_panel(surf, top_bar, fill=cfg.UI_BG, fill2=cfg.CARD_BG_ALT, border=cfg.UI_BORDER, radius=0, alpha=238, shadow=False)
        pygame.draw.line(surf, cfg.UI_BORDER, (0, 63), (cfg.SW, 63), 1)

        brand = pygame.Rect(14, 8, 236, 48)
        stats = pygame.Rect(cfg.SW - 226, 8, 212, 48)
        mid = pygame.Rect(brand.right + 12, 8, max(220, stats.left - brand.right - 24), 48)
        coin = pygame.Rect(mid.left, mid.top, min(160, max(120, mid.w // 3)), mid.h)
        oxygen = pygame.Rect(coin.right + 12, mid.top, max(120, mid.right - coin.right - 12), mid.h)

        draw_panel(surf, brand, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE_SOFT, radius=14, alpha=236, shadow=False)
        draw_text(surf, "Aquarium Simulator", (brand.left + 14, brand.top + 8), cfg.TXT, 20, bold=True)
        draw_text(surf, "Eco tank management", (brand.left + 14, brand.top + 29), cfg.TXT_DIM, 12)

        draw_panel(surf, coin, fill=cfg.CARD_BG, fill2=cfg.CARD_HOVER, border=cfg.CARD_EDGE_SOFT, radius=14, alpha=236, shadow=False)
        draw_text(surf, "Coins", (coin.left + 12, coin.top + 8), cfg.TXT_DIM, 12)
        draw_text(surf, int(self.coins), (coin.left + 12, coin.top + 24), cfg.COIN_C, 22, bold=True)

        prod, cons = self.compute_o2()
        net = prod - cons
        draw_panel(surf, oxygen, fill=cfg.CARD_BG, fill2=cfg.CARD_BG_ALT, border=cfg.CARD_EDGE_SOFT, radius=14, alpha=236, shadow=False)
        draw_text(surf, "Oxygen", (oxygen.left + 12, oxygen.top + 8), cfg.TXT_DIM, 12)
        draw_text(surf, f"{int(self.o2_level * 100)}%", (oxygen.right - 12, oxygen.top + 8), cfg.TXT, 12, anchor="topright", bold=True)
        meter = pygame.Rect(oxygen.left + 12, oxygen.top + 24, oxygen.w - 96, 14)
        fill_color = tuple(int(lerp(cfg.O2_RED[i], cfg.O2_GREEN[i], self.o2_level)) for i in range(3))
        draw_meter(surf, meter, self.o2_level, fill_color, border_color=cfg.CARD_EDGE_SOFT)
        net_color = cfg.O2_GREEN if net >= 0 else cfg.O2_RED
        draw_text(surf, f"{net:+.3f}/s", (oxygen.right - 12, oxygen.top + 26), net_color, 11, anchor="topright", bold=True)

        draw_panel(surf, stats, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE_SOFT, radius=14, alpha=236, shadow=False)
        draw_text(surf, f"Fish {len(self.fish)}", (stats.left + 12, stats.top + 8), cfg.TXT, 13, bold=True)
        draw_text(surf, f"Plants {len(self.plants)}", (stats.left + 12, stats.top + 25), cfg.TXT_DIM, 12)
        income = sum(fish.income_rate for fish in self.fish)
        draw_text(surf, f"+{income:.1f}/s", (stats.right - 12, stats.top + 8), cfg.COIN_C, 13, anchor="topright", bold=True)
        predators = sum(1 for fish in self.fish if fish.kind in PREDATOR_SPECIES)
        if predators:
            draw_text(surf, f"Predators {predators}", (stats.right - 12, stats.top + 25), cfg.WARN_C, 12, anchor="topright")

        warning = None
        warning_color = cfg.WARN_C
        if self.o2_level < 0.05:
            warning = "Critical oxygen - fish are dying"
            warning_color = cfg.O2_RED
        elif self.o2_level < 0.25 and self.frame % 44 < 22:
            warning = "Low oxygen - add more plants"

        if warning:
            warning_rect = pygame.Rect(cfg.SW // 2 - 140, 66, 280, 24)
            draw_chip(surf, warning_rect, warning, warning_color, text_color=cfg.UI_BG, bold=True)

        if self.paused:
            overlay = pygame.Rect(cfg.SW // 2 - 84, cfg.SH // 2 - 30, 168, 44)
            draw_panel(surf, overlay, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE, radius=14, alpha=240, shadow=True)
            draw_text(surf, "Paused", overlay.center, cfg.TXT, 22, anchor="center", bold=True)

        bottom_y, shop_rect, pause_rect, glass_rect = self._bottom_controls()
        if not self.glass_mode:
            draw_panel(surf, pygame.Rect(0, bottom_y, cfg.SW, 54), fill=cfg.UI_BG, fill2=cfg.CARD_BG_ALT, border=cfg.UI_BORDER, radius=0, alpha=230, shadow=False)
        pygame.draw.line(surf, cfg.UI_BORDER, (0, bottom_y), (cfg.SW, bottom_y), 1)

        mouse_pos = pygame.mouse.get_pos()
        draw_button(surf, shop_rect, "Shop [S]", mouse_pos, active=self.shop.visible, emphasis=not self.shop.visible and not self.pending_plant, size=15)
        draw_button(surf, pause_rect, "Resume" if self.paused else "Pause", mouse_pos, active=self.paused, size=12)
        draw_button(surf, glass_rect, "Glass ON" if self.glass_mode else "Glass [G]", mouse_pos, active=self.glass_mode, size=12)

        selected = self.shop.selected_fish
        info_width = max(0, shop_rect.left - 32)
        if selected and selected in self.fish and info_width >= 250:
            info = pygame.Rect(18, bottom_y + 8, min(360, info_width), 36)
            draw_panel(surf, info, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE_SOFT, radius=12, alpha=232, shadow=False)
            mood = cfg.O2_GREEN if selected.happiness > 0.6 else cfg.WARN_C if selected.happiness > 0.3 else cfg.O2_RED
            accessory = selected.accessory or "none"
            fish_name = f'"{selected.name}"' if selected.name else selected.data['label']
            text = f"{fish_name}  Happy {int(selected.happiness * 100)}%  Acc {accessory}  [N] rename"
            draw_text(surf, text, (info.left + 12, info.centery), mood, 13, anchor="midleft", bold=True)
            # (Hunger meter moved to appear above selected fish)

        if not self.fish:
            draw_text(surf, "Open the shop to add fish and plants", (cfg.TANK.centerx, cfg.TANK.centery), cfg.TXT_DIM, 20, anchor="center", bold=True)

        # Naming input overlay
        if self._naming_fish is not None:
            box = pygame.Rect(cfg.SW // 2 - 200, cfg.SH // 2 - 36, 400, 72)
            draw_panel(surf, box, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.COIN_C, radius=14, alpha=248)
            draw_text(surf, "Name this fish (Enter to confirm, Esc to cancel):", (box.centerx, box.top + 12), cfg.TXT_DIM, 12, anchor="midtop")
            cursor = "|" if (self.frame // 30) % 2 == 0 else ""
            draw_text(surf, self._name_input + cursor, (box.centerx, box.centery + 6), cfg.COIN_C, 22, anchor="center", bold=True)

    def _draw_tutorial(self, surf: pygame.Surface):
        alpha = self.tutorial_alpha
        panel = pygame.Rect(cfg.TANK.centerx - 305, cfg.TANK.centery - 110, 610, 210)
        draw_panel(surf, panel, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE, radius=16, alpha=min(240, alpha), shadow=True)
        lines = [
            ("Welcome to your aquarium", cfg.TXT, 20, True),
            ("Plants slowly make oxygen — fish suffocate without it.", cfg.TXT_DIM, 14, False),
            ("Herbivores nibble plants, keeping populations in check.", cfg.TXT_DIM, 14, False),
            ("Predators hunt smaller fish — add plants to balance.", cfg.TXT_DIM, 14, False),
            ("Happy fish earn coins to spend in the shop.", cfg.TXT_DIM, 14, False),
            ("Click fish to select. N = name it (25 coins). S = shop.", cfg.TXT_DIM, 14, False),
        ]
        y = panel.top + 18
        for text, color, size, bold in lines:
            label = fnt(size, bold=bold).render(text, True, color)
            label.set_alpha(alpha)
            surf.blit(label, (panel.centerx - label.get_width() // 2, y))
            y += size + 12

    def toggle_glass(self):
        self.glass_mode = not self.glass_mode
        flags = pygame.RESIZABLE | (pygame.NOFRAME if self.glass_mode else 0)
        self.screen = pygame.display.set_mode((cfg.SW, cfg.SH), flags)
        if sys.platform == "win32" and self._hwnd:
            if self.glass_mode:
                set_window_alpha_win32(self._hwnd, 230)
            else:
                clear_window_alpha_win32(self._hwnd)
        label = "Glass mode ON" if self.glass_mode else "Glass mode OFF"
        self.float_texts.append(FloatText(f"{label} (G to toggle)", cfg.SW // 2, cfg.SH // 2, cfg.GLASS_ACCENT, 18))

    def on_resize(self, w: int, h: int):
        cfg.update_layout(w, h)
        flags = pygame.RESIZABLE | (pygame.NOFRAME if self.glass_mode else 0)
        self.screen = pygame.display.set_mode((cfg.SW, cfg.SH), flags)
        self._bg = self._build_bg()
        self._sand = self._build_sand()
        self._glass_bg = build_glass_bg()
        self.shader = WaterShader(cfg.TANK.w, cfg.TANK.h)
        self.shop.sync_layout()

        for plant in self.plants:
            plant.floor_y = cfg.SAND_Y
        for fish in self.fish:
            fish.x = clamp(fish.x, cfg.TANK.left + fish.size, cfg.TANK.right - fish.size)
            fish.y = clamp(fish.y, cfg.TANK.top + fish.size, cfg.SAND_Y - fish.size)

    def handle_event(self, event):
        if event.type == pygame.VIDEORESIZE:
            self.on_resize(event.w, event.h)
            return

        if self.shop.handle_event(event, self):
            return

        if event.type == pygame.KEYDOWN:
            # Naming input mode
            if self._naming_fish is not None:
                if event.key == pygame.K_RETURN:
                    name = self._name_input.strip()
                    if name:
                        self._naming_fish.name = name
                        self.float_texts.append(FloatText(f'Named "{name}"', self._naming_fish.x, self._naming_fish.y - 38, cfg.COIN_C, 16))
                    self._naming_fish = None
                    self._name_input = ""
                elif event.key == pygame.K_ESCAPE:
                    self._naming_fish = None
                    self._name_input = ""
                elif event.key == pygame.K_BACKSPACE:
                    self._name_input = self._name_input[:-1]
                elif len(self._name_input) < 16 and event.unicode.isprintable():
                    self._name_input += event.unicode
                return
            if event.key == pygame.K_s:
                self.shop.toggle()
            elif event.key == pygame.K_n:
                sel = self.shop.selected_fish
                if sel and sel in self.fish:
                    if self.coins >= 25:
                        self.coins -= 25
                        self._naming_fish = sel
                        self._name_input = sel.name or ""
                        self.float_texts.append(FloatText("Type a name, press Enter", cfg.SW // 2, cfg.TANK.top + 30, cfg.TXT, 14))
                    else:
                        self.float_texts.append(FloatText("Need 25 coins to name fish", cfg.SW // 2, 50, cfg.O2_RED, 15))
            elif event.key == pygame.K_p:
                self.paused = not self.paused
            elif event.key == pygame.K_g:
                self.toggle_glass()
            elif event.key == pygame.K_ESCAPE:
                if self.pending_plant:
                    self.pending_plant = None
                elif self.glass_mode:
                    self.toggle_glass()
                else:
                    self.shop.visible = False

        if event.type == pygame.MOUSEBUTTONDOWN:
            mouse_x, mouse_y = event.pos
            _, shop_rect, pause_rect, glass_rect = self._bottom_controls()

            if shop_rect.collidepoint(mouse_x, mouse_y):
                self.shop.toggle()
                return
            if pause_rect.collidepoint(mouse_x, mouse_y):
                self.paused = not self.paused
                return
            if glass_rect.collidepoint(mouse_x, mouse_y):
                self.toggle_glass()
                return

            if self.pending_plant:
                if cfg.TANK.collidepoint(mouse_x, mouse_y) and mouse_y < cfg.SAND_Y - 10:
                    key, data = self.pending_plant
                    cost = data["cost"]
                    if self.coins >= cost:
                        self.coins -= cost
                        self.plants.append(Plant(key, mouse_x, cfg.SAND_Y))
                        self.float_texts.append(FloatText(f"Added {data['label']}", mouse_x, cfg.SAND_Y - 55, cfg.SUCCESS_C, 17))
                        self.float_texts.append(FloatText(f"-{cost} coins", cfg.SW // 2, 50, cfg.COIN_C, 16))
                    else:
                        self.float_texts.append(FloatText("Not enough coins", mouse_x, mouse_y - 20, cfg.O2_RED, 16))
                    self.pending_plant = None
                return

            if not self.shop.visible:
                best_dist = 999
                best_fish = None
                for fish in self.fish:
                    dist = math.hypot(mouse_x - fish.x, mouse_y - fish.y)
                    if dist < fish.size * 1.9 and dist < best_dist:
                        best_dist = dist
                        best_fish = fish
                if best_fish:
                    for fish in self.fish:
                        fish.selected = False
                    best_fish.selected = True
                    self.shop.selected_fish = best_fish
                    self.float_texts.append(FloatText(f"{best_fish.data['label']} selected", mouse_x, mouse_y - 32, cfg.TXT, 14))
                else:
                    for fish in self.fish:
                        fish.selected = False

    # ------------------------------------------------------------------
    # Save / load
    # ------------------------------------------------------------------

    @staticmethod
    def _save_path() -> Path:
        """Stable save-file location that works from source and as a
        PyInstaller exe.  When frozen, writes next to the .exe so the
        file is always in a user-writable, predictable place."""
        if getattr(sys, "frozen", False):
            base = Path(sys.executable).parent
        else:
            base = Path(__file__).resolve().parent.parent
        return base / cfg.SAVE_FILE

    def save(self) -> None:
        data = {
            "coins": self.coins,
            "o2_level": self.o2_level,
            "fish": [
                {
                    "kind": f.kind,
                    "x": f.x,
                    "y": f.y,
                    "accessory": f.accessory,
                    "color": list(f.color),
                    "fin_color": list(f.fin_color),
                    "pattern_seed": f.pattern_seed,
                    "hunger": f.hunger,
                    "happiness": f.happiness,
                    "name": f.name,
                }
                for f in self.fish
            ],
            "plants": [
                {
                    "kind": p.kind,
                    "x": p.x,
                    "floor_y": p.floor_y,
                    "growth": p.growth,
                    "seed": p.seed,
                }
                for p in self.plants
            ],
        }
        try:
            self._save_path().write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as exc:
            print(f"[save] failed: {exc}")

    def _load(self) -> bool:
        try:
            path = self._save_path()
            if not path.exists():
                return False
            data = json.loads(path.read_text(encoding="utf-8"))
            self.coins = float(data.get("coins", 180.0))
            self.o2_level = float(data.get("o2_level", 0.55))
            for fd in data.get("fish", []):
                try:
                    fish = Fish(fd["kind"], fd["x"], fd["y"])
                    fish.accessory = fd.get("accessory")
                    fish.color = tuple(fd["color"])
                    fish.fin_color = tuple(fd["fin_color"])
                    fish.pattern_seed = float(fd.get("pattern_seed", 0.5))
                    fish.hunger = float(fd.get("hunger", 0.0))
                    fish.happiness = float(fd.get("happiness", 1.0))
                    fish.name = fd.get("name")
                    self.fish.append(fish)
                except Exception as exc:
                    print(f"[load] skipping fish {fd.get('kind')}: {exc}")
            for pd in data.get("plants", []):
                try:
                    plant = Plant(pd["kind"], pd["x"], pd["floor_y"])
                    plant.growth = float(pd.get("growth", 0.5))
                    plant.seed = int(pd.get("seed", plant.seed))
                    plant._build_pattern()
                    self.plants.append(plant)
                except Exception as exc:
                    print(f"[load] skipping plant {pd.get('kind')}: {exc}")
            print(f"[load] restored from {path}")
            return True
        except Exception as exc:
            print(f"[load] failed: {exc}")
            return False

    def run(self):
        while True:
            dt_ms = self.clock.tick(cfg.FPS)
            dt_frames = dt_ms * cfg.FPS / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.save()
                    if self.glass_mode and sys.platform == "win32" and self._hwnd:
                        clear_window_alpha_win32(self._hwnd)
                    pygame.quit()
                    sys.exit()
                self.handle_event(event)
            self.update(dt_frames)
            self.draw()