"""Repaint the background inside the Windows modal resize loop."""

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
HALFTONE = 4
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
gdi.SetStretchBltMode.argtypes = (wt.HDC, ct.c_int)
gdi.SetStretchBltMode.restype = ct.c_int
gdi.SetBrushOrgEx.argtypes = (wt.HDC, ct.c_int, ct.c_int, ct.POINTER(wt.POINT))
gdi.SetBrushOrgEx.restype = wt.BOOL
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


def _paint_background(hwnd, pixels, header, source_rect, background_crop):
    client = wt.RECT()
    if not user.GetClientRect(hwnd, ct.byref(client)) or not client.right or not client.bottom:
        return
    size = (client.right, client.bottom)
    crop = background_crop(source_rect, size)
    dc = user.GetDC(hwnd)
    if not dc:
        return

    try:
        previous_mode = gdi.SetStretchBltMode(dc, HALFTONE)
        previous_origin = wt.POINT()
        origin_set = gdi.SetBrushOrgEx(dc, 0, 0, ct.byref(previous_origin))
        try:
            gdi.StretchDIBits(
                dc, 0, 0, *size, *crop, pixels, ct.byref(header), DIB_RGB_COLORS, SRCCOPY
            )
        finally:
            if origin_set:
                gdi.SetBrushOrgEx(dc, previous_origin.x, previous_origin.y, None)
            if previous_mode:
                gdi.SetStretchBltMode(dc, previous_mode)
    finally:
        user.ReleaseDC(hwnd, dc)


@contextmanager
def repaint_during_resize(hwnd, image, background_crop):
    """Paint from cached image bytes while SDL's regular event loop is paused."""
    pixels = pygame.image.tobytes(image, "BGRA")
    source_rect = image.get_rect()
    header = BitmapHeader(ct.sizeof(BitmapHeader), source_rect.width,
                          -source_rect.height, 1, 32)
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
                _paint_background(window, pixels, header, source_rect, background_crop)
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
