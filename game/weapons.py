import math
import time
import random
from ursina import Entity, color, camera, raycast, Vec3, mouse, held_keys, time as ursina_time, destroy, invoke, PointLight, curve
from audio.audio_manager import AudioManager
from game.juice_manager import JuiceManager

class SparkParticle(Entity):
    def __init__(self, position, velocity):
        super().__init__(
            model='sphere',
            scale=0.04,
            color=color.yellow,
            position=position
        )
        self.velocity = velocity
    
    def update(self):
        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return
        dt = ursina_time.dt
        self.velocity.y -= 9.8 * dt
        self.position += self.velocity * dt

class DroppedMag(Entity):
    def __init__(self, position, texture_color=color.dark_gray):
        super().__init__(
            model='cube',
            scale=(0.06, 0.32, 0.08),
            color=texture_color,
            position=position
        )
        self.velocity = camera.forward * random.uniform(0.5, 1.5) + camera.right * random.uniform(-0.5, 0.5) + camera.up * random.uniform(1.0, 2.0)
        self.rot_speed = Vec3(random.uniform(-200, 200), random.uniform(-200, 200), random.uniform(-200, 200))
        self.bounced = False
        invoke(self.fade_and_destroy, delay=1.5)
    
    def update(self):
        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return
        dt = ursina_time.dt
        self.velocity.y -= 18.0 * dt
        self.position += self.velocity * dt
        self.rotation_x += self.rot_speed.x * dt
        self.rotation_y += self.rot_speed.y * dt
        self.rotation_z += self.rot_speed.z * dt
        
        if self.y <= 0.05 and not self.bounced:
            self.y = 0.05
            self.velocity.y = -self.velocity.y * 0.3
            self.velocity.x *= 0.5
            self.velocity.z *= 0.5
            self.rot_speed *= 0.5
            self.bounced = True

    def fade_and_destroy(self):
        self.animate_color(color.rgba(self.color.r, self.color.g, self.color.b, 0), duration=0.3)
        invoke(destroy, self, delay=0.3)

class ShellCasing(Entity):
    """
    Selongsong peluru kuningan/emas yang terpental keluar dari samping senjata:
    - Meluncur ke kanan atas, berputar, memantul di lantai, dan otomatis musnah.
    """
    all_casings = []

    def __init__(self, position, right_dir, up_dir, forward_dir):
        super().__init__(
            position=position,
            model='cube',
            scale=(0.025, 0.025, 0.065),
            color=color.gold
        )
        self.spawn_time = time.time()
        # Vektor lemparan selongsong
        self.velocity = (
            right_dir * random.uniform(2.8, 4.2) +
            up_dir * random.uniform(1.8, 3.2) +
            forward_dir * random.uniform(-1.0, 1.0)
        )
        self.rot_speed = Vec3(
            random.uniform(400, 800),
            random.uniform(400, 800),
            random.uniform(400, 800)
        )
        self.highlight = Entity(parent=self, model='cube', color=color.white, scale=(0.2, 0.2, 0.2), position=(0, 0, -0.4))
        ShellCasing.all_casings.append(self)
        invoke(self.cleanup, delay=2.5)

    def update(self):
        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return
        dt = ursina_time.dt
        # Gravitasi selongsong
        self.velocity.y -= 18.0 * dt
        self.position += self.velocity * dt

        # Rotasi saat berputar
        self.rotation_x += self.rot_speed.x * dt
        self.rotation_y += self.rot_speed.y * dt
        self.rotation_z += self.rot_speed.z * dt

        # Pantulan di lantai (y <= 0.05)
        if self.y <= 0.05:
            self.y = 0.05
            self.velocity.y = -self.velocity.y * 0.35
            self.velocity.x *= 0.6
            self.velocity.z *= 0.6

    def cleanup(self):
        if self in ShellCasing.all_casings:
            ShellCasing.all_casings.remove(self)
        try:
            destroy(self)
        except Exception:
            pass

    @classmethod
    def clear_all(cls):
        for c in list(cls.all_casings):
            try:
                destroy(c)
            except Exception:
                pass
        cls.all_casings.clear()


