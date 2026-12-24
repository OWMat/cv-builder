"""Makes Windows treat the studio as a program of its own, in the taskbar and when it is pinned.

The window belongs to Chrome or Edge, so Windows shows their icon, and pinning it would pin the
browser. A window and a shortcut can say which program they are, but only through a Windows
interface that Python has no function for.
"""

import ctypes
import subprocess
import time
from ctypes import POINTER, byref, c_void_p
from pathlib import Path

TITLE = "CV Builder"  # the title of the page, and the name under a pinned icon
APP_ID = "CVBuilder.Studio"  # windows and shortcuts with the same id share one place
WINDOW_CLASS = "Chrome_WidgetWin_1"  # of every Chrome and Edge window
WAIT = 20  # seconds for the window to appear

PROPERTY_STORE = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"
APP_PROPERTIES = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"
COMMAND, ICON, NAME, ID = 2, 3, 4, 5  # what a pinned icon starts, shows and is called
RELEASE, SET_VALUE, COMMIT = 2, 6, 7  # places in the list of functions of a property store
TEXT = 31  # the type number of a piece of text
READ_WRITE = 2
MAX_TEXT = 260  # characters in a property of a window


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


def _windows(process_id: int) -> list[int]:
    """The visible windows of a program, and those that show the studio in another one.

    When the studio is already open, the browser gives the page to the window that is there.
    """
    user32 = ctypes.windll.user32
    found: list[int] = []

    def text(function: str, window: int) -> str:
        buffer = ctypes.create_unicode_buffer(256)
        getattr(user32, function)(c_void_p(window), buffer, len(buffer))
        return buffer.value

    @ctypes.WINFUNCTYPE(ctypes.c_int, c_void_p, c_void_p)
    def look(window: int, _: int) -> int:
        owner = ctypes.c_uint32()
        user32.GetWindowThreadProcessId(c_void_p(window), byref(owner))
        if user32.IsWindowVisible(c_void_p(window)):
            # A normal browser tab has the name of the browser behind its title.
            is_studio = text("GetWindowTextW", window) == TITLE
            is_studio = is_studio and text("GetClassNameW", window) == WINDOW_CLASS
            if owner.value == process_id or is_studio:
                found.append(window)
        return 1

    user32.EnumWindows(look, None)
    return found


def _write(store: c_void_p, properties: dict[int, str]) -> None:
    """Fill in the properties of a window or a shortcut, and let go of it."""
    functions = ctypes.cast(store, POINTER(POINTER(c_void_p))).contents
    set_value = ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, POINTER(_Key), POINTER(_Value))(
        functions[SET_VALUE]
    )
    try:
        for number, text in properties.items():
            buffer = ctypes.create_unicode_buffer(text)
            value = _Value(type=TEXT, text=ctypes.cast(buffer, c_void_p))
            set_value(store, byref(_Key(_guid(APP_PROPERTIES), number)), byref(value))
        ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p)(functions[COMMIT])(store)
    finally:
        ctypes.WINFUNCTYPE(ctypes.c_uint32, c_void_p)(functions[RELEASE])(store)


def _claim_window(window: int, icon: Path, command: str) -> None:
    store = c_void_p()
    ctypes.windll.ole32.CoInitialize(None)
    ctypes.oledll.shell32.SHGetPropertyStoreForWindow(
        c_void_p(window), byref(_guid(PROPERTY_STORE)), byref(store)
    )
    properties = {ICON: f"{icon},0", ID: APP_ID}
    if len(command) < MAX_TEXT:
        properties = {COMMAND: command, NAME: TITLE} | properties
    else:
        print("The folder has a long path, so pin the icon from the Start menu, not the window.")
    # The id comes last: that is when the taskbar looks at the window again.
    _write(store, properties)


def claim_shortcut(path: Path) -> None:
    """Give a shortcut the same id as the window, so Windows sees them as one program."""
    store = c_void_p()
    ctypes.windll.ole32.CoInitialize(None)
    ctypes.oledll.shell32.SHGetPropertyStoreFromParsingName(
        ctypes.c_wchar_p(str(path)), None, READ_WRITE, byref(_guid(PROPERTY_STORE)), byref(store)
    )
    _write(store, {ID: APP_ID})


def claim(program: subprocess.Popen[bytes], icon: Path, command: str) -> None:
    """Wait for the window, and give it our icon, our name and the command that starts it again.

    Without this the studio still works, but it looks like the browser.
    """
    already_open = _windows(program.pid)
    for _ in range(WAIT * 5):
        if windows := set(_windows(program.pid)).difference(already_open):
            try:
                for window in windows:
                    _claim_window(window, icon, command)
            except OSError as error:
                print(f"The taskbar shows the icon of the browser: {error}")
            return
        time.sleep(0.2)
