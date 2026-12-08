import math
import time
import random
from ursina import camera, mouse, Vec2, Vec3, color, invoke, Entity, held_keys, time as ursina_time, curve
from ursina.prefabs.first_person_controller import FirstPersonController
from audio.audio_manager import AudioManager
from game.weapons import create_weapon_arsenal
from game.drops import PickupDrop
from game.lootbox import Grenade, Lootbox
from game.juice_manager import JuiceManager
from game.collision_manager import CollisionManager

class Player(FirstPersonController):
    """
    Player FPS Controller Berbobot (Juice & Polish):
    - Head Bobbing (langkah kaki halus).
    - Dynamic FOV (efek terowongan angin saat sprint).
    - Right-Click Scope Zoom khusus Sniper Rifle.
    - Camera Shake dinamis saat terkena damage / ledakan.
    - HP & Shield system, Granat (G), Buffs, dan Akurasi Tracker.
    """
    instance = None

    def __init__(self, **kwargs):
        super().__init__(
            position=(0, 2, -15),
            speed=9,
            jump_height=1.6,
            **kwargs
        )
        Player.instance = self
        self.base_sensitivity = Vec2(40, 40)
        self.mouse_sensitivity = self.base_sensitivity

        # Matikan kursor pink Ursina
        if hasattr(self, 'cursor') and self.cursor:
            self.cursor.enabled = False

        self.max_hp = 100
        self.hp = 100
        self.max_shield = 100
        self.shield = 50
        self.grenades = 2
        self.alive = True

        # Buff Timers
        self.buff_damage_timer = 0.0
        self.buff_speed_timer = 0.0

        # Statistik Tempur
        self.score = 0
        self.kills = 0
        self.shots_fired = 0
        self.shots_hit = 0
        self.game_start_time = time.time()

        # Camera Shake & FOV Kick
        self.camera_shake_intensity = 0.0
        self.camera_shake_dir = Vec3(0,0,0)
        self.camera_shake_roll = 0.0
        self.fov_bump = 0.0

        # Jump & Double Jump Physics
        self.jump_count = 0
        self.max_jumps = 2
        self.vertical_velocity = 0.0

        # Senjata
        self.weapons = create_weapon_arsenal()
        self.current_weapon_idx = 0
        self.weapons[self.current_weapon_idx].enabled = True

        # Damage flash overlay
        self.damage_overlay = Entity(
            parent=camera.ui,
            model='quad',
            scale=(4, 4),
            color=color.rgba(1, 0, 0, 0),
            enabled=True
        )

        self.footstep_timer = 0.0
        self.last_empty_click_time = 0.0
        self.hud = None
        self.on_death_callback = None

        # =====================================================================
        # GRENADE TRAJECTORY PREDICTION GUIDELINE & LANDING IMPACT RING
        # Bantuan garis proyeksi parabola + indikator lingkaran pendaratan & jarak
        # =====================================================================
        self.trajectory_dots = []
        for _ in range(24):
            dot = Entity(
                model='sphere',
                scale=0.10,
                color=color.rgba(1.0, 0.6, 0.1, 0.8),
                enabled=False
            )
            self.trajectory_dots.append(dot)

        # Cincin penanda titik jatuh (Impact Circle Landing Marker)
        self.landing_ring = Entity(
            model='circle',
            scale=(2.2, 2.2, 2.2),
            rotation=(90, 0, 0),
            color=color.rgba(1.0, 0.25, 0.1, 0.75),
            enabled=False
        )
        self.landing_core = Entity(
            parent=self.landing_ring,
            model='sphere',
            scale=(0.2, 0.2, 0.2),
            color=color.yellow,
            enabled=True
        )

    @property
    def current_weapon(self):
        return self.weapons[self.current_weapon_idx]

    @property
    def accuracy(self):
        if self.shots_fired == 0:
            return 0.0
        return min(100.0, (self.shots_hit / self.shots_fired) * 100.0)

    def switch_weapon(self, index):
        if index < 0 or index >= len(self.weapons) or index == self.current_weapon_idx:
            return

        self.current_weapon.cancel_reload()
        self.current_weapon.enabled = False

        self.current_weapon_idx = index
        self.current_weapon.enabled = True
        AudioManager.get().play_sfx('ui_click', volume=0.5, pitch=1.3)

    def apply_buff(self, buff_type, duration=15.0):
        if buff_type == 'damage':
            self.buff_damage_timer = duration
            for w in self.weapons:
                if not getattr(w, 'buffed_damage', False):
                    w.damage *= 2
                    w.buffed_damage = True
        elif buff_type == 'speed':
            self.buff_speed_timer = duration

    def set_sensitivity(self, val):
        self.base_sensitivity = Vec2(val, val)
        self.mouse_sensitivity = self.base_sensitivity

    def add_shield(self, amount):
        self.shield = min(self.max_shield, self.shield + amount)

    def throw_grenade(self):
        if self.grenades <= 0:
            return
        self.grenades -= 1
        AudioManager.get().play_sfx('grenade_throw', volume=0.85)
        Grenade(position=camera.world_position + camera.forward * 0.8, forward_direction=camera.forward)

    def shake_camera(self, intensity=0.3, shake_direction=None):
        self.camera_shake_intensity = max(self.camera_shake_intensity, intensity)
        if shake_direction:
            self.camera_shake_dir = shake_direction
        else:
            self.camera_shake_dir = Vec3(0,0,0)

    def update(self):
        if not self.alive:
            return

        super().update()

        # Out-of-Bounds safety net: jika terdorong tembus lantai atau jatuh ke void
        if self.y < -8.0:
            self.position = Vec3(0, 1.5, 0)
            self.y = 1.5
            self.air_time = 0
            self.grounded = True

        dt = ursina_time.dt
        t = time.time()

        # 1. Update Buff Timers
        if self.buff_damage_timer > 0:
            self.buff_damage_timer = max(0.0, self.buff_damage_timer - dt)
            if self.buff_damage_timer == 0:
                for w in self.weapons:
                    if getattr(w, 'buffed_damage', False):
                        w.damage /= 2
                        w.buffed_damage = False

        if self.buff_speed_timer > 0:
            self.buff_speed_timer = max(0.0, self.buff_speed_timer - dt)
            base_speed = 13.5
            sprint_speed = 18.0
        else:
            base_speed = 9.0
            sprint_speed = 13.5

        # 2. Sprint & Kecepatan
        is_sprinting = held_keys['left shift'] and (held_keys['w'] or held_keys['s'] or held_keys['a'] or held_keys['d'])
        if is_sprinting:
            self.speed = sprint_speed
        else:
            self.speed = base_speed

        # 3. Dynamic FOV, FOV Bump & Right-Click Scope Zoom (Sniper)
        is_zooming = held_keys['right mouse'] and self.current_weapon.name == 'SNIPER'
        if self.hud:
            self.hud.set_sniper_scope(is_zooming)

        if is_zooming:
            target_fov = 28.0   # Zoom tajam teropong sniper
            self.mouse_sensitivity = self.base_sensitivity * 0.45
            self.current_weapon.visible = False
        else:
            self.current_weapon.visible = True
            self.mouse_sensitivity = self.base_sensitivity
            if is_sprinting:
                target_fov = 103.0  # Efek tunnel speed
            else:
                target_fov = 90.0   # Normal

        # Recover FOV kick smoothly
        if self.fov_bump > 0:
            self.fov_bump = max(0.0, self.fov_bump - dt * 15.0)

        target_fov += self.fov_bump
        camera.fov = camera.fov + (target_fov - camera.fov) * min(1.0, dt * 8.0)

        # 4. Head Bobbing & Footstep SFX
        is_moving = held_keys['w'] or held_keys['s'] or held_keys['a'] or held_keys['d']
        if is_moving and self.grounded and not is_zooming:
            if is_sprinting:
                camera_bob_y = math.sin(t * 15.0) * 0.055
                camera_bob_x = math.cos(t * 7.5) * 0.028
                target_cam_rot_z = math.sin(t * 3.0) * 2.0
            else:
                camera_bob_y = math.sin(t * 9.5) * 0.028
                camera_bob_x = math.cos(t * 4.75) * 0.014
                target_cam_rot_z = 0.0

            # Rhythmic Footstep SFX
            step_interval = 0.32 if is_sprinting else 0.50
            self.footstep_timer += dt
            if self.footstep_timer >= step_interval:
                self.footstep_timer = 0.0
                AudioManager.get().play_sfx('footstep', volume=0.32 if is_sprinting else 0.20, pitch=random.uniform(0.9, 1.1))
        else:
            camera_bob_y = 0.0
            camera_bob_x = 0.0
            target_cam_rot_z = 0.0
            self.footstep_timer = 0.2
            
        camera.rotation_z = camera.rotation_z + (target_cam_rot_z - camera.rotation_z) * min(1.0, dt * 6.0)

        # 5. JuiceManager Screen Shake + Local Decay
        jm = JuiceManager.get()
        if self.camera_shake_intensity > 0:
            shake_offset_x = random.uniform(-1, 1) * self.camera_shake_intensity
            shake_offset_y = random.uniform(-1, 1) * self.camera_shake_intensity
            
            if self.camera_shake_dir.length() > 0:
                shake_offset_x += self.camera_shake_dir.x * self.camera_shake_intensity * 0.5
                shake_offset_y += self.camera_shake_dir.y * self.camera_shake_intensity * 0.5
                
            self.camera_shake_intensity = max(0.0, self.camera_shake_intensity - dt * 2.5)
        else:
            shake_offset_x = 0.0
            shake_offset_y = 0.0

        camera.x = camera_bob_x + shake_offset_x + jm.shake_offset.x
        camera.y = camera_bob_y + shake_offset_y + jm.shake_offset.y
        
        total_roll = self.camera_shake_roll + jm.camera_rot_roll
        if abs(total_roll) > 0.01:
            camera.rotation_z += total_roll
            self.camera_shake_roll = self.camera_shake_roll * (1.0 - dt * 4.0)
            if abs(self.camera_shake_roll) < 0.05:
                self.camera_shake_roll = 0.0

        # Reset jump count when truly landed on ground (not during jump takeoff)
        if self.grounded and not getattr(self, 'is_jumping', False):
            self.jump_count = 0

        # Automatic firing for SMG
        if held_keys['left mouse'] and self.current_weapon.name == 'SMG':
            self.try_shoot()

        # Collisions
        self.check_pickup_collisions()
        self.check_lootbox_collisions()

        # Fade out damage overlay
        if self.damage_overlay.color.a > 0:
            new_a = max(0.0, self.damage_overlay.color.a - 0.05)
            self.damage_overlay.color = color.rgba(1, 0, 0, new_a)

        # =====================================================================
        # GRENADE TRAJECTORY PREDICTION GUIDELINE (BANTUAN GARIS & ESTIMASI JARAK)
        # Tampilkan garis lintasan parabola dan titik pendaratan saat tombol G ditekan
        # =====================================================================
        is_holding_grenade = held_keys['g'] and self.grenades > 0
        if is_holding_grenade:
            throw_start = camera.world_position + camera.forward * 0.8
            traj_pts, landing_pt = Grenade.calculate_trajectory(throw_start, camera.forward, sim_time=1.5, step_dt=0.04)

            # Update posisi dot bantuan lintasan
            num_dots = len(self.trajectory_dots)
            pts_count = len(traj_pts)
            for idx, dot in enumerate(self.trajectory_dots):
                if pts_count > 1:
                    sample_i = min(pts_count - 1, int(idx * (pts_count - 1) / max(1, num_dots - 1)))
                    dot.position = traj_pts[sample_i]
                    # Alpha memudar ke arah ujung garis
                    alpha = 0.95 - (idx / num_dots) * 0.45
                    dot.color = color.rgba(1.0, 0.65, 0.15, alpha)
                    dot.enabled = True
                else:
                    dot.enabled = False

            # Update indikator lingkaran pendaratan (Impact Circle) & Estimasi Jarak
            self.landing_ring.position = landing_pt + Vec3(0, 0.05, 0)
            self.landing_ring.enabled = True
            
            # Hitung estimasi jarak lemparan horizontal
            est_dist = (Vec3(landing_pt.x, 0, landing_pt.z) - Vec3(self.x, 0, self.z)).length()
            if self.hud:
                self.hud.set_grenade_aim_text(f"[G] AIMING... ({est_dist:.1f}m)")
        else:
            if self.landing_ring.enabled:
                self.landing_ring.enabled = False
                for dot in self.trajectory_dots:
                    dot.enabled = False
                if self.hud:
                    self.hud.set_grenade_aim_text(None)

    def try_shoot(self):
        w = self.current_weapon
        if w.can_shoot():
            self.shots_fired += 1
            # FOV bump kick (2-3 degrees on fire)
            self.fov_bump = 3.0 if w.name == 'SNIPER' else 1.8
            w.shoot(on_hit_callback=self.on_enemy_hit)
        elif not w.is_reloading:
            if w.current_ammo == 0:
                if w.reserve_ammo > 0:
                    w.reload()
                else:
                    now = time.time()
                    if now - getattr(self, 'last_empty_click_time', 0.0) >= 0.22:
                        self.last_empty_click_time = now
                        AudioManager.get().play_sfx('empty_click', volume=0.8, pitch=random.uniform(0.95, 1.05))

    def jump(self):
        if not self.grounded:
            return

        if hasattr(self, 'y_animator') and self.y_animator:
            self.y_animator.pause()

        self.air_time = 0
        self.grounded = False
        dt_safe = max(0.001, getattr(ursina_time, 'dt', 0.016))
        self.animate_y(self.y + self.jump_height, self.jump_up_duration, resolution=int(1 // dt_safe), curve=curve.out_expo)
        invoke(self.start_fall, delay=self.fall_after)

    def input(self, key):
        if not self.alive:
            return

        # Jump & Double Jump Support with safe head-level ceiling check
        if key == 'space':
            # Check ceiling clearance from eye/head level (self.y + 1.7) to avoid hitting floor collider
            head_pos = Vec3(self.x, self.y + 1.7, self.z)
            has_ceil, ceil_y = CollisionManager.get().check_ceiling(head_pos, clearance=0.8, ignore_list=[self])
            if has_ceil and (ceil_y - (self.y + 1.8)) < 0.15:
                return # Block jump if low ceiling immediately above head

            if self.grounded:
                self.jump_count = 1
                self.is_jumping = True
                invoke(setattr, self, 'is_jumping', False, delay=0.25)
                self.jump()
                return
            elif self.jump_count < self.max_jumps:
                self.jump_count += 1
                self.is_jumping = True
                invoke(setattr, self, 'is_jumping', False, delay=0.25)
                # Mid-air double jump boost
                if hasattr(self, 'y_animator') and self.y_animator:
                    self.y_animator.pause()
                self.air_time = 0
                self.grounded = False
                self.animate_y(self.y + self.jump_height * 0.9, self.jump_up_duration * 0.85, resolution=int(1 // max(0.001, ursina_time.dt)), curve=curve.out_expo)
                invoke(self.start_fall, delay=self.fall_after * 0.85)
                AudioManager.get().play_sfx('footstep', volume=0.4, pitch=1.4)
                JuiceManager.get().shake(duration=0.1, magnitude=0.04)
                return

        super().input(key)

        # Semi-auto shoot (Pistol & Sniper)
        if key == 'left mouse down':
            if self.current_weapon.name != 'SMG':
                self.try_shoot()

        # Granat (Tahan G untuk membidik garis lintasan & jarak, lepas G untuk melempar)
        elif key == 'g up':
            self.throw_grenade()

        # Reload (R)
        elif key == 'r':
            self.current_weapon.reload()

        # Switch weapons (1, 2, 3)
        elif key == '1':
            self.switch_weapon(0)
        elif key == '2':
            self.switch_weapon(1)
        elif key == '3':
            self.switch_weapon(2)

        # Scroll mouse
        elif key == 'scroll up':
            new_idx = (self.current_weapon_idx - 1) % len(self.weapons)
            self.switch_weapon(new_idx)
        elif key == 'scroll down':
            new_idx = (self.current_weapon_idx + 1) % len(self.weapons)
            self.switch_weapon(new_idx)

    def check_pickup_collisions(self):
        for drop in list(PickupDrop.all_drops):
            dist = (drop.position - self.position).length()
            if dist < 2.2:
                drop.collect(self)

    def check_lootbox_collisions(self):
        for box in list(Lootbox.all_lootboxes):
            dist = (box.position - self.position).length()
            if dist < 2.5:
                box.open_box(self)

    def on_enemy_hit(self, is_headshot=False):
        self.shots_hit += 1
        points = 35 if is_headshot else 15
        self.score += points
        if self.hud:
            self.hud.show_hitmarker(is_headshot)

    def take_damage(self, amount, attacker_position=None):
        if not self.alive:
            return
        if getattr(self, 'god_mode', False):
            return

        if self.shield > 0:
            if self.shield >= amount:
                self.shield -= amount
                amount = 0
            else:
                amount -= self.shield
                self.shield = 0

        self.hp = max(0, self.hp - amount)
        AudioManager.get().play_sfx('player_hurt', volume=0.85)

        # Efek visual damage
        self.damage_overlay.color = color.rgba(1, 0, 0, 0.55)
        
        shake_dir = None
        if attacker_position:
            shake_dir = (attacker_position - self.position).normalized()
            
        self.shake_camera(intensity=0.25, shake_direction=shake_dir)
        
        # Determine if it's an explosion, simple check based on amount (could be refined)
        if amount > 40:
            self.camera_shake_roll = random.uniform(-3, 3)
            self.shake_camera(intensity=0.5, shake_direction=shake_dir)

        if hasattr(self, 'hud') and self.hud:
            self.hud.trigger_damage_punch()

        # Panah arah musuh
        if attacker_position and hasattr(self, 'hud') and self.hud:
            self.hud.show_hit_direction(attacker_position, self.position, self.rotation_y)

        if self.hp <= 0:
            self.die()

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + amount)

    def die(self):
        self.alive = False
        self.speed = 0
        self.jump_height = 0
        self.current_weapon.visible = False
        if self.hud:
            self.hud.set_sniper_scope(False)
            self.hud.set_grenade_aim_text(None)
        if hasattr(self, 'landing_ring') and self.landing_ring:
            self.landing_ring.enabled = False
        if hasattr(self, 'trajectory_dots'):
            for dot in self.trajectory_dots:
                dot.enabled = False
        if hasattr(self, 'on_death_callback') and self.on_death_callback:
            self.on_death_callback()

    def reset_player(self):
        self.hp = self.max_hp
        self.shield = 50
        self.god_mode = False
        self.grenades = 2
        self.buff_damage_timer = 0.0
        self.buff_speed_timer = 0.0
        self.alive = True
        self.position = Vec3(0, 2, -15)
        self.speed = 9
        self.jump_height = 1.6
        self.jump_count = 0
        self.score = 0
        self.kills = 0
        self.shots_fired = 0
        self.shots_hit = 0
        self.game_start_time = time.time()
        self.camera_shake_intensity = 0.0
        self.camera_shake_dir = Vec3(0,0,0)
        self.camera_shake_roll = 0.0

        if hasattr(self, 'cursor') and self.cursor:
            self.cursor.enabled = False

        camera.fov = 90.0
        camera.x = 0
        camera.y = 0
        camera.position = Vec3(0, 0, 0)
        camera.rotation = Vec3(0, 0, 0)
        self.damage_overlay.color = color.rgba(1, 0, 0, 0)

        for w in self.weapons:
            w.current_ammo = w.max_mag
            w.buffed_damage = False
            w.visible = True
            if w.name == 'PISTOL':
                w.damage = 28
                w.reserve_ammo = 48
            elif w.name == 'SMG':
                w.damage = 16
                w.reserve_ammo = 96
            elif w.name == 'SNIPER':
                w.damage = 120
                w.reserve_ammo = 20
            w.cancel_reload()
            w.enabled = False

        self.current_weapon_idx = 0
        self.current_weapon.enabled = True

    def clear_damage_overlay(self):
        """Hapus efek flash merah di layar seketika."""
        if hasattr(self, 'damage_overlay') and self.damage_overlay:
            self.damage_overlay.color = color.rgba(1, 0, 0, 0)

    def on_disable(self):
        self.clear_damage_overlay()

    def on_enable(self):
        self.clear_damage_overlay()
