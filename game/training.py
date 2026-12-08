"""
=============================================================================
STICKDOWN — Training Mode Simulator & Target Range
Includes:
- TrainingDummy: Cybernetic Target Dummies with real-time DPS tracking,
  damage popups, and auto-healing/respawning.
- BullseyeTarget: Reactive mechanical target boards at 10m, 25m, 40m
  with concentric point rings, sound feedback, and tilt animation.
Zero External Assets — 100% Procedural Ursina primitives and math.
=============================================================================
"""

import math
import time
import random
from collections import deque
from ursina import Entity, Text, color, Vec3, destroy, invoke, curve
from audio.audio_manager import AudioManager
from game.juice_manager import FloatingText

class TrainingDummy(Entity):
    """
    Target Dummy Tempur untuk Uji Senjata & Kalkulasi DPS:
    - Model 3D Stickman Cybernetic (Runner / Skirmisher / Heavy Commander).
    - Memiliki HP bar dan teks overhead interaktif.
    - Menghitung DPS (Damage Per Second) rata-rata secara rolling window 2.0 detik.
    - Jika HP habis (500 HP), otomatis melakukan 'reboot' / respawn dalam 0.5s.
    """
    all_dummies = []

    def __init__(self, position, dummy_type='runner', player=None):
        scale_val = 1.4 if dummy_type == 'commander' else (1.05 if dummy_type == 'skirmisher' else 1.0)
        super().__init__(
            position=position,
            scale=Vec3(scale_val, scale_val, scale_val),
            collider='box',
            rotation_y=180
        )
        self.player = player
        self.dummy_type = dummy_type
        self.enemy_type = dummy_type
        self.alive = True
        self.max_hp = 600 if dummy_type == 'commander' else 400
        self.hp = self.max_hp
        self.is_commander = (dummy_type == 'commander')
        self.is_boss = False
        self.is_attacking = False
        self.last_attack_time = 0

        # DPS Tracking: Deque menyimpan pasangan (timestamp, damage)
        self.damage_history = deque()
        self.current_dps = 0.0

        # Bangun Model 3D Stickman
        self._build_dummy_model()

        # Overhead Hologram Status (HP Bar & DPS Readout)
        self._build_overhead_ui()

        TrainingDummy.all_dummies.append(self)

    def _build_dummy_model(self):
        theme_col = color.red if self.dummy_type == 'commander' else (color.yellow if self.dummy_type == 'skirmisher' else color.lime)
        armor_col = color.rgb(0.14, 0.16, 0.20)

        # Torso
        self.torso = Entity(parent=self, model='cube', scale=(0.34, 0.85, 0.22), position=(0, 0.95, 0), color=armor_col)
        self.core = Entity(parent=self.torso, model='sphere', scale=(0.35, 0.35, 0.5), position=(0, 0.1, 0.4), color=theme_col)

        # Neck & Head
        self.neck = Entity(parent=self, model='cube', scale=(0.12, 0.16, 0.12), position=(0, 1.42, 0), color=armor_col)
        self.head = Entity(parent=self, model='sphere', scale=(0.42, 0.44, 0.42), position=(0, 1.68, 0), color=armor_col)
        self.visor = Entity(parent=self.head, model='quad', scale=(0.55, 0.18), position=(0, 0.04, 0.46), color=theme_col)

        # Arms
        self.arm_l = Entity(parent=self, model='cube', scale=(0.12, 0.72, 0.12), position=(-0.28, 0.98, 0), color=theme_col)
        self.arm_r = Entity(parent=self, model='cube', scale=(0.12, 0.72, 0.12), position=(0.28, 0.98, 0), color=theme_col)

        # Legs & Base
        self.leg_l = Entity(parent=self, model='cube', scale=(0.14, 0.85, 0.14), position=(-0.14, 0.42, 0), color=armor_col)
        self.leg_r = Entity(parent=self, model='cube', scale=(0.14, 0.85, 0.14), position=(0.14, 0.42, 0), color=armor_col)
        self.stand_base = Entity(parent=self, model='cube', scale=(0.85, 0.08, 0.85), position=(0, 0.04, 0), color=color.rgb(0.08, 0.10, 0.14))

        # Commander Pauldrons
        if self.dummy_type == 'commander':
            self.p_l = Entity(parent=self, model='cube', scale=(0.24, 0.22, 0.24), position=(-0.36, 1.38, 0), color=color.red)
            self.p_r = Entity(parent=self, model='cube', scale=(0.24, 0.22, 0.24), position=(0.36, 1.38, 0), color=color.red)

    def _build_overhead_ui(self):
        head_y = 2.1 if self.dummy_type == 'commander' else 1.95
        self.ui_anchor = Entity(parent=self, position=(0, head_y, 0), billboard=True)

        type_names = {
            'runner': 'AGILE DUMMY',
            'skirmisher': 'COMBAT DUMMY',
            'commander': 'HEAVY TITAN DUMMY'
        }
        title_str = type_names.get(self.dummy_type, 'TARGET DUMMY')

        self.title_text = Text(
            parent=self.ui_anchor,
            text=title_str,
            origin=(0, 0),
            position=(0, 0.36),
            scale=1.1,
            color=color.cyan,
            billboard=True
        )

        # HP Bar Backing
        self.hp_bar_bg = Entity(
            parent=self.ui_anchor,
            model='quad',
            scale=(0.75, 0.075),
            position=(0, 0.24, 0),
            color=color.rgba(0.04, 0.06, 0.10, 0.85)
        )
        self.hp_bar_fill = Entity(
            parent=self.hp_bar_bg,
            model='quad',
            scale=(1.0, 0.80),
            origin=(-0.5, 0),
            position=(-0.5, 0, -0.01),
            color=color.lime
        )

        # DPS & HP Text
        self.info_text = Text(
            parent=self.ui_anchor,
            text=f"HP: {self.hp}/{self.max_hp} | DPS: 0",
            origin=(0, 0),
            position=(0, 0.12),
            scale=0.9,
            color=color.gold,
            billboard=True
        )

    def take_damage(self, amount, hit_point=None, is_headshot=False):
        if not self.alive:
            return

        now = time.time()
        self.damage_history.append((now, amount))

        self.hp = max(0, self.hp - amount)

        # Audio feedback using generated procedural sfx
        pitch_val = 1.45 if is_headshot else 1.0
        AudioManager.get().play_sfx('hit_marker', volume=0.85, pitch=pitch_val)

        # Floating damage number
        pop_pos = (hit_point if hit_point is not None else self.position + Vec3(0, 1.7, 0))
        FloatingText(position=pop_pos, text=amount, is_headshot=is_headshot)

        # Mesh flash feedback
        orig_col = self.torso.color
        self.torso.color = color.white
        self.head.color = color.white
        invoke(setattr, self.torso, 'color', orig_col, delay=0.08)
        invoke(setattr, self.head, 'color', color.rgb(0.14, 0.16, 0.20), delay=0.08)

        # Player hit marker callback
        if self.player and hasattr(self.player, 'on_enemy_hit'):
            self.player.on_enemy_hit(is_headshot)

        # Check death / respawn
        if self.hp <= 0:
            self._trigger_respawn()

    def _trigger_respawn(self):
        if self.player:
            self.player.kills += 1
            self.player.score += 50
            if hasattr(self.player, 'hud') and self.player.hud:
                self.player.hud.show_kill_notification(self.dummy_type, 50, is_headshot=True)

        FloatingText(position=self.position + Vec3(0, 1.2, 0), text="RESPAWN!", is_headshot=True)
        self.hp = self.max_hp
        self.hp_bar_fill.scale_x = 1.0
        self.hp_bar_fill.color = color.lime

    def update(self):
        now = time.time()

        # Clean damage history older than 2.0s
        while self.damage_history and (now - self.damage_history[0][0] > 2.0):
            self.damage_history.popleft()

        total_dmg = sum(dmg for _, dmg in self.damage_history)
        self.current_dps = round(total_dmg / 2.0, 1)

        # Update HP Bar
        frac = max(0.0, min(1.0, self.hp / max(1, self.max_hp)))
        self.hp_bar_fill.scale_x = frac
        if frac > 0.5:
            self.hp_bar_fill.color = color.lime
        elif frac > 0.25:
            self.hp_bar_fill.color = color.yellow
        else:
            self.hp_bar_fill.color = color.red

        self.info_text.text = f"HP: {int(self.hp)}/{self.max_hp} | DPS: {self.current_dps}"

    def destroy_dummy(self):
        self.alive = False
        try:
            if self in TrainingDummy.all_dummies:
                TrainingDummy.all_dummies.remove(self)
        except Exception:
            pass
        try:
            destroy(self)
        except Exception:
            pass

    @classmethod
    def clear_all(cls):
        for d in list(cls.all_dummies):
            d.alive = False
            try:
                destroy(d)
            except Exception:
                pass
        cls.all_dummies.clear()


