import ctypes

import pygame


def get_hwnd():
    try:
        info = pygame.display.get_wm_info()
        return info.get("window") or info.get("hwnd")
    except Exception:
        return None


def set_window_alpha_win32(hwnd, alpha=220):
    try:
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        LWA_ALPHA = 0x00000002
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        user32.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA)
        return True
    except Exception:
        return False


def clear_window_alpha_win32(hwnd):
    try:
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & ~WS_EX_LAYERED
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass
