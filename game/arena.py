import random
import time
import math
from ursina import Entity, Text, color, PointLight, AmbientLight, Vec3, destroy, invoke, curve

def spawn_cinematic_explosion(position, radius=6.5, max_damage=None):
    """
    VISUAL ONLY - Multi-layer cinematic explosion effect.
    Does not deal damage.
    """
    # 1. Fireball core
    core = Entity(model='sphere', color=color.rgb(1, 0.95, 0.8), scale=0.8, position=position)
    core.animate_scale(radius * 1.2, duration=0.15)
    core.animate_color(color.rgba(1, 0.95, 0.8, 0), duration=0.18)
    invoke(destroy, core, delay=0.18)

    # 2. Fireball outer
    outer = Entity(model='sphere', color=color.rgb(1, 0.5, 0.1), scale=1.0, position=position)
    outer.animate_scale(radius * 1.5, duration=0.25)
    outer.animate_color(color.rgba(1, 0, 0, 0), duration=0.28)
    invoke(destroy, outer, delay=0.28)

    # 3. Shockwave ring
    ring = Entity(model='circle', color=color.rgba(1, 1, 1, 0.6), scale=1.0, position=position, rotation=(90, 0, 0))
    ring.animate_scale(radius * 3.0, duration=0.2)
    ring.animate_color(color.rgba(1, 1, 1, 0), duration=0.22)
    invoke(destroy, ring, delay=0.22)

    # 4. Debris sparks
    for _ in range(random.randint(15, 20)):
        spark = Entity(
            model='sphere', 
            scale=random.uniform(0.06, 0.10), 
            position=position,
            color=random.choice([color.orange, color.yellow, color.red])
        )
        vx = random.uniform(-radius, radius) * 2.0
        vy = random.uniform(radius*0.5, radius*1.5) * 2.0
        vz = random.uniform(-radius, radius) * 2.0
        spark_vel = Vec3(vx, vy, vz)
        
        def spark_update(s=spark, v=spark_vel):
            from ursina import time as ursina_time
            v.y -= 30.0 * ursina_time.dt
            s.position += v * ursina_time.dt
        spark.update = spark_update
        invoke(destroy, spark, delay=0.4)

    # 5. Smoke wisps
    for _ in range(random.randint(3, 4)):
        smoke = Entity(
            model='quad', 
            color=color.rgba(0.3, 0.3, 0.3, 0.4), 
            scale=0.5, 
            position=position + Vec3(random.uniform(-1, 1), random.uniform(-0.5, 1.5), random.uniform(-1, 1)),
            billboard=True
        )
        smoke.animate_scale(2.5, duration=2.0)
        smoke.animate_color(color.rgba(0.3, 0.3, 0.3, 0), duration=2.5)
        invoke(destroy, smoke, delay=2.8)


class JumpPad(Entity):
    """
    Launch Pad / Jump Pad Neon:
    Saat diinjak pemain, melontarkan pemain terbang langsung ke platform tujuan secara akurat.
    Mendukung target_pos (3D arc trajectory) agar pendaratan 100% solid dan presisi.
    """
    def __init__(self, position, target_y=5.2, target_pos=None, pad_color=color.cyan):
        super().__init__(
            position=position,
            model='cube',
            collider='box',
            scale=(2.6, 0.15, 2.6),
            color=pad_color
        )
        self.target_y = target_y
        self.target_pos = target_pos
        self.pad_color = pad_color
        self.cooldown = False

        # Cincin neon pulsing di sekeliling jump pad
        self.ring = Entity(parent=self, model='circle', scale=(1.25, 1.25, 1.25), rotation=(90, 0, 0), color=color.white)
        # Teks melayang penunjuk dinamis sesuai tujuan
        pad_text = "^^ JUMP PAD (LT 3 APEX) ^^" if (target_pos and target_pos.y > 6.0) else "^ JUMP PAD (LT 2) ^"
        self.label = Text(parent=self, text=pad_text, position=(0, 2.5), scale=2.2, color=pad_color, origin=(0, 0), billboard=True)
        # PointLight pulsing
        self.light = PointLight(parent=self, color=pad_color, position=(0, 1, 0), attenuation=(0.5, 0.5, 0.5))

    def update(self):
        from game.player import Player
        if Player.instance and not getattr(Player.instance, 'enabled', True):
            return

        t = time.time()
        self.ring.scale = 1.0 + 0.3 * math.sin(t * 4)
        alpha = 0.5 + 0.3 * math.sin(t * 3)
        self.ring.color = color.rgba(1, 1, 1, alpha)
        pulse_att = 0.5 + 0.2 * math.sin(t * 4)
        self.light.attenuation = (pulse_att, pulse_att, pulse_att)

    def trigger(self, player):
        if self.cooldown or not player or not getattr(player, 'alive', True):
            return False

        # Jump pad hanya untuk pemain (AI harus jalan manual lewat tangga/ramp!)
        from game.player import Player
        if not isinstance(player, Player):
            return False

        self.cooldown = True
        from audio.audio_manager import AudioManager

        # Mainkan suara sci-fi launch pad
        AudioManager.get().play_sfx('launch_pad', volume=1.0)

        # Flash visual jump pad
        self.color = color.white
        invoke(setattr, self, 'color', self.pad_color, delay=0.3)
        invoke(setattr, self, 'cooldown', False, delay=1.0)

        # Spawn shockwave ring
        sw = Entity(model='circle', color=color.white, scale=1.0, position=self.position + Vec3(0, 0.5, 0), rotation=(90, 0, 0))
        sw.animate_scale(4.0, duration=0.3)
        sw.animate_color(color.rgba(1, 1, 1, 0), duration=0.3)
        invoke(destroy, sw, delay=0.3)

        # Lontarkan pemain terbang ke atas platform tujuan
        player.grounded = False
        if getattr(self, 'target_pos', None) is not None:
            player.animate_position(self.target_pos, duration=0.65, curve=curve.out_quad)
        else:
            player.animate_y(self.target_y, duration=0.6, curve=curve.out_quad)

        if hasattr(player, 'start_fall'):
            invoke(player.start_fall, delay=0.6)
            
        # Camera shake
        if hasattr(player, 'shake_camera'):
            player.shake_camera(0.08)
            
        return True


