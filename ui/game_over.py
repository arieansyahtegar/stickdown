import time
import math
from ursina import Entity, Text, Button, color, camera, application, invoke
from audio.audio_manager import AudioManager

class GameOverScreen:
    """
    Layar Game Over saat HP pemain habis:
    - Menampilkan scorecard lengkap: Waktu bertahan (MM:SS), Wave, Kills, Akurasi %, Skor.
    - Badges Grade Rank Tempur: S, A, B, atau C.
    - Tombol RESTART (main lagi), MAIN MENU, dan QUIT GAME.
    """
    def __init__(self, on_restart_callback, on_menu_callback):
        self.on_restart_callback = on_restart_callback
        self.on_menu_callback = on_menu_callback
        self.root = Entity(parent=camera.ui, enabled=False)

        # Overlay merah kehitaman
        self.bg = Entity(
            parent=self.root,
            model='quad',
            scale=(4, 4),
            color=color.rgba(0.06, 0.02, 0.02, 0.94)
        )

        self.title = Text(
            parent=self.root,
            text="G A M E   O V E R",
            origin=(0, 0),
            position=(0, 0.32),
            scale=3.4,
            color=color.red
        )

        # Kartu Skor / Card Container
        self.card = Entity(
            parent=self.root,
            model='quad',
            scale=(0.78, 0.28),
            position=(0, 0.12),
            color=color.rgba(0.10, 0.12, 0.16, 0.85)
        )

        # Badge Rank di sisi kiri kartu skor
        self.rank_label = Text(
            parent=self.root,
            text="RANK",
            origin=(0, 0),
            position=(-0.25, 0.20),
            scale=1.2,
            color=color.light_gray
        )
        
        # Rank Glow
        self.rank_glow = Entity(
            parent=self.root,
            model='quad',
            scale=(0.15, 0.15),
            position=(-0.25, 0.11),
            color=color.clear
        )
        
        self.rank_badge = Text(
            parent=self.root,
            text="S",
            origin=(0, 0),
            position=(-0.25, 0.11),
            scale=4.5,
            color=color.cyan
        )

        # Detail Statistik di sisi kanan kartu skor
        self.stats_text = Text(
            parent=self.root,
            text="",
            origin=(-0.5, 0),
            position=(-0.08, 0.12),
            scale=1.3,
            color=color.white
        )

        # Tombol RESTART
        self.restart_btn = Button(
            parent=self.root,
            text="PLAY AGAIN",
            color=color.red,
            highlight_color=color.salmon,
            scale=(0.34, 0.075),
            position=(0, -0.07)
        )
        self.restart_btn.on_click = self._on_restart

        # Tombol MAIN MENU
        self.menu_btn = Button(
            parent=self.root,
            text="MAIN MENU",
            color=color.dark_gray,
            highlight_color=color.azure,
            scale=(0.34, 0.07),
            position=(0, -0.16)
        )
        self.menu_btn.on_click = self._on_menu

        # Tombol QUIT
        self.quit_btn = Button(
            parent=self.root,
            text="QUIT GAME",
            color=color.rgb(0.12, 0.12, 0.15),
            highlight_color=color.red,
            scale=(0.34, 0.07),
            position=(0, -0.25)
        )
        self.quit_btn.on_click = application.quit
        
        self.current_rank = "C"

    def show(self, wave, score, kills=0, accuracy=0.0, survival_seconds=0):
        AudioManager.get().play_sfx('player_hurt', volume=1.0)
        AudioManager.get().play_music('music_calm', loop=True)

        # Format waktu bertahan (MM:SS)
        mins = int(survival_seconds) // 60
        secs = int(survival_seconds) % 60
        time_str = f"{mins:02d}:{secs:02d}"

        # Hitung combat rank
        if wave >= 8 and accuracy >= 55.0 and kills >= 40:
            rank = "S"
            rank_col = color.cyan
        elif wave >= 5 and kills >= 20:
            rank = "A"
            rank_col = color.lime
        elif wave >= 3:
            rank = "B"
            rank_col = color.yellow
        else:
            rank = "C"
            rank_col = color.light_gray
            
        self.current_rank = rank

        self.stats_text.text = (
            f"SURVIVED: WAVE {wave}\n"
            f"TOTAL KILLS: {kills}\n"
            f"ACCURACY: {accuracy:.1f}%\n"
            f"SURVIVAL TIME: {time_str}\n"
            f"FINAL SCORE: {score}"
        )
        
        # Setup initial invisible/offset states
        self.bg.color = color.rgba(0.06, 0.02, 0.02, 0.0)
        self.title.position = (0, 0.42)
        self.title.color = color.rgba(1, 0, 0, 0)
        self.card.position = (0, 0.02)
        self.card.color = color.rgba(0.10, 0.12, 0.16, 0.0)
        
        self.rank_label.color = color.rgba(0.75, 0.75, 0.75, 0)
        self.rank_badge.scale = 0
        self.rank_badge.text = rank
        self.rank_badge.color = color.rgba(rank_col.r, rank_col.g, rank_col.b, 0)
        self.rank_glow.color = color.clear
        
        self.stats_text.color = color.rgba(1, 1, 1, 0)
        
        self.restart_btn.color = color.rgba(1, 0, 0, 0)
        self.restart_btn.text_entity.color = color.rgba(1, 1, 1, 0)
        self.menu_btn.color = color.rgba(0.2, 0.2, 0.2, 0)
        self.menu_btn.text_entity.color = color.rgba(1, 1, 1, 0)
        self.quit_btn.color = color.rgba(0.12, 0.12, 0.15, 0)
        self.quit_btn.text_entity.color = color.rgba(1, 1, 1, 0)

        self.root.enabled = True
        
        # Animate entrance
        self.bg.animate_color(color.rgba(0.06, 0.02, 0.02, 0.94), duration=0.3)
        
        def anim_title():
            self.title.animate_position((0, 0.32), duration=0.3)
            self.title.animate_color(color.red, duration=0.3)
        invoke(anim_title, delay=0.1)
        
        def anim_card():
            self.card.animate_position((0, 0.12), duration=0.3)
            self.card.animate_color(color.rgba(0.10, 0.12, 0.16, 0.85), duration=0.3)
            self.rank_label.animate_color(color.light_gray, duration=0.3)
        invoke(anim_card, delay=0.2)
        
        def anim_rank():
            self.rank_badge.color = rank_col
            self.rank_badge.animate_scale(5.5, duration=0.15)
            invoke(lambda: self.rank_badge.animate_scale(4.5, duration=0.15), delay=0.15)
            if rank == "A":
                self.rank_glow.color = color.rgba(0, 1, 0, 0.3)
            # S rank glow is handled in update
        invoke(anim_rank, delay=0.3)
        
        def anim_stats():
            self.stats_text.animate_color(color.white, duration=0.3)
        invoke(anim_stats, delay=0.4)
        
        def anim_btn(btn, col):
            btn.animate_color(col, duration=0.3)
            btn.text_entity.animate_color(color.white, duration=0.3)
            
        invoke(lambda: anim_btn(self.restart_btn, color.red), delay=0.5)
        invoke(lambda: anim_btn(self.menu_btn, color.dark_gray), delay=0.6)
        invoke(lambda: anim_btn(self.quit_btn, color.rgb(0.12, 0.12, 0.15)), delay=0.7)
        
    def update(self):
        if not self.root.enabled:
            return
        if self.current_rank == "S":
            alpha = 0.5 + 0.2 * math.sin(time.time() * 5.0) # 0.3 to 0.7
            self.rank_glow.color = color.rgba(0, 1, 1, alpha)

    def hide(self):
        self.root.enabled = False

    def _on_restart(self):
        AudioManager.get().play_sfx('ui_click', volume=0.8)
        self.hide()
        if self.on_restart_callback:
            self.on_restart_callback()

    def _on_menu(self):
        AudioManager.get().play_sfx('ui_click', volume=0.8)
        self.hide()
        if self.on_menu_callback:
            self.on_menu_callback()
