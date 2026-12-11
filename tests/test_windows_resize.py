import sys
import unittest
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == "win32", "Requires the Win32 resize handler")
class WindowsResizeTests(unittest.TestCase):
    def test_repaints_during_native_resize_and_removes_handler_on_exit(self):
        from game.platform import windows_resize as native

        draw_frame = Mock()
        with (
            patch.object(native.controls, "SetWindowSubclass", return_value=True) as install,
            patch.object(native.controls, "RemoveWindowSubclass") as remove,
            patch.object(native.controls, "DefSubclassProc", return_value=77),
            patch.object(native, "_paint_frame") as paint,
        ):
            with native.repaint_during_resize(1, draw_frame):
                callback = install.call_args.args[1]
                self.assertEqual(callback(1, native.WM_SIZE, 0, 0, 1, 0), 77)
                paint.assert_not_called()

                callback(1, native.WM_ENTERSIZEMOVE, 0, 0, 1, 0)
                self.assertEqual(callback(1, native.WM_ERASEBKGND, 0, 0, 1, 0), 1)
                self.assertEqual(callback(1, native.WM_SIZE, 0, 0, 1, 0), 77)
                self.assertEqual(callback(1, native.WM_PAINT, 0, 0, 1, 0), 77)
                self.assertEqual(paint.call_count, 2)
                paint.assert_called_with(1, draw_frame)

                callback(1, native.WM_EXITSIZEMOVE, 0, 0, 1, 0)
                callback(1, native.WM_PAINT, 0, 0, 1, 0)
                self.assertEqual(paint.call_count, 2)

            remove.assert_called_once_with(1, callback, 1)