class ExplosiveBarrel(Entity):
    """
    Tong Peledak Taktis Cyberpunk (Hazard Barrel):
    - Ditempatkan di titik strategis lantai 1 dan catwalk lantai 2.
    - Menghasilkan ledakan dahsyat saat terkena peluru / granat.
    - Menghasilkan 140 AoE Damage dalam radius 6.5 unit.
    - Dapat memicu ledakan berantai (chain reaction) antar sesama tong peledak.
    """
    all_barrels = []

    def __init__(self, position):
        super().__init__(
            position=position,
            model='cube',
            scale=(1.1, 1.6, 1.1),
            color=color.rgb(0.85, 0.15, 0.1),
            collider='box'
        )
        self.barrel_owner = self
        self.is_barrel = True
        self.alive = True
        self.hp = 35
        self.max_hp = 35

        # Garis hazard stripes kuning-hitam di sekeliling tong
        self.stripe1 = Entity(parent=self, model='cube', scale=(1.04, 0.18, 1.04), position=(0, 0.25, 0), color=color.yellow)
        self.stripe2 = Entity(parent=self, model='cube', scale=(1.04, 0.18, 1.04), position=(0, -0.25, 0), color=color.black)
        # Ring lampu neon bahaya di atas tong & Beacon LED berkedip
        self.top_ring = Entity(parent=self, model='circle', scale=(1.02, 1.02, 1.02), position=(0, 0.51, 0), rotation=(90, 0, 0), color=color.orange)
        self.beacon = Entity(parent=self, model='sphere', scale=(0.28, 0.28, 0.28), position=(0, 0.58, 0), color=color.yellow)
        # Teks peringatan [DANGER]
        self.label = Text(parent=self, text="! DANGER !", position=(0, 1.3), scale=1.8, color=color.yellow, origin=(0, 0), billboard=True)

        ExplosiveBarrel.all_barrels.append(self)

    def take_damage(self, amount):
        if not self.alive:
            return
        self.hp -= amount
        # Flash visual putih-oranye
        self.color = color.white
        invoke(setattr, self, 'color', color.rgb(0.85, 0.15, 0.1), delay=0.08)

        # Percikan bunga api bahaya saat tong tertembak
        spark = Entity(model='sphere', scale=0.35, position=self.position + Vec3(random.uniform(-0.3, 0.3), 0.6, random.uniform(-0.3, 0.3)), color=color.orange)
        spark.animate_scale(0.05, duration=0.2)
        invoke(destroy, spark, delay=0.22)

        if self.hp <= 0:
            self.explode()

    def explode(self):
        if not self.alive:
            return
        self.alive = False
        self.collider = None

        from audio.audio_manager import AudioManager
        AudioManager.get().play_sfx('explosion', volume=1.1, pitch=random.uniform(0.9, 1.15))

        # Cinematic Explosion
        spawn_cinematic_explosion(self.position + Vec3(0, 0.5, 0), radius=6.5)

        blast_pos = self.position
        radius = 6.5
        max_damage = 140

        # 1. Damage musuh di sekitar
        from game.enemies import Enemy
        for enemy in list(Enemy.all_enemies):
            if enemy.alive:
                dist = (enemy.position - blast_pos).length()
                if dist <= radius:
                    dmg = max_damage * (1.0 - (dist / radius) * 0.5)
                    enemy.take_damage(dmg)

        # 2. Damage pemain jika terlalu dekat
        try:
            from game.player import Player
            if Player.instance and Player.instance.alive:
                p = Player.instance
                dist = (p.position - blast_pos).length()
                if dist <= radius:
                    p_dmg = (max_damage * 0.45) * (1.0 - (dist / radius) * 0.5)
                    p.take_damage(p_dmg, attacker_position=blast_pos)
                    p.shake_camera(0.4)
        except Exception:
            pass

        # 3. Chain reaction ke tong peledak lain di dekatnya
        for other in list(ExplosiveBarrel.all_barrels):
            if other != self and other.alive:
                dist = (other.position - blast_pos).length()
                if dist <= radius:
                    invoke(other.explode, delay=random.uniform(0.1, 0.2))

        if self in ExplosiveBarrel.all_barrels:
            ExplosiveBarrel.all_barrels.remove(self)

        invoke(destroy, self, delay=0.05)

    @classmethod
    def clear_all(cls):
        for b in list(cls.all_barrels):
            b.alive = False
            try:
                destroy(b)
            except Exception:
                pass
        cls.all_barrels.clear()