class BullseyeTarget(Entity):
    """
    Sasaran Tembak Mekanikal Bullseye Reaktif:
    - Papan bidik presisi konsentris (Outer: 25 Pts, Mid: 50 Pts, Bullseye: 100 Pts).
    - Animasi memantul / tilt saat tertembak.
    - Efek suara 'Ding' memuaskan.
    """
    all_targets = []

    def __init__(self, position, distance_label="10m"):
        super().__init__(
            position=position,
            rotation_y=180,
            collider='box'
        )
        self.distance_label = distance_label
        self.is_animating = False

        # Post / Tiang Penyangga
        self.pole = Entity(
            parent=self,
            model='cube',
            scale=(0.10, position.y if position.y > 0.5 else 1.6, 0.10),
            position=(0, -position.y / 2.0 if position.y > 0.5 else -0.8, 0),
            color=color.rgb(0.20, 0.22, 0.26)
        )

        # Papan Utama (Pivot Animasi Wobble)
        self.board_pivot = Entity(parent=self, position=(0, 0, 0))

        # 1. Ring Luar Putih (25 Pts)
        self.outer_ring = Entity(
            parent=self.board_pivot,
            model='circle',
            scale=(1.4, 1.4, 1.0),
            color=color.white,
            z=0.02
        )
        # 2. Ring Tengah Merah (50 Pts)
        self.mid_ring = Entity(
            parent=self.board_pivot,
            model='circle',
            scale=(0.90, 0.90, 1.0),
            color=color.red,
            z=0.01
        )
        # 3. Bullseye Tengah Kuning Emas (100 Pts)
        self.bullseye = Entity(
            parent=self.board_pivot,
            model='circle',
            scale=(0.36, 0.36, 1.0),
            color=color.gold,
            z=0.0
        )

        # Label Jarak di Atas Target
        self.dist_text = Text(
            parent=self.board_pivot,
            text=f"[ {distance_label} ]",
            origin=(0, 0),
            position=(0, 0.95),
            scale=1.4,
            color=color.cyan,
            billboard=True
        )

        BullseyeTarget.all_targets.append(self)

    def take_damage(self, amount, hit_point=None, is_headshot=False):
        # Hit distance relative to center
        hit_dist = 0.5
        if hit_point is not None:
            local_hp = self.board_pivot.world_position
            hit_dist = math.sqrt((hit_point.x - local_hp.x)**2 + (hit_point.y - local_hp.y)**2)

        if hit_dist <= 0.20:
            points = 100
            label = "★ BULLSEYE! +100 ★"
            AudioManager.get().play_sfx('hit_marker', volume=1.0, pitch=1.8)
        elif hit_dist <= 0.48:
            points = 50
            label = "+50 PTS"
            AudioManager.get().play_sfx('hit_marker', volume=0.85, pitch=1.3)
        else:
            points = 25
            label = "+25 PTS"
            AudioManager.get().play_sfx('hit_marker', volume=0.7, pitch=1.0)

        # Floating popup
        pop_pos = hit_point if hit_point is not None else self.position + Vec3(0, 0.5, 0)
        FloatingText(position=pop_pos, text=label, is_headshot=(points == 100))

        # Tilt Wobble Animation
        if not self.is_animating:
            self.is_animating = True
            self.board_pivot.animate_rotation_x(-28, duration=0.07, curve=curve.out_quad)
            invoke(self._spring_back, delay=0.08)

        # Award player score
        from game.player import Player
        if Player.instance:
            Player.instance.score += points
            if hasattr(Player.instance, 'hud') and Player.instance.hud:
                Player.instance.hud.show_hitmarker(is_headshot=(points == 100))

    def _spring_back(self):
        self.board_pivot.animate_rotation_x(12, duration=0.10, curve=curve.in_out_quad)
        invoke(lambda: self.board_pivot.animate_rotation_x(0, duration=0.08), delay=0.11)
        invoke(self._finish_anim, delay=0.20)

    def _finish_anim(self):
        self.is_animating = False

    def destroy_target(self):
        try:
            if self in BullseyeTarget.all_targets:
                BullseyeTarget.all_targets.remove(self)
        except Exception:
            pass
        try:
            destroy(self)
        except Exception:
            pass

    @classmethod
    def clear_all(cls):
        for t in list(cls.all_targets):
            try:
                destroy(t)
            except Exception:
                pass
        cls.all_targets.clear()
