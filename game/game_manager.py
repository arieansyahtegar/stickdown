import os
import json
import time
import random
import math
from ursina import mouse, Vec3, time as ursina_time
from audio.audio_manager import AudioManager
from game.arena import Arena, ExplosiveBarrel
from game.player import Player
from game.wave_manager import WaveManager
from game.drops import PickupDrop
from game.lootbox import Lootbox, Grenade
from game.enemies import Enemy
from game.weapons import ShellCasing
from ui.hud import HUD
from ui.main_menu import MainMenu
from ui.game_over import GameOverScreen
from ui.pause_menu import PauseMenu
from game.juice_manager import JuiceManager
from game.collision_manager import CollisionManager
from game.training import TrainingDummy, BullseyeTarget

class GameManager:
    """
    State Manager utama game:
    - Mengelola transisi State: MENU -> PLAYING -> TRAINING -> PAUSED -> GAME_OVER.
    - Mengatur Arena, Player, Wave Manager, Lootbox, dan HUD.
    - Sistem Pause & Resume dengan tombol ESC.
    - Persistensi Rekor Skor Tertinggi (highscore.json).
    """
    STATE_MENU = 'menu'
    STATE_PLAYING = 'playing'
    STATE_TRAINING = 'training'
    STATE_PAUSED = 'paused'
    STATE_GAME_OVER = 'game_over'

    def __init__(self):
        self.state = self.STATE_MENU
        self.highscore_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'highscore.json')
        self.high_score = self.load_highscore()

        # Inisialisasi Audio Manager
        self.audio = AudioManager.get()

        # Inisialisasi Arena Luas dengan Lantai Dua & Jump Pads
        self.arena = Arena(size=80)

        # Inisialisasi Player
        self.player = Player()
        self.player.disable()
        self.player.on_death_callback = self.trigger_game_over

        # Inisialisasi Wave Manager dengan referensi arena untuk spawn barrels
        self.wave_manager = WaveManager(player=self.player, arena_size=70, arena=self.arena)
        self.wave_manager.on_break_start_callback = self._on_wave_break_start
        self.wave_manager.on_break_end_callback = self._on_wave_break_end

        # Inisialisasi UI Screens
        self.hud = HUD()
        self.player.hud = self.hud
        self.main_menu = MainMenu(
            on_play_callback=self.start_game,
            on_training_callback=self.start_training_mode,
            player_ref=self.player
        )
        self.game_over_screen = GameOverScreen(
            on_restart_callback=self.restart_game,
            on_menu_callback=self.return_to_menu
        )
        self.pause_menu = PauseMenu(
            on_resume_callback=self.resume_game,
            on_menu_callback=self.return_to_menu,
            player_ref=self.player
        )

        self.last_lootbox_spawn = 0
        self.enter_menu_state()

    def _on_wave_break_start(self):
        self.audio.play_music('music_calm', loop=True)

    def _on_wave_break_end(self):
        cur_w = getattr(self.wave_manager, 'current_wave', 1)
        self.audio.play_wave_music(cur_w)
        if hasattr(self, 'hud') and self.hud:
            track_title = self.audio.get_current_track_title()
            self.hud.show_music_toast(f"NOW PLAYING: {track_title}")

    def enter_menu_state(self):
        ursina_time.time_scale = 1.0
        self.state = self.STATE_MENU
        self.player.disable()
        self.player.clear_damage_overlay()
        if hasattr(self.player, 'current_weapon') and self.player.current_weapon:
            self.player.current_weapon.visible = False
            self.player.current_weapon.enabled = False
        self.hud.hide()
        self.game_over_screen.hide()
        self.main_menu.show()

        mouse.locked = False
        mouse.visible = True
        chosen_menu_track = self.audio.get_current_menu_track_name()
        self.audio.play_music(chosen_menu_track, loop=True)

    def start_game(self):
        ursina_time.time_scale = 1.0
        self.state = self.STATE_PLAYING
        self.main_menu.hide()
        self.game_over_screen.hide()

        # Randomize posisi cover rintangan agar run terasa unik
        self.arena.randomize_crates()

        # Reset player
        self.player.enable()
        self.player.reset_player()
        if hasattr(self.player, 'current_weapon') and self.player.current_weapon:
            self.player.current_weapon.visible = True
            self.player.current_weapon.enabled = True

        # Reset wave, musuh, drops, dan lootboxes
        self.wave_manager.reset()
        from game.enemies import Enemy
        Enemy.clear_all()
        PickupDrop.clear_all()
        Lootbox.clear_all()
        Grenade.clear_all()
        ExplosiveBarrel.clear_all()
        ShellCasing.clear_all()
        JuiceManager.get().clear_decals()
        CollisionManager.get().clear_debug()
        self.wave_manager.start_next_wave()

        # Spawn 3 Lootbox di awal: 1 di lantai dasar, 1 di lantai 2, 1 di lantai 3 (NE Sniper Pod)
        Lootbox(position=Vec3(0, 0.6, 8))
        Lootbox(position=Vec3(0, 4.4, 25))
        Lootbox(position=Vec3(16.0, 8.2, 16.0))
        self.last_lootbox_spawn = time.time()

        # Aktifkan HUD
        self.hud.show()

        # Kunci mouse untuk FPS
        mouse.locked = True
        mouse.visible = False

        # Putar musik combat dinamis sesuai wave saat ini
        cur_w = getattr(self.wave_manager, 'current_wave', 1)
        self.audio.play_wave_music(cur_w)
        if hasattr(self, 'hud') and self.hud:
            track_title = self.audio.get_current_track_title()
            self.hud.show_music_toast(f"NOW PLAYING: {track_title}")

    def start_training_mode(self):
        """
        Memulai Simulator Mode Training / Lapangan Tembak:
        - Amunisi tak terbatas, granat tak terbatas, god mode aktif.
        - Target Dummy: Runner, Skirmisher, Heavy Commander dengan kalkulasi DPS interaktif.
        - Sasaran Tembak Mekanikal Bullseye di 10m, 25m, dan 40m.
        """
        ursina_time.time_scale = 1.0
        self.state = self.STATE_TRAINING
        self.main_menu.hide()
        self.game_over_screen.hide()
        self.pause_menu.hide()

        # Reset player in God Mode with unlimited ammo
        self.player.enable()
        self.player.reset_player()
        self.player.god_mode = True
        self.player.position = Vec3(0, 1.5, -12)
        if hasattr(self.player, 'current_weapon') and self.player.current_weapon:
            self.player.current_weapon.visible = True
            self.player.current_weapon.enabled = True

        for w in self.player.weapons:
            w.current_ammo = w.max_mag
            w.reserve_ammo = 999
        self.player.grenades = 3

        # Clean existing entities
        self.wave_manager.reset()
        self.wave_manager.is_training = True
        from game.enemies import Enemy
        Enemy.clear_all()
        PickupDrop.clear_all()
        Lootbox.clear_all()
        Grenade.clear_all()
        ExplosiveBarrel.clear_all()
        ShellCasing.clear_all()
        JuiceManager.get().clear_decals()
        CollisionManager.get().clear_debug()
        TrainingDummy.clear_all()
        BullseyeTarget.clear_all()

        # Spawn Training Dummies
        TrainingDummy(position=Vec3(-7, 0, 8), dummy_type='runner', player=self.player)
        TrainingDummy(position=Vec3(0, 0, 11), dummy_type='skirmisher', player=self.player)
        TrainingDummy(position=Vec3(7, 0, 8), dummy_type='commander', player=self.player)

        # Spawn Reactive Bullseye Targets
        # 10m target (ground center)
        BullseyeTarget(position=Vec3(0, 1.8, 14), distance_label="10m")
        # 25m target (catwalk east platform at y=3.8)
        BullseyeTarget(position=Vec3(16, 4.6, 22), distance_label="25m")
        # 40m target (sky-deck south vantage at y=7.6)
        BullseyeTarget(position=Vec3(-12, 8.4, 30), distance_label="40m")

        # Spawn a Lootbox on ground for interaction testing
        Lootbox(position=Vec3(0, 0.6, -4))

        # Show HUD
        self.hud.show()

        mouse.locked = True
        mouse.visible = False

        # Play calm music
        self.audio.play_music('music_calm', loop=True)
        if hasattr(self, 'hud') and self.hud:
            self.hud.show_music_toast("TRAINING SIMULATOR ACTIVE")

    def load_highscore(self):
        default_data = {"best_wave": 0, "best_score": 0, "best_kills": 0, "best_rank": "C"}
        if os.path.exists(self.highscore_file):
            try:
                with open(self.highscore_file, 'r') as f:
                    return json.load(f)
            except Exception:
                return default_data
        return default_data

    def save_highscore(self, wave, score, kills, rank):
        updated = False
        if score > self.high_score.get("best_score", 0):
            self.high_score["best_score"] = score
            updated = True
        if wave > self.high_score.get("best_wave", 0):
            self.high_score["best_wave"] = wave
            updated = True
        if kills > self.high_score.get("best_kills", 0):
            self.high_score["best_kills"] = kills
            updated = True

        rank_order = {"S": 4, "A": 3, "B": 2, "C": 1}
        cur_rank = self.high_score.get("best_rank", "C")
        if rank_order.get(rank, 0) > rank_order.get(cur_rank, 0):
            self.high_score["best_rank"] = rank
            updated = True

        if updated:
            try:
                with open(self.highscore_file, 'w') as f:
                    json.dump(self.high_score, f, indent=2)
            except Exception:
                pass

    def pause_game(self):
        if self.state not in (self.STATE_PLAYING, self.STATE_TRAINING):
            return
        ursina_time.time_scale = 1.0
        self.prev_state_before_pause = self.state
        self.state = self.STATE_PAUSED
        self.pause_start_time = time.time()
        self.player.disable()
        self.player.clear_damage_overlay()
        if hasattr(self.player, 'current_weapon') and self.player.current_weapon:
            self.player.current_weapon.visible = False
            self.player.current_weapon.enabled = False
        mouse.locked = False
        mouse.visible = True
        is_tr = (getattr(self, 'prev_state_before_pause', None) == self.STATE_TRAINING)
        self.pause_menu.show(is_training=is_tr)
        self.audio.play_music('music_calm', loop=True)

    def resume_game(self):
        if self.state != self.STATE_PAUSED:
            return
        ursina_time.time_scale = 1.0
        self.state = getattr(self, 'prev_state_before_pause', self.STATE_PLAYING)
        if hasattr(self, 'pause_start_time') and self.pause_start_time > 0:
            pause_duration = time.time() - self.pause_start_time
            if hasattr(self, 'wave_manager'):
                if self.wave_manager.is_on_break:
                    self.wave_manager.break_start_time += pause_duration
                else:
                    self.wave_manager.last_spawn_time += pause_duration
            self.pause_start_time = 0
        self.pause_menu.hide()
        self.player.enable()
        if hasattr(self.player, 'current_weapon') and self.player.current_weapon:
            self.player.current_weapon.visible = True
            self.player.current_weapon.enabled = True
        mouse.locked = True
        mouse.visible = False
        mouse.velocity = Vec3(0, 0, 0)
        if self.state == self.STATE_TRAINING:
            self.audio.play_music('music_calm', loop=True)
        elif self.wave_manager.is_on_break:
            self.audio.play_music('music_calm', loop=True)
        else:
            cur_w = getattr(self.wave_manager, 'current_wave', 1)
            self.audio.play_wave_music(cur_w)

    def trigger_game_over(self):
        if self.state == self.STATE_GAME_OVER:
            return
        ursina_time.time_scale = 1.0
        self.state = self.STATE_GAME_OVER
        self.hud.hide()
        self.player.disable()
        self.player.clear_damage_overlay()

        mouse.locked = False
        mouse.visible = True

        self.audio.stop_music()
        survival_time = max(0.0, time.time() - self.player.game_start_time)
        wave_reached = self.wave_manager.current_wave
        final_score = self.player.score
        total_kills = self.player.kills
        accuracy = self.player.accuracy

        # Hitung rank tempur
        if wave_reached >= 8 and accuracy >= 55.0 and total_kills >= 40:
            rank = "S"
        elif wave_reached >= 5 and total_kills >= 20:
            rank = "A"
        elif wave_reached >= 3:
            rank = "B"
        else:
            rank = "C"

        self.save_highscore(wave_reached, final_score, total_kills, rank)

        self.game_over_screen.show(
            wave=wave_reached,
            score=final_score,
            kills=total_kills,
            accuracy=accuracy,
            survival_seconds=survival_time
        )

    def restart_game(self):
        self.start_game()

    def return_to_menu(self):
        ursina_time.time_scale = 1.0
        self.pause_menu.hide()
        self.game_over_screen.hide()
        self.player.clear_damage_overlay()
        self.wave_manager.reset()
        from game.enemies import Enemy
        Enemy.clear_all()
        PickupDrop.clear_all()
        Lootbox.clear_all()
        Grenade.clear_all()
        ExplosiveBarrel.clear_all()
        ShellCasing.clear_all()
        JuiceManager.get().clear_decals()
        CollisionManager.get().clear_debug()
        TrainingDummy.clear_all()
        BullseyeTarget.clear_all()
        if hasattr(self, 'wave_manager'):
            self.wave_manager.is_training = False
        self.enter_menu_state()

    def spawn_random_lootbox(self):
        # Peluang spawn di lantai 1 (40%), lantai 2 (35%), atau lantai 3 (25%)
        floor_choice = random.choices([1, 2, 3], weights=[0.40, 0.35, 0.25], k=1)[0]
        if floor_choice == 3:
            loc = random.choice(['hub', 'nw_pod', 'ne_pod', 'sw_pod', 'se_pod'])
            if loc == 'hub':
                angle = random.uniform(0, 6.28)
                rad = random.uniform(2.6, 4.2)
                x_pos = math.cos(angle) * rad
                z_pos = math.sin(angle) * rad
            elif loc == 'nw_pod':
                x_pos = -16.0
                z_pos = 16.0
            elif loc == 'ne_pod':
                x_pos = 16.0
                z_pos = 16.0
            elif loc == 'sw_pod':
                x_pos = -16.0
                z_pos = -16.0
            else:
                x_pos = 16.0
                z_pos = -16.0
            Lootbox(position=Vec3(x_pos, 8.2, z_pos))
        elif floor_choice == 2:
            z_pos = random.choice([25, -25])
            x_pos = random.uniform(-20, 20)
            Lootbox(position=Vec3(x_pos, 4.4, z_pos))
        else:
            x_pos = random.uniform(-20, 20)
            z_pos = random.uniform(-20, 20)
            Lootbox(position=Vec3(x_pos, 0.6, z_pos))

    def update(self):
        # Update Screen Juice Effects (Shake decay, Hit-stop, Slow-Mo ramp)
        JuiceManager.get().update()

        if self.state == self.STATE_MENU:
            self.main_menu.update()
            new_title = self.audio.update_menu_music(ursina_time.dt)
            if new_title:
                if hasattr(self.main_menu, 'music_indicator') and self.main_menu.music_indicator:
                    self.main_menu.music_indicator.text = f"♫ THEME: {new_title}"
                if hasattr(self.main_menu, 'bgm_track_text') and self.main_menu.bgm_track_text:
                    self.main_menu.bgm_track_text.text = new_title

        elif self.state == self.STATE_PLAYING:
            self.wave_manager.update()
            self.hud.update(self.player, self.wave_manager)

            # Cek Jump Pad arena (hanya untuk pemain)
            self.arena.check_jump_pads(self.player)

            # Spawn lootbox berkala jika kotak di arena sedikit
            now = time.time()
            if now - self.last_lootbox_spawn >= 25.0:
                self.last_lootbox_spawn = now
                if len(Lootbox.all_lootboxes) < 4:
                    self.spawn_random_lootbox()

            # Cek jika pemain mati
            if not self.player.alive:
                self.trigger_game_over()

        elif self.state == self.STATE_TRAINING:
            # Pastikan amunisi & granat selalu terisi penuh
            if self.player and hasattr(self.player, 'current_weapon') and self.player.current_weapon:
                self.player.current_weapon.reserve_ammo = 999
                self.player.grenades = 3

            # Update Dummies
            for dummy in list(TrainingDummy.all_dummies):
                if dummy.alive:
                    dummy.update()

            # Update HUD & Minimap (dummies ditampilkan di radar)
            self.hud.update(self.player, self.wave_manager, active_enemies=TrainingDummy.all_dummies)

            # Cek Jump Pad
            self.arena.check_jump_pads(self.player)

    def input(self, key):
        if key == 'f3':
            # Toggle Collision Wireframe Debug Mode & HUD FPS Counter
            CollisionManager.get().toggle_debug()
            if hasattr(self, 'hud') and self.hud:
                self.hud.toggle_fps_counter()
            return

        if key == 'escape':
            if self.state == self.STATE_MENU:
                if self.main_menu.is_settings_open():
                    self.main_menu.close_settings()
            elif self.state in (self.STATE_PLAYING, self.STATE_TRAINING):
                self.pause_game()
            elif self.state == self.STATE_PAUSED:
                if self.pause_menu.is_settings_open():
                    self.pause_menu.close_settings()
                else:
                    self.resume_game()
