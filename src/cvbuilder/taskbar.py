"""Gives the window of the studio its own icon in the Windows taskbar.

The window belongs to Chrome or Edge, so Windows shows their icon. A window can carry its own icon
and a name to group by, but only through a Windows interface that Python has no function for.
"""

import ctypes
import subprocess
import time
from ctypes import POINTER, byref, c_void_p
from pathlib import Path

APP_NAME = "CVBuilder.Studio"  # windows with the same name share one place in the taskbar
WAIT = 20  # seconds for the window to appear

PROPERTY_STORE = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"
APP_PROPERTIES = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"
ICON_PROPERTY, NAME_PROPERTY = 3, 5
RELEASE, SET_VALUE, COMMIT = 2, 6, 7  # places in the list of functions of a property store
TEXT = 31  # the type number of a piece of text


class _Guid(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]


class _Key(ctypes.Structure):
    _fields_ = [("group", _Guid), ("number", ctypes.c_uint32)]


class _Value(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint16),
        ("reserved", ctypes.c_uint16 * 3),
        ("text", c_void_p),
        ("unused", c_void_p),
    ]


def _guid(text: str) -> _Guid:
    guid = _Guid()
    ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(text), byref(guid))
    return guid


def _window_of(process_id: int) -> int | None:
    """The visible window of a program, if it has one already."""
    user32 = ctypes.windll.user32
    found: list[int] = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, c_void_p, c_void_p)
    def look(window: int, _: int) -> int:
        owner = ctypes.c_uint32()
        user32.GetWindowThreadProcessId(c_void_p(window), byref(owner))
        if owner.value == process_id and user32.IsWindowVisible(c_void_p(window)):
            found.append(window)
        return 1

    user32.EnumWindows(look, None)
    return found[0] if found else None


def _set_icon(window: int, icon: Path) -> None:
    ctypes.windll.ole32.CoInitialize(None)
    store = c_void_p()
    ctypes.oledll.shell32.SHGetPropertyStoreForWindow(
        c_void_p(window), byref(_guid(PROPERTY_STORE)), byref(store)
    )
    functions = ctypes.cast(store, POINTER(POINTER(c_void_p))).contents
    set_value = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, POINTER(_Key), POINTER(_Value))(
        functions[SET_VALUE]
    )
    try:
        # The name comes last: that is when the taskbar looks at the window again.
        for number, text in ((ICON_PROPERTY, f"{icon},0"), (NAME_PROPERTY, APP_NAME)):
            buffer = ctypes.create_unicode_buffer(text)
            value = _Value(type=TEXT, text=ctypes.cast(buffer, c_void_p))
            set_value(store, byref(_Key(_guid(APP_PROPERTIES), number)), byref(value))
        ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p)(functions[COMMIT])(store)
    finally:
        ctypes.WINFUNCTYPE(ctypes.c_uint32, c_void_p)(functions[RELEASE])(store)


def use_icon(program: subprocess.Popen[bytes], icon: Path) -> None:
    """Wait for the window of a program and give it our icon. Without it, the studio still works."""
    for _ in range(WAIT * 5):
        if program.poll() is not None:
            return
        if window := _window_of(program.pid):
            try:
                _set_icon(window, icon)
            except OSError as error:
                print(f"The taskbar shows the icon of the browser: {error}")
            return
        time.sleep(0.2)
