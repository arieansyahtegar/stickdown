import math
import time
import random
from ursina import Entity, color, time as ursina_time, Vec3, invoke, destroy, raycast, Text
from audio.audio_manager import AudioManager
from game.drops import PickupDrop
from game.juice_manager import JuiceManager
from game.collision_manager import CollisionManager

def get_enemy_ground_y(x, z, current_y):
    """
    Menghitung ketinggian tanah yang valid pada koordinat (x, z) secara presisi.
    - Lantai 1: Ground level (y = 0.0)
    - Dual Grand Staircases (Lt 1 -> Lt 2):
      * Barat (x: -28.0 s/d -20.0, z: -10.0 s/d 18.5, slope 0.0 s/d 3.8)
      * Timur (x: 20.0 s/d 28.0, z: -10.0 s/d 18.5, slope 0.0 s/d 3.8)
    - Lantai 2: Catwalk Mezzanine (Balkon Utara/Selatan & Sayap Selatan, y = 3.8)
    - Dual Central Sky-Stairs (Lt 2 -> Lt 3):
      * Utara (abs(x) <= 3.5, z: 7.0 s/d 19.0, slope 3.8 s/d 7.6)
      * Selatan (abs(x) <= 3.5, z: -19.0 s/d -7.0, slope 3.8 s/d 7.6)
    - Lantai 3: Apex Cyber-Nexus (Octagonal Hub, 4 Diagonal Skywalks, 4 Corner Pods, y = 7.6)
    """
    # 1. Cek Dual Central Sky-Stairs (Lantai 2 -> Lantai 3 Apex Hub)
    if abs(x) <= 3.5:
        # Sky-Stair Utara (z: 7.0 s/d 19.0)
        if 7.0 <= z <= 19.0:
            slope_t = (19.0 - z) / 12.0
            stair_y = 3.8 + (slope_t * 3.8)
            if current_y >= 3.0:
                return max(3.8, min(7.6, stair_y))
        # Sky-Stair Selatan (z: -19.0 s/d -7.0)
        elif -19.0 <= z <= -7.0:
            slope_t = (z - (-19.0)) / 12.0
            stair_y = 3.8 + (slope_t * 3.8)
            if current_y >= 3.0:
                return max(3.8, min(7.6, stair_y))

    # 2. Area Lantai 3: Apex Cyber-Nexus (Octagonal Hub, 4 Diagonal Skywalks, 4 Corner Pods)
    on_nexus_hub = (-7.5 <= x <= 7.5 and -7.5 <= z <= 7.5) or (abs(x) + abs(z) <= 10.5)
    
    # 4 Corner Vantage Pods (NW, NE, SW, SE)
    on_corner_nw = (-20.5 <= x <= -11.5) and (11.5 <= z <= 20.5)
    on_corner_ne = (11.5 <= x <= 20.5) and (11.5 <= z <= 20.5)
    on_corner_sw = (-20.5 <= x <= -11.5) and (-20.5 <= z <= -11.5)
    on_corner_se = (11.5 <= x <= 20.5) and (-20.5 <= z <= -11.5)

    # 4 Diagonal Skywalk Corridors (menghubungkan Hub ke 4 Corner Pods)
    on_diag_nw = abs(x + z) <= 3.2 and (-17.0 <= x <= 0) and (0 <= z <= 17.0)
    on_diag_ne = abs(x - z) <= 3.2 and (0 <= x <= 17.0) and (0 <= z <= 17.0)
    on_diag_sw = abs(x - z) <= 3.2 and (-17.0 <= x <= 0) and (-17.0 <= z <= 0)
    on_diag_se = abs(x + z) <= 3.2 and (0 <= x <= 17.0) and (-17.0 <= z <= 0)

    is_over_floor_3 = (on_nexus_hub or on_corner_nw or on_corner_ne or on_corner_sw or on_corner_se or
                       on_diag_nw or on_diag_ne or on_diag_sw or on_diag_se)

    if is_over_floor_3 and current_y >= 5.0:
        return 7.6

    # 3. Cek Dual Grand Staircases Simetris (Lantai 1 -> Lantai 2)
    # Tangga Barat (x: -28.0 s/d -20.0, z: -10.0 s/d 18.5)
    if -28.0 <= x <= -20.0 and -10.0 <= z <= 18.5:
        slope_t = (z - (-10.0)) / 28.0
        stair_y = slope_t * 3.8
        if current_y < 5.0:
            return max(0.0, min(3.8, stair_y))

    # Tangga Timur (x: 20.0 s/d 28.0, z: -10.0 s/d 18.5)
    if 20.0 <= x <= 28.0 and -10.0 <= z <= 18.5:
        slope_t = (z - (-10.0)) / 28.0
        stair_y = slope_t * 3.8
        if current_y < 5.0:
            return max(0.0, min(3.8, stair_y))

    # 4. Cek Lantai Dua (Catwalk Mezzanine)
    # Balkon Utara
    on_north_balcony = (-30.5 <= x <= 30.5) and (18.5 <= z <= 31.5)
    # Balkon Selatan
    on_south_balcony = (-30.5 <= x <= 30.5) and (-31.5 <= z <= -18.5)
    # Sayap Selatan Barat & Timur (z: -19.0 s/d -9.5)
    on_west_stub = (-28.5 <= x <= -19.5) and (-19.0 <= z <= -9.5)
    on_east_stub = (19.5 <= x <= 28.5) and (-19.0 <= z <= -9.5)

    is_over_catwalk = on_north_balcony or on_south_balcony or on_west_stub or on_east_stub

    if is_over_catwalk and current_y >= 2.0:
        return 3.8

    # Default adalah lantai 1 (y = 0.0)
    return 0.0

