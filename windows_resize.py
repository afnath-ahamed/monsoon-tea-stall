"""Repaint the current screen inside the Windows modal resize loop."""

from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
import logging

import pygame


WM_SIZE = 0x0005
WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
WM_ENTERSIZEMOVE = 0x0231
WM_EXITSIZEMOVE = 0x0232
DIB_RGB_COLORS = 0
SRCCOPY = 0x00CC0020

SUBCLASS_PROC = ct.WINFUNCTYPE(
    wt.LPARAM, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, ct.c_size_t, ct.c_size_t
)


class BitmapHeader(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("width", wt.LONG), ("height", wt.LONG),
        ("planes", wt.WORD), ("bits_per_pixel", wt.WORD),
        ("compression", wt.DWORD), ("size_image", wt.DWORD),
        ("x_pixels_per_meter", wt.LONG), ("y_pixels_per_meter", wt.LONG),
        ("colors_used", wt.DWORD), ("colors_important", wt.DWORD),
    ]


user = ct.WinDLL("user32")
user.GetClientRect.argtypes = (wt.HWND, ct.POINTER(wt.RECT))
user.GetClientRect.restype = wt.BOOL
user.GetDC.argtypes = (wt.HWND,)
user.GetDC.restype = wt.HDC
user.ReleaseDC.argtypes = (wt.HWND, wt.HDC)
user.ReleaseDC.restype = ct.c_int

gdi = ct.WinDLL("gdi32")
gdi.StretchDIBits.argtypes = (
    wt.HDC, *(ct.c_int,) * 8, ct.c_char_p, ct.POINTER(BitmapHeader), wt.UINT, wt.DWORD
)
gdi.StretchDIBits.restype = ct.c_int

controls = ct.WinDLL("comctl32")
controls.SetWindowSubclass.argtypes = (
    wt.HWND, SUBCLASS_PROC, ct.c_size_t, ct.c_size_t
)
controls.SetWindowSubclass.restype = wt.BOOL
controls.RemoveWindowSubclass.argtypes = (wt.HWND, SUBCLASS_PROC, ct.c_size_t)
controls.RemoveWindowSubclass.restype = wt.BOOL
controls.DefSubclassProc.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
controls.DefSubclassProc.restype = wt.LPARAM


def _paint_frame(hwnd, draw_frame):
    client = wt.RECT()
    if not user.GetClientRect(hwnd, ct.byref(client)) or not client.right or not client.bottom:
        return
    size = (client.right, client.bottom)
    frame = draw_frame(size)
    pixels = pygame.image.tobytes(frame, "BGRA")
    header = BitmapHeader(ct.sizeof(BitmapHeader), size[0], -size[1], 1, 32)
    dc = user.GetDC(hwnd)
    if not dc:
        return

    try:
        gdi.StretchDIBits(
            dc, 0, 0, *size, 0, 0, *size, pixels, ct.byref(header), DIB_RGB_COLORS, SRCCOPY
        )
    finally:
        user.ReleaseDC(hwnd, dc)


@contextmanager
def repaint_during_resize(hwnd, draw_frame):
    """Draw without advancing gameplay while SDL's regular loop is paused."""
    resizing = False

    @SUBCLASS_PROC
    def window_proc(window, message, wparam, lparam, subclass_id, reference):
        nonlocal resizing
        if message == WM_ENTERSIZEMOVE:
            resizing = True
        elif message == WM_EXITSIZEMOVE:
            resizing = False
        elif resizing and message == WM_ERASEBKGND:
            return 1

        result = controls.DefSubclassProc(window, message, wparam, lparam)
        if resizing and message in (WM_PAINT, WM_SIZE):
            try:
                _paint_frame(window, draw_frame)
            except Exception:
                resizing = False
                logging.getLogger(__name__).exception("Could not repaint during window resize")
        return result

    installed = controls.SetWindowSubclass(hwnd, window_proc, 1, 0)
    if not installed:
        logging.getLogger(__name__).warning("Live window repaint could not be enabled")
    try:
        yield
    finally:
        if installed:
            controls.RemoveWindowSubclass(hwnd, window_proc, 1)
