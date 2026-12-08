"""
=============================================================================
STICKDOWN — Juice Manager
Screen effects, procedural feedback, hit-stop, floating text, and decals.
Zero External Assets — All procedural primitives and math.
=============================================================================
"""

import math
import time
import random
from collections import deque
from ursina import Entity, camera, Vec3, color, destroy, invoke, PointLight, Text, time as ursina_time

class FloatingText(Entity):
    """
    3D Billboarded Floating Damage Number.
    Floats upward and fades out, automatically destroying itself.
    """
    def __init__(self, position, text, is_headshot=False):
        super().__init__(
            position=position + Vec3(random.uniform(-0.15, 0.15), random.uniform(0.1, 0.3), random.uniform(-0.15, 0.15)),
            billboard=True
        )
        self.is_headshot = is_headshot
        self.duration = 1.0 if is_headshot else 0.8
        self.float_dist = 1.4 if is_headshot else 0.9
        self.spawn_time = time.time()
        self.start_y = self.y

        txt_col = color.red if is_headshot else color.yellow
        txt_scale = 1.8 if is_headshot else 1.2

        self.label = Text(
            parent=self,
            text=str(int(text)) if isinstance(text, (int, float)) else str(text),
            color=txt_col,
            scale=txt_scale,
            origin=(0, 0),
            billboard=True
        )
        invoke(self.cleanup, delay=self.duration)

    def update(self):
        elapsed = time.time() - self.spawn_time
        t_norm = min(1.0, elapsed / self.duration)

        # Smooth upward float
        self.y = self.start_y + (self.float_dist * math.sin(t_norm * (math.pi / 2)))

        # Fade out alpha in the second half
        if t_norm > 0.5:
            fade_alpha = max(0.0, 1.0 - ((t_norm - 0.5) / 0.5))
            if self.is_headshot:
                self.label.color = color.rgba(1.0, 0.15, 0.15, fade_alpha)
            else:
                self.label.color = color.rgba(1.0, 0.9, 0.1, fade_alpha)

    def cleanup(self):
        try:
            if hasattr(self, 'label') and self.label:
                destroy(self.label)
            destroy(self)
        except Exception:
            pass


class JuiceManager:
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = JuiceManager()
        return cls._instance

    def __init__(self):
        # Screen Shake state
        self.shake_duration = 0.0
        self.shake_timer = 0.0
        self.shake_magnitude = 0.0
        self.shake_offset = Vec3(0, 0, 0)
        self.camera_rot_roll = 0.0

        # Hit Stop / Freeze Frame state
        self.hit_stop_timer = 0.0
        self.slow_mo_timer = 0.0
        self.slow_mo_duration = 0.2
        self.is_frozen = False

        # Bullet Hole Decals pool (max 50)
        self.decal_pool = deque(maxlen=50)

        # Volumetric Fog simulation plane
        self.fog_plane = None
        self._init_fog_plane()

    def _init_fog_plane(self):
        """Volumetric fog simulation quad following camera front plane."""
        try:
            self.fog_plane = Entity(
                parent=camera,
                model='quad',
                position=(0, 0, 0.5),
                scale=(4.0, 3.0),
                color=color.rgba(0.02, 0.03, 0.06, 0.12),
                double_sided=True,
                enabled=True
            )
        except Exception:
            self.fog_plane = None

    def shake(self, duration=0.2, magnitude=0.15):
        """Trigger dynamic screen shake decaying over duration."""
        self.shake_duration = max(self.shake_duration, duration)
        self.shake_timer = self.shake_duration
        self.shake_magnitude = max(self.shake_magnitude, magnitude)

    def trigger_hit_stop(self, freeze_time=0.05, slow_mo_duration=0.2):
        """Micro freeze-frame for crunchy headshot impact."""
        self.hit_stop_timer = freeze_time
        self.slow_mo_duration = slow_mo_duration
        self.slow_mo_timer = slow_mo_duration
        self.is_frozen = True
        ursina_time.time_scale = 0.0

    def spawn_damage_number(self, position, damage, is_headshot=False):
        """Instantiate a floating 3D damage indicator."""
        return FloatingText(position, damage, is_headshot=is_headshot)

    def spawn_muzzle_flash_light(self, position, color_light=color.yellow):
        """Temporary dynamic pointlight at gun muzzle with rapid decay."""
        try:
            pl = PointLight(
                position=position,
                color=color_light,
                attenuation=(1.0, 0.1, 0.05)
            )
            def _fade():
                try:
                    destroy(pl)
                except Exception:
                    pass
            invoke(_fade, delay=0.05)
            return pl
        except Exception:
            return None

    def spawn_bullet_decal(self, position, normal):
        """Create a dark grey quad decal aligned to hit normal. Pooled to max 50."""
        try:
            decal = Entity(
                model='quad',
                position=position + normal * 0.015,
                scale=(0.14, 0.14),
                color=color.rgba(0.12, 0.12, 0.15, 0.85),
                double_sided=True
            )
            decal.look_at(position + normal)
            decal.rotation_z = random.uniform(0, 360)

            if len(self.decal_pool) >= 50:
                oldest = self.decal_pool.popleft()
                try:
                    destroy(oldest)
                except Exception:
                    pass

            self.decal_pool.append(decal)
            return decal
        except Exception:
            return None

    def clear_decals(self):
        """Clear all bullet decals on game reset."""
        while self.decal_pool:
            d = self.decal_pool.popleft()
            try:
                destroy(d)
            except Exception:
                pass

    def update(self):
        """Tick all screen juice effects."""
        dt = ursina_time.dt

        # 1. Hit-Stop & Slow-Mo Ramp
        if self.hit_stop_timer > 0:
            self.hit_stop_timer -= 0.016
            if self.hit_stop_timer <= 0:
                self.is_frozen = False
                ursina_time.time_scale = 0.25
        elif self.slow_mo_timer > 0:
            self.slow_mo_timer -= dt
            t_ramp = 1.0 - max(0.0, self.slow_mo_timer / self.slow_mo_duration)
            ursina_time.time_scale = 0.25 + 0.75 * (t_ramp * t_ramp)
            if self.slow_mo_timer <= 0:
                ursina_time.time_scale = 1.0

        # 2. Dynamic Screen Shake
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            progress = self.shake_timer / max(0.001, self.shake_duration)
            current_mag = self.shake_magnitude * progress

            self.shake_offset = Vec3(
                random.uniform(-1, 1) * current_mag,
                random.uniform(-1, 1) * current_mag,
                random.uniform(-0.5, 0.5) * current_mag * 0.5
            )
            self.camera_rot_roll = random.uniform(-1, 1) * current_mag * 12.0
        else:
            self.shake_offset = Vec3(0, 0, 0)
            self.camera_rot_roll = 0.0
            self.shake_magnitude = 0.0