class Enemy(Entity):
    """
    Karakter Stickman 3D Prosedural dengan 3 Varian Utama yang Dirombak:
    1. RUNNER (Hijau Neon): Bersenjata Pisau, sangat lincah, animasi swing slash jarak dekat.
    2. SKIRMISHER (Kuning Neon): Bersenjata Blaster Jarak Dekat-Menengah, bergerak menyebar (strafe flank) agar tidak ngumpul.
    3. COMMANDER (Merah Neon): Lebih berbahaya, persenjataan Multi-Range (Cannon jauh & Heavy Melee dekat), mampu mengkoordinir stick lain lewat War Rally Aura.
    4. ELITE BOSS (Magenta): Muncul tiap wave ke-3.

    Fitur Tambahan:
    - Navigasi mendaki ramp terbuka ke lantai 2 saat pemain berada di catwalk.
    - Raycast Line-of-Sight untuk tembakan jarak jauh (tidak tembus dinding/lantai).
    - Soft Separation antar musuh agar tidak menumpuk jadi satu model.
    """
    all_enemies = []
    dying_enemies = []

    def __init__(self, player, position=(0, 0, 0), enemy_type='runner', **kwargs):
        super().__init__(
            position=position,
            collider='box',
            **kwargs
        )
        self.player = player
        self.enemy_type = enemy_type
        self.alive = True
        self.walk_cycle = random.uniform(0, 10)
        self.last_attack_time = 0
        self.last_rally_time = time.time() + random.uniform(1.0, 3.0)
        self.is_rallied = False
        self.rally_timer = 0.0

        # Strafe flank offset untuk musuh kuning agar menyebar
        self.strafe_dir = random.choice([-1.0, 1.0])
        self.strafe_timer = time.time() + random.uniform(1.5, 3.5)

        # Konfigurasi berdasarkan tipe musuh
        if enemy_type == 'runner':
            # 1. RUNNER (Hijau Neon): Pisau, cepat, lincah
            self.max_hp = 45
            self.hp = 45
            self.base_speed = 5.4
            self.speed = self.base_speed
            self.damage = 14
            self.attack_cooldown = 0.85
            self.attack_range = 1.7
            self.theme_color = color.lime
            self.scale_mod = 1.0

        elif enemy_type == 'sniper' or enemy_type == 'skirmisher':
            # 2. KUNING (Skirmisher Mid-Range): Range 6-16 unit, menyebar flank
            self.enemy_type = 'skirmisher'
            self.max_hp = 65
            self.hp = 65
            self.base_speed = 3.4
            self.speed = self.base_speed
            self.damage = 13
            self.attack_cooldown = 1.5
            self.attack_range = 16.0
            self.theme_color = color.yellow
            self.scale_mod = 1.05

        elif enemy_type == 'tank' or enemy_type == 'commander':
            # 3. MERAH (Commander): Sangat berbahaya, multi-range, mengkoordinir stick lain
            self.enemy_type = 'commander'
            self.max_hp = 180
            self.hp = 180
            self.base_speed = 2.7
            self.speed = self.base_speed
            self.damage_melee = 32
            self.damage_ranged = 22
            self.damage = self.damage_melee
            self.attack_cooldown = 1.3
            self.attack_range = 2.6
            self.ranged_range = 28.0
            self.theme_color = color.red
            self.scale_mod = 1.45

        elif enemy_type == 'elite':
            # Boss wave
            self.max_hp = 380
            self.hp = 380
            self.base_speed = 2.6
            self.speed = self.base_speed
            self.damage = 38
            self.attack_cooldown = 1.2
            self.attack_range = 2.8
            self.theme_color = color.magenta
            self.scale_mod = 1.85

        self.scale = Vec3(self.scale_mod, self.scale_mod, self.scale_mod)
        self.collider_scale = Vec3(1.2, 2.2, 1.2)
        self.velocity_y = 0.0

        # Bangun Stickman 3D & Senjata uniknya
        self.is_commander = (self.enemy_type == 'commander')
        self.is_boss = (self.enemy_type == 'elite')
        self.is_attacking = False

        # Bangun Stickman 3D & Senjata uniknya
        self.build_stickman()

        Enemy.all_enemies.append(self)

    def build_stickman(self):
        # 0. Leher Cybernetic & Rangka Dasar
        self.neck = Entity(
            parent=self,
            model='cube',
            scale=(0.14, 0.20, 0.14),
            position=(0, 1.45, 0),
            color=color.rgb(0.08, 0.10, 0.14)
        )

        # 1. Kepala (Sphere) dengan Hitbox Headshot
        self.head = Entity(
            parent=self,
            model='sphere',
            scale=(0.55, 0.55, 0.55),
            position=(0, 1.75, 0),
            color=self.theme_color,
            collider='sphere'
        )
        self.head.enemy_owner = self
        self.head.is_head = True

        # 2. Batang Tubuh (Torso)
        self.torso = Entity(
            parent=self,
            model='cube',
            scale=(0.32, 0.90, 0.24),
            position=(0, 1.0, 0),
            color=self.theme_color,
            collider='box'
        )
        self.torso.enemy_owner = self

        # Vertebrae Tulang Belakang Cyberpunk di Punggung
        self.spine1 = Entity(parent=self.torso, model='cube', scale=(0.40, 0.14, 0.14), position=(0, 0.32, -0.48), color=color.rgb(0.06, 0.08, 0.12))
        self.spine2 = Entity(parent=self.torso, model='cube', scale=(0.40, 0.14, 0.14), position=(0, 0.02, -0.48), color=color.rgb(0.06, 0.08, 0.12))
        self.spine3 = Entity(parent=self.torso, model='cube', scale=(0.40, 0.14, 0.14), position=(0, -0.28, -0.48), color=color.rgb(0.06, 0.08, 0.12))
        self.spine_core = Entity(parent=self.torso, model='cube', scale=(0.10, 0.80, 0.08), position=(0, 0.02, -0.52), color=self.theme_color)

        # 3. Lengan Kiri & Kanan
        self.arm_l = Entity(
            parent=self,
            model='cube',
            scale=(0.13, 0.70, 0.13),
            position=(-0.28, 1.15, 0),
            origin=(0, 0.5, 0),
            color=self.theme_color
        )
        self.arm_r = Entity(
            parent=self,
            model='cube',
            scale=(0.13, 0.70, 0.13),
            position=(0.28, 1.15, 0),
            origin=(0, 0.5, 0),
            color=self.theme_color
        )

        # 4. Kaki Kiri & Kanan
        self.leg_l = Entity(
            parent=self,
            model='cube',
            scale=(0.15, 0.80, 0.15),
            position=(-0.14, 0.55, 0),
            origin=(0, 0.5, 0),
            color=self.theme_color
        )
        self.leg_r = Entity(
            parent=self,
            model='cube',
            scale=(0.15, 0.80, 0.15),
            position=(0.14, 0.55, 0),
            origin=(0, 0.5, 0),
            color=self.theme_color
        )

        # =====================================================================
        # KUSTOMISASI MODEL 3D & SENJATA UNIK BER-GLOW TINGGI TIAP VARIAN
        # =====================================================================
        if self.enemy_type == 'runner':
            # --- 1. RUNNER (Agile Cyber-Stalker - Hijau Neon) ---
            # Helm aerodinamis dengan Visor Segitiga Tajam
            self.runner_helmet = Entity(parent=self.head, model='cube', scale=(0.58, 0.32, 0.58), position=(0, 0.12, -0.04), color=color.rgb(0.06, 0.10, 0.08))
            self.visor = Entity(parent=self.head, model='cube', scale=(0.42, 0.16, 0.20), position=(0, 0.04, 0.26), color=color.lime)
            self.visor_slit = Entity(parent=self.visor, model='cube', scale=(0.75, 0.30, 0.25), position=(0, 0, 0.40), color=color.white)
            
            # Ear fins aerodinamis
            self.ear_fin_l = Entity(parent=self.head, model='cube', scale=(0.04, 0.28, 0.18), position=(-0.28, 0.18, -0.10), rotation=(-20, 0, 0), color=color.lime)
            self.ear_fin_r = Entity(parent=self.head, model='cube', scale=(0.04, 0.28, 0.18), position=(0.28, 0.18, -0.10), rotation=(-20, 0, 0), color=color.lime)

            # Pelindung Dada & Lutut Kecepatan
            self.chest_plate = Entity(parent=self.torso, model='cube', scale=(1.12, 0.55, 1.15), position=(0, 0.10, 0.05), color=color.rgb(0.08, 0.14, 0.10))
            self.chest_core = Entity(parent=self.torso, model='sphere', scale=(0.18, 0.18, 0.18), position=(0, 0.12, 0.60), color=color.lime)

            # SENJATA: DUAL PLASMA MANTIS BLADES (Bilah Pedang Plasma Kembar di Kedua Tangan)
            # Lengan Kanan:
            self.knife_root = Entity(parent=self.arm_r, position=(0, -0.65, 0.22), rotation=(80, 0, 0))
            self.knife_handle = Entity(parent=self.knife_root, model='cube', scale=(0.10, 0.28, 0.10), color=color.black)
            self.knife_guard = Entity(parent=self.knife_root, model='cube', scale=(0.35, 0.08, 0.16), position=(0, 0.14, 0), color=color.rgb(0.12, 0.18, 0.14))
            self.knife_blade_bg = Entity(parent=self.knife_root, model='cube', scale=(0.08, 0.88, 0.20), position=(0, 0.50, 0), color=color.rgb(0.04, 0.06, 0.05))
            self.knife_blade = Entity(parent=self.knife_root, model='cube', scale=(0.07, 0.82, 0.18), position=(0, 0.50, 0), color=color.lime)
            self.knife_edge = Entity(parent=self.knife_root, model='cube', scale=(0.08, 0.76, 0.06), position=(0, 0.50, 0.10), color=color.white)

            # Lengan Kiri (Dual Wield Plasma Blade):
            self.blade_l_root = Entity(parent=self.arm_l, position=(0, -0.65, 0.22), rotation=(80, 0, 0))
            self.blade_l_handle = Entity(parent=self.blade_l_root, model='cube', scale=(0.10, 0.28, 0.10), color=color.black)
            self.blade_l_guard = Entity(parent=self.blade_l_root, model='cube', scale=(0.35, 0.08, 0.16), position=(0, 0.14, 0), color=color.rgb(0.12, 0.18, 0.14))
            self.blade_l_bg = Entity(parent=self.blade_l_root, model='cube', scale=(0.08, 0.88, 0.20), position=(0, 0.50, 0), color=color.rgb(0.04, 0.06, 0.05))
            self.blade_l_fg = Entity(parent=self.blade_l_root, model='cube', scale=(0.07, 0.82, 0.18), position=(0, 0.50, 0), color=color.lime)
            self.blade_l_edge = Entity(parent=self.blade_l_root, model='cube', scale=(0.08, 0.76, 0.06), position=(0, 0.50, 0.10), color=color.white)

            # Pose lari agresif
            self.arm_r.rotation_x = -50
            self.arm_r.rotation_z = -20

        elif self.enemy_type == 'skirmisher':
            # --- 2. SKIRMISHER (Tactical Marksman - Kuning Neon) ---
            # Helm Taktis dengan Lensa Optik Siklop
            self.skirm_helmet = Entity(parent=self.head, model='cube', scale=(0.62, 0.38, 0.62), position=(0, 0.14, 0), color=color.rgb(0.12, 0.14, 0.18))
            self.cyclops_lens = Entity(parent=self.head, model='cube', scale=(0.32, 0.12, 0.18), position=(0, 0.08, 0.26), color=color.yellow)
            self.cyclops_pupil = Entity(parent=self.cyclops_lens, model='sphere', scale=(0.35, 0.45, 0.45), position=(0, 0, 0.42), color=color.white)
            
            # Antena Komunikasi di Bahu/Helm Kiri dengan Lampu LED Berkedip
            self.antenna = Entity(parent=self.head, model='cube', scale=(0.04, 0.42, 0.04), position=(-0.26, 0.42, -0.08), color=color.dark_gray)
            self.antenna_led = Entity(parent=self.antenna, model='sphere', scale=(2.2, 0.25, 2.2), position=(0, 0.52, 0), color=color.yellow)

            # Rompi Tempur Garis Bahaya (Hazard Vest)
            self.hazard_vest = Entity(parent=self.torso, model='cube', scale=(1.16, 0.65, 1.20), position=(0, 0.08, 0.04), color=color.rgb(0.15, 0.16, 0.20))
            self.vest_stripe1 = Entity(parent=self.hazard_vest, model='cube', scale=(1.04, 0.14, 1.04), position=(0, 0.15, 0), color=color.yellow)
            self.vest_stripe2 = Entity(parent=self.hazard_vest, model='cube', scale=(1.04, 0.14, 1.04), position=(0, -0.15, 0), color=color.black)

            # SENJATA: HEAVY TWIN-BARRELED PLASMA CARBINE + LASER SIGHT
            self.gun_root = Entity(parent=self.arm_r, position=(0, -0.65, 0.28), rotation=(90, 0, 0))
            self.gun_body_bg = Entity(parent=self.gun_root, model='cube', scale=(0.20, 0.65, 0.24), color=color.rgb(0.04, 0.04, 0.06))
            self.gun_body = Entity(parent=self.gun_root, model='cube', scale=(0.18, 0.58, 0.22), color=color.rgb(0.16, 0.18, 0.22))
            
            # Baterai Kapasitor Energi Kuning di Atas Senjata
            self.gun_battery = Entity(parent=self.gun_root, model='cube', scale=(0.16, 0.28, 0.18), position=(0, 0.08, 0.16), color=color.yellow)
            self.gun_battery_core = Entity(parent=self.gun_battery, model='cube', scale=(0.7, 0.8, 0.7), color=color.white)

            # Laras Ganda (Twin Over-Under Barrels)
            self.barrel_top = Entity(parent=self.gun_root, model='cube', scale=(0.09, 0.48, 0.09), position=(0, 0.44, 0.06), color=color.yellow)
            self.barrel_btm = Entity(parent=self.gun_root, model='cube', scale=(0.09, 0.48, 0.09), position=(0, 0.44, -0.06), color=color.yellow)
            self.muzzle_ring = Entity(parent=self.gun_root, model='circle', scale=(0.15, 0.15, 0.15), position=(0, 0.69, 0.0), rotation=(90, 0, 0), color=color.white)

            # Sinar Laser Pembidik Real-Time (Visible Laser Sight Beam)
            self.laser_sight = Entity(
                parent=self.gun_root,
                model='cube',
                scale=(0.016, 15.0, 0.016),
                position=(0, 7.8, -0.06),
                color=color.rgba(1.0, 0.95, 0.1, 0.45)
            )

            # Stance membidik lurus ke depan
            self.arm_r.rotation_x = -85
            self.arm_r.rotation_z = 0

        elif self.enemy_type == 'commander':
            # --- 3. COMMANDER (Heavy War Titan - Merah Neon) ---
            # Mahkota Tanduk Tempur & Helm Zirah Berat
            self.crest_l = Entity(parent=self.head, model='cube', scale=(0.14, 0.48, 0.18), position=(-0.24, 0.38, 0), rotation=(0, 0, -25), color=color.gold)
            self.crest_r = Entity(parent=self.head, model='cube', scale=(0.14, 0.48, 0.18), position=(0.24, 0.38, 0), rotation=(0, 0, 25), color=color.gold)
            self.comm_visor = Entity(parent=self.head, model='cube', scale=(0.45, 0.15, 0.22), position=(0, 0.05, 0.26), color=color.red)
            self.comm_eye1 = Entity(parent=self.comm_visor, model='cube', scale=(0.20, 0.50, 0.30), position=(-0.14, 0, 0.35), color=color.yellow)
            self.comm_eye2 = Entity(parent=self.comm_visor, model='cube', scale=(0.20, 0.50, 0.30), position=(0.14, 0, 0.35), color=color.yellow)

            # Pelindung Bahu Raksasa (Heavy Spiked Pauldrons)
            self.pauldron_l = Entity(parent=self.arm_l, model='cube', scale=(0.42, 0.34, 0.42), position=(0, 0.08, 0), color=color.rgb(0.18, 0.14, 0.16))
            self.pauldron_l_spike = Entity(parent=self.pauldron_l, model='cube', scale=(0.30, 0.45, 0.30), position=(-0.20, 0.25, 0), rotation=(0, 0, -35), color=color.red)
            self.pauldron_r = Entity(parent=self.arm_r, model='cube', scale=(0.42, 0.34, 0.42), position=(0, 0.08, 0), color=color.rgb(0.18, 0.14, 0.16))
            self.pauldron_r_spike = Entity(parent=self.pauldron_r, model='cube', scale=(0.30, 0.45, 0.30), position=(0.20, 0.25, 0), rotation=(0, 0, 35), color=color.red)

            # Arc Reactor Core di Dada
            self.heavy_chest = Entity(parent=self.torso, model='cube', scale=(1.25, 0.80, 1.35), position=(0, 0.06, 0.08), color=color.rgb(0.14, 0.10, 0.12))
            self.arc_reactor = Entity(parent=self.torso, model='sphere', scale=(0.26, 0.26, 0.26), position=(0, 0.10, 0.70), color=color.red)
            self.arc_ring = Entity(parent=self.torso, model='circle', scale=(0.32, 0.32, 0.32), position=(0, 0.10, 0.72), rotation=(0, 0, 0), color=color.gold)

            # SENJATA: DEVASTATOR HEAVY CANNON + TITAN BAYONET (Dua Tangan)
            self.heavy_root = Entity(parent=self.arm_r, position=(0, -0.65, 0.38), rotation=(80, 0, 0))
            self.heavy_cannon_bg = Entity(parent=self.heavy_root, model='cube', scale=(0.32, 1.35, 0.32), color=color.rgb(0.04, 0.04, 0.06))
            self.heavy_cannon = Entity(parent=self.heavy_root, model='cube', scale=(0.28, 1.25, 0.28), color=color.rgb(0.15, 0.15, 0.18))
            
            # Tiga Cincin Kumparan Panas Bercahaya Merah
            self.heavy_coil1 = Entity(parent=self.heavy_root, model='cube', scale=(0.35, 0.18, 0.35), position=(0, 0.28, 0), color=color.red)
            self.heavy_coil2 = Entity(parent=self.heavy_root, model='cube', scale=(0.35, 0.18, 0.35), position=(0, 0.55, 0), color=color.red)
            self.heavy_coil3 = Entity(parent=self.heavy_root, model='cube', scale=(0.35, 0.18, 0.35), position=(0, 0.82, 0), color=color.red)
            
            # Moncong Meriam Berkelongsong Besar
            self.heavy_muzzle = Entity(parent=self.heavy_root, model='cube', scale=(0.36, 0.24, 0.36), position=(0, 0.95, 0), color=color.dark_gray)
            self.muzzle_core = Entity(parent=self.heavy_muzzle, model='sphere', scale=(0.6, 0.6, 0.6), position=(0, 0.45, 0), color=color.red)

            # Titan Serrated Bayonet Merah
            self.bayonet = Entity(parent=self.heavy_root, model='cube', scale=(0.08, 0.80, 0.32), position=(0, 1.10, -0.22), color=color.light_gray)
            self.bayonet_edge = Entity(parent=self.heavy_root, model='cube', scale=(0.09, 0.75, 0.08), position=(0, 1.10, -0.38), color=color.red)

            # Stance dua tangan
            self.arm_r.rotation_x = -75
            self.arm_l.rotation_x = -65
            self.arm_l.rotation_y = 35

        elif self.enemy_type == 'elite':
            # --- 4. ELITE BOSS (Cyber Overlord - Magenta & Cyan) ---
            # Mahkota 4 Tanduk Hologram
            for rot_z in [-35, -15, 15, 35]:
                Entity(parent=self.head, model='cube', scale=(0.10, 0.48, 0.12), position=(rot_z * 0.008, 0.36, 0), rotation=(0, 0, rot_z), color=color.magenta)

            # Sayap Hologram Energi di Punggung
            self.wing_l = Entity(parent=self.torso, model='cube', scale=(0.06, 1.4, 0.5), position=(-0.40, 0.25, -0.35), rotation=(15, -35, 25), color=color.rgba(1, 0, 1, 0.6))
            self.wing_r = Entity(parent=self.torso, model='cube', scale=(0.06, 1.4, 0.5), position=(0.40, 0.25, -0.35), rotation=(15, 35, -25), color=color.rgba(0, 1, 1, 0.6))

            # SENJATA: DUAL NEON OVERLOAD GREATSWORDS (Magenta & Cyan)
            # Pedang Kanan (Magenta)
            self.knife_root = Entity(parent=self.arm_r, position=(0, -0.65, 0.22), rotation=(80, 0, 0))
            self.blade_r = Entity(parent=self.knife_root, model='cube', scale=(0.09, 1.15, 0.24), position=(0, 0.65, 0), color=color.magenta)
            self.blade_r_edge = Entity(parent=self.knife_root, model='cube', scale=(0.10, 1.05, 0.08), position=(0, 0.65, 0.14), color=color.white)

            # Pedang Kiri (Cyan)
            self.blade_l_root = Entity(parent=self.arm_l, position=(0, -0.65, 0.22), rotation=(80, 0, 0))
            self.blade_l = Entity(parent=self.blade_l_root, model='cube', scale=(0.09, 1.15, 0.24), position=(0, 0.65, 0), color=color.cyan)
            self.blade_l_edge = Entity(parent=self.blade_l_root, model='cube', scale=(0.10, 1.05, 0.08), position=(0, 0.65, 0.14), color=color.white)

            self.arm_r.rotation_x = -55
            self.arm_r.rotation_z = -25
            self.arm_l.rotation_x = -55
            self.arm_l.rotation_z = 25

        # Visual mini-HP Bar di atas kepala
        bar_w = 1.2 if (self.enemy_type == 'commander' or self.enemy_type == 'elite') else 0.85
        self.hp_bg = Entity(parent=self, model='quad', scale=(bar_w, 0.1, 1), position=(0, 2.3, 0), billboard=True, color=color.black66)
        self.hp_fg = Entity(parent=self.hp_bg, model='quad', scale=(1, 1, 1), position=(0, 0, -0.01), color=color.lime)

        # Aggro Indicator ("!" alert floating above head)
        self.has_spotted_player = False
        self.aggro_indicator = Entity(
            parent=self,
            model='quad',
            position=(0, 2.7, 0),
            scale=(0.35, 0.35),
            color=color.red,
            billboard=True,
            enabled=False
        )
        self.aggro_text = Text(
            parent=self.aggro_indicator,
            text='!',
            origin=(0, 0),
            scale=3.5,
            color=color.white,
            billboard=True
        )

    def get_my_ignore_list(self):
        ign = [self]
        if hasattr(self, 'head') and self.head:
            ign.append(self.head)
        if hasattr(self, 'torso') and self.torso:
            ign.append(self.torso)
        return ign

    def trigger_aggro(self):
        """Show red exclamation indicator above head for 1.5 seconds when player spotted."""
        if not self.has_spotted_player:
            self.has_spotted_player = True
            if hasattr(self, 'aggro_indicator') and self.aggro_indicator:
                self.aggro_indicator.enabled = True
                def _hide_aggro():
                    if hasattr(self, 'aggro_indicator') and self.aggro_indicator:
                        self.aggro_indicator.enabled = False
                invoke(_hide_aggro, delay=1.5)

    def update(self):
        if not self.alive or not self.player or not getattr(self.player, 'enabled', True):
            return

        dt = ursina_time.dt
        t = time.time()

        # Update Rally Buff duration
        if self.is_rallied:
            self.rally_timer -= dt
            if self.rally_timer <= 0:
                self.is_rallied = False
                self.speed = self.base_speed
                if self.theme_color != color.red:
                    self._restore_color()

        # Posisi relatif ke pemain
        to_player = self.player.position - self.position
        dist = to_player.length()

        # Menghadap ke arah pemain horizontal
        target_look = Vec3(self.player.x, self.y, self.player.z)
        self.look_at(target_look)

        # Pulsing edges
        if self.enemy_type == 'runner' and hasattr(self, 'knife_edge'):
            _pulse = math.sin(t * 8) * 0.5 + 0.5
            self.knife_edge.color = color.rgb(_pulse * 0.0 + (1 - _pulse) * 1.0, _pulse * 1.0 + (1 - _pulse) * 1.0, _pulse * 0.0 + (1 - _pulse) * 1.0)
        elif self.enemy_type == 'commander' and hasattr(self, 'bayonet_edge'):
            _pulse = math.sin(t * 8) * 0.5 + 0.5
            self.bayonet_edge.color = color.rgb(1.0, _pulse * 1.0, _pulse * 1.0)

        # -----------------------------------------------------------------
        # 1. GRAVITASI & DETEKSI TANAH (ANTI-FLOATING DI LANTAI 2)
        # -----------------------------------------------------------------
        ground_y = get_enemy_ground_y(self.x, self.z, self.y)
        if self.y > ground_y + 0.05:
            # Musuh sedang berada di udara / jatuh / melompat dari catwalk
            self.velocity_y -= 22.0 * dt
            self.y += self.velocity_y * dt
            if self.y <= ground_y:
                self.y = ground_y
                self.velocity_y = 0.0
        elif self.y < ground_y - 0.05:
            self.y = ground_y
            self.velocity_y = 0.0
        else:
            self.velocity_y = 0.0

        # -----------------------------------------------------------------
        # 2. NAVIGASI VERTIKAL (LANTAI 1, LANTAI 2, DAN LANTAI 3)
        # -----------------------------------------------------------------
        player_floor = 3 if self.player.y >= 5.6 else (2 if self.player.y >= 1.9 else 1)
        my_floor = 3 if self.y >= 5.6 else (2 if self.y >= 1.9 else 1)

        # Tentukan titik tujuan gerakan
        target_nav_pos = self.player.position

        if player_floor > my_floor:
            # Pemain berada di lantai yang lebih tinggi dari musuh
            if my_floor == 1:
                # Naik ke Lantai 2 via Grand Stair terdekat (Barat x = -24 atau Timur x = +24)
                stair_x = -24.0 if self.x < 0 else 24.0
                is_on_grand_stair = (abs(self.x - stair_x) <= 4.0) and (-10.5 <= self.z <= 19.0)
                if is_on_grand_stair:
                    target_nav_pos = Vec3(stair_x, 3.8, 22.0)
                else:
                    target_nav_pos = Vec3(stair_x, 0.0, -10.0)
            elif my_floor == 2 and player_floor == 3:
                # Sedang di Lantai 2, pemain di Lantai 3: Naik via Central Sky-Stair terdekat
                stair_z = 19.0 if self.z >= 0 else -19.0
                exit_z = 6.0 if self.z >= 0 else -6.0
                is_on_sky_stair = (abs(self.x) <= 3.5) and (6.5 <= abs(self.z) <= 19.5)
                if is_on_sky_stair:
                    target_nav_pos = Vec3(0.0, 7.6, exit_z)
                else:
                    target_nav_pos = Vec3(0.0, 3.8, stair_z)

        elif player_floor < my_floor:
            # Pemain berada di lantai yang lebih rendah:
            horiz_dist = math.sqrt((self.x - self.player.x)**2 + (self.z - self.player.z)**2)
            if horiz_dist < 10.0:
                # Terjun langsung ke posisi pemain
                target_nav_pos = self.player.position
            else:
                if my_floor == 3:
                    # Turun ke lantai 2 via Central Sky-Stair terdekat
                    exit_z = 19.0 if self.player.z >= 0 else -19.0
                    entry_z = 7.0 if self.player.z >= 0 else -7.0
                    is_on_sky_stair = (abs(self.x) <= 3.5) and (6.5 <= abs(self.z) <= 19.5)
                    if is_on_sky_stair:
                        target_nav_pos = Vec3(0.0, 3.8, exit_z)
                    else:
                        target_nav_pos = Vec3(0.0, 7.6, entry_z)
                else:
                    # Turun ke lantai 1 via Grand Stair terdekat
                    stair_x = -24.0 if self.x < 0 else 24.0
                    is_on_grand_stair = (abs(self.x - stair_x) <= 4.0) and (-10.5 <= self.z <= 19.0)
                    if is_on_grand_stair:
                        target_nav_pos = Vec3(stair_x, 0.0, -10.0)
                    else:
                        target_nav_pos = Vec3(stair_x, 3.8, 19.0)

        # -----------------------------------------------------------------
        # 3. LOGIKA GERAKAN & TAKTIK SESUAI TIPE
        # -----------------------------------------------------------------
        # Trigger aggro indicator on first spotting player (< 35 units)
        if dist < 35.0 and not self.has_spotted_player:
            self.trigger_aggro()

        move_vec = (target_nav_pos - self.position)
        move_dir = Vec3(move_vec.x, 0, move_vec.z).normalized()
        should_move = False

        my_ign = self.get_my_ignore_list()

        # Performance Optimization: Wall steering avoidance only for enemies within 50 units
        if dist <= 50.0:
            steering = CollisionManager.get().get_obstacle_steering(self.position, target_nav_pos, look_ahead=1.5, ignore_list=my_ign)
            if steering.length() > 0:
                move_dir = (move_dir + steering).normalized()

        # Perhitungan pergerakan AI dengan Wall Sliding & Collision Protection
        if self.enemy_type == 'runner':
            # RUNNER: Selalu mendekat secara agresif untuk menebas pisau
            if dist > self.attack_range or (player_floor != my_floor):
                desired = move_dir * self.speed * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.45, ignore_list=my_ign)
                self.position += adjusted
                should_move = True
            else:
                self.perform_knife_slash()

        elif self.enemy_type == 'skirmisher':
            # SKIRMISHER (KUNING): Jaga jarak mid-range (6 - 15 unit) dan strafe agar tidak ngumpul
            if t >= self.strafe_timer:
                self.strafe_timer = t + random.uniform(2.0, 4.0)
                self.strafe_dir = -self.strafe_dir

            strafe_perp = Vec3(-move_dir.z, 0, move_dir.x) * self.strafe_dir

            if dist > 14.0 or (player_floor != my_floor):
                # Maju mendekat jika terlalu jauh
                final_dir = (move_dir * 0.7 + strafe_perp * 0.5).normalized()
                desired = final_dir * self.speed * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.45, ignore_list=my_ign)
                self.position += adjusted
                should_move = True
            elif dist < 5.5:
                # Mundur sedikit jika pemain terlalu dekat
                final_dir = (-move_dir * 0.7 + strafe_perp * 0.5).normalized()
                desired = final_dir * self.speed * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.45, ignore_list=my_ign)
                self.position += adjusted
                should_move = True
            else:
                # Bermanuver menyamping (strafe) di jarak menengah
                desired = strafe_perp * (self.speed * 0.75) * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.45, ignore_list=my_ign)
                self.position += adjusted
                should_move = True

            # Tembak tembakan blaster mid-range (Line of Sight)
            if dist <= self.attack_range:
                self.perform_blaster_attack()

        elif self.enemy_type == 'commander':
            # COMMANDER (MERAH): Koordinir pasukan & Multi-Range
            # Picu War Rally jika cooldown siap
            if t - self.last_rally_time >= 7.5:
                self.perform_commander_rally()

            if dist > self.attack_range or (player_floor != my_floor):
                desired = move_dir * self.speed * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.55, ignore_list=my_ign)
                self.position += adjusted
                should_move = True
                # Tembak plasma cannon jarak jauh saat sedang mengejar jika LoS clear
                if dist <= self.ranged_range:
                    self.perform_heavy_cannon_attack()
            else:
                # Serangan brutal jarak dekat
                self.perform_commander_melee()

        elif self.enemy_type == 'elite':
            # BOSS ELITE
            if dist > self.attack_range:
                desired = move_dir * self.speed * dt
                adjusted = CollisionManager.get().compute_wall_slide(self.position, desired, radius=0.7, ignore_list=my_ign)
                self.position += adjusted
                should_move = True
            else:
                self.perform_knife_slash()

        # -----------------------------------------------------------------
        # 3. SOFT SEPARATION CEPAT (MENCEGAH MUSUH MENUMPUK)
        # -----------------------------------------------------------------
        if dist <= 40.0:
            for other in Enemy.all_enemies:
                if other != self and other.alive:
                    dx = self.x - other.x
                    dz = self.z - other.z
                    if abs(dx) < 1.3 and abs(dz) < 1.3:
                        sq_dist = dx * dx + dz * dz
                        if 0.001 < sq_dist < 1.69: # Jarak kurang dari 1.3 unit
                            actual_dist = math.sqrt(sq_dist)
                            push_mult = (1.3 - actual_dist) * (2.0 / actual_dist) * dt
                            self.x += dx * push_mult
                            self.z += dz * push_mult

        # -----------------------------------------------------------------
        # 4. ANIMASI LIMB SWING
        # -----------------------------------------------------------------
        if should_move:
            self.walk_cycle += dt * 11.5
            angle = math.sin(self.walk_cycle) * 42
            
            self.leg_l.rotation_x = angle
            self.leg_r.rotation_x = -angle

            if self.enemy_type == 'runner':
                # Pisau diangkat siap menikam saat berlari
                self.arm_r.rotation_x = -50 + math.sin(self.walk_cycle) * 15
                self.arm_r.rotation_z = -20
                self.arm_l.rotation_x = -angle * 0.75
            elif self.enemy_type == 'skirmisher':
                # Lengan kanan SELALU terangkat lurus membidik ke depan
                self.arm_r.rotation_x = -85
                self.arm_r.rotation_z = 0
                self.arm_l.rotation_x = -angle * 0.45
            elif self.enemy_type == 'commander':
                # Senapan berat dua tangan
                self.arm_r.rotation_x = -75
                self.arm_l.rotation_x = -65
                self.arm_l.rotation_y = 35
                self.torso.rotation_x = 5
            else:
                self.arm_l.rotation_x = -angle * 0.75
                self.arm_r.rotation_x = angle * 0.75
        else:
            self.leg_l.rotation_x = 0
            self.leg_r.rotation_x = 0
            if self.enemy_type == 'runner':
                self.arm_r.rotation_x = -50
                self.arm_r.rotation_z = -20
                self.arm_l.rotation_x = 5
            elif self.enemy_type == 'skirmisher':
                self.arm_r.rotation_x = -85
                self.arm_r.rotation_z = 0
                self.arm_l.rotation_x = 5
            elif self.enemy_type == 'commander':
                self.arm_r.rotation_x = -75
                self.arm_l.rotation_x = -65
                self.arm_l.rotation_y = 35
                self.torso.rotation_x = 0
            else:
                self.arm_l.rotation_x = 5
                self.arm_r.rotation_x = 5

    # =====================================================================
    # SERANGAN SPESIFIK
    # =====================================================================
    def perform_knife_slash(self):
        """Runner: Tebasan pisau jarak dekat cepat dengan audio slash."""
        now = time.time()
        if now - self.last_attack_time >= self.attack_cooldown:
            self.last_attack_time = now
            AudioManager.get().play_sfx('knife_slash', volume=0.8, pitch=random.uniform(0.9, 1.2))

            # Animasi ayunan tebasan pisau (slashing swing)
            self.arm_r.rotation_x = -70
            self.arm_r.rotation_z = -40
            invoke(setattr, self.arm_r, 'rotation_x', 20, delay=0.12)
            invoke(setattr, self.arm_r, 'rotation_z', 40, delay=0.12)
            invoke(setattr, self.arm_r, 'rotation_x', 0, delay=0.25)
            invoke(setattr, self.arm_r, 'rotation_z', 0, delay=0.25)

            # Cek damage ke pemain jika masih dalam jangkauan
            if (self.player.position - self.position).length() <= (self.attack_range + 0.5):
                self.player.take_damage(self.damage, attacker_position=self.position)

    def perform_blaster_attack(self):
        """Skirmisher (Kuning): Tembakan blaster mid-range dengan pengecekan Line-of-Sight."""
        now = time.time()
        if now - self.last_attack_time >= self.attack_cooldown:
            self.last_attack_time = now

            # Pengecekan Line-of-Sight (tidak tembus dinding/lantai/pilar)
            eye_pos = self.position + Vec3(0, 1.6, 0)
            target_pos = self.player.position + Vec3(0, 1.0, 0)
            dir_to_player = (target_pos - eye_pos).normalized()
            total_dist = (target_pos - eye_pos).length()

            los_hit = raycast(
                origin=eye_pos,
                direction=dir_to_player,
                distance=total_dist + 0.5,
                ignore=[self, self.head, self.torso]
            )

            # Jika ray mengenai pemain atau tidak terhalang rintangan solid
            if los_hit.hit and los_hit.entity == self.player or not los_hit.hit:
                AudioManager.get().play_sfx('pistol_shot', volume=0.45, pitch=1.6)

                # Visual tracer laser kuning
                tracer = Entity(
                    model='cube',
                    scale=(0.04, 0.04, total_dist),
                    position=eye_pos,
                    color=color.yellow
                )
                tracer.look_at(target_pos)
                invoke(destroy, tracer, delay=0.07)

                # Peluang kena 75%
                if random.random() < 0.75:
                    self.player.take_damage(self.damage, attacker_position=self.position)

    def perform_heavy_cannon_attack(self):
        """Commander (Merah): Tembakan Plasma Cannon Jarak Jauh."""
        now = time.time()
        if now - self.last_attack_time >= 2.0:
            self.last_attack_time = now

            eye_pos = self.position + Vec3(0, 1.8, 0)
            target_pos = self.player.position + Vec3(0, 1.0, 0)
            dir_to_player = (target_pos - eye_pos).normalized()
            total_dist = (target_pos - eye_pos).length()

            los_hit = raycast(
                origin=eye_pos,
                direction=dir_to_player,
                distance=total_dist + 0.5,
                ignore=[self, self.head, self.torso]
            )

            # Hanya tembak jika ada line-of-sight
            if los_hit.hit and los_hit.entity == self.player or not los_hit.hit:
                AudioManager.get().play_sfx('shotgun_shot', volume=0.6, pitch=1.4)

                # Tracer plasma merah tebal
                tracer = Entity(
                    model='cube',
                    scale=(0.08, 0.08, total_dist),
                    position=eye_pos,
                    color=color.red
                )
                tracer.look_at(target_pos)
                invoke(destroy, tracer, delay=0.09)

                if random.random() < 0.80:
                    self.player.take_damage(self.damage_ranged, attacker_position=self.position)

    def perform_commander_melee(self):
        """Commander (Merah): Pukulan bayonet brutal berdamage tinggi."""
        now = time.time()
        if now - self.last_attack_time >= self.attack_cooldown:
            self.last_attack_time = now
            AudioManager.get().play_sfx('knife_slash', volume=1.0, pitch=0.7)

            self.arm_r.rotation_x = -80
            invoke(setattr, self.arm_r, 'rotation_x', 30, delay=0.15)
            invoke(setattr, self.arm_r, 'rotation_x', 0, delay=0.3)

            if (self.player.position - self.position).length() <= (self.attack_range + 0.6):
                self.player.take_damage(self.damage_melee, attacker_position=self.position)

    def perform_commander_rally(self):
        """Commander Kemampuan Khusus: Mengkoordinir & mem-buff pasukan stickman di sekitar."""
        self.last_rally_time = time.time()
        AudioManager.get().play_sfx('commander_rally', volume=0.9)

        # Efek visual gelombang cincin aura merah meluas
        ring = Entity(
            model='circle',
            scale=(1.0, 1.0, 1.0),
            position=self.position + Vec3(0, 0.2, 0),
            rotation=(90, 0, 0),
            color=color.red
        )
        ring.animate_scale(Vec3(28, 28, 28), duration=0.6)
        ring.animate_color(color.rgba(1, 0, 0, 0), duration=0.6)
        invoke(destroy, ring, delay=0.65)

        # Berikan buff kecepatan kepada semua musuh kawan dalam radius 22 unit
        for enemy in Enemy.all_enemies:
            if enemy != self and enemy.alive:
                dist = (enemy.position - self.position).length()
                if dist <= 22.0:
                    enemy.apply_rally_buff(duration=4.5)

    def apply_rally_buff(self, duration=4.5):
        """Menerima buff komando dari Merah: kecepatan naik +30%."""
        self.is_rallied = True
        self.rally_timer = duration
        self.speed = self.base_speed * 1.30
        for part in [self.head, self.torso, self.arm_l, self.arm_r]:
            part.color = color.gold

    # =====================================================================
    # SISTEM DAMAGE & KEMATIAN
    # =====================================================================
    def take_damage(self, amount, hit_point=None, is_headshot=False):
        if not self.alive:
            return

        self._last_killed_by_headshot = bool(is_headshot)
        self.hp -= amount
        AudioManager.get().play_sfx('hit_marker', volume=0.6)

        # Update HP Bar
        hp_ratio = max(0.0, self.hp / self.max_hp)
        self.hp_fg.scale_x = hp_ratio
        if hp_ratio > 0.5:
            self.hp_fg.color = color.lime
        elif hp_ratio > 0.25:
            self.hp_fg.color = color.yellow
        else:
            self.hp_fg.color = color.red

        self.flash_white()

        # Stagger fisik knockback
        if self.player:
            away_dir = (self.position - self.player.position).normalized()
            knockback_dist = 1.0 if is_headshot else 0.6
            self.position += Vec3(away_dir.x, 0, away_dir.z) * knockback_dist
            
            head_snap = -60 if is_headshot else -40
            self.head.rotation_x = head_snap
            self.arm_l.rotation_z = 45
            self.arm_r.rotation_z = -45
            
            def _reset_stagger():
                if getattr(self, 'alive', False):
                    if hasattr(self, 'head') and self.head: self.head.rotation_x = 0
                    if hasattr(self, 'arm_l') and self.arm_l: self.arm_l.rotation_z = 0
                    if hasattr(self, 'arm_r') and self.arm_r: self.arm_r.rotation_z = 0
            invoke(_reset_stagger, delay=0.2)
            
            if is_headshot:
                spark = Entity(
                    model='sphere', 
                    color=color.yellow, 
                    scale=0.3, 
                    position=self.head.world_position
                )
                spark.animate_scale(Vec3(0.6, 0.6, 0.6), duration=0.2)
                spark.animate_color(color.rgba(1, 1, 0, 0), duration=0.2)
                invoke(destroy, spark, delay=0.2)

        if self.hp <= 0:
            self.die()

    def flash_white(self):
        # Instant pure white damage indicator flash for 0.05s
        for part in [self.head, self.torso, self.arm_l, self.arm_r, self.leg_l, self.leg_r]:
            if part:
                part.color = color.white
        invoke(self._restore_color, delay=0.05)

    def _restore_color(self):
        if not self.alive:
            return
        current_col = color.gold if self.is_rallied else self.theme_color
        for part in [self.head, self.torso, self.arm_l, self.arm_r, self.leg_l, self.leg_r]:
            if part:
                part.color = current_col

    def _death_color_sequence(self):
        parts = [self.head, self.torso, self.arm_l, self.arm_r, self.leg_l, self.leg_r]
        for p in parts:
            if p:
                p.color = color.white
        
        def set_red():
            try:
                for p in parts:
                    if p: p.color = color.red
            except Exception:
                pass
        
        def set_gray():
            try:
                for p in parts:
                    if p: p.animate_color(color.rgb(0.3, 0.3, 0.3), duration=0.3)
            except Exception:
                pass
        
        invoke(set_red, delay=0.08)
        invoke(set_gray, delay=0.22)

    def die(self):
        if not self.alive:
            return
        self.alive = False
        self.collider = None
        if hasattr(self, 'head') and self.head:
            self.head.collider = None
        if hasattr(self, 'torso') and self.torso:
            self.torso.collider = None
        if hasattr(self, 'aggro_indicator') and self.aggro_indicator:
            self.aggro_indicator.enabled = False

        AudioManager.get().play_sfx('enemy_die', volume=0.75)

        if self.player:
            self.player.kills += 1
            kill_bonus = 150 if self.enemy_type == 'elite' else (80 if self.enemy_type == 'commander' else 40)
            self.player.score += kill_bonus
            is_hs = getattr(self, '_last_killed_by_headshot', False)
            if hasattr(self.player, 'hud') and self.player.hud:
                self.player.hud.show_kill_notification(self.enemy_type, kill_bonus, is_headshot=is_hs)

        # Drop item
        drop_pos = Vec3(self.x, self.y + 0.3, self.z)
        if self.enemy_type == 'elite':
            PickupDrop(position=drop_pos, drop_type='medkit')
            PickupDrop(position=drop_pos + Vec3(1, 0, 0), drop_type='ammo')
        elif self.enemy_type == 'commander':
            if random.random() < 0.75:
                PickupDrop(position=drop_pos, drop_type='medkit')
            else:
                PickupDrop(position=drop_pos, drop_type='ammo')
        else:
            roll = random.random()
            if roll < 0.38:
                PickupDrop(position=drop_pos, drop_type='medkit')
            elif roll < 0.85:
                PickupDrop(position=drop_pos, drop_type='ammo')

        if self in Enemy.all_enemies:
            Enemy.all_enemies.remove(self)
        if self not in Enemy.dying_enemies:
            Enemy.dying_enemies.append(self)

        # Procedural Blood / Energy Splatter Spheres (5-8 expanding red spheres)
        death_loc = self.world_position + Vec3(0, 1.0, 0)
        for _ in range(random.randint(6, 9)):
            splatter = Entity(
                model='sphere',
                position=death_loc,
                scale=random.uniform(0.12, 0.22),
                color=color.red
            )
            # Scatter velocity
            s_vel = Vec3(
                random.uniform(-2.5, 2.5),
                random.uniform(1.0, 3.5),
                random.uniform(-2.5, 2.5)
            )
            splatter.animate_position(death_loc + s_vel, duration=0.35)
            splatter.animate_scale(0.02, duration=0.35)
            splatter.animate_color(color.rgba(0.8, 0, 0, 0), duration=0.35)
            invoke(destroy, splatter, delay=0.38)

        # Procedural Death Ragdoll & Limb Detachment Impulse
        if self.player:
            away_dir = (self.position - self.player.position).normalized()
        else:
            away_dir = Vec3(0, 0, 1)

        # Torso upward and backward impulse
        fly_target = self.position + Vec3(away_dir.x * 2.8, 1.4, away_dir.z * 2.8)
        self.animate_position(fly_target, duration=0.5)
        self.animate_rotation(Vec3(random.uniform(80, 120), self.rotation_y + random.uniform(-90, 90), random.uniform(-45, 45)), duration=0.5)

        # Detach & scatter limbs
        for limb in [self.arm_l, self.arm_r, self.leg_l, self.leg_r]:
            if limb:
                limb.animate_rotation(Vec3(random.uniform(-100, 100), random.uniform(-100, 100), random.uniform(-100, 100)), duration=0.45)
                limb.animate_position(limb.position + Vec3(random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.2), random.uniform(-0.4, 0.4)), duration=0.45)

        self._death_color_sequence()
        invoke(self.cleanup, delay=0.8)

    def cleanup(self):
        if self in Enemy.dying_enemies:
            try:
                Enemy.dying_enemies.remove(self)
            except Exception:
                pass
        try:
            destroy(self)
        except Exception:
            pass

    @classmethod
    def clear_all(cls):
        for e in list(cls.all_enemies):
            e.cleanup()
        cls.all_enemies.clear()
        for e in list(cls.dying_enemies):
            e.cleanup()
        cls.dying_enemies.clear()
