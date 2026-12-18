"""Several mascots at once, and no helper programs left behind when they go.

- Place: each running mascot has a seat. It decides where he stands, and whoever has seat 0 is
  the one with the keyboard shortcuts: those can only belong to one. They also see
  through it who else is out, and whether one of the others is talking.
- helpers(): a Windows job, a group of programs that end together. All mascots hold on to the same
  one, and the voice server they share is in it. When the last mascot goes, the server goes.

Both lean on Windows, not on code that runs while he quits: after a crash or End task no such
code runs, but Windows still lets go of everything the program had open.
"""
from __future__ import annotations

import ctypes
import subprocess
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateMutexW.restype = _k32.OpenMutexW.restype = _k32.CreateJobObjectW.restype = wintypes.HANDLE
_k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
_k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
_k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]

ALREADY_EXISTS, SYNCHRONIZE = 183, 0x00100000
NAME = "ClaudeDesktopMascot"          # what the shared things are called. Tests use another name.


def _named(what: str) -> str:
    return f"Local\\{NAME}-{what}"


class Place:
    """One mascot's seat among the ones that are running."""

    def __init__(self) -> None:
        self.number = 0
        self._seat = self._who = self._talk = None
        while self._seat is None and self.number < 99:
            self._seat = self._take(self.number)
            self.number += self._seat is None

    @staticmethod
    def _take(number: int):
        """A seat is a named object that exists for as long as somebody has it."""
        seat = _k32.CreateMutexW(None, False, _named(f"seat-{number}"))
        if seat and ctypes.get_last_error() == ALREADY_EXISTS:
            _k32.CloseHandle(seat)
            return None
        return seat or None

    @property
    def first(self) -> bool:
        return self.number == 0

    def move_up(self) -> bool:
        """True if the first seat was free, and it's his now."""
        if self.first or not (seat := self._take(0)):
            return False
        _k32.CloseHandle(self._seat)
        self._seat, self.number = seat, 0
        return True

    def be(self, who_id: str) -> None:
        """Let the others know who he is."""
        old, self._who = self._who, _k32.CreateMutexW(None, False, _named("is-" + who_id))
        if old:
            _k32.CloseHandle(old)

    @staticmethod
    def _there(what: str) -> bool:
        found = _k32.OpenMutexW(SYNCHRONIZE, False, _named(what))
        if found:
            _k32.CloseHandle(found)
        return bool(found)

    def is_out(self, who_id: str) -> bool:
        """Is this character on the screen already?"""
        return self._there("is-" + who_id)

    def talk(self, on: bool) -> None:
        """He's in a conversation or saying something (or done with it). Call it as often as you like."""
        if on and not self._talk:
            self._talk = _k32.CreateMutexW(None, False, _named("talking"))
        elif not on and self._talk:
            _k32.CloseHandle(self._talk)
            self._talk = None

    def others_talk(self) -> bool:
        """Is one of the others talking? (Only asked while he's quiet himself.)"""
        return not self._talk and self._there("talking")


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _Limits(ctypes.Structure):
    _fields_ = [("Basic", _BasicLimits), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


class Helpers:
    """The job the shared helpers are in. Keep it: while any mascot holds it, they may run."""

    def __init__(self) -> None:
        self._job = _k32.CreateJobObjectW(None, _named("helpers"))      # makes it, or joins the one there is
        limits = _Limits()
        limits.Basic.LimitFlags = 0x2000                                # nobody holds it any more: end them all
        if not self._job or not _k32.SetInformationJobObject(self._job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            print(f"couldn't make a job for the helpers: error {ctypes.get_last_error()}", flush=True)

    def add(self, proc: subprocess.Popen) -> None:
        """This program, and every program it starts."""
        if not _k32.AssignProcessToJobObject(self._job, int(proc._handle)) and proc.poll() is None:
            print(f"a helper may outlive me: error {ctypes.get_last_error()}", flush=True)

    def end(self) -> None:
        """Stop them now, for everybody."""
        _k32.TerminateJobObject(self._job, 1)


_helpers: Helpers | None = None


def helpers() -> Helpers:
    global _helpers
    _helpers = _helpers or Helpers()
    return _helpers
