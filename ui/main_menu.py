import math
import time
from ursina import Entity, Text, Button, color, camera, application, invoke, Vec3, Vec2
from audio.audio_manager import AudioManager
from game.display import DisplayManager
from ursina import time as ursina_time

class MainMenu:
    """
    Menu Utama game STICKDOWN:
    - Judul bergaya Neon Cyberpunk.
    - Kamera sinematik 3D orbit mengelilingi arena saat menu aktif.
    - Tombol START SURVIVAL, SETTINGS, dan QUIT GAME.
    - Modal Pengaturan Volume SFX, Volume BGM, dan Sensitivitas Mouse.
    - Panduan kontrol lengkap termasuk Sniper Scope Zoom.
    """
    def __init__(self, on_play_callback, on_training_callback=None, player_ref=None):
        self.on_play_callback = on_play_callback
        self.on_training_callback = on_training_callback
        self.player = player_ref
        self.root = Entity(parent=camera.ui, enabled=True)
        self.audio = AudioManager.get()

        # Background gelap semi-transparan tipis agar arena di baliknya tetap terlihat
        self.bg = Entity(
            parent=self.root,
            model='quad',
            scale=(4, 4),
            color=color.rgba(0.04, 0.05, 0.08, 0.78)
        )

        # -------------------------------------------------------------
        # PANEL UTAMA
        # -------------------------------------------------------------
        self.main_panel = Entity(parent=self.root, enabled=True)

        self.title = Text(
            parent=self.main_panel,
            text="S T I C K D O W N",
            origin=(0, 0),
            position=(0, 0.32),
            scale=3.2,
            color=color.cyan
        )
        
        # Title Scanlines
        self.scanline1 = Entity(parent=self.main_panel, model='quad', scale=(0.5, 0.002), position=(0, 0.35), color=color.rgba(1, 1, 1, 0.15))
        self.scanline2 = Entity(parent=self.main_panel, model='quad', scale=(0.5, 0.002), position=(0, 0.31), color=color.rgba(1, 1, 1, 0.15))

        self.subtitle = Text(
            parent=self.main_panel,
            text="CYBERPUNK PROCEDURAL FPS SURVIVAL",
            origin=(0, 0),
            position=(0, 0.24),
            scale=1.2,
            color=color.magenta
        )

        self.record_text = Text(
            parent=self.main_panel,
            text="",
            origin=(0, 0),
            position=(0, 0.17),
            scale=1.1,
            color=color.gold
        )

        # Button glows
        self.play_btn_glow = Entity(parent=self.main_panel, model='quad', scale=(0.38, 0.08), position=(0, 0.10), color=color.rgba(0, 1, 1, 0.15), z=0.01)
        self.training_btn_glow = Entity(parent=self.main_panel, model='quad', scale=(0.38, 0.075), position=(0, 0.015), color=color.rgba(1, 0.5, 0, 0.15), z=0.01)
        self.settings_btn_glow = Entity(parent=self.main_panel, model='quad', scale=(0.38, 0.075), position=(0, -0.07), color=color.rgba(0.18, 0.22, 0.30, 0.15), z=0.01)
        self.quit_btn_glow = Entity(parent=self.main_panel, model='quad', scale=(0.38, 0.075), position=(0, -0.155), color=color.rgba(0.5, 0.2, 0.2, 0.15), z=0.01)

        # 1. Tombol PLAY
        self.play_btn = Button(
            parent=self.main_panel,
            text="START SURVIVAL",
            color=color.cyan,
            highlight_color=color.azure,
            scale=(0.36, 0.072),
            position=(0, 0.10)
        )
        self.play_btn.on_click = self._start_game

        # 2. Tombol TRAINING MODE
        self.training_btn = Button(
            parent=self.main_panel,
            text="TRAINING MODE",
            color=color.rgb(0.85, 0.45, 0.08),
            highlight_color=color.orange,
            scale=(0.36, 0.068),
            position=(0, 0.015)
        )
        self.training_btn.on_click = self._start_training

        # 3. Tombol SETTINGS
        self.settings_btn = Button(
            parent=self.main_panel,
            text="SETTINGS",
            color=color.rgb(0.18, 0.22, 0.30),
            highlight_color=color.azure,
            scale=(0.36, 0.068),
            position=(0, -0.07)
        )
        self.settings_btn.on_click = self._open_settings

        # 4. Tombol QUIT
        self.quit_btn = Button(
            parent=self.main_panel,
            text="QUIT GAME",
            color=color.rgb(0.30, 0.15, 0.15),
            highlight_color=color.red,
            scale=(0.36, 0.068),
            position=(0, -0.155)
        )
        self.quit_btn.on_click = self._open_quit_modal

        # Panduan Kontrol di bawah
        guide_text = (
            "CONTROLS:\n"
            "WASD : Move | SHIFT : Sprint | SPACE : Jump | RIGHT CLICK : Sniper Scope Zoom\n"
            "LEFT CLICK : Shoot | G : Throw Grenade | 1, 2, 3 / SCROLL : Switch Weapons | R : Reload\n"
            "F3 : Toggle FPS & Collision Debug | F11 : Fullscreen | ESC : Pause / Menu"
        )
        self.guide = Text(
            parent=self.main_panel,
            text=guide_text,
            origin=(0, 0),
            position=(0, -0.27),
            scale=1.02,
            color=color.light_gray
        )

        # Cyberpunk OST Theme Indicator & Controls
        self.music_panel = Entity(parent=self.main_panel, position=(0, -0.41))
        self.music_prev_btn = Button(
            parent=self.music_panel,
            text="PREV",
            scale=(0.08, 0.04),
            position=(-0.36, 0),
            color=color.rgb(0.12, 0.16, 0.22),
            highlight_color=color.cyan
        )
        self.music_next_btn = Button(
            parent=self.music_panel,
            text="NEXT",
            scale=(0.08, 0.04),
            position=(0.36, 0),
            color=color.rgb(0.12, 0.16, 0.22),
            highlight_color=color.cyan
        )
        self.music_indicator = Text(
            parent=self.music_panel,
            text=f"♫ THEME: {self.audio.get_current_menu_track_title()}",
            origin=(0, 0),
            position=(0, 0),
            scale=0.9,
            color=color.rgba(0.2, 0.9, 1.0, 0.8)
        )
        self.music_prev_btn.on_click = lambda: self._change_menu_track(-1)
        self.music_next_btn.on_click = lambda: self._change_menu_track(1)

        # -------------------------------------------------------------
        # MODAL QUIT CONFIRMATION
        # -------------------------------------------------------------
        self.quit_modal = Entity(parent=self.root, enabled=False)
        self.quit_modal_bg = Entity(
            parent=self.quit_modal,
            model='quad',
            scale=(0.68, 0.32),
            color=color.rgba(0.04, 0.06, 0.10, 0.96)
        )
        self.quit_modal_border = Entity(
            parent=self.quit_modal_bg,
            model='quad',
            scale=(1.015, 1.03),
            color=color.rgba(1, 0.2, 0.2, 0.5),
            z=0.01
        )
        self.quit_modal_title = Text(
            parent=self.quit_modal,
            text="TERMINATE SIMULATION?",
            origin=(0, 0),
            position=(0, 0.08),
            scale=2.0,
            color=color.red
        )
        self.quit_modal_desc = Text(
            parent=self.quit_modal,
            text="Are you sure you want to shut down STICKDOWN and exit to desktop?",
            origin=(0, 0),
            position=(0, 0.01),
            scale=0.95,
            color=color.light_gray
        )
        self.quit_confirm_btn = Button(
            parent=self.quit_modal,
            text="CONFIRM EXIT",
            scale=(0.24, 0.065),
            position=(-0.14, -0.075),
            color=color.red,
            highlight_color=color.salmon
        )
        self.quit_confirm_btn.on_click = self._quit_game

        self.quit_cancel_btn = Button(
            parent=self.quit_modal,
            text="CANCEL",
            scale=(0.24, 0.065),
            position=(0.14, -0.075),
            color=color.rgb(0.20, 0.25, 0.32),
            highlight_color=color.azure
        )
        self.quit_cancel_btn.on_click = self._close_quit_modal

        # -------------------------------------------------------------
        # PANEL SETTINGS (MODAL)
        # -------------------------------------------------------------
        self.settings_panel = Entity(parent=self.root, enabled=False)

        self.settings_title = Text(
            parent=self.settings_panel,
            text="AUDIO & DISPLAY SETTINGS",
            origin=(0, 0),
            position=(0, 0.30),
            scale=2.2,
            color=color.cyan
        )

        # 1. BGM Volume
        self.bgm_label = Text(parent=self.settings_panel, text="MUSIC VOLUME:", origin=(-0.5, 0), position=(-0.35, 0.17), scale=1.3, color=color.white)
        self.bgm_val_text = Text(parent=self.settings_panel, text=f"{int(self.audio.music_volume * 100)}%", origin=(0, 0), position=(0.10, 0.17), scale=1.3, color=color.gold)
        self.bgm_down_btn = Button(parent=self.settings_panel, text="-", scale=(0.06, 0.06), position=(0.02, 0.17), color=color.dark_gray)
        self.bgm_up_btn = Button(parent=self.settings_panel, text="+", scale=(0.06, 0.06), position=(0.18, 0.17), color=color.dark_gray)
        self.bgm_down_btn.on_click = lambda: self._adjust_music(-0.1)
        self.bgm_up_btn.on_click = lambda: self._adjust_music(0.1)

        # 2. SFX Volume
        self.sfx_label = Text(parent=self.settings_panel, text="SFX VOLUME:", origin=(-0.5, 0), position=(-0.35, 0.08), scale=1.3, color=color.white)
        self.sfx_val_text = Text(parent=self.settings_panel, text=f"{int(self.audio.sfx_volume * 100)}%", origin=(0, 0), position=(0.10, 0.08), scale=1.3, color=color.gold)
        self.sfx_down_btn = Button(parent=self.settings_panel, text="-", scale=(0.06, 0.06), position=(0.02, 0.08), color=color.dark_gray)
        self.sfx_up_btn = Button(parent=self.settings_panel, text="+", scale=(0.06, 0.06), position=(0.18, 0.08), color=color.dark_gray)
        self.sfx_down_btn.on_click = lambda: self._adjust_sfx(-0.1)
        self.sfx_up_btn.on_click = lambda: self._adjust_sfx(0.1)

        # 2b. Menu BGM Track Selection
        self.bgm_track_label = Text(parent=self.settings_panel, text="MENU BGM TRACK:", origin=(-0.5, 0), position=(-0.35, 0.00), scale=1.2, color=color.white)
        self.bgm_track_prev = Button(parent=self.settings_panel, text="PREV", scale=(0.08, 0.05), position=(0.02, 0.00), color=color.dark_gray)
        self.bgm_track_next = Button(parent=self.settings_panel, text="NEXT", scale=(0.08, 0.05), position=(0.30, 0.00), color=color.dark_gray)
        self.bgm_track_text = Text(parent=self.settings_panel, text=self.audio.get_current_menu_track_title(), origin=(0, 0), position=(0.16, 0.00), scale=0.9, color=color.cyan)
        self.bgm_track_prev.on_click = lambda: self._change_menu_track(-1)
        self.bgm_track_next.on_click = lambda: self._change_menu_track(1)

        # 3. Mouse Sensitivity
        self.sens_label = Text(parent=self.settings_panel, text="MOUSE SENSITIVITY:", origin=(-0.5, 0), position=(-0.35, -0.08), scale=1.3, color=color.white)
        self.sens_val = 40.0
        self.sens_val_text = Text(parent=self.settings_panel, text=f"{int(self.sens_val)}", origin=(0, 0), position=(0.10, -0.08), scale=1.3, color=color.gold)
        self.sens_down_btn = Button(parent=self.settings_panel, text="-", scale=(0.06, 0.06), position=(0.02, -0.08), color=color.dark_gray)
        self.sens_up_btn = Button(parent=self.settings_panel, text="+", scale=(0.06, 0.06), position=(0.18, -0.08), color=color.dark_gray)
        self.sens_down_btn.on_click = lambda: self._adjust_sens(-5.0)
        self.sens_up_btn.on_click = lambda: self._adjust_sens(5.0)

        # 4. Display Mode (Windowed / Fullscreen)
        self.display_label = Text(parent=self.settings_panel, text="DISPLAY MODE:", origin=(-0.5, 0), position=(-0.35, -0.16), scale=1.3, color=color.white)
        self.display_btn = Button(
            parent=self.settings_panel,
            text="WINDOWED",
            scale=(0.24, 0.058),
            position=(0.10, -0.16),
            color=color.rgb(0.20, 0.25, 0.32),
            highlight_color=color.azure
        )
        self.display_btn.on_click = self._toggle_display_mode
        self._update_display_button()
        DisplayManager.get().register_callback(self._on_display_mode_changed)

        # Back Button
        self.back_btn = Button(
            parent=self.settings_panel,
            text="BACK TO MENU",
            color=color.cyan,
            highlight_color=color.azure,
            scale=(0.32, 0.075),
            position=(0, -0.26)
        )
        self.back_btn.on_click = self._close_settings

    def _toggle_display_mode(self):
        self.audio.play_sfx('ui_click', volume=0.8)
        DisplayManager.get().toggle_fullscreen()

    def _on_display_mode_changed(self, is_fullscreen):
        self._update_display_button()

    def _update_display_button(self):
        if DisplayManager.get().is_fullscreen():
            self.display_btn.text = "FULLSCREEN"
            self.display_btn.color = color.rgb(0.12, 0.35, 0.25)
        else:
            self.display_btn.text = "WINDOWED"
            self.display_btn.color = color.rgb(0.20, 0.25, 0.32)

    def _open_settings(self):
        self.audio.play_sfx('ui_click', volume=0.8)
        self._update_display_button()
        self.main_panel.enabled = False
        self.settings_panel.enabled = True

    def _close_settings(self):
        self.audio.play_sfx('ui_click', volume=0.8)
        self.settings_panel.enabled = False
        self.main_panel.enabled = True

    def is_settings_open(self):
        return self.settings_panel.enabled

    def close_settings(self):
        self._close_settings()

    def _adjust_music(self, delta):
        new_vol = round(self.audio.music_volume + delta, 1)
        self.audio.set_music_volume(new_vol)
        self.bgm_val_text.text = f"{int(self.audio.music_volume * 100)}%"
        self.audio.play_sfx('ui_click', volume=0.8)

    def _adjust_sfx(self, delta):
        new_vol = round(self.audio.sfx_volume + delta, 1)
        self.audio.set_sfx_volume(new_vol)
        self.sfx_val_text.text = f"{int(self.audio.sfx_volume * 100)}%"
        self.audio.play_sfx('ui_click', volume=0.8)

    def _adjust_sens(self, delta):
        self.sens_val = max(10.0, min(100.0, self.sens_val + delta))
        self.sens_val_text.text = f"{int(self.sens_val)}"
        if self.player:
            self.player.set_sensitivity(self.sens_val)
        self.audio.play_sfx('ui_click', volume=0.8)

    def _change_menu_track(self, delta):
        track_title = self.audio.cycle_menu_music(delta)
        if hasattr(self, 'bgm_track_text') and self.bgm_track_text:
            self.bgm_track_text.text = track_title
        if hasattr(self, 'music_indicator') and self.music_indicator:
            self.music_indicator.text = f"♫ THEME: {track_title}"
        self.audio.play_sfx('ui_click', volume=0.8)

    def update(self):
        """Kamera sinematik berputar perlahan mengelilingi arena 3D saat di menu."""
        if not self.root.enabled:
            return
            
        if self.main_panel.enabled:
            # Title scanline animation
            self.scanline1.y -= ursina_time.dt * 0.05
            self.scanline2.y -= ursina_time.dt * 0.05
            if self.scanline1.y < 0.28:
                self.scanline1.y = 0.36
            if self.scanline2.y < 0.28:
                self.scanline2.y = 0.36
                
        t = time.time() * 0.18
        cam_x = math.sin(t) * 34.0
        cam_z = math.cos(t) * 34.0
        cam_y = 13.0 + math.sin(t * 0.5) * 2.0
        camera.position = Vec3(cam_x, cam_y, cam_z)
        camera.look_at(Vec3(0, 3.5, 0))

    def _start_game(self):
        try:
            self.audio.play_sfx('ui_click', volume=0.8)
        except Exception:
            pass

        self.hide()
        if self.on_play_callback:
            invoke(self.on_play_callback, delay=0.05)

    def _start_training(self):
        try:
            self.audio.play_sfx('ui_click', volume=0.8)
        except Exception:
            pass

        self.hide()
        if self.on_training_callback:
            invoke(self.on_training_callback, delay=0.05)
        elif self.on_play_callback:
            invoke(self.on_play_callback, delay=0.05)

    def _open_quit_modal(self):
        try:
            self.audio.play_sfx('ui_click', volume=0.8)
        except Exception:
            pass
        self.main_panel.enabled = False
        self.settings_panel.enabled = False
        if hasattr(self, 'quit_modal') and self.quit_modal:
            self.quit_modal.enabled = True

    def _close_quit_modal(self):
        try:
            self.audio.play_sfx('ui_click', volume=0.8)
        except Exception:
            pass
        if hasattr(self, 'quit_modal') and self.quit_modal:
            self.quit_modal.enabled = False
        self.main_panel.enabled = True

    def _quit_game(self):
        try:
            self.audio.play_sfx('ui_click', volume=0.8)
        except Exception:
            pass
        application.quit()

    def show(self):
        self.root.enabled = True
        self.main_panel.enabled = True
        self.settings_panel.enabled = False
        if hasattr(self, 'quit_modal') and self.quit_modal:
            self.quit_modal.enabled = False

        if hasattr(self, 'music_indicator') and self.music_indicator:
            self.music_indicator.text = f"♫ THEME: {self.audio.get_current_menu_track_title()}"

        # Refresh best record display
        import os, json
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        hs_file = os.path.join(base_dir, 'highscore.json')
        if os.path.exists(hs_file):
            try:
                with open(hs_file, 'r') as f:
                    data = json.load(f)
                    if data.get('best_score', 0) > 0:
                        self.record_text.text = f"RECORD: WAVE {data.get('best_wave', 0)} | SCORE: {data.get('best_score', 0)} | RANK [{data.get('best_rank', 'C')}]"
                    else:
                        self.record_text.text = ""
            except Exception:
                self.record_text.text = ""
        else:
            self.record_text.text = ""

    def hide(self):
        self.root.enabled = False
        self.settings_panel.enabled = False
        if hasattr(self, 'quit_modal') and self.quit_modal:
            self.quit_modal.enabled = False
