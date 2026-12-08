"""
=============================================================================
STICKDOWN — 3D Neon Stickman FPS Survival Game
Engine: Ursina Engine (Python)
=============================================================================
"""

import sys
import os
import time
import traceback

# Pastikan root direktori dikenali
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Pasang logging error otomatis
def handle_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    log_file = os.path.join(BASE_DIR, "error.log")
    with open(log_file, "a") as f:
        f.write("\n=== UNCAUGHT EXCEPTION ===\n")
        traceback.print_exception(exc_type, exc_value, exc_traceback, file=f)
    print("CRASH DETECTED. Log written to error.log", file=sys.stderr)
    sys.__excepthook__(exc_type, exc_value, exc_traceback)

sys.excepthook = handle_exception

# Inisialisasi Windows High-DPI Awareness SEBELUM Ursina dijalankan
from game.display import init_dpi_awareness, DisplayManager
init_dpi_awareness()

from pathlib import Path
from ursina import Ursina, window, color, application
from game.game_manager import GameManager

# Inisialisasi jendela game Ursina
app = Ursina(
    title="STICKDOWN — Stickman FPS Survival",
    vsync=True,
    borderless=False,
    fullscreen=False
)
application.asset_folder = Path(BASE_DIR)

# Konfigurasi jendela
window.color = color.rgb(0.04, 0.05, 0.07)
if hasattr(window, 'fps_counter') and window.fps_counter:
    window.fps_counter.enabled = False
    window.fps_counter.visible = False
if hasattr(window, 'entity_counter') and window.entity_counter:
    window.entity_counter.enabled = False
    window.entity_counter.visible = False
if hasattr(window, 'collider_counter') and window.collider_counter:
    window.collider_counter.enabled = False
    window.collider_counter.visible = False

# Inisialisasi status jendela DisplayManager
DisplayManager.get().init_window_state()

# Matikan exit button & input_entity internal Ursina agar shortcut F11 tidak dieksekusi ganda
if hasattr(window, 'exit_button') and window.exit_button:
    window.exit_button.visible = False
    window.exit_button.enabled = False

if hasattr(window, 'input_entity') and window.input_entity:
    window.input_entity.enabled = False

# Inisialisasi Game Manager
game_manager = GameManager()

# Throttled error logger to prevent disk thrashing
_last_update_err_time = 0.0
_last_input_err_time = 0.0

def update():
    global _last_update_err_time
    try:
        if game_manager:
            game_manager.update()
    except Exception as e:
        now = time.time()
        if now - _last_update_err_time > 1.5:
            _last_update_err_time = now
            log_file = os.path.join(BASE_DIR, "error.log")
            try:
                with open(log_file, "a") as f:
                    f.write(f"\n[Error in update]: {e}\n")
                    traceback.print_exc(file=f)
            except Exception:
                pass

def input(key):
    global _last_input_err_time
    try:
        if key == 'f11':
            DisplayManager.get().toggle_fullscreen()
            return
        if game_manager:
            game_manager.input(key)
    except Exception as e:
        now = time.time()
        if now - _last_input_err_time > 1.5:
            _last_input_err_time = now
            log_file = os.path.join(BASE_DIR, "error.log")
            try:
                with open(log_file, "a") as f:
                    f.write(f"\n[Error in input]: {e}\n")
                    traceback.print_exc(file=f)
            except Exception:
                pass

if __name__ == '__main__':
    app.run()