class Weapon(Entity):
    """
    Representasi Senjata FPS Berbobot:
    - Viewmodel 3D geometris unik.
    - Weapon Sway (ayunan dinamis mengikuti mouse & gerak tubuh).
    - Idle Breathing (napas halus saat diam).
    - Ejeksi selongsong peluru fisik.
    - Muzzle flash multi-burst dramatis.
    - Recoil & reload mekanikal.
    """
    def __init__(self, name, damage, fire_rate, mag_size, reserve_ammo, reload_time,
                 spread=0.01, pellets=1, sfx_name='pistol_shot', **kwargs):
        super().__init__(
            parent=camera,
            position=(0.35, -0.32, 0.65),
            rotation=(0, -5, 0),
            scale=(0.8, 0.8, 0.8),
            enabled=False,
            **kwargs
        )
        self.name = name
        self.damage = damage
        self.fire_rate = fire_rate
        self.max_mag = mag_size
        self.current_ammo = mag_size
        self.reserve_ammo = reserve_ammo
        self.reload_time = reload_time
        self.spread = spread
        self.pellets = pellets
        self.sfx_name = sfx_name

        self.last_shot_time = 0
        self.is_reloading = False
        self.reload_start_time = 0

        # Posisi viewmodel default & target lerp
        self.default_pos = Vec3(0.35, -0.32, 0.65)
        self.default_rot = Vec3(0, -5, 0)
        self.current_sway_pos = Vec3(0, 0, 0)
        self.current_sway_rot = Vec3(0, 0, 0)

        # Bangun model senjata 3D
        self.build_model()

        # Muzzle Flash multi-burst
        self.flash_container = Entity(parent=self.barrel, position=(0, 0, 0.55))
        self.flash_core = Entity(parent=self.flash_container, model='sphere', scale=(0.18, 0.18, 0.18), color=color.white, enabled=False)
        self.flash_outer = Entity(parent=self.flash_container, model='quad', scale=(0.4, 0.4), color=color.rgba(1, 0.5, 0, 0.7), double_sided=True, enabled=False)

    def build_model(self):
        """Membuat viewmodel 3D unik bergaya retro neon."""
        if self.name == 'PISTOL':
            # Pistol Starter (Hitam / Cyan)
            self.body = Entity(parent=self, model='cube', scale=(0.08, 0.14, 0.35), color=color.dark_gray)
            self.barrel = Entity(parent=self, model='cube', scale=(0.07, 0.08, 0.45), position=(0, 0.05, 0.1), color=color.cyan)
            self.grip = Entity(parent=self, model='cube', scale=(0.07, 0.22, 0.1), position=(0, -0.15, -0.08), rotation=(15, 0, 0), color=color.black)

        elif self.name == 'SMG':
            # Submachine Gun Taktis (Hitam / Emas / Kuning neon)
            self.body = Entity(parent=self, model='cube', scale=(0.09, 0.16, 0.5), color=color.dark_gray)
            self.barrel = Entity(parent=self, model='cube', scale=(0.07, 0.07, 0.6), position=(0, 0.05, 0.15), color=color.yellow)
            self.grip = Entity(parent=self, model='cube', scale=(0.07, 0.22, 0.1), position=(0, -0.14, -0.12), rotation=(20, 0, 0), color=color.black)
            self.mag = Entity(parent=self, model='cube', scale=(0.06, 0.32, 0.08), position=(0, -0.2, 0.08), rotation=(-10, 0, 0), color=color.gold)
            self.fgrip = Entity(parent=self, model='cube', scale=(0.06, 0.16, 0.06), position=(0, -0.12, 0.25), color=color.black)

        elif self.name == 'SNIPER':
            # SNIPER RIFLE Jarak Jauh (Laras Sangat Panjang + Teropong Scope)
            self.body = Entity(parent=self, model='cube', scale=(0.09, 0.14, 0.75), color=color.rgb(0.12, 0.14, 0.18))
            # Laras sniper panjang aksen magenta
            self.barrel = Entity(parent=self, model='cube', scale=(0.06, 0.06, 1.2), position=(0, 0.04, 0.45), color=color.magenta)
            # Muzzle brake ujung laras
            self.brake = Entity(parent=self.barrel, model='cube', scale=(1.4, 1.4, 0.15), position=(0, 0, 0.6), color=color.black)
            # Teropong Scope silinder/kotak di atas body
            self.scope_mount = Entity(parent=self, model='cube', scale=(0.04, 0.06, 0.35), position=(0, 0.12, -0.05), color=color.dark_gray)
            self.scope_tube = Entity(parent=self, model='cube', scale=(0.09, 0.09, 0.55), position=(0, 0.18, -0.05), color=color.rgb(0.08, 0.10, 0.14))
            self.scope_lens = Entity(parent=self.scope_tube, model='circle', scale=(0.9, 0.9, 0.9), position=(0, 0, 0.51), color=color.cyan)
            # Grip & Popor
            self.grip = Entity(parent=self, model='cube', scale=(0.08, 0.24, 0.12), position=(0, -0.16, -0.18), rotation=(25, 0, 0), color=color.black)
            self.stock = Entity(parent=self, model='cube', scale=(0.08, 0.16, 0.4), position=(0, -0.04, -0.55), color=color.dark_gray)

    def update(self):
        from game.player import Player
        if not self.enabled or self.is_reloading or (Player.instance and not getattr(Player.instance, 'enabled', True)):
            return

        dt = ursina_time.dt
        t = time.time()

        # 1. Idle Breathing & Low HP Tension State (< 30% HP)
        is_low_hp = False
        if Player.instance and getattr(Player.instance, 'hp', 100) < 30:
            is_low_hp = True

        if is_low_hp:
            # Panicked, heavy breathing
            breath_freq = 4.2
            breath_amp = 0.016
            breath_roll_amp = 1.4
        else:
            # Normal steady breathing (1.5 Hz frequency, ~0.008-0.02 units)
            breath_freq = 1.5 * (2 * math.pi)
            breath_amp = 0.008
            breath_roll_amp = 0.5

        breath_y = math.sin(t * breath_freq) * breath_amp
        breath_x = math.sin(t * (breath_freq * 0.5)) * math.cos(t * (breath_freq * 0.5)) * (breath_amp * 0.5)
        breath_roll = math.sin(t * (breath_freq * 0.35)) * breath_roll_amp

        # 2. Look Ahead Weapon Sway & Mouse Lag (target offset lerp)
        sway_factor_x = 0.05
        sway_factor_y = 0.05
        target_sway_x = -mouse.velocity[0] * sway_factor_x
        target_sway_y = -mouse.velocity[1] * sway_factor_y
        target_sway_rot_z = mouse.velocity[0] * 14.0
        target_sway_rot_x = -mouse.velocity[1] * 12.0

        # 3. Movement Sway (Hip-sway based on WASD & sine wave)
        is_moving = held_keys['w'] or held_keys['s'] or held_keys['a'] or held_keys['d']
        bob_speed = 14.0 if held_keys['left shift'] else 8.5
        bob_amount = 0.022 if held_keys['left shift'] else 0.012

        if is_moving:
            walk_bob_y = math.sin(t * bob_speed) * bob_amount
            walk_bob_x = math.cos(t * bob_speed * 0.5) * bob_amount * 0.9
            walk_bob_roll = math.sin(t * bob_speed * 0.5) * 1.5
        else:
            walk_bob_y = 0.0
            walk_bob_x = 0.0
            walk_bob_roll = 0.0

        # Combine all procedural offsets into target vectors
        target_pos = self.default_pos + Vec3(
            breath_x + target_sway_x + walk_bob_x,
            breath_y + target_sway_y + walk_bob_y,
            0
        )
        target_rot = self.default_rot + Vec3(
            target_sway_rot_x,
            target_sway_rot_z * 0.3,
            target_sway_rot_z + breath_roll + walk_bob_roll
        )

        # Smooth lerp towards target
        self.position = self.position + (target_pos - self.position) * min(1.0, dt * 10.0)
        self.rotation = self.rotation + (target_rot - self.rotation) * min(1.0, dt * 10.0)

    def can_shoot(self):
        now = time.time()
        return (not self.is_reloading and
                self.current_ammo > 0 and
                now - self.last_shot_time >= self.fire_rate)

    def shoot(self, on_hit_callback=None):
        if not self.can_shoot():
            if self.current_ammo == 0 and not self.is_reloading:
                self.reload()
            return False

        self.last_shot_time = time.time()
        self.current_ammo -= 1

        # Play SFX dengan micro pitch randomizer
        AudioManager.get().play_sfx(self.sfx_name, volume=0.85)

        # Lontarkan selongsong peluru emas
        casing_spawn_pos = self.world_position + camera.right * 0.12 + camera.up * 0.04
        ShellCasing(casing_spawn_pos, camera.right, camera.up, camera.forward)

        # Muzzle Flash dramatis + Dynamic PointLight
        self.flash_core.enabled = True
        self.flash_outer.enabled = True
        self.flash_outer.rotation_z = random.uniform(0, 360)

        # Spawn dynamic PointLight via JuiceManager at muzzle tip
        JuiceManager.get().spawn_muzzle_flash_light(self.barrel.world_position, color.yellow if self.name != 'SNIPER' else color.cyan)

        if self.name == 'PISTOL':
            self.flash_core.scale = 0.2
            self.flash_outer.scale = 0.4
            num_sparks = 3
        elif self.name == 'SMG':
            self.flash_core.scale = 0.15
            self.flash_outer.scale = 0.3
            num_sparks = 2
        else: # SNIPER
            self.flash_core.scale = 0.4
            self.flash_outer.scale = 0.8
            num_sparks = 7
            
        for _ in range(num_sparks):
            vel = camera.forward * random.uniform(2, 5) + camera.right * random.uniform(-2, 2) + camera.up * random.uniform(-2, 2)
            spark = SparkParticle(self.flash_container.world_position, vel)
            invoke(destroy, spark, delay=random.uniform(0.08, 0.12))
            
        invoke(setattr, self.flash_core, 'enabled', False, delay=0.04)
        invoke(setattr, self.flash_outer, 'enabled', False, delay=0.06)

        # Procedural Recoil with Ease-Out Recovery (Instant kick up/back, ease-out curve return)
        if self.name == 'PISTOL':
            kick_z = -0.09
            kick_y = 0.03
            kick_rot = -9
            settle_dur = 0.16
            rot_z = 0
        elif self.name == 'SMG':
            kick_z = -0.05
            kick_y = 0.015
            kick_rot = -4.5
            settle_dur = 0.09
            rot_z = random.uniform(-1.5, 1.5)
        else: # SNIPER
            kick_z = -0.12
            kick_y = 0.04
            kick_rot = -7.0
            settle_dur = 0.22
            rot_z = 0

        # Instant Kick
        self.position = self.default_pos + Vec3(0, kick_y, kick_z)
        self.rotation = self.default_rot + Vec3(kick_rot, 0, rot_z)
        
        # Ease-Out Recovery Curve back to default
        self.animate_position(self.default_pos, duration=settle_dur, curve=curve.out_expo)
        self.animate_rotation(self.default_rot, duration=settle_dur, curve=curve.out_expo)

        # Raycasting tembakan
        hits_registered = 0
        for _ in range(self.pellets):
            spread_x = random.uniform(-self.spread, self.spread)
            spread_y = random.uniform(-self.spread, self.spread)
            shoot_dir = (camera.forward + camera.right * spread_x + camera.up * spread_y).normalized()

            ignore_targets = [self, camera]
            from game.player import Player
            if Player.instance:
                ignore_targets.append(Player.instance)

            hit_info = raycast(
                origin=camera.world_position,
                direction=shoot_dir,
                distance=120,
                ignore=ignore_targets
            )

            # Bullet Tracer Neon Visual
            hit_distance = hit_info.distance if hit_info.hit else 80.0
            
            if self.name == 'PISTOL':
                tracer_col = color.gold
                halo_col = color.gold
                core_th = 0.04
                halo_th = 0.12
            elif self.name == 'SMG':
                tracer_col = color.rgb(1.0, 0.5, 0.1)
                halo_col = color.rgb(1.0, 0.5, 0.1)
                core_th = 0.04
                halo_th = 0.12
            else: # SNIPER
                tracer_col = color.white
                halo_col = color.red
                core_th = 0.07
                halo_th = 0.18

            # Core
            tracer_core = Entity(
                model='cube',
                scale=(core_th, core_th, hit_distance),
                position=camera.world_position + shoot_dir * (hit_distance * 0.5),
                color=tracer_col
            )
            tracer_core.look_at(camera.world_position + shoot_dir * hit_distance)
            invoke(destroy, tracer_core, delay=0.12)
            
            # Halo
            tracer_halo = Entity(
                model='quad',
                scale=(halo_th, hit_distance),
                position=camera.world_position + shoot_dir * (hit_distance * 0.5),
                color=color.rgba(halo_col.r, halo_col.g, halo_col.b, 0.3),
                double_sided=True
            )
            tracer_halo.look_at(camera.world_position + shoot_dir * hit_distance)
            invoke(destroy, tracer_halo, delay=0.12)

            if hit_info.hit and hit_info.entity:
                target = hit_info.entity
                enemy = getattr(target, 'enemy_owner', None)
                if enemy is None and hasattr(target, 'enemy_type'):
                    enemy = target

                barrel = getattr(target, 'barrel_owner', None)
                if barrel is None and getattr(target, 'is_barrel', False):
                    barrel = target

                if enemy and hasattr(enemy, 'take_damage') and getattr(enemy, 'alive', True):
                    is_headshot = getattr(target, 'is_head', False)
                    mult = 1.8 if is_headshot else 1.0
                    dmg_dealt = self.damage * mult
                    enemy_hp_before = enemy.hp
                    enemy.take_damage(dmg_dealt, hit_point=hit_info.world_point, is_headshot=is_headshot)
                    hits_registered += 1

                    # Spawn 3D Floating Damage Number
                    JuiceManager.get().spawn_damage_number(hit_info.world_point, dmg_dealt, is_headshot=is_headshot)

                    # Crunchy Hit-Stop Freeze Frame if Headshot Kill
                    if is_headshot and enemy_hp_before <= dmg_dealt:
                        JuiceManager.get().trigger_hit_stop(freeze_time=0.05, slow_mo_duration=0.2)

                    if is_headshot:
                        AudioManager.get().play_sfx('headshot', volume=0.9)
                    if on_hit_callback:
                        on_hit_callback(is_headshot)
                elif barrel and hasattr(barrel, 'take_damage') and getattr(barrel, 'alive', True):
                    barrel.take_damage(self.damage)
                    hits_registered += 1
                    JuiceManager.get().spawn_damage_number(hit_info.world_point, self.damage, is_headshot=False)
                    if on_hit_callback:
                        on_hit_callback(False)
                else:
                    # Spawn Bullet Hole Decal on wall/floor surface
                    if hit_info.world_normal:
                        JuiceManager.get().spawn_bullet_decal(hit_info.world_point, hit_info.world_normal)

                    # Spark impak pada dinding/lantai/pilar
                    spark = Entity(
                        model='sphere',
                        scale=0.18,
                        position=hit_info.world_point,
                        color=color.gold
                    )
                    spark.animate_scale(0.38, duration=0.1)
                    spark.animate_color(color.rgba(1, 0.5, 0, 0), duration=0.15)
                    invoke(destroy, spark, delay=0.16)

        return True

    def reload(self):
        if self.is_reloading or self.current_ammo == self.max_mag or self.reserve_ammo <= 0:
            return

        self.is_reloading = True
        self.reload_start_time = time.time()
        AudioManager.get().play_sfx('reload', volume=0.85)
        
        mag_col = color.dark_gray
        if self.name == 'SMG': mag_col = color.gold
        elif self.name == 'SNIPER': mag_col = color.black
        DroppedMag(self.world_position, texture_color=mag_col)

        # Procedural Reload Step 1: Tilt weapon down 30 degrees
        self.animate_position(self.default_pos + Vec3(0, -0.22, -0.12), duration=self.reload_time * 0.35, curve=curve.out_quad)
        self.animate_rotation(self.default_rot + Vec3(30, -12, 10), duration=self.reload_time * 0.35, curve=curve.out_quad)

        # Procedural Reload Step 2: Slide / Rack for Pistol and SMG midway through reload
        if hasattr(self, 'barrel') and self.name in ['PISTOL', 'SMG']:
            self._orig_bpos = self.barrel.position
            orig_bpos = self._orig_bpos
            def _rack_back():
                if getattr(self, 'is_reloading', False) and hasattr(self, 'barrel') and self.barrel:
                    self.barrel.animate_position(orig_bpos + Vec3(0, 0, -0.08), duration=0.08, curve=curve.out_quad)
            def _rack_fwd():
                if getattr(self, 'is_reloading', False) and hasattr(self, 'barrel') and self.barrel:
                    self.barrel.animate_position(orig_bpos, duration=0.08, curve=curve.in_quad)
            invoke(_rack_back, delay=self.reload_time * 0.55)
            invoke(_rack_fwd, delay=self.reload_time * 0.55 + 0.1)

        invoke(self._finish_reload, delay=self.reload_time)

    def _finish_reload(self):
        if not getattr(self, 'is_reloading', False):
            return

        needed = self.max_mag - self.current_ammo
        added = min(needed, self.reserve_ammo)
        self.current_ammo += added
        self.reserve_ammo -= added
        self.is_reloading = False

        # Return to idle with ease-out curve
        self.animate_position(self.default_pos, duration=0.22, curve=curve.out_quad)
        self.animate_rotation(self.default_rot, duration=0.22, curve=curve.out_quad)
        
        self.scale = Vec3(1.03, 1.03, 1.03) * 0.8
        self.animate_scale(Vec3(0.8, 0.8, 0.8), duration=0.1)

    def cancel_reload(self):
        self.is_reloading = False
        self.position = self.default_pos
        self.rotation = self.default_rot
        self.scale = Vec3(0.8, 0.8, 0.8)
        if hasattr(self, 'barrel') and hasattr(self, '_orig_bpos') and self.barrel:
            self.barrel.position = self._orig_bpos


def create_weapon_arsenal():
    """Membuat 3 senjata utama: Pistol, SMG, dan Sniper Rifle."""
    pistol = Weapon(
        name='PISTOL',
        damage=28,
        fire_rate=0.28,
        mag_size=12,
        reserve_ammo=48,
        reload_time=1.3,
        spread=0.012,
        pellets=1,
        sfx_name='pistol_shot'
    )

    smg = Weapon(
        name='SMG',
        damage=16,
        fire_rate=0.10,
        mag_size=32,
        reserve_ammo=96,
        reload_time=1.8,
        spread=0.035,
        pellets=1,
        sfx_name='smg_shot'
    )

    # SNIPER RIFLE menggantikan Shotgun: 120 Damage, Scope Zoom, Sangat Akurat
    sniper = Weapon(
        name='SNIPER',
        damage=120,
        fire_rate=1.10,
        mag_size=5,
        reserve_ammo=20,
        reload_time=2.4,
        spread=0.001,
        pellets=1,
        sfx_name='sniper_shot' # Booming sub-bass + supersonic crack
    )

    return [pistol, smg, sniper]