class Arena:
    """
    Arena pertempuran cyberpunk luas (80x80) dengan:
    - LANTAI DUA (Catwalk Mezzanine keliling) setinggi 3.8 unit.
    - 2 Open-Air RAMP landai yang 100% bisa dinaiki dengan mulus.
    - 2 JUMP PADS NEON yang melontarkan pemain langsung ke Lantai 2.
    - Railing pembatas dan cover tactical.
    """
    def __init__(self, size=80):
        self.size = size
        self.entities = []
        self.jump_pads = []
        self.build_arena()

    def build_arena(self):
        half = self.size / 2

        # 1. Lantai Utama (Kubus tebal solid)
        floor = Entity(
            model='cube',
            collider='box',
            scale=(self.size, 2, self.size),
            color=color.rgb(0.07, 0.08, 0.11),
            position=(0, -1, 0)
        )
        self.entities.append(floor)

        # Garis batas neon luar
        edge_th = 0.5
        edges = [
            Entity(model='cube', scale=(self.size, 0.15, edge_th), position=(0, 0.05, half), color=color.cyan),
            Entity(model='cube', scale=(self.size, 0.15, edge_th), position=(0, 0.05, -half), color=color.cyan),
            Entity(model='cube', scale=(edge_th, 0.15, self.size), position=(half, 0.05, 0), color=color.cyan),
            Entity(model='cube', scale=(edge_th, 0.15, self.size), position=(-half, 0.05, 0), color=color.cyan),
        ]
        self.entities.extend(edges)

        # Tactical Floor Grid (Garis kisi taktis cyberpunk halus di lantai)
        grid_col = color.rgb(0.10, 0.14, 0.20)
        offsets = [-20, -10, 10, 20]
        for offset in offsets:
            grid_x = Entity(model='cube', scale=(self.size * 0.95, 0.02, 0.15), position=(0, 0.02, offset), color=grid_col)
            grid_z = Entity(model='cube', scale=(0.15, 0.02, self.size * 0.95), position=(offset, 0.02, 0), color=grid_col)
            self.entities.extend([grid_x, grid_z])

        # Grid Node Glow Intersections
        for gx in offsets:
            for gz in offsets:
                node = Entity(model='cube', scale=(0.35, 0.04, 0.35), position=(gx, 0.025, gz), color=color.rgba(0, 1, 1, 0.8))
                self.entities.append(node)

        # 2. Dinding Luar (Ditinggikan ke 16.0 unit, tebal 2.0 unit untuk mencegah raycast tunneling)
        wall_h = 16.0
        w_th = 2.0
        w_col = color.rgb(0.05, 0.06, 0.08)
        
        wall_north = Entity(model='cube', collider='box', scale=(self.size + w_th*2, wall_h, w_th), position=(0, wall_h / 2, half + w_th / 2), color=w_col)
        wall_south = Entity(model='cube', collider='box', scale=(self.size + w_th*2, wall_h, w_th), position=(0, wall_h / 2, -half - w_th / 2), color=w_col)
        wall_east = Entity(model='cube', collider='box', scale=(w_th, wall_h, self.size + w_th*2), position=(half + w_th / 2, wall_h / 2, 0), color=w_col)
        wall_west = Entity(model='cube', collider='box', scale=(w_th, wall_h, self.size + w_th*2), position=(-half - w_th / 2, wall_h / 2, 0), color=w_col)
        
        # Ceiling bounding box (y=20) to prevent entities escaping arena
        ceiling = Entity(model='cube', collider='box', scale=(self.size + w_th*2, 1.0, self.size + w_th*2), position=(0, 20.0, 0), color=w_col, visible=False)

        self.entities.extend([wall_north, wall_south, wall_east, wall_west, ceiling])

        # Wall Panel Detail
        panel1 = Entity(model='cube', scale=(8, 3, 0.3), position=(-15, 4.5, half + 0.3), color=color.rgb(0.02, 0.02, 0.03))
        panel2 = Entity(model='cube', scale=(8, 3, 0.3), position=(0, 4.5, half + 0.3), color=color.rgb(0.02, 0.02, 0.03))
        panel3 = Entity(model='cube', scale=(8, 3, 0.3), position=(15, 4.5, half + 0.3), color=color.rgb(0.02, 0.02, 0.03))
        self.entities.extend([panel1, panel2, panel3])

        # =====================================================================
        # 3. LANTAI DUA (CATWALK MEZZANINE KETINGGIAN Y = 3.6, PERMUKAAN Y = 3.8)
        # =====================================================================
        cat_y = 3.6
        cat_th = 0.4
        cat_col = color.rgb(0.12, 0.14, 0.18)

        # Balkon Utara & Selatan (60 x 12 unit, permukaan y = 3.8)
        balcony_n = Entity(model='cube', collider='box', scale=(60, cat_th, 12), position=(0, cat_y, 25), color=cat_col)
        balcony_s = Entity(model='cube', collider='box', scale=(60, cat_th, 12), position=(0, cat_y, -25), color=cat_col)

        # Sayap Catwalk Selatan Barat & Timur (Penghubung balkon selatan ke tepi overlooking)
        catwalk_w_stub = Entity(model='cube', collider='box', scale=(8.0, cat_th, 9.0), position=(-24.0, cat_y, -14.5), color=cat_col)
        catwalk_e_stub = Entity(model='cube', collider='box', scale=(8.0, cat_th, 9.0), position=(24.0, cat_y, -14.5), color=cat_col)

        # Strip neon tepi dalam catwalk
        neon_n = Entity(model='cube', scale=(60, 0.1, 0.3), position=(0, cat_y + 0.25, 19), color=color.cyan)
        neon_s = Entity(model='cube', scale=(60, 0.1, 0.3), position=(0, cat_y + 0.25, -19), color=color.cyan)
        neon_w_stub = Entity(model='cube', scale=(0.3, 0.1, 9.0), position=(-20.0, cat_y + 0.25, -14.5), color=color.magenta)
        neon_e_stub = Entity(model='cube', scale=(0.3, 0.1, 9.0), position=(20.0, cat_y + 0.25, -14.5), color=color.magenta)

        self.entities.extend([
            balcony_n, balcony_s, catwalk_w_stub, catwalk_e_stub,
            neon_n, neon_s, neon_w_stub, neon_e_stub
        ])

        # Railing / Pagar Pengaman Rendah Lantai 2 dengan Bukaan Pintu Sempurna
        rail_col = color.rgb(0.18, 0.22, 0.28)
        railings = [
            # Railing Balkon Utara (Bukaan terbuka untuk Tangga Grand Barat, Sky-Stair Utara, dan Tangga Grand Timur)
            Entity(model='cube', collider='box', scale=(17.5, 0.85, 0.25), position=(-11.75, cat_y + 0.65, 19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(17.5, 0.85, 0.25), position=(11.75, cat_y + 0.65, 19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(2.5, 0.85, 0.25), position=(-28.75, cat_y + 0.65, 19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(2.5, 0.85, 0.25), position=(28.75, cat_y + 0.65, 19.1), color=rail_col),

            # Railing Balkon Selatan (Bukaan terbuka di tengah x: -3..+3 untuk Sky-Stair Selatan)
            Entity(model='cube', collider='box', scale=(17.0, 0.85, 0.25), position=(-11.5, cat_y + 0.65, -19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(17.0, 0.85, 0.25), position=(11.5, cat_y + 0.65, -19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(2.0, 0.85, 0.25), position=(-29.0, cat_y + 0.65, -19.1), color=rail_col),
            Entity(model='cube', collider='box', scale=(2.0, 0.85, 0.25), position=(29.0, cat_y + 0.65, -19.1), color=rail_col),

            # Railing Sayap Selatan Barat (x = -24)
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 9.0), position=(-20.0, cat_y + 0.65, -14.5), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 9.0), position=(-28.0, cat_y + 0.65, -14.5), color=rail_col),
            Entity(model='cube', collider='box', scale=(8.0, 0.85, 0.25), position=(-24.0, cat_y + 0.65, -10.0), color=rail_col),

            # Railing Sayap Selatan Timur (x = +24)
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 9.0), position=(20.0, cat_y + 0.65, -14.5), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 9.0), position=(28.0, cat_y + 0.65, -14.5), color=rail_col),
            Entity(model='cube', collider='box', scale=(8.0, 0.85, 0.25), position=(24.0, cat_y + 0.65, -10.0), color=rail_col),
        ]
        self.entities.extend(railings)

        # =====================================================================
        # 3b. TEMBOK TIPIS TAKTIS LANTAI 2 (SNIPER COVER & PEEK WALLS)
        # =====================================================================
        sniper_walls = [
            Entity(model='cube', collider='box', scale=(6.0, 1.30, 0.22), position=(-7.5, cat_y + 0.65, 26.0), color=color.rgb(0.12, 0.14, 0.18)),
            Entity(model='cube', scale=(6.0, 0.08, 0.28), position=(-7.5, cat_y + 1.32, 26.0), color=color.cyan),
            Entity(model='cube', collider='box', scale=(6.0, 1.30, 0.22), position=(7.5, cat_y + 0.65, 26.0), color=color.rgb(0.12, 0.14, 0.18)),
            Entity(model='cube', scale=(6.0, 0.08, 0.28), position=(7.5, cat_y + 1.32, 26.0), color=color.cyan),

            Entity(model='cube', collider='box', scale=(6.0, 1.30, 0.22), position=(-7.5, cat_y + 0.65, -26.0), color=color.rgb(0.12, 0.14, 0.18)),
            Entity(model='cube', scale=(6.0, 0.08, 0.28), position=(-7.5, cat_y + 1.32, -26.0), color=color.magenta),
            Entity(model='cube', collider='box', scale=(6.0, 1.30, 0.22), position=(7.5, cat_y + 0.65, -26.0), color=color.rgb(0.12, 0.14, 0.18)),
            Entity(model='cube', scale=(6.0, 0.08, 0.28), position=(7.5, cat_y + 1.32, -26.0), color=color.magenta),
        ]
        self.entities.extend(sniper_walls)

        # =====================================================================
        # 4. DUAL GRAND STAIRCASES SIMETRIS (LANTAI 1 KE LANTAI 2: BARAT & TIMUR)
        # Tanjakan landai presisi: z: -10.0 (y=0.0) s/d 18.0 (y=3.8), panjang 28 unit
        # =====================================================================
        # TANGGA GRAND BARAT (x = -24.0)
        ramp_west = Entity(
            model='cube',
            collider='box',
            scale=(7.0, 0.35, 28.3),
            position=(-24.0, 1.9, 4.0),
            rotation=(-7.75, 0, 0),
            color=color.rgb(0.15, 0.18, 0.23)
        )
        ramp_west_stripe_l = Entity(model='cube', scale=(0.3, 0.45, 28.3), position=(-27.3, 1.95, 4.0), rotation=(-7.75, 0, 0), color=color.cyan)
        ramp_west_stripe_r = Entity(model='cube', scale=(0.3, 0.45, 28.3), position=(-20.7, 1.95, 4.0), rotation=(-7.75, 0, 0), color=color.cyan)
        west_side_l = Entity(model='cube', collider='box', scale=(0.4, 2.0, 28.3), position=(-27.6, 2.5, 4.0), rotation=(-7.75, 0, 0), visible=False)
        west_side_r = Entity(model='cube', collider='box', scale=(0.4, 2.0, 28.3), position=(-20.4, 2.5, 4.0), rotation=(-7.75, 0, 0), visible=False)

        self.entities.extend([ramp_west, ramp_west_stripe_l, ramp_west_stripe_r, west_side_l, west_side_r])

        for i in range(7):
            z_pct = -0.42 + (i * 0.14)
            step_mark = Entity(
                parent=ramp_west,
                model='cube',
                scale=(6.5/7.0, 0.06/0.35, 0.3/28.3),
                position=(0, 0.5, z_pct),
                color=color.cyan
            )
            self.entities.append(step_mark)

        # TANGGA GRAND TIMUR (x = +24.0)
        ramp_east = Entity(
            model='cube',
            collider='box',
            scale=(7.0, 0.35, 28.3),
            position=(24.0, 1.9, 4.0),
            rotation=(-7.75, 0, 0),
            color=color.rgb(0.15, 0.18, 0.23)
        )
        ramp_east_stripe_l = Entity(model='cube', scale=(0.3, 0.45, 28.3), position=(20.7, 1.95, 4.0), rotation=(-7.75, 0, 0), color=color.magenta)
        ramp_east_stripe_r = Entity(model='cube', scale=(0.3, 0.45, 28.3), position=(27.3, 1.95, 4.0), rotation=(-7.75, 0, 0), color=color.magenta)
        east_side_l = Entity(model='cube', collider='box', scale=(0.4, 2.0, 28.3), position=(20.4, 2.5, 4.0), rotation=(-7.75, 0, 0), visible=False)
        east_side_r = Entity(model='cube', collider='box', scale=(0.4, 2.0, 28.3), position=(27.6, 2.5, 4.0), rotation=(-7.75, 0, 0), visible=False)

        self.entities.extend([ramp_east, ramp_east_stripe_l, ramp_east_stripe_r, east_side_l, east_side_r])

        for i in range(7):
            z_pct = -0.42 + (i * 0.14)
            step_mark = Entity(
                parent=ramp_east,
                model='cube',
                scale=(6.5/7.0, 0.06/0.35, 0.3/28.3),
                position=(0, 0.5, z_pct),
                color=color.magenta
            )
            self.entities.append(step_mark)

        # =====================================================================
        # 4b. LANTAI TIGA: THE APEX CYBER-NEXUS (OCTAGONAL CORE & 4 DIAGONAL SKYWALKS)
        # Ketinggian Y = 7.4, Permukaan Y = 7.6
        # =====================================================================
        cat3_y = 7.4
        cat3_th = 0.4

        # 1. Central Octagonal Nexus Platform (2 Overlapping Cross-Plates at 0 and 45 deg)
        nexus_core_1 = Entity(model='cube', collider='box', scale=(14.0, cat3_th, 14.0), position=(0, cat3_y, 0), color=cat_col)
        nexus_core_2 = Entity(model='cube', collider='box', scale=(14.0, cat3_th, 14.0), position=(0, cat3_y, 0), rotation_y=45, color=cat_col)
        
        # Halo neon dekoratif di tepi Nexus
        nexus_ring = Entity(model='circle', scale=(15.5, 15.5, 15.5), position=(0, cat3_y + 0.22, 0), rotation=(90, 0, 0), color=color.gold)

        # Tactical Apex Reactor Beacon di tengah Nexus
        reactor_column = Entity(model='cube', collider='box', scale=(1.8, 3.2, 1.8), position=(0, cat3_y + 1.6, 0), color=color.rgb(0.08, 0.10, 0.14))
        reactor_core = Entity(parent=reactor_column, model='sphere', scale=(0.55, 0.55, 0.55), position=(0, 0.1, 0), color=color.gold)
        reactor_ring1 = Entity(parent=reactor_column, model='circle', scale=(1.2, 1.2, 1.2), position=(0, 0.1, 0), rotation=(90, 0, 0), color=color.cyan)
        reactor_ring2 = Entity(parent=reactor_column, model='circle', scale=(1.4, 1.4, 1.4), position=(0, 0.1, 0), rotation=(0, 0, 90), color=color.magenta)
        reactor_light = PointLight(parent=reactor_column, position=(0, 1.0, 0), color=color.gold, attenuation=(0.04, 0.04, 0.02))

        # 2. 4 Jembatan Gantung Diagonal 45 Derajat (Diagonal Skywalks)
        bridge_nw = Entity(model='cube', collider='box', scale=(4.4, cat3_th, 14.5), position=(-8.0, cat3_y, 8.0), rotation_y=-45, color=cat_col)
        bridge_ne = Entity(model='cube', collider='box', scale=(4.4, cat3_th, 14.5), position=(8.0, cat3_y, 8.0), rotation_y=45, color=cat_col)
        bridge_sw = Entity(model='cube', collider='box', scale=(4.4, cat3_th, 14.5), position=(-8.0, cat3_y, -8.0), rotation_y=45, color=cat_col)
        bridge_se = Entity(model='cube', collider='box', scale=(4.4, cat3_th, 14.5), position=(8.0, cat3_y, -8.0), rotation_y=-45, color=cat_col)

        # Neon runners di sepanjang sisi skywalk diagonal
        neon_nw_l = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(-6.4, cat3_y + 0.25, 9.6), rotation_y=-45, color=color.gold)
        neon_nw_r = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(-9.6, cat3_y + 0.25, 6.4), rotation_y=-45, color=color.gold)
        neon_ne_l = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(9.6, cat3_y + 0.25, 6.4), rotation_y=45, color=color.gold)
        neon_ne_r = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(6.4, cat3_y + 0.25, 9.6), rotation_y=45, color=color.gold)

        neon_sw_l = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(-9.6, cat3_y + 0.25, -6.4), rotation_y=45, color=color.gold)
        neon_sw_r = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(-6.4, cat3_y + 0.25, -9.6), rotation_y=45, color=color.gold)
        neon_se_l = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(6.4, cat3_y + 0.25, -9.6), rotation_y=-45, color=color.gold)
        neon_se_r = Entity(model='cube', scale=(0.2, 0.1, 14.5), position=(9.6, cat3_y + 0.25, -6.4), rotation_y=-45, color=color.gold)

        # 3. 4 Corner Sniper Vantage Pods (Platform Menara Pengintai Sudut)
        pod_nw = Entity(model='cube', collider='box', scale=(8.5, cat3_th, 8.5), position=(-16.0, cat3_y, 16.0), color=cat_col)
        pod_ne = Entity(model='cube', collider='box', scale=(8.5, cat3_th, 8.5), position=(16.0, cat3_y, 16.0), color=cat_col)
        pod_sw = Entity(model='cube', collider='box', scale=(8.5, cat3_th, 8.5), position=(-16.0, cat3_y, -16.0), color=cat_col)
        pod_se = Entity(model='cube', collider='box', scale=(8.5, cat3_th, 8.5), position=(16.0, cat3_y, -16.0), color=cat_col)

        # Neon trim di tepian tiap Corner Pod
        pod_trims = [
            Entity(model='cube', scale=(8.5, 0.1, 0.25), position=(-16.0, cat3_y + 0.25, 20.25), color=color.cyan),
            Entity(model='cube', scale=(0.25, 0.1, 8.5), position=(-20.25, cat3_y + 0.25, 16.0), color=color.cyan),
            Entity(model='cube', scale=(8.5, 0.1, 0.25), position=(16.0, cat3_y + 0.25, 20.25), color=color.magenta),
            Entity(model='cube', scale=(0.25, 0.1, 8.5), position=(20.25, cat3_y + 0.25, 16.0), color=color.magenta),
            Entity(model='cube', scale=(8.5, 0.1, 0.25), position=(-16.0, cat3_y + 0.25, -20.25), color=color.cyan),
            Entity(model='cube', scale=(0.25, 0.1, 8.5), position=(-20.25, cat3_y + 0.25, -16.0), color=color.cyan),
            Entity(model='cube', scale=(8.5, 0.1, 0.25), position=(16.0, cat3_y + 0.25, -20.25), color=color.magenta),
            Entity(model='cube', scale=(0.25, 0.1, 8.5), position=(20.25, cat3_y + 0.25, -16.0), color=color.magenta),
        ]

        # JumpPad 3 Landing Deck Indicator di Nexus Hub
        jumppad_landing_f3 = Entity(model='circle', scale=(3.0, 3.0, 3.0), position=(0.0, cat3_y + 0.22, 6.5), rotation=(90, 0, 0), color=color.gold)

        # Railing Pengaman Sudut Luar Pods Simetris
        railings_f3 = [
            Entity(model='cube', collider='box', scale=(8.5, 0.85, 0.25), position=(-16.0, cat3_y + 0.65, 20.25), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 8.5), position=(-20.25, cat3_y + 0.65, 16.0), color=rail_col),
            Entity(model='cube', collider='box', scale=(8.5, 0.85, 0.25), position=(-16.0, cat3_y + 0.65, -20.25), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 8.5), position=(-20.25, cat3_y + 0.65, -16.0), color=rail_col),
            Entity(model='cube', collider='box', scale=(8.5, 0.85, 0.25), position=(16.0, cat3_y + 0.65, 20.25), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 8.5), position=(20.25, cat3_y + 0.65, 16.0), color=rail_col),
            Entity(model='cube', collider='box', scale=(8.5, 0.85, 0.25), position=(16.0, cat3_y + 0.65, -20.25), color=rail_col),
            Entity(model='cube', collider='box', scale=(0.25, 0.85, 8.5), position=(20.25, cat3_y + 0.65, -16.0), color=rail_col),
        ]

        # Cyber-Barricades (Cover Khusus Lantai 3 di tiap Corner Pod)
        cyber_barricades = [
            Entity(model='cube', collider='box', scale=(3.5, 1.25, 0.35), position=(-14.5, cat3_y + 0.65, 14.5), rotation_y=-45, color=color.rgb(0.14, 0.16, 0.22)),
            Entity(model='cube', scale=(3.5, 0.08, 0.40), position=(-14.5, cat3_y + 1.28, 14.5), rotation_y=-45, color=color.gold),
            Entity(model='cube', collider='box', scale=(3.5, 1.25, 0.35), position=(14.5, cat3_y + 0.65, 14.5), rotation_y=45, color=color.rgb(0.14, 0.16, 0.22)),
            Entity(model='cube', scale=(3.5, 0.08, 0.40), position=(14.5, cat3_y + 1.28, 14.5), rotation_y=45, color=color.gold),
            Entity(model='cube', collider='box', scale=(3.5, 1.25, 0.35), position=(-14.5, cat3_y + 0.65, -14.5), rotation_y=45, color=color.rgb(0.14, 0.16, 0.22)),
            Entity(model='cube', scale=(3.5, 0.08, 0.40), position=(-14.5, cat3_y + 1.28, -14.5), rotation_y=45, color=color.gold),
            Entity(model='cube', collider='box', scale=(3.5, 1.25, 0.35), position=(14.5, cat3_y + 0.65, -14.5), rotation_y=-45, color=color.rgb(0.14, 0.16, 0.22)),
            Entity(model='cube', scale=(3.5, 0.08, 0.40), position=(14.5, cat3_y + 1.28, -14.5), rotation_y=-45, color=color.gold),
        ]

        # Suspension Cables
        suspension_cables = [
            Entity(model='cube', scale=(0.08, 12.0, 0.08), position=(-16.0, 13.5, 16.0), color=color.rgba(0, 1, 1, 0.4)),
            Entity(model='cube', scale=(0.08, 12.0, 0.08), position=(16.0, 13.5, 16.0), color=color.rgba(1, 0, 1, 0.4)),
            Entity(model='cube', scale=(0.08, 12.0, 0.08), position=(-16.0, 13.5, -16.0), color=color.rgba(0, 1, 1, 0.4)),
            Entity(model='cube', scale=(0.08, 12.0, 0.08), position=(16.0, 13.5, -16.0), color=color.rgba(1, 0, 1, 0.4)),
        ]

        self.entities.extend([
            nexus_core_1, nexus_core_2, nexus_ring,
            reactor_column,
            bridge_nw, bridge_ne, bridge_sw, bridge_se,
            neon_nw_l, neon_nw_r, neon_ne_l, neon_ne_r,
            neon_sw_l, neon_sw_r, neon_se_l, neon_se_r,
            pod_nw, pod_ne, pod_sw, pod_se,
            jumppad_landing_f3
        ])
        self.entities.extend(pod_trims)
        self.entities.extend(railings_f3)
        self.entities.extend(cyber_barricades)
        self.entities.extend(suspension_cables)

        # =====================================================================
        # 4c. DUAL CENTRAL SKY-STAIRS (LANTAI 2 KE LANTAI 3 APEX HUB)
        # Menghubungkan Balkon Mezzanine (y=3.8) langsung ke Hub Inti Lantai 3 (y=7.6)
        # =====================================================================
        # SKY-STAIR UTARA (x = 0.0, z: 19.0 -> 7.0)
        sky_stair_n = Entity(
            model='cube',
            collider='box',
            scale=(6.0, 0.35, 12.6),
            position=(0.0, 5.7, 13.0),
            rotation=(17.57, 0, 0),
            color=color.rgb(0.15, 0.18, 0.23)
        )
        sky_stair_n_stripe_l = Entity(model='cube', scale=(0.25, 0.45, 12.6), position=(-2.9, 5.75, 13.0), rotation=(17.57, 0, 0), color=color.gold)
        sky_stair_n_stripe_r = Entity(model='cube', scale=(0.25, 0.45, 12.6), position=(2.9, 5.75, 13.0), rotation=(17.57, 0, 0), color=color.gold)
        sky_n_side_l = Entity(model='cube', collider='box', scale=(0.3, 2.0, 12.6), position=(-3.1, 6.3, 13.0), rotation=(17.57, 0, 0), visible=False)
        sky_n_side_r = Entity(model='cube', collider='box', scale=(0.3, 2.0, 12.6), position=(3.1, 6.3, 13.0), rotation=(17.57, 0, 0), visible=False)

        self.entities.extend([sky_stair_n, sky_stair_n_stripe_l, sky_stair_n_stripe_r, sky_n_side_l, sky_n_side_r])

        for i in range(4):
            z_pct = -0.36 + (i * 0.24)
            step_mark = Entity(
                parent=sky_stair_n,
                model='cube',
                scale=(5.5/6.0, 0.06/0.35, 0.3/12.6),
                position=(0, 0.5, z_pct),
                color=color.gold
            )
            self.entities.append(step_mark)

        # SKY-STAIR SELATAN (x = 0.0, z: -19.0 -> -7.0)
        sky_stair_s = Entity(
            model='cube',
            collider='box',
            scale=(6.0, 0.35, 12.6),
            position=(0.0, 5.7, -13.0),
            rotation=(-17.57, 0, 0),
            color=color.rgb(0.15, 0.18, 0.23)
        )
        sky_stair_s_stripe_l = Entity(model='cube', scale=(0.25, 0.45, 12.6), position=(-2.9, 5.75, -13.0), rotation=(-17.57, 0, 0), color=color.gold)
        sky_stair_s_stripe_r = Entity(model='cube', scale=(0.25, 0.45, 12.6), position=(2.9, 5.75, -13.0), rotation=(-17.57, 0, 0), color=color.gold)
        sky_s_side_l = Entity(model='cube', collider='box', scale=(0.3, 2.0, 12.6), position=(-3.1, 6.3, -13.0), rotation=(-17.57, 0, 0), visible=False)
        sky_s_side_r = Entity(model='cube', collider='box', scale=(0.3, 2.0, 12.6), position=(3.1, 6.3, -13.0), rotation=(-17.57, 0, 0), visible=False)

        self.entities.extend([sky_stair_s, sky_stair_s_stripe_l, sky_stair_s_stripe_r, sky_s_side_l, sky_s_side_r])

        for i in range(4):
            z_pct = -0.36 + (i * 0.24)
            step_mark = Entity(
                parent=sky_stair_s,
                model='cube',
                scale=(5.5/6.0, 0.06/0.35, 0.3/12.6),
                position=(0, 0.5, z_pct),
                color=color.gold
            )
            self.entities.append(step_mark)

        # =====================================================================
        # 5. JUMP PADS NEON (PELONTAR TINGKAT TINGGI DENGAN TARGET POSISI AKURAT)
        # =====================================================================
        # Pad 1 (Barat Daya): Lontar ke Balkon Selatan Lantai 2 (-14, 4.0, -22)
        pad_1 = JumpPad(position=(-14.0, 0.08, -14.0), target_pos=Vec3(-14.0, 4.0, -22.0), pad_color=color.cyan)
        # Pad 2 (Tenggara): Lontar ke Balkon Selatan Lantai 2 (14, 4.0, -22)
        pad_2 = JumpPad(position=(14.0, 0.08, -14.0), target_pos=Vec3(14.0, 4.0, -22.0), pad_color=color.magenta)
        # Pad 3 (Balkon Utara Lt 2): Lontar langsung ke Hub Inti Lantai 3 (0, 7.8, 6.5)
        pad_3 = JumpPad(position=(0.0, 3.88, 23.5), target_pos=Vec3(0.0, 7.8, 6.5), pad_color=color.gold)
        self.jump_pads.extend([pad_1, pad_2, pad_3])
        self.entities.extend([pad_1, pad_2, pad_3])

        # =====================================================================
        # 6. PILAR PENYANGGA LANTAI DUA DENGAN KERAH ENERGI NEON (ARSITEKTURAL BERSIH)
        # =====================================================================
        # Pilar diletakkan tepat di titik perimeter tanpa menghalangi sirkulasi
        pillar_pts = [
            (-20, 19), (20, 19),                # Garis Mezzanine Utara
            (-20, -19), (20, -19),              # Garis Mezzanine Selatan
            (-24, -19), (24, -19),              # Penyangga Sayap Selatan
            (0, 27), (0, -27)                   # Penyangga Luar Balkon
        ]
        for pt in pillar_pts:
            support = Entity(model='cube', collider='box', scale=(1.8, 3.8, 1.8), position=(pt[0], 1.9, pt[1]), color=color.rgb(0.10, 0.12, 0.15))
            support_neon = Entity(model='cube', scale=(0.25, 3.7, 1.9), position=(pt[0], 1.9, pt[1]), color=color.cyan)
            support_ring = Entity(model='cube', scale=(2.0, 0.25, 2.0), position=(pt[0], 2.2, pt[1]), color=color.yellow)
            self.entities.extend([support, support_neon, support_ring])

        # =====================================================================
        # 7. CRATES COVER TAKTIS DI LANTAI 1, LANTAI 2 & LANTAI 3 (TEMPAT PERUNDUK TAKTIS)
        # =====================================================================
        self.cover_crates = []
        # Lantai 1: Ditempatkan di sisi luar & sudut courtyard, menjamin clearance koridor utama
        ground_crates = [
            (-9, -9, 2.0, 1.4, 2.0),
            (-9, 9, 2.0, 1.4, 2.0),
            (9, -9, 2.0, 1.4, 2.0),
            (9, 9, 2.0, 1.4, 2.0),
            (-15, 0, 2.2, 1.4, 2.2),
            (15, 0, 2.2, 1.4, 2.2),
        ]
        for c in ground_crates:
            box = Entity(model='cube', collider='box', scale=(c[2], c[3], c[4]), position=(c[0], c[3] / 2, c[1]), color=color.rgb(0.14, 0.16, 0.20))
            ring = Entity(model='cube', scale=(c[2] * 0.9, 0.1, c[4] * 0.9), position=(c[0], c[3] + 0.05, c[1]), color=color.orange)
            self.entities.extend([box, ring])
            self.cover_crates.append((box, ring, c[0], c[1], c[3]))

        # Lantai 2: Crate cover di sepanjang balkon utara & selatan (merapat ke dinding belakang z=±27)
        upper_crates = [
            (-14, 27, 2.0, 1.3, 1.8),
            (14, 27, 2.0, 1.3, 1.8),
            (-14, -27, 2.0, 1.3, 1.8),
            (14, -27, 2.0, 1.3, 1.8),
        ]
        for c in upper_crates:
            box = Entity(model='cube', collider='box', scale=(c[2], c[3], c[4]), position=(c[0], cat_y + 0.2 + c[3]/2, c[1]), color=color.rgb(0.18, 0.20, 0.26))
            ring = Entity(model='cube', scale=(c[2] * 0.9, 0.1, c[4] * 0.9), position=(c[0], cat_y + 0.2 + c[3] + 0.05, c[1]), color=color.gold)
            self.entities.extend([box, ring])

        # Lantai 3: Cover tactical perunduk di 4 Corner Sniper Vantage Pods
        f3_crates = [
            (-17.0, 17.0, 1.8, 1.3, 1.8),
            (17.0, 17.0, 1.8, 1.3, 1.8),
            (-17.0, -17.0, 1.8, 1.3, 1.8),
            (17.0, -17.0, 1.8, 1.3, 1.8),
        ]
        for c in f3_crates:
            box = Entity(model='cube', collider='box', scale=(c[2], c[3], c[4]), position=(c[0], cat3_y + 0.2 + c[3]/2, c[1]), color=color.rgb(0.18, 0.20, 0.26))
            ring = Entity(model='cube', scale=(c[2] * 0.9, 0.1, c[4] * 0.9), position=(c[0], cat3_y + 0.2 + c[3] + 0.05, c[1]), color=color.cyan)
            self.entities.extend([box, ring])

        # =====================================================================
        # 8. LIGHTING CYBERPUNK
        # =====================================================================
        ambient = AmbientLight(color=color.rgb(0.30, 0.33, 0.42))
        self.entities.append(ambient)

        light_key = PointLight(position=(15, 14, 10), color=color.cyan)
        light_key.attenuation = (0.005, 0.005, 0.002)
        self.entities.append(light_key)

        light_fill = PointLight(position=(-15, 8, -10), color=color.rgb(0.6, 0.3, 0.6))
        light_fill.attenuation = (0.012, 0.012, 0.006)
        self.entities.append(light_fill)

        light_north = PointLight(position=(0, 6, 24), color=color.magenta)
        light_north.attenuation = (0.008, 0.008, 0.004)
        self.entities.append(light_north)

        light_south = PointLight(position=(0, 6, -24), color=color.yellow)
        light_south.attenuation = (0.008, 0.008, 0.004)
        self.entities.append(light_south)
        
        light_rim_e = PointLight(position=(25, 5, 0), color=color.rgba(1.0, 0.6, 0.1, 1.0))
        light_rim_e.attenuation = (0.01, 0.01, 0.005)
        self.entities.append(light_rim_e)

        light_rim_w = PointLight(position=(-25, 5, 0), color=color.rgba(1.0, 0.6, 0.1, 1.0))
        light_rim_w.attenuation = (0.01, 0.01, 0.005)
        self.entities.append(light_rim_w)

        light_skydeck = PointLight(position=(0, 11, 0), color=color.cyan)
        light_skydeck.attenuation = (0.008, 0.008, 0.003)
        self.entities.append(light_skydeck)

    def spawn_barrels(self):
        """Memunculkan tong peledak baru setiap awal wave di lokasi taktis strategis."""
        ExplosiveBarrel.clear_all()
        # Titik taktis lantai 1: Choke-point mulut tangga Grand Barat/Timur & sudut cover
        ground_locs = [
            (-20.5, 0.8, -9.5),  # Mulut bawah tangga Barat (choke point musuh saat mendaki!)
            (20.5, 0.8, -9.5),   # Mulut bawah tangga Timur (choke point musuh saat mendaki!)
            (-7.0, 0.8, -7.0),   # Sudut cover crate tengah Barat
            (7.0, 0.8, 7.0),     # Sudut cover crate tengah Timur
        ]
        # Titik taktis lantai 2: Catwalk mezzanine (dekat pendaratan tangga Grand)
        upper_locs = [
            (-24.0, 4.6, 22.0),  # Balkon Utara dekat pendaratan tangga Barat
            (24.0, 4.6, 22.0),   # Balkon Utara dekat pendaratan tangga Timur
        ]
        # Titik taktis lantai 3: The Apex Cyber-Nexus (Pod Sudut & Mulut Masuk Sky-Stair)
        floor3_locs = [
            (-16.0, 8.4, 16.0),   # NW Corner Sniper Pod (Tactical hazard cover)
            (16.0, 8.4, -16.0),   # SE Corner Sniper Pod (Tactical hazard cover)
            (0.0, 8.4, 7.2),      # Pintu masuk Sky-Stair Utara ke Apex Hub
        ]
        for pos in ground_locs + upper_locs + floor3_locs:
            ExplosiveBarrel(position=Vec3(pos[0], pos[1], pos[2]))

    def check_jump_pads(self, player, *args):
        """Mengecek apakah pemain menginjak jump pad untuk melontarkannya ke lantai atas."""
        if not player or not player.alive:
            return
        for pad in self.jump_pads:
            dist = (pad.position - player.position).length()
            if dist < 2.2 and abs(player.y - pad.y) < 1.6:
                pad.trigger(player)

    def randomize_crates(self):
        """Merandom posisi rintangan/cover lantai 1 di setiap sesi bermain baru agar variatif."""
        for box, ring, bx, bz, h in self.cover_crates:
            ox = random.uniform(-2.2, 2.2)
            oz = random.uniform(-2.2, 2.2)
            rot = random.uniform(-25, 25)
            box.x = bx + ox
            box.z = bz + oz
            box.rotation_y = rot
            ring.x = bx + ox
            ring.z = bz + oz
            ring.rotation_y = rot

    def destroy(self):
        """Menghapus seluruh entitas arena saat reset game."""
        ExplosiveBarrel.clear_all()
        for e in self.entities:
            try:
                destroy(e)
            except Exception:
                pass
        self.entities.clear()
        self.jump_pads.clear()
        self.cover_crates.clear()
