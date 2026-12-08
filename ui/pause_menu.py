from ursina import Entity, Text, Button, color, camera, Vec2
from audio.audio_manager import AudioManager
from game.display import DisplayManager

class PauseMenu:
    """
    Menu Pause saat pemain menekan tombol ESC di tengah gameplay:
    - Tidak me-reset progres permainan / wave saat ini.
    - Opsi: RESUME GAME, SETTINGS (Volume & Sensitivitas), QUIT TO MENU.
    """
    def __init__(self, on_resume_callback, on_menu_callback, player_ref=None):
        self.on_resume_callback = on_resume_callback
        self.on_menu_callback = on_menu_callback
        self.player = player_ref
        self.audio = AudioManager.get()

        self.root = Entity(parent=camera.ui, enabled=False)

        # Background gelap semi-transparan
        self.bg = Entity(
            parent=self.root,
            model='quad',
            scale=(4, 4),
            color=color.rgba(0.03, 0.04, 0.06, 0.88)
        )

        # -------------------------------------------------------------
        # PANEL UTAMA PAUSE
        # -------------------------------------------------------------
        self.main_panel = Entity(parent=self.root, enabled=True)

        self.title = Text(
            parent=self.main_panel,
            text="P A U S E D",
            origin=(0, 0),
            position=(0, 0.28),
            scale=3.2,
            color=color.cyan
        )

        self.subtitle = Text(
            parent=self.main_panel,
            text="MISSION SUSPENDED",
            origin=(0, 0),
            position=(0, 0.20),
            scale=1.1,
            color=color.magenta
        )

        # Tombol RESUME
        self.resume_btn = Button(
            parent=self.main_panel,
            text="RESUME GAME",
            color=color.cyan,
            highlight_color=color.azure,
            scale=(0.36, 0.08),
            position=(0, 0.06)
        )
        self.resume_btn.on_click = self._resume

        # Tombol SETTINGS
        self.settings_btn = Button(
            parent=self.main_panel,
            text="SETTINGS",
            color=color.rgb(0.18, 0.22, 0.30),
            highlight_color=color.azure,
            scale=(0.36, 0.075),
            position=(0, -0.04)
        )
        self.settings_btn.on_click = self._open_settings

        # Tombol QUIT TO MENU
        self.quit_btn = Button(
            parent=self.main_panel,
            text="QUIT TO MENU",
            color=color.dark_gray,
            highlight_color=color.red,
            scale=(0.36, 0.075),
            position=(0, -0.14)
        )
        self.quit_btn.on_click = self._quit_to_menu

        # -------------------------------------------------------------
        # PANEL SETTINGS DI DALAM PAUSE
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

        # 3. Mouse Sensitivity
        self.sens_label = Text(parent=self.settings_panel, text="MOUSE SENSITIVITY:", origin=(-0.5, 0), position=(-0.35, -0.01), scale=1.3, color=color.white)
        self.sens_val = 40.0
        self.sens_val_text = Text(parent=self.settings_panel, text=f"{int(self.sens_val)}", origin=(0, 0), position=(0.10, -0.01), scale=1.3, color=color.gold)
        self.sens_down_btn = Button(parent=self.settings_panel, text="-", scale=(0.06, 0.06), position=(0.02, -0.01), color=color.dark_gray)
        self.sens_up_btn = Button(parent=self.settings_panel, text="+", scale=(0.06, 0.06), position=(0.18, -0.01), color=color.dark_gray)
        self.sens_down_btn.on_click = lambda: self._adjust_sens(-5.0)
        self.sens_up_btn.on_click = lambda: self._adjust_sens(5.0)

        # 4. Display Mode (Windowed / Fullscreen)
        self.display_label = Text(parent=self.settings_panel, text="DISPLAY MODE:", origin=(-0.5, 0), position=(-0.35, -0.10), scale=1.3, color=color.white)
        self.display_btn = Button(
            parent=self.settings_panel,
            text="WINDOWED",
            scale=(0.24, 0.058),
            position=(0.10, -0.10),
            color=color.rgb(0.20, 0.25, 0.32),
            highlight_color=color.azure
        )
        self.display_btn.on_click = self._toggle_display_mode
        self._update_display_button()
        DisplayManager.get().register_callback(self._on_display_mode_changed)

        # Back Button
        self.back_btn = Button(
            parent=self.settings_panel,
            text="BACK TO PAUSE",
            color=color.cyan,
            highlight_color=color.azure,
            scale=(0.32, 0.075),
            position=(0, -0.22)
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

    def _resume(self):
        self.audio.play_sfx('ui_click', volume=0.8)
        self.hide()
        if self.on_resume_callback:
            self.on_resume_callback()

    def _quit_to_menu(self):
        self.audio.play_sfx('ui_click', volume=0.8)
        self.hide()
        if self.on_menu_callback:
            self.on_menu_callback()

    def show(self, is_training=False):
        self.root.enabled = True
        self.main_panel.enabled = True
        self.settings_panel.enabled = False
        if is_training:
            self.title.text = "T R A I N I N G"
            self.subtitle.text = "SIMULATION SUSPENDED"
            self.quit_btn.text = "EXIT TRAINING TO MENU"
        else:
            self.title.text = "P A U S E D"
            self.subtitle.text = "MISSION SUSPENDED"
            self.quit_btn.text = "QUIT TO MENU"

    def hide(self):
        self.root.enabled = False
        self.settings_panel.enabled = False
