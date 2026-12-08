import math
import time
from ursina import Entity, Text, color, time as ursina_time, Vec3, destroy, invoke
from audio.audio_manager import AudioManager

class FloatingText(Entity):
    """Teks melayang saat item diambil (+40 HP atau +AMMO)"""
    def __init__(self, position, text, text_color=color.lime):
        super().__init__(position=position, scale=1)
        self.label = Text(parent=self, text=text, color=text_color, scale=3, origin=(0, 0), billboard=True)
        self.spawn_time = time.time()
        self.animate_position(position + Vec3(0, 1.8, 0), duration=0.8)
        invoke(self.cleanup, delay=0.85)

    def cleanup(self):
        try:
            destroy(self)
        except Exception:
            pass

class PickupDrop(Entity):
    """
    Entitas dasar untuk item drop (Amunisi atau Medkit Darah) yang mengambang
    dan berputar di arena setelah musuh dikalahkan.
    """
    all_drops = []

    def __init__(self, position=(0, 0.5, 0), drop_type='ammo', lifespan=18.0):
        super().__init__(
            position=position,
            collider='box',
            scale=0.75
        )
        self.drop_type = drop_type
        self.spawn_time = time.time()
        self.lifespan = lifespan
        self.base_y = position[1] if position[1] > 0.4 else 0.6
        self.y = self.base_y
        self.collected = False

        if drop_type == 'ammo':
            self.model = 'cube'
            self.color = color.gold
            # Aksen kotak peluru hitam-emas
            self.accent = Entity(parent=self, model='cube', scale=(1.05, 0.35, 1.05), color=color.black)
            self.top_symbol = Entity(parent=self, model='cube', scale=(0.4, 1.08, 0.4), color=color.yellow)
        else: # medkit darah
            self.model = 'cube'
            self.color = color.white
            # Palang merah tebal di semua sisi
            self.cross_v = Entity(parent=self, model='cube', scale=(0.32, 0.9, 1.05), color=color.red)
            self.cross_h = Entity(parent=self, model='cube', scale=(0.9, 0.32, 1.05), color=color.red)
            self.cross_top_v = Entity(parent=self, model='cube', scale=(0.32, 1.05, 0.9), color=color.red)

            # Cincin neon merah berputar di sekeliling medkit darah
            self.aura_ring = Entity(parent=self, model='circle', scale=(1.6, 1.6, 1.6), rotation=(90, 0, 0), color=color.red)

        PickupDrop.all_drops.append(self)

    def update(self):
        if self.collected:
            return

        # Animasi berputar dan mengambang naik-turun
        self.rotation_y += ursina_time.dt * 100
        t = time.time()
        self.y = self.base_y + math.sin(t * 4.5) * 0.18

        # Kedip saat waktu hampir habis (< 3 detik tersisa)
        remaining = self.lifespan - (t - self.spawn_time)
        if remaining <= 0:
            self.destroy_drop()
            return
        elif remaining < 3.0:
            self.visible = int(t * 8) % 2 == 0

    def collect(self, player):
        if self.collected:
            return False

        collected = False
        pickup_pos = Vec3(self.x, self.y + 0.5, self.z)

        if self.drop_type == 'ammo':
            for w in player.weapons:
                w.reserve_ammo += w.max_mag * 2
            collected = True
            FloatingText(position=pickup_pos, text="+AMMO", text_color=color.gold)

        elif self.drop_type == 'medkit':
            if player.hp < player.max_hp:
                heal_amount = 40
                player.heal(heal_amount)
                collected = True
                FloatingText(position=pickup_pos, text=f"+{heal_amount} HP", text_color=color.lime)
            elif player.shield < player.max_shield:
                # Jika darah sudah 100% penuh tapi shield belum, konversi jadi +20 shield
                shield_gain = min(20, player.max_shield - player.shield)
                player.shield += shield_gain
                collected = True
                FloatingText(position=pickup_pos, text=f"+{shield_gain} SHIELD", text_color=color.cyan)
            else:
                # Jika darah & shield sama-sama 100% penuh, jangan buang medkit! Biarkan tetap di lantai
                return False

        if collected:
            self.collected = True
            AudioManager.get().play_sfx('pickup', volume=0.85)
            self.destroy_drop()
            return True
        return False

    def destroy_drop(self):
        if self in PickupDrop.all_drops:
            PickupDrop.all_drops.remove(self)
        try:
            destroy(self)
        except Exception:
            pass

    @classmethod
    def clear_all(cls):
        for drop in list(cls.all_drops):
            drop.destroy_drop()
        cls.all_drops.clear()
