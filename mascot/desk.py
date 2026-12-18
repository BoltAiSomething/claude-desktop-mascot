"""What the mascot needs to know about the other windows on the desktop. Windows only.

Three jobs:

- keep_on_top(): Windows keeps "always on top" windows in a pile of their own, and whichever
  one was used last sits on top of that pile. So another always-on-top app can cover him.
  A few times a second we look at what is stacked above him, and if a real window is in his
  way he goes back to the top.
- ledges(): the top edges of the windows you can see. He can stand on those.
- front_app() and idle_seconds(): which app you're using, and how long since you touched
  anything. That's what he makes remarks about (life.py).

Everything here asks Windows directly (the Win32 API, through ctypes). Sizes come back in
real screen pixels; `scale` turns them into the pixels Qt uses when the display is zoomed.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass

WINDOWS = sys.platform == "win32"

if WINDOWS:
    import ctypes
    from ctypes import wintypes

    _user = ctypes.WinDLL("user32", use_last_error=True)
    _dwm = ctypes.WinDLL("dwmapi")
    _ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user.GetWindow.restype = wintypes.HWND
    _user.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    _user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user.GetWindowLongW.restype = ctypes.c_long
    _user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wintypes.UINT]
    _user.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
    for _name in ("IsWindow", "IsWindowVisible", "IsIconic", "GetWindowTextLengthW"):
        getattr(_user, _name).argtypes = [wintypes.HWND]
    _user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

_ABOVE = 3                      # GetWindow: the window stacked just above this one
_EXSTYLE = -20
_TOPMOST, _CLICK_THROUGH, _TOOL, _NO_FOCUS = 0x8, 0x20, 0x80, 0x08000000
_FRAME, _CLOAKED = 9, 14        # DwmGetWindowAttribute: the visible frame; hidden by Windows
_HWND_TOPMOST = -1
_NOSIZE_NOMOVE_NOACTIVATE = 0x1 | 0x2 | 0x10
# Menus, tooltips and the taskbar come and go above everything. He never climbs over those.
# (A hidden taskbar leaves a 2 pixel strip along the bottom of the screen, right where he stands.)
# So does the Alt+Tab switcher: found the hard way, he jumped in front of it.
_PASSING = {"#32768", "tooltips_class32", "Xaml_WindowedPopupClass", "DropDown", "ComboLBox",
            "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "MultitaskingViewFrame", "TaskSwitcherWnd",
            "XamlExplorerHostIslandWindow", "ForegroundStaging"}
# Not places to stand: the desktop itself and the taskbar.
_NOT_FURNITURE = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}
_ME = os.getpid()


@dataclass
class Ledge:
    """A stretch of a window's top edge that nothing covers."""
    window: int
    y: float
    left: float
    right: float


def _pid(h: int) -> int:
    pid = wintypes.DWORD()
    _user.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def _class(h: int) -> str:
    buf = ctypes.create_unicode_buffer(80)
    _user.GetClassNameW(h, buf, 80)
    return buf.value


def _real(h: int) -> bool:
    """Is this a window you can actually see? Leaves out hidden, minimised and click-through ones
    (game overlays cover the whole screen with a see-through window)."""
    if not _user.IsWindowVisible(h) or _user.IsIconic(h):
        return False
    if _user.GetWindowLongW(h, _EXSTYLE) & _CLICK_THROUGH:
        return False
    cloaked = wintypes.DWORD()
    _dwm.DwmGetWindowAttribute(h, _CLOAKED, ctypes.byref(cloaked), 4)
    return not cloaked.value


def _box(h: int) -> tuple[int, int, int, int] | None:
    r = wintypes.RECT()
    if _dwm.DwmGetWindowAttribute(h, _FRAME, ctypes.byref(r), ctypes.sizeof(r)) != 0:   # the frame you see,
        if not _user.GetWindowRect(h, ctypes.byref(r)):                                 # without its shadow
            return None
    return r.left, r.top, r.right, r.bottom


_exe_names: dict[int, str] = {}


def _exe(pid: int) -> str:
    """The file name of a running program ("chrome.exe"), in lower case. "" if Windows won't say."""
    if pid in _exe_names:
        return _exe_names[pid]
    name = ""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                  ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)            # 0x1000: allowed to ask its name, nothing more
    if handle:
        buf, size = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
        if kernel.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            name = buf.value.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        kernel.CloseHandle(handle)
    if len(_exe_names) > 300:
        _exe_names.clear()
    _exe_names[pid] = name
    return name


