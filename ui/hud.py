import math
import time
import random
from ursina import Entity, Text, color, camera, Vec2, Vec3, Mesh, time as ursina_time, window, invoke, destroy, held_keys
from ui.minimap import Minimap

class HUD:
    """
    Tampilan Head-Up Display (HUD) real-time:
    - Crosshair presisi di tengah layar.
    - INDIKATOR ARAH PANAH SAAT DI-HIT (Damage Direction Indicator).
    - HP & SHIELD bar dinamis.
    - Status senjata aktif, Granat [G], Ammo & Reserve.
    - Informasi Buff Aktif (Double Damage / Speed Boost).
    - Informasi Wave & Score.
    - Layout Responsive: otomatis menyesuaikan dengan aspect ratio monitor (16:9, 16:10, 4:3, 21:9)
      tanpa pernah terpotong / ke-crop.
    """
    def __init__(self):
        self.root = Entity(parent=camera.ui, enabled=False)

        # 1. Crosshair (titik dan 4 garis halus dengan dynamic spread)
        self.crosshair_dot = Entity(parent=self.root, model='circle', scale=0.006, color=color.cyan)
        self.crosshair_top = Entity(parent=self.root, model='quad', scale=(0.002, 0.015), position=(0, 0.02), color=color.cyan)
        self.crosshair_bottom = Entity(parent=self.root, model='quad', scale=(0.002, 0.015), position=(0, -0.02), color=color.cyan)
        self.crosshair_left = Entity(parent=self.root, model='quad', scale=(0.015, 0.002), position=(-0.02, 0), color=color.cyan)
        self.crosshair_right = Entity(parent=self.root, model='quad', scale=(0.015, 0.002), position=(0.02, 0), color=color.cyan)
        self.crosshair_spread = 0.018
        self.crosshair_base_gap = 0.018

        # 1b. Hitmarker (4 garis diagonal membentuk X)
        self.hitmarker_lines = [
            Entity(parent=self.root, model='quad', scale=(0.003, 0.016), rotation_z=45, position=(0.012, 0.012), color=color.clear),
            Entity(parent=self.root, model='quad', scale=(0.003, 0.016), rotation_z=-45, position=(-0.012, 0.012), color=color.clear),
            Entity(parent=self.root, model='quad', scale=(0.003, 0.016), rotation_z=-45, position=(0.012, -0.012), color=color.clear),
            Entity(parent=self.root, model='quad', scale=(0.003, 0.016), rotation_z=45, position=(-0.012, -0.012), color=color.clear),
        ]
        self.hitmarker_timer = 0.0

        # 1c. Sniper Scope Reticle Overlay
        self.scope_root = Entity(parent=self.root, enabled=False)
        self.scope_top = Entity(parent=self.scope_root, model='quad', scale=(3.0, 1.2), position=(0, 0.75), color=color.black)
        self.scope_bottom = Entity(parent=self.scope_root, model='quad', scale=(3.0, 1.2), position=(0, -0.75), color=color.black)
        self.scope_left = Entity(parent=self.scope_root, model='quad', scale=(1.2, 3.0), position=(-0.85, 0), color=color.black)
        self.scope_right = Entity(parent=self.scope_root, model='quad', scale=(1.2, 3.0), position=(0.85, 0), color=color.black)
        self.scope_ring = Entity(parent=self.scope_root, model='circle', scale=0.68, color=color.cyan, mode='line', thickness=2)
        self.scope_cross_h = Entity(parent=self.scope_root, model='quad', scale=(0.68, 0.0016), position=(0, 0), color=color.cyan)
        self.scope_cross_v = Entity(parent=self.scope_root, model='quad', scale=(0.0016, 0.68), position=(0, 0), color=color.cyan)
        self.scope_dots = []
        for offset in [-0.18, -0.10, 0.10, 0.18]:
            self.scope_dots.append(Entity(parent=self.scope_root, model='circle', scale=0.006, position=(0, offset), color=color.red))
            self.scope_dots.append(Entity(parent=self.scope_root, model='circle', scale=0.006, position=(offset, 0), color=color.red))

        # 1d. Low HP Critical Warning (< 25 HP)
        self.low_hp_overlay = Entity(parent=self.root, model='quad', scale=(4, 4), color=color.rgba(1, 0, 0, 0), position=(0, 0, 0.02))
        self.last_heartbeat_time = 0.0

        # 2. Indikator Arah Panah Saat Di-Hit
        self.damage_pivot = Entity(parent=self.root, position=(0, 0))
        arrow_mesh = Mesh(
            vertices=[(0, 0.035, 0), (-0.022, -0.015, 0), (0.022, -0.015, 0)],
            triangles=[(0, 1, 2)],
            mode='triangle'
        )
        self.hit_arrow = Entity(
            parent=self.damage_pivot,
            model=arrow_mesh,
            color=color.rgba(1, 0.1, 0.1, 0.0),
            position=(0, 0.14, 0),
            scale=(1.4, 1.4, 1.0)
        )
        self.hit_arc = Entity(
            parent=self.damage_pivot,
            model='quad',
            scale=(0.06, 0.006),
            position=(0, 0.115, 0),
            color=color.rgba(1, 0, 0, 0.0)
        )

        # 3. SHIELD & HP Cluster (Kiri Bawah) — Tata letak responsif dinamis
        self.status_panel = Entity(
            parent=self.root,
            model='quad',
            scale=(0.54, 0.20),
            position=(-0.58, -0.35),
            color=color.rgba(0.04, 0.06, 0.09, 0.80)
        )

        # Baris 1: Buff Status
        self.buff_text = Text(
            parent=self.root,
            text="",
            origin=(-0.5, 0),
            position=(-0.82, -0.27),
            scale=1.05,
            color=color.gold,
            enabled=False
        )

        # Baris 2: Shield Bar & Text
        self.shield_label = Text(parent=self.root, text="SHIELD", origin=(-0.5, 0), position=(-0.82, -0.325), scale=1.0, color=color.cyan)
        self.shield_glow = Entity(parent=self.root, model='quad', scale=(0.254, 0.020), position=(-0.64, -0.325), origin=(-0.5, 0), color=color.rgba(0, 1, 1, 0.25))
        self.shield_bg = Entity(parent=self.root, model='quad', scale=(0.25, 0.016), position=(-0.64, -0.325), origin=(-0.5, 0), color=color.rgb(0.10, 0.14, 0.18))
        self.shield_fg = Entity(parent=self.shield_bg, model='quad', scale=(1.0, 1.0), position=(0, 0, -0.01), origin=(-0.5, 0), color=color.cyan)
        self.shield_val_text = Text(parent=self.root, text="50", origin=(-0.5, 0), position=(-0.36, -0.325), scale=1.05, color=color.cyan)

        # Baris 3: HP Bar & Text
        self.hp_label = Text(parent=self.root, text="HEALTH", origin=(-0.5, 0), position=(-0.82, -0.38), scale=1.05, color=color.white)
        self.hp_glow = Entity(parent=self.root, model='quad', scale=(0.254, 0.026), position=(-0.64, -0.38), origin=(-0.5, 0), color=color.rgba(0, 1, 0, 0.25))
        self.hp_bg = Entity(parent=self.root, model='quad', scale=(0.25, 0.022), position=(-0.64, -0.38), origin=(-0.5, 0), color=color.rgb(0.12, 0.12, 0.16))
        self.hp_fg = Entity(parent=self.hp_bg, model='quad', scale=(1.0, 1.0), position=(0, 0, -0.01), origin=(-0.5, 0), color=color.lime)
        
        # HP Scanlines (garis aksen futuristik halus)
        self.hp_scanlines = [
            Entity(parent=self.hp_bg, model='quad', scale=(1.0, 0.08), position=(0.5, 0.3, -0.02), color=color.rgba(1, 1, 1, 0.25)),
            Entity(parent=self.hp_bg, model='quad', scale=(1.0, 0.08), position=(0.5, -0.3, -0.02), color=color.rgba(1, 1, 1, 0.25)),
        ]
        
        self.hp_val_text = Text(parent=self.root, text="100", origin=(-0.5, 0), position=(-0.36, -0.38), scale=1.1, color=color.white)

        # 4. Ammo, Tactical Weapon Bar, Reload Progress & Granat (Kanan Bawah)
        self.grenade_text = Text(parent=self.root, text="[G] GRENADES: 2", origin=(0.5, 0), position=(0.52, -0.22), scale=1.2, color=color.orange)

        # 4a. Tactical 3-Slot Weapon Selector Bar
        self.weapon_slot_root = Entity(parent=self.root)
        self.weapon_slots = []
        slot_data = [('1', 'PISTOL'), ('2', 'SMG'), ('3', 'SNIPER')]
        for key, name in slot_data:
            s_bg = Entity(
                parent=self.weapon_slot_root,
                model='quad',
                scale=(0.092, 0.030),
                color=color.rgba(0.04, 0.07, 0.11, 0.75),
                origin=(0, 0)
            )
            s_border = Entity(
                parent=s_bg,
                model='quad',
                scale=(1.0, 0.12),
                position=(0, -0.44, -0.01),
                color=color.rgba(0.2, 0.3, 0.4, 0.4)
            )
            s_txt = Text(
                parent=self.weapon_slot_root,
                text=f"[{key}] {name}",
                scale=0.85,
                origin=(0, 0),
                color=color.gray
            )
            self.weapon_slots.append({
                'bg': s_bg,
                'border': s_border,
                'text': s_txt,
                'name': name
            })

        self.weapon_text = Text(parent=self.root, text="[1] PISTOL", origin=(0.5, 0), position=(0.52, -0.34), scale=1.35, color=color.cyan)
        self.ammo_text = Text(parent=self.root, text="12 / 48", origin=(0.5, 0), position=(0.52, -0.40), scale=1.75, color=color.gold)

        # 4b. Interactive Linear Reload Progress Bar
        self.reload_bar_bg = Entity(
            parent=self.root,
            model='quad',
            scale=(0.28, 0.016),
            position=(0.24, -0.45),
            origin=(-0.5, 0),
            color=color.rgb(0.08, 0.12, 0.16),
            enabled=False
        )
        self.reload_bar_fg = Entity(
            parent=self.reload_bar_bg,
            model='quad',
            scale=(1.0, 1.0),
            position=(0, 0, -0.01),
            origin=(-0.5, 0),
            color=color.yellow
        )
        self.reload_text = Text(parent=self.root, text="RELOADING 0%", origin=(0.5, 0), position=(0.52, -0.475), scale=0.95, color=color.yellow, enabled=False)

        # 5. Wave, Score & Kills (Tengah & Kanan Atas)
        self.wave_text = Text(parent=self.root, text="WAVE 1", origin=(0, 0), position=(0, 0.45), scale=1.6, color=color.white)
        self.score_text = Text(parent=self.root, text="SCORE: 0", origin=(0.5, 0), position=(0.55, 0.45), scale=1.4, color=color.white)
        self.kills_text = Text(parent=self.root, text="KILLS: 0", origin=(0.5, 0), position=(0.55, 0.40), scale=1.2, color=color.cyan)

        # 6. Wave Banner Tengah dengan Countdown Jeda 5 Detik
        self.banner_text = Text(parent=self.root, text="", origin=(0, 0), position=(0, 0.15), scale=2.2, color=color.yellow, enabled=False)

        # 6b. Music Toast (Notifikasi Judul Musik saat Wave Berganti)
        self.music_toast = Text(parent=self.root, text="", origin=(0, 0), position=(0, 0.40), scale=1.0, color=color.cyan, enabled=False)
        self.music_toast_timer = 0.0

        # 6c. Cyber Combat Elimination Toast / Kill Feed
        self.kill_toast_bg = Entity(
            parent=self.root,
            model='quad',
            scale=(0.44, 0.054),
            position=(0, 0.24),
            color=color.rgba(0.02, 0.04, 0.08, 0.0),
            enabled=False
        )
        self.kill_toast_border = Entity(
            parent=self.kill_toast_bg,
            model='quad',
            scale=(1.0, 0.09),
            position=(0, -0.455, -0.01),
            color=color.rgba(0, 1, 1, 0.0)
        )
        self.kill_toast_text = Text(
            parent=self.kill_toast_bg,
            text="",
            origin=(0, 0),
            position=(0, 0, -0.02),
            scale=1.15,
            color=color.white
        )
        self.kill_toast_timer = 0.0
        self.kill_toast_base_y = 0.24

        # Animasi bar punch saat hit
        self.hp_shake = 0.0

        # 6d. Cyberpunk FPS Counter (Top Left)
        self.fps_counter_visible = True
        self.fps_bg = Entity(
            parent=self.root,
            model='quad',
            scale=(0.17, 0.042),
            position=(-0.75, 0.45),
            color=color.rgba(0.02, 0.04, 0.07, 0.82)
        )
        self.fps_border = Entity(
            parent=self.fps_bg,
            model='quad',
            scale=(1.03, 1.12),
            position=(0, 0, 0.005),
            color=color.rgba(0, 1, 1, 0.35)
        )
        self.fps_text = Text(
            parent=self.fps_bg,
            text="FPS: 60",
            origin=(0, 0),
            position=(0, 0, -0.01),
            scale=0.88,
            color=color.lime
        )

        # 7. Multi-Layer Tactical Radar / Minimap (Top Right)
        self.minimap = Minimap(parent_ui=self.root, position=(0.70, 0.22), radius=0.10)

        # Lakukan kalkulasi penataan responsif awal
        self._last_aspect_ratio = None
        self.realign_ui()

    def get_current_aspect(self):
        """Ambil aspect ratio aktif termasuk jika forced_aspect_ratio diset."""
        if hasattr(window, 'forced_aspect_ratio') and window.forced_aspect_ratio:
            return window.forced_aspect_ratio
        return getattr(window, 'aspect_ratio', 16/9)

    def realign_ui(self):
        """
        Hitung ulang koordinat posisi elemen HUD berbasis window.aspect_ratio saat ini.
        Menjamin seluruh teks, bar HP, dan status senjata selalu berada di safe margins
        layar tanpa pernah terpotong di berbagai rasio (16:9, 16:10, 4:3, 21:9).
        """
        aspect = self.get_current_aspect()
        self._last_aspect_ratio = aspect
        half_w = aspect / 2.0

        # Margin aman 0.04 dari batas tepi kiri & kanan layar
        left_margin = -half_w + 0.04
        right_margin = half_w - 0.04

        # 1. Cluster Status Kiri Bawah (HP, Shield, Buff)
        panel_w = 0.54
        panel_center_x = left_margin + (panel_w / 2.0)
        self.status_panel.position = (panel_center_x, -0.35)
        self.status_panel.scale = (panel_w, 0.20)

        self.buff_text.position = (left_margin + 0.02, -0.27)

        self.shield_label.position = (left_margin + 0.02, -0.325)
        self.shield_bg.position = (left_margin + 0.16, -0.325)
        self.shield_glow.position = (left_margin + 0.16, -0.325)
        self.shield_val_text.position = (left_margin + 0.44, -0.325)

        self.hp_label.position = (left_margin + 0.02, -0.38)
        self.hp_bg.position = (left_margin + 0.16, -0.38)
        self.hp_glow.position = (left_margin + 0.16, -0.38)
        self.hp_val_text.position = (left_margin + 0.44, -0.38)

        # 2. Cluster Kanan Bawah (Ammo, Senjata, Granat - Spacing Lega)
        self.grenade_text.position = (right_margin, -0.22)

        # Tactical 3-Slot Weapon Selector Bar
        slot_w = 0.092
        slot_gap = 0.007
        total_w = 3 * slot_w + 2 * slot_gap
        bar_left = right_margin - total_w
        for i, slot in enumerate(self.weapon_slots):
            cx = bar_left + i * (slot_w + slot_gap) + (slot_w / 2.0)
            slot['bg'].position = (cx, -0.28)
            slot['text'].position = (cx, -0.28)

        self.weapon_text.position = (right_margin, -0.34)
        self.ammo_text.position = (right_margin, -0.40)

        # Interactive Reload Bar (aligned right)
        reload_w = 0.28
        self.reload_bar_bg.position = (right_margin - reload_w, -0.45)
        self.reload_text.position = (right_margin, -0.475)

        # 3. Wave, Score & Kills (Atas)
        self.wave_text.position = (0, 0.45)
        self.music_toast.position = (0, 0.40)
        self.score_text.position = (right_margin, 0.45)
        self.kills_text.position = (right_margin, 0.40)

        # 4. Cyberpunk FPS Counter (Top Left) & Minimap (Top Right)
        if hasattr(self, 'fps_bg') and self.fps_bg:
            self.fps_bg.position = (left_margin + 0.09, 0.45)
        if hasattr(self, 'minimap') and self.minimap:
            self.minimap.root.position = (right_margin - 0.11, 0.22)

    def toggle_fps_counter(self):
        self.fps_counter_visible = not getattr(self, 'fps_counter_visible', True)
        if hasattr(self, 'fps_bg') and self.fps_bg:
            self.fps_bg.enabled = self.fps_counter_visible
        return self.fps_counter_visible

    def show(self):
        self.root.enabled = True
        self.set_sniper_scope(False)
        self.set_grenade_aim_text(None)
        self.kill_toast_bg.enabled = False
        self.kill_toast_timer = 0.0
        self.reload_bar_bg.enabled = False
        self.reload_text.enabled = False
        if hasattr(self, 'minimap') and self.minimap:
            self.minimap.show()

    def hide(self):
        self.root.enabled = False
        self.set_sniper_scope(False)
        self.set_grenade_aim_text(None)
        self.kill_toast_bg.enabled = False
        self.kill_toast_timer = 0.0
        self.reload_bar_bg.enabled = False
        self.reload_text.enabled = False
        if hasattr(self, 'minimap') and self.minimap:
            self.minimap.hide()

    def show_kill_notification(self, enemy_type, points, is_headshot=False):
        """Menampilkan notifikasi eliminasi cyber combat real-time saat musuh dikalahkan."""
        self.kill_toast_timer = 2.0
        self.kill_toast_bg.enabled = True
        self.kill_toast_bg.y = self.kill_toast_base_y
        self.kill_toast_bg.scale = (0.48, 0.058)
        self.kill_toast_bg.animate_scale((0.44, 0.054), duration=0.15)

        type_str = str(enemy_type).upper()
        if is_headshot:
            self.kill_toast_text.text = f"☠ HEADSHOT! +{points}  [{type_str}]"
            self.kill_toast_text.color = color.yellow
            self.kill_toast_border.color = color.yellow
        elif enemy_type == 'elite':
            self.kill_toast_text.text = f"★ BOSS SLAIN! +{points}  [CYBER ELITE]"
            self.kill_toast_text.color = color.magenta
            self.kill_toast_border.color = color.magenta
        elif enemy_type == 'commander':
            self.kill_toast_text.text = f"⚔ COMMANDER ELIMINATED! +{points}"
            self.kill_toast_text.color = color.orange
            self.kill_toast_border.color = color.orange
        else:
            self.kill_toast_text.text = f"+{points}  ELIMINATED  [{type_str}]"
            self.kill_toast_text.color = color.cyan
            self.kill_toast_border.color = color.cyan

    def show_music_toast(self, text):
        self.music_toast.text = f"♫ {text}"
        self.music_toast.color = color.cyan
        self.music_toast.enabled = True
        self.music_toast_timer = 4.0

    def trigger_damage_punch(self):
        self.hp_shake = 0.018

    def show_hit_direction(self, attacker_pos, player_pos, player_rot_y):
        dx = attacker_pos[0] - player_pos[0]
        dz = attacker_pos[2] - player_pos[2]
        world_angle = math.degrees(math.atan2(dx, dz))
        rel_angle = (world_angle - player_rot_y) % 360
        self.damage_pivot.rotation_z = -rel_angle
        self.hit_arrow.color = color.rgba(1.0, 0.1, 0.1, 1.0)
        self.hit_arc.color = color.rgba(1.0, 0.1, 0.1, 0.7)

    def show_hitmarker(self, is_headshot=False):
        """Memunculkan efek visual hitmarker silang X (putih biasa, merah headshot)."""
        col = color.red if is_headshot else color.white
        start_scale = 2.0 if is_headshot else 1.5
        for line in self.hitmarker_lines:
            line.color = col
            line.scale = (0.003 * start_scale, 0.016 * start_scale)
            line.animate_scale((0.003 * 0.9, 0.016 * 0.9), duration=0.08)
        self.hitmarker_timer = 0.14
        
        if is_headshot:
            ring = Entity(parent=self.root, model='circle', scale=0.01, color=color.rgba(1, 0, 0, 1), mode='line', thickness=2)
            ring.animate_scale(0.04, duration=0.15)
            ring.animate_color(color.rgba(1, 0, 0, 0), duration=0.15)
            invoke(destroy, ring, delay=0.15)

    def set_grenade_aim_text(self, text):
        """Set custom grenade aim text (e.g. '[G] AIMING... (18.4m)') or None to reset."""
        self._grenade_aim_override = text

    def set_sniper_scope(self, enabled):
        """Mengaktifkan / menonaktifkan reticle scope teropong sniper."""
        if self.scope_root.enabled != enabled:
            self.scope_root.enabled = enabled
            for ch in [self.crosshair_dot, self.crosshair_top, self.crosshair_bottom, self.crosshair_left, self.crosshair_right]:
                ch.enabled = not enabled

    def update(self, player, wave_manager, active_enemies=None, lootboxes=None):
        if not self.root.enabled:
            return

        # Periksa apakah aspect ratio berubah (misal toggle fullscreen / resize)
        if self.get_current_aspect() != self._last_aspect_ratio:
            self.realign_ui()

        dt = ursina_time.dt

        # Update Cyberpunk FPS Counter
        if getattr(self, 'fps_counter_visible', True):
            fps_val = int(1.0 / max(0.0005, dt))
            self.fps_text.text = f"FPS: {fps_val}"
            if fps_val >= 50:
                self.fps_text.color = color.lime
            elif fps_val >= 28:
                self.fps_text.color = color.yellow
            else:
                self.fps_text.color = color.red

        # Fade out hitmarker
        if self.hitmarker_timer > 0:
            self.hitmarker_timer = max(0.0, self.hitmarker_timer - dt)
            alpha = self.hitmarker_timer / 0.14
            for line in self.hitmarker_lines:
                cur = line.color
                line.color = color.rgba(cur.r, cur.g, cur.b, alpha)
        else:
            for line in self.hitmarker_lines:
                line.color = color.clear

        # Dynamic Crosshair Spread (pinpoint saat diam, melebar saat lari/melompat/menembak)
        if not self.scope_root.enabled:
            target_spread = self.crosshair_base_gap
            is_sprinting = held_keys['left shift'] and (held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d'])
            is_moving = held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']
            
            if is_sprinting:
                target_spread += 0.015
            elif is_moving:
                target_spread += 0.007
                
            if not getattr(player, 'grounded', True):
                target_spread += 0.014
                
            cw = getattr(player, 'current_weapon', None)
            if cw and (time.time() - getattr(cw, 'last_shot_time', 0) < 0.12):
                target_spread += 0.009
                
            self.crosshair_spread += (target_spread - self.crosshair_spread) * min(1.0, dt * 14.0)
            
            line_offset = self.crosshair_spread + 0.0075
            self.crosshair_top.y = line_offset
            self.crosshair_bottom.y = -line_offset
            self.crosshair_left.x = -line_offset
            self.crosshair_right.x = line_offset

        # Low HP critical heartbeat & red vignette pulse (< 25 HP)
        if player.alive and player.hp < 25:
            pulse = 0.265 + 0.085 * math.sin(time.time() * 8.0)
            self.low_hp_overlay.color = color.rgba(1, 0, 0, pulse)
            
            # HP bar flickers: alternate between hp color and white every 0.15s
            if int(time.time() / 0.15) % 2 == 0:
                self.hp_fg.color = color.white
            else:
                self.hp_fg.color = color.red
                
            # Border glow behind HP pulses red
            self.hp_glow.color = color.rgba(1, 0, 0, 0.3 + 0.2 * math.sin(time.time() * 8.0))

            if time.time() - self.last_heartbeat_time >= 0.75:
                self.last_heartbeat_time = time.time()
                from audio.audio_manager import AudioManager
                AudioManager.get().play_sfx('heartbeat', volume=0.85)
        else:
            self.low_hp_overlay.color = color.rgba(1, 0, 0, 0)
            self.hp_glow.color = color.rgba(0, 1, 0, 0.2)
            
        # HP scanlines animation
        self.hp_scanlines[0].y = 0.25 * math.sin(time.time() * 2.0)
        self.hp_scanlines[1].y = -0.25 * math.cos(time.time() * 2.5)

        # Fade out panah hit
        if self.hit_arrow.color.a > 0:
            new_a = max(0.0, self.hit_arrow.color.a - dt * 1.5)
            self.hit_arrow.color = color.rgba(1.0, 0.1, 0.1, new_a)
            self.hit_arc.color = color.rgba(1.0, 0.1, 0.1, new_a * 0.7)

        # HP Bar shake decay
        if self.hp_shake > 0:
            self.hp_shake = max(0.0, self.hp_shake - dt * 0.12)
            shake_offset = (random.random() * 2 - 1) * self.hp_shake if self.hp_shake > 0.001 else 0
            self.hp_bg.y = -0.38 + shake_offset
            self.hp_glow.y = -0.38 + shake_offset
        else:
            self.hp_bg.y = -0.38
            self.hp_glow.y = -0.38

        # Update Shield
        shield_ratio = max(0.0, player.shield / player.max_shield)
        self.shield_fg.scale_x = shield_ratio
        self.shield_val_text.text = f"{int(player.shield)}"

        # Update HP Bar & Text
        hp_ratio = max(0.0, player.hp / player.max_hp)
        self.hp_fg.scale_x = hp_ratio
        self.hp_val_text.text = f"{int(player.hp)}"

        if not (player.alive and player.hp < 25):
            if hp_ratio > 0.5:
                self.hp_fg.color = color.lime
            elif hp_ratio > 0.25:
                self.hp_fg.color = color.yellow
            else:
                self.hp_fg.color = color.red

        # Update Granat
        if getattr(self, '_grenade_aim_override', None):
            self.grenade_text.text = self._grenade_aim_override
            self.grenade_text.color = color.yellow
        else:
            self.grenade_text.text = f"[G] GRENADES: {player.grenades}"
            self.grenade_text.color = color.orange if player.grenades > 0 else color.dark_gray

        # Update Tactical 3-Slot Weapon Bar
        for i, slot in enumerate(self.weapon_slots):
            is_active = (i == player.current_weapon_idx)
            if is_active:
                slot['bg'].color = color.rgba(0.08, 0.20, 0.32, 0.90)
                slot['border'].scale = (1.0, 0.20)
                if slot['name'] == 'PISTOL':
                    slot['border'].color = color.cyan
                    slot['text'].color = color.cyan
                elif slot['name'] == 'SMG':
                    slot['border'].color = color.yellow
                    slot['text'].color = color.yellow
                else: # SNIPER
                    slot['border'].color = color.magenta
                    slot['text'].color = color.magenta
            else:
                slot['bg'].color = color.rgba(0.03, 0.05, 0.08, 0.55)
                slot['border'].scale = (1.0, 0.08)
                slot['border'].color = color.rgba(0.25, 0.30, 0.35, 0.35)
                slot['text'].color = color.rgb(0.5, 0.55, 0.6)

        # Update Senjata & Ammo
        w = player.current_weapon
        idx_key = player.current_weapon_idx + 1
        self.weapon_text.text = f"[{idx_key}] {w.name}"

        if w.name == 'PISTOL':
            self.weapon_text.color = color.cyan
        elif w.name == 'SMG':
            self.weapon_text.color = color.yellow
        elif w.name == 'SNIPER':
            self.weapon_text.color = color.magenta

        if w.is_reloading:
            self.ammo_text.text = f"-- / {w.reserve_ammo}"
            self.ammo_text.color = color.yellow
            self.ammo_text.scale = 1.75
            
            # Progress reload bar & percent
            rel_dur = getattr(w, 'reload_time', 1.5)
            rel_start = getattr(w, 'reload_start_time', time.time())
            rel_prog = min(1.0, max(0.0, (time.time() - rel_start) / max(0.01, rel_dur)))
            
            self.reload_bar_bg.enabled = True
            self.reload_bar_fg.scale_x = rel_prog
            if rel_prog > 0.8:
                self.reload_bar_fg.color = color.lime
            else:
                self.reload_bar_fg.color = color.yellow
                
            self.reload_text.enabled = True
            self.reload_text.text = f"RELOADING {int(rel_prog * 100)}%"
            self.reload_text.color = color.yellow if rel_prog <= 0.8 else color.lime
        elif w.current_ammo == 0:
            self.reload_bar_bg.enabled = False
            self.reload_text.enabled = False
            if w.reserve_ammo > 0:
                self.ammo_text.text = f"0 / {w.reserve_ammo}  [R]"
                self.ammo_text.color = color.red
                self.ammo_text.scale = 1.80 + 0.06 * math.sin(time.time() * 8.0)
            else:
                self.ammo_text.text = "EMPTY (NO AMMO)"
                self.ammo_text.color = color.red
                self.ammo_text.scale = 1.75
        else:
            self.reload_bar_bg.enabled = False
            self.reload_text.enabled = False
            self.ammo_text.text = f"{w.current_ammo} / {w.reserve_ammo}"
            if w.current_ammo <= max(2, w.max_mag // 4):
                self.ammo_text.color = color.orange
                self.ammo_text.scale = 1.80 + 0.05 * math.sin(time.time() * 6.0)
            else:
                self.ammo_text.color = color.gold
                self.ammo_text.scale = 1.75

        # Update Status Buff
        active_buffs = []
        if player.buff_damage_timer > 0:
            active_buffs.append(f"2X DAMAGE ({player.buff_damage_timer:.1f}s)")
        if player.buff_speed_timer > 0:
            active_buffs.append(f"SPEED BOOST ({player.buff_speed_timer:.1f}s)")

        if active_buffs:
            self.buff_text.enabled = True
            self.buff_text.text = " | ".join(active_buffs)
        else:
            self.buff_text.enabled = False

        # Update Wave, Score & Kills
        if getattr(wave_manager, 'is_training', False):
            self.wave_text.text = "TRAINING RANGE"
            self.wave_text.color = color.orange
            self.score_text.text = f"TARGETS: {getattr(player, 'score', 0)}"
            self.kills_text.text = f"DUMMIES: {getattr(player, 'kills', 0)}"
        elif wave_manager:
            self.wave_text.text = f"WAVE {wave_manager.current_wave}"
            self.wave_text.color = color.white
            self.score_text.text = f"SCORE: {player.score}"
            self.kills_text.text = f"KILLS: {player.kills}"

        # Banner jeda wave dengan Countdown 5 Detik yang Akurat
        if wave_manager and getattr(wave_manager, 'is_on_break', False):
            rem = max(0, int(wave_manager.break_duration - (time.time() - wave_manager.break_start_time)) + 1)
            self.banner_text.enabled = True
            self.banner_text.text = f"WAVE {wave_manager.current_wave} CLEARED!\nNEXT WAVE IN {rem}s"
        else:
            self.banner_text.enabled = False

        # Update Music Toast fade
        if self.music_toast_timer > 0:
            self.music_toast_timer = max(0.0, self.music_toast_timer - dt)
            if self.music_toast_timer < 1.0:
                self.music_toast.color = color.rgba(0.2, 0.9, 1.0, self.music_toast_timer)
            else:
                self.music_toast.color = color.cyan
            if self.music_toast_timer == 0.0:
                self.music_toast.enabled = False

        # Update Cyber Combat Elimination Toast float and fade
        if self.kill_toast_timer > 0:
            self.kill_toast_timer = max(0.0, self.kill_toast_timer - dt)
            self.kill_toast_bg.y += dt * 0.018
            
            alpha = min(1.0, self.kill_toast_timer / 0.6) if self.kill_toast_timer < 0.6 else 1.0
            
            self.kill_toast_bg.color = color.rgba(0.02, 0.04, 0.08, 0.85 * alpha)
            cur_border = self.kill_toast_border.color
            self.kill_toast_border.color = color.rgba(cur_border.r, cur_border.g, cur_border.b, alpha)
            cur_text = self.kill_toast_text.color
            self.kill_toast_text.color = color.rgba(cur_text.r, cur_text.g, cur_text.b, alpha)
            
            if self.kill_toast_timer <= 0:
                self.kill_toast_bg.enabled = False

        # Update Tactical Radar / Minimap
        if hasattr(self, 'minimap') and self.minimap:
            try:
                from game.enemies import Enemy
                from game.lootbox import Lootbox
                ens = active_enemies if active_enemies is not None else Enemy.all_enemies
                lbs = lootboxes if lootboxes is not None else Lootbox.all_lootboxes
                self.minimap.update(player, enemies=ens, lootboxes=lbs)
            except Exception:
                pass

