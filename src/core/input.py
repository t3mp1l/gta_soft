from __future__ import annotations

import sys
import time

try:
    import pydirectinput
    pydirectinput.PAUSE = 0
    pydirectinput.FAILSAFE = False
except ImportError:
    pydirectinput = None  # type: ignore[assignment]


def click(point: tuple[int, int], button: str = "left") -> None:
    if pydirectinput is None:
        raise RuntimeError("pydirectinput is not installed")
    x, y = point
    pydirectinput.moveTo(x, y)
    # игровой цикл не всегда успевает зарегистрировать перемещение курсора
    time.sleep(0.01)
    pydirectinput.click(x=x, y=y, button=button)


def move_to(point: tuple[int, int]) -> None:
    if pydirectinput is None:
        raise RuntimeError("pydirectinput is not installed")
    x, y = point
    pydirectinput.moveTo(x, y)


def set_cursor_pos(point: tuple[int, int]) -> None:
    # прямой SetCursorPos без генерации input-событий — нужен для агрессивного
    # удержания курсора в паузе между циклами (пользователь не может отвести
    # мышь: каждые ~15мс она возвращается на точку). Делаем через WinAPI,
    # а не pydirectinput.moveTo — последний шлёт MOUSEEVENTF_MOVE, игра
    # интерпретирует это как движение камеры.
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.user32.SetCursorPos(int(point[0]), int(point[1]))
    except (AttributeError, OSError):
        pass


_VK_MENU = 0x12  # Alt


def is_alt_pressed() -> bool:
    # «панчер» для агрессивного удержания курсора: пока зажат Alt,
    # цикл удержания пропускает SetCursorPos — пользователь может
    # свободно двигать мышь (ткнуть в оверлей, выключить тумблер и т.п.).
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetAsyncKeyState(_VK_MENU) & 0x8000)
    except (AttributeError, OSError):
        return False