def front_app() -> tuple[str, str, bool]:
    """The app you're using right now: (its program file in lower case, its window's title, whether
    it fills the whole screen like a game or a full-screen video). ("", "", False) when it can't
    tell, or when it's the mascot himself."""
    if not WINDOWS:
        return "", "", False
    _user.GetForegroundWindow.restype = wintypes.HWND
    h = _user.GetForegroundWindow()
    if not h or _pid(h) == _ME:
        return "", "", False
    title = ctypes.create_unicode_buffer(200)
    _user.GetWindowTextW(h, title, 200)
    full = False
    box = wintypes.RECT()
    if _user.GetWindowRect(h, ctypes.byref(box)) and not _user.GetWindowLongW(h, -16) & 0x01000000:   # not just maximised
        _user.MonitorFromWindow.restype = wintypes.HANDLE
        _user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        _user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        info = (wintypes.DWORD * 10)(40)                       # size, then the monitor's left, top, right, bottom
        if _user.GetMonitorInfoW(_user.MonitorFromWindow(h, 2), ctypes.byref(info)):
            left, top, right, bottom = (ctypes.c_long(v).value for v in info[1:5])
            full = box.left <= left and box.top <= top and box.right >= right and box.bottom >= bottom
    return _exe(_pid(h)), title.value, full


def idle_seconds() -> float:
    """How long since you last touched the mouse or keyboard, in any app."""
    if not WINDOWS:
        return 0.0
    last = (wintypes.DWORD * 2)(8)                             # size, then the time of the last input
    if not _user.GetLastInputInfo(ctypes.byref(last)):
        return 0.0
    ctypes.windll.kernel32.GetTickCount.restype = wintypes.DWORD
    return ((ctypes.windll.kernel32.GetTickCount() - last[1]) & 0xFFFFFFFF) / 1000.0


def rect(h: int, scale: float = 1.0) -> tuple[float, float, float, float] | None:
    """Where a window is now: left, top, right, bottom. None: it's gone, hidden or minimised."""
    if not WINDOWS or not h or not _user.IsWindow(h) or not _real(h):
        return None
    box = _box(h)
    return None if box is None else tuple(v / scale for v in box)


def keep_on_top(h: int, body: tuple[float, float, float, float], scale: float = 1.0) -> str:
    """Put window h back on top if another app's window is stacked above it and overlaps `body`
    (left, top, right, bottom: the part of h that has him in it). Returns what was in the way
    (the kind of window, as Windows names it), or "" if nothing was."""
    if not WINDOWS or not h:
        return ""
    left, top, right, bottom = (v * scale for v in body)
    # Something can take "always on top" away from a window altogether.
    lost = "" if _user.GetWindowLongW(h, _EXSTYLE) & _TOPMOST else "no longer always-on-top"
    above, steps, twin = _user.GetWindow(h, _ABOVE), 0, _class(h)
    while above and not lost and steps < 400:
        steps += 1
        # (twin: a second copy of him is running. Two of them would fight over the top for ever.)
        if _real(above) and _pid(above) != _ME and _class(above) not in _PASSING and _class(above) != twin:
            box = _box(above)
            if box and box[0] < right and box[2] > left and box[1] < bottom and box[3] > top:
                lost = _class(above) or "a window"
        above = _user.GetWindow(above, _ABOVE)
    if lost:
        _user.SetWindowPos(h, _HWND_TOPMOST, 0, 0, 0, 0, _NOSIZE_NOMOVE_NOACTIVATE)
    return lost


def _stack() -> list[tuple[int, tuple[int, int, int, int]]]:
    """Every real window that isn't ours, from the top of the pile to the bottom."""
    found: list[tuple[int, tuple[int, int, int, int]]] = []

    def each(h, _):
        if _real(h) and _pid(h) != _ME:
            box = _box(h)
            if box and box[2] - box[0] >= 80 and box[3] - box[1] >= 40:
                found.append((h, box))
        return True

    _user.EnumWindows(_ENUM(each), 0)
    return found


def ledges(area: tuple[float, float, float, float], head_room: float, scale: float = 1.0) -> list[Ledge]:
    """The window tops he could stand on, inside `area` (left, top, right, bottom of the screen).
    head_room: how far below the top of the screen an edge must be for him to fit on it."""
    if not WINDOWS:
        return []
    a_left, a_top, a_right, a_bottom = (v * scale for v in area)
    pile = _stack()
    out: list[Ledge] = []
    for i, (h, (left, top, right, bottom)) in enumerate(pile):
        style = _user.GetWindowLongW(h, _EXSTYLE)
        if style & (_TOOL | _NO_FOCUS) or not _user.GetWindowTextLengthW(h) or _class(h) in _NOT_FURNITURE:
            continue
        if right - left < 200 * scale or bottom - top < 80 * scale:
            continue
        if top < a_top + head_room * scale or top > a_bottom - 110 * scale:
            continue
        spans = [(max(left, a_left), min(right, a_right))]
        for _, (l2, t2, r2, b2) in pile[:i]:              # windows in front of this one
            if t2 <= top - 3 < b2:                        # ...that cover the spot just above its edge
                spans = [piece for s0, s1 in spans for piece in ((s0, min(s1, l2)), (max(s0, r2), s1))
                         if piece[1] - piece[0] > 0]
        out += [Ledge(h, top / scale, s0 / scale, s1 / scale) for s0, s1 in spans if s1 - s0 >= 90 * scale]
    return out
