import math
import time
import random
from ursina import Entity, Text, color, time as ursina_time, Vec3, destroy, invoke
from audio.audio_manager import AudioManager

class Grenade(Entity):
    """
    Proyektil Bom Granat yang dilempar pemain (tombol G):
    - Bergerak parabola dengan gravitasi & pantulan di lantai.
    - Meledak setelah 1.5 detik atau saat mengenai musuh.
    - Menghasilkan ledakan masif (Damage AoE) menghancurkan gerombolan stickman.
    """
    all_grenades = []

    def __init__(self, position, forward_direction, **kwargs):
        super().__init__(
            position=position,
            model='sphere',
            color=color.orange,
            scale=0.35,
            collider='sphere',
            **kwargs
        )
        # Sumbu lempar melengkung ke atas
        throw_dir = (forward_direction + Vec3(0, 0.35, 0)).normalized()
        self.velocity = throw_dir * 24.0
        self.spawn_time = time.time()
        self.fuse_time = 1.6
        self.exploded = False
        self.radius = 8.0
        self.damage = 130
        
        self.smoke_timer = 0.0
        self.active_smokes = []

        # Ring detektor visual
        self.core = Entity(parent=self, model='cube', scale=0.6, color=color.red)

        Grenade.all_grenades.append(self)

    @classmethod
    def calculate_trajectory(cls, start_pos, forward_dir, sim_time=1.4, step_dt=0.04):
        """
        Kalkulasi titik-titik lintasan parabola dan estimasi titik pendaratan (landing point)
        dengan memperhitungkan gravitasi dan lantai bertingkat.
        Returns: (trajectory_points, landing_point)
        """
        throw_dir = (forward_dir + Vec3(0, 0.35, 0)).normalized()
        vel = throw_dir * 24.0
        pos = Vec3(start_pos)
        points = [Vec3(pos)]
        steps = int(sim_time / step_dt)

        for _ in range(steps):
            vel.y -= 25.0 * step_dt
            pos += vel * step_dt

            floor_y = Grenade.get_floor_height(pos.x, pos.z, pos.y)
            if pos.y <= floor_y:
                pos.y = floor_y
                points.append(Vec3(pos))
                return points, Vec3(pos)

            points.append(Vec3(pos))

        return points, Vec3(pos)

    @staticmethod
    def get_floor_height(x, z, current_y):
        """Menghitung ketinggian pantulan granat pada lantai, catwalk, tangga grand, dan sky-stairs."""
        # 1. Sky-Stairs Lantai 2 -> Lantai 3
        if abs(x) <= 3.5:
            if 7.0 <= z <= 19.0:
                stair_y = 3.8 + ((19.0 - z) / 12.0) * 3.8
                if current_y >= stair_y - 0.3:
                    return stair_y + 0.15
            elif -19.0 <= z <= -7.0:
                stair_y = 3.8 + ((z - (-19.0)) / 12.0) * 3.8
                if current_y >= stair_y - 0.3:
                    return stair_y + 0.15

        # 2. Lantai 3: Hub Inti & 4 Pods Sudut
        on_f3 = (
            (-7.5 <= x <= 7.5 and -7.5 <= z <= 7.5) or (abs(x) + abs(z) <= 10.5) or
            ((-20.5 <= x <= -11.5) and (11.5 <= z <= 20.5)) or # NW Pod
            ((11.5 <= x <= 20.5) and (11.5 <= z <= 20.5)) or   # NE Pod
            ((-20.5 <= x <= -11.5) and (-20.5 <= z <= -11.5)) or # SW Pod
            ((11.5 <= x <= 20.5) and (-20.5 <= z <= -11.5)) or   # SE Pod
            (abs(x + z) <= 3.2 and -17.0 <= x <= 17.0) or        # Diag NW-SE
            (abs(x - z) <= 3.2 and -17.0 <= x <= 17.0)          # Diag NE-SW
        )
        if on_f3 and current_y >= 7.3:
            return 7.65

        # 3. Grand Staircases Lantai 1 -> Lantai 2
        if (abs(abs(x) - 24.0) <= 4.0) and (-10.0 <= z <= 18.5):
            stair_y = ((z - (-10.0)) / 28.0) * 3.8
            if current_y >= stair_y - 0.3:
                return stair_y + 0.15

        # 4. Catwalk Lantai 2
        on_f2 = (
            (-30.0 <= x <= 30.0 and 18.5 <= z <= 31.0) or
            (-30.0 <= x <= 30.0 and -31.0 <= z <= -18.5) or
            (abs(x) >= 19.5 and abs(x) <= 28.5 and -19.0 <= z <= -9.5)
        )
        if on_f2 and current_y >= 3.6:
            return 3.85

        return 0.2

    def update(self):
        if self.exploded:
            return

        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return

        dt = ursina_time.dt
        # Gerakan gravitasi
        self.velocity.y -= 25.0 * dt
        self.position += self.velocity * dt

        # Cek pantulan di Lantai 3, Lantai 2, Tangga, atau Lantai 1
        floor_y = Grenade.get_floor_height(self.x, self.z, self.y)

        if self.y <= floor_y:
            self.y = floor_y
            self.velocity.y = -self.velocity.y * 0.45
            self.velocity.x *= 0.7
            self.velocity.z *= 0.7

        # Putar granat saat melayang
        self.rotation_x += dt * 360
        self.rotation_y += dt * 180

        # Grenade Trail Smoke
        self.smoke_timer += dt
        if self.smoke_timer >= 0.06:
            self.smoke_timer = 0.0
            if len(self.active_smokes) < 25:
                smoke = Entity(
                    model='sphere',
                    color=color.rgba(0.5, 0.5, 0.5, 0.35),
                    scale=0.12,
                    position=self.position
                )
                smoke.animate_scale(0.4, duration=0.3)
                smoke.animate_color(color.rgba(0.5, 0.5, 0.5, 0), duration=0.3)
                invoke(destroy, smoke, delay=0.35)
                self.active_smokes.append(smoke)
        
        # Clean up active_smokes list
        self.active_smokes = [s for s in self.active_smokes if s]

        # Cek kontak langsung dengan musuh (detonasi benturan)
        from game.enemies import Enemy
        for enemy in Enemy.all_enemies:
            if enemy.alive and (enemy.position - self.position).length() < 1.1:
                self.explode()
                return

        # Cek ledakan timer
        if time.time() - self.spawn_time >= self.fuse_time:
            self.explode()

    def explode(self):
        if self.exploded:
            return
        self.exploded = True

        AudioManager.get().play_sfx('explosion', volume=1.0)

        from game.arena import spawn_cinematic_explosion
        spawn_cinematic_explosion(self.position, radius=self.radius)

        # Damage musuh di radius ledakan
        from game.enemies import Enemy
        for enemy in list(Enemy.all_enemies):
            if enemy.alive:
                dist = (enemy.position - self.position).length()
                if dist <= self.radius:
                    dmg = self.damage * (1.0 - (dist / self.radius) * 0.5)
                    enemy.take_damage(dmg)

        # Damage pemain jika berada dalam radius ledakan (self-damage realistis)
        try:
            from game.player import Player
            if Player.instance and Player.instance.alive:
                p = Player.instance
                dist = (p.position - self.position).length()
                if dist <= self.radius * 0.75:
                    p_dmg = 45.0 * (1.0 - (dist / (self.radius * 0.75)) * 0.6)
                    p.take_damage(p_dmg, attacker_position=self.position)
                    p.shake_camera(0.4)
        except Exception:
            pass

        # Detonasi tong peledak yang berada dalam radius ledakan
        try:
            from game.arena import ExplosiveBarrel
            for b in list(ExplosiveBarrel.all_barrels):
                if b.alive:
                    dist = (b.position - self.position).length()
                    if dist <= self.radius:
                        b.take_damage(self.damage)
        except Exception:
            pass

        if self in Grenade.all_grenades:
            Grenade.all_grenades.remove(self)
        destroy(self)

    @classmethod
    def clear_all(cls):
        for g in list(cls.all_grenades):
            try:
                destroy(g)
            except Exception:
                pass
        cls.all_grenades.clear()


