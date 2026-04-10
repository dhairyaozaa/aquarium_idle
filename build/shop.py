from __future__ import annotations

import math
import random
from typing import Optional

import pygame

from aquarium_app import settings as cfg
from aquarium_app.data import ACCESSORY_TYPES, FISH_SPECIES, HERBIVORE_SPECIES, PLANT_TYPES, PREDATOR_SPECIES
from aquarium_app.effects import FloatText
from aquarium_app.fish import Fish
from aquarium_app.helpers import clamp, draw_rrect, draw_text, rnd
from aquarium_app.ui import draw_button, draw_chip, draw_panel, draw_scrollbar


class Shop:
    TAB_FISH = 0
    TAB_PLANTS = 1
    TAB_ACCS = 2

    TAB_META = {
        TAB_FISH: ("Fish", "Add life and income to the tank."),
        TAB_PLANTS: ("Plants", "Grow oxygen and stabilize the ecosystem."),
        TAB_ACCS: ("Accessories", "Style up a selected fish."),
    }

    def __init__(self):
        self.visible = False
        self.tab = self.TAB_FISH
        self.scroll = 0.0
        self.selected_fish: Optional[Fish] = None
        self.rect = self._build_rect()
        self.all_items = {
            self.TAB_FISH: list(FISH_SPECIES.items()),
            self.TAB_PLANTS: list(PLANT_TYPES.items()),
            self.TAB_ACCS: list(ACCESSORY_TYPES.items()),
        }

    def _build_rect(self) -> pygame.Rect:
        return pygame.Rect(30, 85, cfg.SW - 60, cfg.SH - 155)

    def sync_layout(self):
        self.rect = self._build_rect()
        self.scroll = clamp(self.scroll, 0, self._max_scroll())

    def toggle(self):
        self.visible = not self.visible
        if self.visible:
            self.scroll = 0.0
            self.sync_layout()

    def _header_rect(self) -> pygame.Rect:
        return pygame.Rect(self.rect.left + 18, self.rect.top + 16, self.rect.w - 36, 54)

    def _tab_rect(self, idx: int) -> pygame.Rect:
        header = self._header_rect()
        width = min(164, max(120, (header.w - 24) // 3))
        gap = 12
        return pygame.Rect(header.left + idx * (width + gap), header.bottom + 12, width, 34)

    def _body_rect(self) -> pygame.Rect:
        top = self._tab_rect(0).bottom + 16
        return pygame.Rect(self.rect.left + 18, top, self.rect.w - 52, self.rect.bottom - top - 46)

    def _grid_metrics(self):
        body = self._body_rect()
        content_w = max(1, body.w - 18)
        gap = 14
        card_min_w = 208
        cols = max(1, min(4, (content_w + gap) // (card_min_w + gap)))
        card_w = (content_w - (cols - 1) * gap) // cols
        card_h = 176
        return cols, card_w, card_h, gap

    def _item_rect(self, idx: int) -> pygame.Rect:
        body = self._body_rect()
        cols, card_w, card_h, gap = self._grid_metrics()
        row = idx // cols
        col = idx % cols
        return pygame.Rect(
            body.left + col * (card_w + gap),
            body.top + row * (card_h + gap) - int(self.scroll),
            card_w,
            card_h,
        )

    def _max_scroll(self) -> int:
        body = self._body_rect()
        cols, _, card_h, gap = self._grid_metrics()
        count = len(self.all_items[self.tab])
        rows = math.ceil(count / cols) if count else 0
        content_h = rows * card_h + max(0, rows - 1) * gap
        return max(0, content_h - body.h)

    def handle_event(self, event, game) -> bool:
        if not self.visible:
            return False

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.visible = False
            return True

        if event.type == pygame.MOUSEWHEEL:
            self.scroll = clamp(self.scroll - event.y * 34, 0, self._max_scroll())
            return True

        mouse_pos = pygame.mouse.get_pos()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mouse_pos = event.pos

            for idx in range(3):
                if self._tab_rect(idx).collidepoint(mouse_pos):
                    self.tab = idx
                    self.scroll = 0.0
                    return True

            for item_idx, (key, data) in enumerate(self.all_items[self.tab]):
                card = self._item_rect(item_idx)
                if card.collidepoint(mouse_pos):
                    self._on_buy(key, data, game)
                    return True

            if not self.rect.collidepoint(mouse_pos):
                self.visible = False
                return True

        return True

    def _on_buy(self, key, data, game):
        cost = data["cost"]
        if game.coins < cost:
            game.float_texts.append(FloatText("Not enough coins", cfg.SW // 2, cfg.SH // 2 - 20, cfg.O2_RED, 20))
            return

        if self.tab == self.TAB_FISH:
            game.coins -= cost
            fish_x = rnd(cfg.TANK.left + 100, cfg.TANK.right - 100)
            fish_y = rnd(cfg.TANK.top + 90, cfg.SAND_Y - 80)
            game.fish.append(Fish(key, fish_x, fish_y))
            game.float_texts.append(FloatText(f"Added {data['label']}", fish_x, fish_y - 45, cfg.SUCCESS_C, 18))
            game.float_texts.append(FloatText(f"-{cost} coins", cfg.SW // 2, 50, cfg.COIN_C, 17))
        elif self.tab == self.TAB_PLANTS:
            game.pending_plant = (key, data)
            self.visible = False
            game.float_texts.append(
                FloatText(
                    f"Click in the tank to place {data['label']}",
                    cfg.SW // 2,
                    cfg.TANK.top + 40,
                    cfg.SUCCESS_C,
                    16,
                )
            )
        else:
            if not self.selected_fish or self.selected_fish not in game.fish:
                game.float_texts.append(FloatText("Select a fish first", cfg.SW // 2, cfg.SH // 2, cfg.WARN_C, 18))
                return
            game.coins -= cost
            self.selected_fish.accessory = key
            game.float_texts.append(
                FloatText(f"Equipped {data['label']}", self.selected_fish.x, self.selected_fish.y - 42, cfg.TXT, 17)
            )

    def draw(self, surf: pygame.Surface, game):
        if not self.visible:
            return

        overlay = pygame.Surface((cfg.SW, cfg.SH), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 165))
        surf.blit(overlay, (0, 0))

        draw_panel(surf, self.rect, fill=cfg.PANEL_BG, fill2=cfg.CARD_BG_ALT, border=cfg.CARD_EDGE, radius=18, alpha=250)

        header = self._header_rect()
        draw_panel(surf, header, fill=cfg.CARD_BG_ALT, fill2=cfg.CARD_BG, border=cfg.CARD_EDGE_SOFT, radius=14, alpha=238, shadow=False)
        _, subtitle = self.TAB_META[self.tab]
        draw_text(surf, "Aquarium Shop", (header.left + 16, header.top + 10), cfg.TXT, 22, bold=True)
        draw_text(surf, subtitle, (header.left + 16, header.top + 33), cfg.TXT_DIM, 12)
        chip = pygame.Rect(header.right - 128, header.top + 10, 112, 24)
        draw_chip(surf, chip, f"Coins {int(game.coins)}", cfg.CARD_HOVER, text_color=cfg.COIN_C, border=cfg.CARD_EDGE_SOFT, bold=True)

        mouse_pos = pygame.mouse.get_pos()
        for idx in range(3):
            label = self.TAB_META[idx][0]
            draw_button(surf, self._tab_rect(idx), label, mouse_pos, active=idx == self.tab, size=13)

        body = self._body_rect()
        surf.set_clip(body)
        for item_idx, (key, data) in enumerate(self.all_items[self.tab]):
            card = self._item_rect(item_idx)
            if card.bottom < body.top or card.top > body.bottom:
                continue
            self._draw_item_card(surf, card, key, data, game, mouse_pos)
        surf.set_clip(None)

        scrollbar = pygame.Rect(body.right + 6, body.top, 10, body.h)
        draw_scrollbar(surf, scrollbar, self._max_scroll(), self.scroll)

        footer_text = "[ESC] Close"
        footer_color = cfg.TXT_DIM
        if self.tab == self.TAB_ACCS:
            fish = self.selected_fish
            if fish and fish in game.fish:
                footer_text = f"Equip on {fish.data['label']}"
                footer_color = cfg.SUCCESS_C
            else:
                footer_text = "Select a fish to buy an accessory"
                footer_color = cfg.WARN_C
        draw_text(surf, footer_text, (self.rect.left + 18, self.rect.bottom - 24), footer_color, 13)
        draw_text(surf, "Click outside to close", (self.rect.right - 18, self.rect.bottom - 24), cfg.TXT_DIM, 12, anchor="topright")

    def _draw_item_card(self, surf, card, key, data, game, mouse_pos):
        hover = card.collidepoint(mouse_pos)
        affordable = game.coins >= data["cost"]
        accent = self._accent_color()
        fill = cfg.CARD_HOVER if hover else cfg.CARD_BG
        fill2 = cfg.CARD_BG if hover else cfg.CARD_BG_ALT
        border = accent if hover else cfg.CARD_EDGE_SOFT
        draw_panel(surf, card, fill=fill, fill2=fill2, border=border, radius=12, alpha=240, shadow=False)
        draw_rrect(surf, accent, pygame.Rect(card.left + 8, card.top + 8, card.w - 16, 6), r=4, alpha=220)

        draw_text(surf, data["label"], (card.left + 12, card.top + 22), cfg.TXT, 16, bold=True)
        draw_text(surf, data["desc"], (card.left + 12, card.bottom - 46), cfg.TXT_DIM, 11)

        icon_x = card.centerx
        icon_y = card.top + 72
        if self.tab == self.TAB_FISH:
            self._draw_fish_icon(surf, key, icon_x, icon_y)
            species = FISH_SPECIES[key]
            draw_text(surf, f"Income {species['income']:.1f}/s", (card.left + 12, card.top + 106), cfg.COIN_C, 12)
            draw_text(surf, f"O2 use {species['o2_use']:.2f}", (card.left + 12, card.top + 124), cfg.TXT_DIM, 11)
            if key in PREDATOR_SPECIES:
                draw_text(surf, "Predator", (card.left + 12, card.top + 142), cfg.WARN_C, 11, bold=True)
            elif key in HERBIVORE_SPECIES:
                draw_text(surf, "Plant nibbler", (card.left + 12, card.top + 142), cfg.O2_GREEN, 11, bold=True)
        elif self.tab == self.TAB_PLANTS:
            self._draw_plant_icon(surf, key, icon_x, icon_y + 2)
            draw_text(surf, f"O2 +{PLANT_TYPES[key]['o2']:.3f}/s", (card.left + 12, card.top + 110), cfg.O2_GREEN, 12)
            draw_text(surf, "Grows over time", (card.left + 12, card.top + 128), cfg.TXT_DIM, 11)
            draw_text(surf, "Can be nibbled", (card.left + 12, card.top + 144), cfg.TXT_DIM, 11)
        else:
            self._draw_accessory_icon(surf, key, icon_x, icon_y + 4)
            target = self.selected_fish.data["label"] if self.selected_fish else "No fish selected"
            draw_text(surf, target, (card.left + 12, card.top + 110), cfg.TXT, 12, bold=bool(self.selected_fish))
            draw_text(surf, "Click card to equip", (card.left + 12, card.top + 128), cfg.TXT_DIM, 11)

        cost_rect = pygame.Rect(card.right - 96, card.bottom - 34, 84, 22)
        cost_fill = cfg.SUCCESS_C if affordable else (130, 68, 68)
        cost_text = f"{data['cost']} coins"
        draw_chip(surf, cost_rect, cost_text, cost_fill, text_color=cfg.UI_BG if affordable else cfg.TXT, bold=True)

        if not affordable:
            veil = pygame.Surface((card.w, card.h), pygame.SRCALPHA)
            veil.fill((12, 16, 26, 70))
            surf.blit(veil, card.topleft)

    def _accent_color(self):
        if self.tab == self.TAB_FISH:
            return cfg.CARD_EDGE
        if self.tab == self.TAB_PLANTS:
            return cfg.SUCCESS_C
        return cfg.COIN_C

    @staticmethod
    def _draw_fish_icon(surf, key, cx, cy):
        species = FISH_SPECIES[key]
        color = species["color"]
        fin_color = species["fin_color"]
        size = 18
        pygame.draw.ellipse(surf, color, (cx - size, cy - size // 2, size * 2, size))
        pygame.draw.polygon(surf, fin_color, [(cx - size, cy), (cx - size * 2, cy - size // 2), (cx - size * 2, cy + size // 2)])
        pygame.draw.circle(surf, (255, 255, 255), (cx + size // 2, cy - 2), 4)
        pygame.draw.circle(surf, (15, 15, 25), (cx + size // 2 + 1, cy - 2), 2)

    @staticmethod
    def _draw_plant_icon(surf, key, cx, cy):
        plant = PLANT_TYPES[key]
        seed = random.Random(key)
        for row in range(6):
            offsets = [0] if row > 3 else [0, cfg.PIXEL_SZ, -cfg.PIXEL_SZ]
            for col_off in offsets:
                shade = seed.uniform(0.4, 0.9)
                color = tuple(int(v * (0.7 + shade * 0.3)) for v in plant["color"])
                pygame.draw.rect(
                    surf,
                    color,
                    (cx + col_off - cfg.PIXEL_SZ // 2, cy - row * cfg.PIXEL_SZ - cfg.PIXEL_SZ, cfg.PIXEL_SZ, cfg.PIXEL_SZ),
                )

    @staticmethod
    def _draw_accessory_icon(surf, key, cx, cy):
        if key == "tophat":
            pygame.draw.rect(surf, (25, 25, 25), (cx - 16, cy - 6, 32, 5), border_radius=2)
            pygame.draw.rect(surf, (18, 18, 18), (cx - 10, cy - 22, 20, 18))
            pygame.draw.rect(surf, (175, 118, 55), (cx - 10, cy - 9, 20, 4))
        elif key == "crown":
            pts = [(cx - 18, cy + 2), (cx - 12, cy - 12), (cx - 4, cy + 2), (cx + 2, cy - 9), (cx + 8, cy + 2), (cx + 16, cy - 12), (cx + 18, cy + 2)]
            pygame.draw.polygon(surf, (255, 205, 0), pts)
            pygame.draw.polygon(surf, (215, 162, 0), pts, 2)
        elif key == "bow":
            pygame.draw.polygon(surf, (215, 78, 78), [(cx, cy), (cx - 18, cy - 10), (cx - 18, cy + 10)])
            pygame.draw.polygon(surf, (215, 78, 78), [(cx, cy), (cx + 18, cy - 10), (cx + 18, cy + 10)])
            pygame.draw.circle(surf, (255, 118, 118), (cx, cy), 5)
        elif key == "shades":
            pygame.draw.circle(surf, (0, 0, 0), (cx - 10, cy), 8)
            pygame.draw.circle(surf, (0, 0, 0), (cx + 10, cy), 8)
            pygame.draw.line(surf, (40, 40, 40), (cx - 18, cy), (cx + 18, cy), 3)
        elif key == "halo":
            pygame.draw.ellipse(surf, (255, 242, 100), (cx - 20, cy - 16, 40, 12), 3)
        elif key == "pirate_hat":
            pygame.draw.rect(surf, (10, 10, 10), (cx - 16, cy - 3, 32, 4), border_radius=2)
            pygame.draw.polygon(surf, (20, 20, 20), [(cx - 14, cy - 3), (cx, cy - 18), (cx + 14, cy - 3)])
            pygame.draw.circle(surf, (200, 200, 200), (cx, cy - 12), 3)
        elif key == "monocle":
            pygame.draw.circle(surf, (180, 160, 100), (cx, cy), 7, 2)
            pygame.draw.line(surf, (140, 120, 60), (cx + 7, cy), (cx + 14, cy + 8), 2)
        elif key == "party_hat":
            pygame.draw.polygon(surf, (255, 80, 200), [(cx - 10, cy + 4), (cx + 10, cy + 4), (cx, cy - 12)])
            pygame.draw.circle(surf, (255, 255, 50), (cx, cy - 12), 3)
            for i, px_ in enumerate(range(cx - 10, cx + 10, 5)):
                pygame.draw.circle(surf, [(255, 80, 80), (80, 255, 80), (80, 80, 255)][i % 3], (px_, cy + 4), 2)