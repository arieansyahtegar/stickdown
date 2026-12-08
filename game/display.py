"""
=============================================================================
STICKDOWN — Display & Compatibility Manager
=============================================================================
Mengelola:
- Windows High-DPI Awareness.
- True Borderless Fullscreen & Windowed mode via Win32 API + Panda3D WindowProperties.
  Menjamin 100% monitor terisi penuh tanpa titlebar, tanpa taskbar, dan tanpa crop.
- Sinkronisasi status fullscreen ke seluruh UI (Menu Utama, Pause Menu).
=============================================================================
"""

import sys
from ursina import window, Vec2

def init_dpi_awareness():
    """
    Wajib dipanggil SEBELUM Ursina() diinisialisasi.
    Mengaktifkan Windows Per-Monitor High-DPI Awareness.
    """
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


class DisplayManager:
    _instance = None

    def __init__(self):
        self._is_fullscreen = False
        self._callbacks = []
        self._windowed_rect = None  # (x, y, width, height)

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = DisplayManager()
        return cls._instance

    def init_window_state(self):
        """Dipanggil setelah Ursina siap untuk mencatat status dan ukuran windowed awal."""
        self._is_fullscreen = False
        try:
            window._fullscreen = False
        except Exception:
            pass

        # Catat ukuran dan posisi awal windowed
        try:
            import ctypes
            user32 = ctypes.windll.user32
            screen_w = user32.GetSystemMetrics(0)
            screen_h = user32.GetSystemMetrics(1)

            win_w = min(int(screen_w * 0.85), 1440)
            win_h = min(int(screen_h * 0.85), 840)
            win_x = max(0, (screen_w - win_w) // 2)
            win_y = max(0, (screen_h - win_h) // 2)
            self._windowed_rect = (win_x, win_y, win_w, win_h)
        except Exception:
            self._windowed_rect = (100, 100, 1280, 720)

    def register_callback(self, cb):
        if cb not in self._callbacks:
            self._callbacks.append(cb)

    def unregister_callback(self, cb):
        if cb in self._callbacks:
            self._callbacks.remove(cb)

    def is_fullscreen(self):
        return self._is_fullscreen

    def set_fullscreen(self, value):
        if self._is_fullscreen == value:
            return

        self._is_fullscreen = value
        try:
            window._fullscreen = value
        except Exception:
            pass

        if sys.platform == 'win32':
            self._set_fullscreen_win32(value)
        else:
            self._set_fullscreen_fallback(value)

        # Beritahu semua listener UI
        for cb in list(self._callbacks):
            try:
                cb(self._is_fullscreen)
            except Exception:
                pass

    def _set_fullscreen_win32(self, value):
        try:
            import ctypes
            from panda3d.core import WindowProperties
            from direct.showbase.ShowBaseGlobal import base

            user32 = ctypes.windll.user32
            hwnd = base.win.getWindowHandle().get_int_handle()

            GWL_STYLE = -16
            WS_OVERLAPPEDWINDOW = 0x00CF0000
            WS_POPUP = 0x80000000
            WS_VISIBLE = 0x10000000
            SWP_FRAMECHANGED = 0x0020
            SWP_SHOWWINDOW = 0x0040
            SWP_NOZORDER = 0x0004

            wp = WindowProperties()

            if value:
                # 1. Simpan ukuran & koordinat windowed sebelum fullscreen
                rect = (ctypes.c_long * 4)()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    rx, ry, rw, rh = rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1]
                    if rw > 400 and rh > 300:
                        self._windowed_rect = (rx, ry, rw, rh)

                # 2. Ambil resolusi fisik monitor aktual
                screen_w = user32.GetSystemMetrics(0)
                screen_h = user32.GetSystemMetrics(1)

                # 3. Ubah gaya window menjadi WS_POPUP (Borderless penuh tanpa titlebar / taskbar)
                user32.SetWindowLongW(hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE)
                user32.SetWindowPos(hwnd, 0, 0, 0, screen_w, screen_h, SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOZORDER)

                # 4. Sinkronkan ke Panda3D dan Ursina
                wp.setSize(screen_w, screen_h)
                wp.setOrigin(0, 0)
                base.win.request_properties(wp)
                window.size = Vec2(screen_w, screen_h)
                window.position = Vec2(0, 0)

            else:
                # Mode Windowed
                if not self._windowed_rect:
                    screen_w = user32.GetSystemMetrics(0)
                    screen_h = user32.GetSystemMetrics(1)
                    win_w, win_h = 1280, 720
                    win_x, win_y = (screen_w - win_w) // 2, (screen_h - win_h) // 2
                    self._windowed_rect = (win_x, win_y, win_w, win_h)

                win_x, win_y, win_w, win_h = self._windowed_rect

                # Kembalikan gaya jendela standar dengan titlebar (WS_OVERLAPPEDWINDOW)
                user32.SetWindowLongW(hwnd, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE)
                user32.SetWindowPos(hwnd, 0, win_x, win_y, win_w, win_h, SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOZORDER)

                wp.setSize(win_w, win_h)
                wp.setOrigin(win_x, win_y)
                base.win.request_properties(wp)
                window.size = Vec2(win_w, win_h)
                window.position = Vec2(win_x, win_y)

            # Render 1 frame agar perubahan langsung diaplikasikan oleh backend
            base.graphicsEngine.renderFrame()

        except Exception as e:
            print(f"[DisplayManager] Win32 fullscreen error: {e}")
            self._set_fullscreen_fallback(value)

    def _set_fullscreen_fallback(self, value):
        try:
            if value:
                window.borderless = True
                window.fullscreen = True
            else:
                window.fullscreen = False
                window.borderless = False
                if hasattr(window, 'center_on_screen'):
                    window.center_on_screen()
        except Exception as e:
            print(f"[DisplayManager] Fallback fullscreen error: {e}")

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.is_fullscreen())