class Lootbox(Entity):
    """
    Peti Lootbox Supply Drop misterius:
    - Muncul di arena dengan cahaya ungu/emas yang berputar.
    - Dibuka saat pemain mendekat.
    - Memberikan hadiah acak: BOM GRANAT, SHIELD (+50), atau BUFF (2X DAMAGE / SPEED).
    """
    all_lootboxes = []

    def __init__(self, position=(0, 0.6, 0), **kwargs):
        super().__init__(
            position=position,
            collider='box',
            scale=1.1,
            **kwargs
        )
        self.model = 'cube'
        self.color = color.magenta
        self.base_y = position[1]
        self.opened = False

        # Bingkai emas di sekeliling lootbox
        self.frame = Entity(parent=self, model='cube', scale=(1.08, 0.4, 1.08), color=color.gold)
        self.lock = Entity(parent=self, model='cube', scale=(0.3, 0.3, 1.15), color=color.cyan)

        # Cincin partikel berputar
        self.ring = Entity(parent=self, model='circle', scale=(2.2, 2.2, 2.2), rotation=(90, 0, 0), color=color.magenta)

        # Teks melayang di atas peti
        self.label = Text(parent=self, text="[ LOOTBOX ]", position=(0, 1.3), scale=2.5, color=color.yellow, origin=(0, 0), billboard=True)

        Lootbox.all_lootboxes.append(self)

    def update(self):
        if self.opened:
            return

        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return

        dt = ursina_time.dt
        self.rotation_y += dt * 50
        self.y = self.base_y + math.sin(time.time() * 3) * 0.15

    def open_box(self, player):
        if self.opened:
            return
        self.opened = True

        AudioManager.get().play_sfx('pickup', volume=1.0, pitch=1.3)

        # Pilih hadiah secara acak
        rewards = ['grenades', 'shield', 'double_damage', 'speed_boost']
        chosen = random.choice(rewards)
        reward_text = ""

        if chosen == 'grenades':
            player.grenades += 3
            reward_text = "+3 GRENADES [G]"
        elif chosen == 'shield':
            player.add_shield(50)
            reward_text = "+50 SHIELD"
        elif chosen == 'double_damage':
            player.apply_buff('damage', duration=15.0)
            reward_text = "BUFF: 2X DAMAGE (15s)!"
        elif chosen == 'speed_boost':
            player.apply_buff('speed', duration=15.0)
            reward_text = "BUFF: SPEED BOOST (15s)!"

        # Munculkan floating text reward
        from game.drops import FloatingText
        FloatingText(position=self.position + Vec3(0, 1.5, 0), text=reward_text, text_color=color.gold)

        if self in Lootbox.all_lootboxes:
            Lootbox.all_lootboxes.remove(self)

        # Efek menghilang
        self.animate_scale(Vec3(0, 0, 0), duration=0.25)
        invoke(destroy, self, delay=0.3)

    @classmethod
    def clear_all(cls):
        for box in list(cls.all_lootboxes):
            try:
                destroy(box)
            except Exception:
                pass
        cls.all_lootboxes.clear()
