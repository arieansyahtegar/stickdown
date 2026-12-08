import random
import time
from ursina import Vec3
from game.enemies import Enemy

class WaveManager:
    """
    Mengatur siklus gelombang musuh (Wave System):
    - Spawn musuh secara bertahap di pinggir arena.
    - Menghitung scaling kesulitan seiring naiknya wave.
    - Menampilkan status interval jeda antar wave.
    - Memunculkan Elite Tank setiap wave ke-3, 6, 9, dst.
    """
    def __init__(self, player, arena_size=50, arena=None):
        self.player = player
        self.arena = arena
        self.arena_size = arena_size
        self.current_wave = 0
        self.wave_in_progress = False
        self.enemies_remaining_to_spawn = 0
        self.spawn_interval = 1.3
        self.last_spawn_time = 0
        self.break_duration = 5.0  # Jeda tepat 5 detik untuk bersiap-siap
        self.break_start_time = 0
        self.is_on_break = False
        self.on_break_start_callback = None
        self.on_break_end_callback = None

    def start_next_wave(self):
        self.current_wave += 1
        self.wave_in_progress = True
        self.is_on_break = False

        if self.on_break_end_callback:
            self.on_break_end_callback()

        # Spawn tong peledak baru setiap awal wave
        if self.arena and hasattr(self.arena, 'spawn_barrels'):
            self.arena.spawn_barrels()

        # Hitung jumlah musuh berimbang: 3 + (wave * 2)
        # Wave 1: 5, Wave 2: 7, Wave 3: 9, Wave 4: 11, Wave 5: 13
        self.enemies_remaining_to_spawn = 3 + (self.current_wave * 2)

        # Interval spawn taktis bergradasi teratur (tidak terlalu cepat membabi buta)
        self.spawn_interval = max(0.9, 1.5 - (self.current_wave * 0.08))

    def update(self):
        now = time.time()

        if self.is_on_break:
            if now - self.break_start_time >= self.break_duration:
                self.start_next_wave()
            return

        if not self.wave_in_progress:
            return

        # Spawn musuh satu per satu sesuai interval
        if self.enemies_remaining_to_spawn > 0:
            if now - self.last_spawn_time >= self.spawn_interval:
                self.last_spawn_time = now
                self.spawn_enemy()
                self.enemies_remaining_to_spawn -= 1
        else:
            # Semua musuh wave ini telah di-spawn, cek apakah semua sudah mati
            active_alive_enemies = [e for e in Enemy.all_enemies if e.alive]
            if len(active_alive_enemies) == 0:
                self.wave_in_progress = False
                self.is_on_break = True
                self.break_start_time = now
                if self.on_break_start_callback:
                    self.on_break_start_callback()
                # Bonus skor saat berhasil menyelesaikan wave
                self.player.score += self.current_wave * 120

    def spawn_enemy(self):
        # 1. Pilihan tipe musuh berimbang sesuai tingkat kesulitan
        if self.current_wave == 1:
            types_pool = ['runner']
        elif self.current_wave == 2:
            types_pool = ['runner', 'runner', 'skirmisher']
        else:
            types_pool = ['runner', 'runner', 'skirmisher', 'skirmisher', 'commander']

        # Boss Elite muncul sebagai musuh pertama di wave kelipatan 3
        if self.current_wave % 3 == 0 and self.enemies_remaining_to_spawn == 1:
            chosen_type = 'elite'
        else:
            chosen_type = random.choice(types_pool)

        # 2. Lokasi spawn: lantai 1, catwalk lantai 2 (Wave 3+), atau skydeck lantai 3 (Wave 4+)
        spawn_on_floor_3 = (self.current_wave >= 4) and (random.random() < 0.20)
        spawn_on_floor_2 = (not spawn_on_floor_3) and (self.current_wave >= 3) and (random.random() < 0.28)

        if spawn_on_floor_3:
            loc = random.choice(['hub', 'nw_pod', 'ne_pod', 'sw_pod', 'se_pod'])
            if loc == 'hub':
                spawn_x = random.uniform(-4.0, 4.0)
                spawn_z = random.uniform(-4.0, 4.0)
            elif loc == 'nw_pod':
                spawn_x = random.uniform(-18.0, -14.0)
                spawn_z = random.uniform(14.0, 18.0)
            elif loc == 'ne_pod':
                spawn_x = random.uniform(14.0, 18.0)
                spawn_z = random.uniform(14.0, 18.0)
            elif loc == 'sw_pod':
                spawn_x = random.uniform(-18.0, -14.0)
                spawn_z = random.uniform(-18.0, -14.0)
            else: # se_pod
                spawn_x = random.uniform(14.0, 18.0)
                spawn_z = random.uniform(-18.0, -14.0)
            spawn_y = 7.6
        elif spawn_on_floor_2:
            spawn_z = random.choice([24.0, -24.0])
            spawn_x = random.uniform(-16.0, 16.0)
            spawn_y = 3.8
        else:
            angle = random.uniform(0, 6.28)
            dist = random.uniform(20, 28)
            spawn_x = math_cos(angle) * dist
            spawn_z = math_sin(angle) * dist
            spawn_y = 0.0

        pos = Vec3(spawn_x, spawn_y, spawn_z)
        # Pastikan musuh tidak spawn tepat di dekat player (< 10 unit)
        if self.player and (pos - self.player.position).length() < 10.0:
            away = (pos - self.player.position).normalized()
            pos += Vec3(away.x, 0, away.z) * 12.0
            pos.y = spawn_y

        Enemy(player=self.player, position=pos, enemy_type=chosen_type)

    def reset(self):
        self.current_wave = 0
        self.wave_in_progress = False
        self.enemies_remaining_to_spawn = 0
        self.is_on_break = False
        Enemy.clear_all()


def math_cos(a):
    import math
    return math.cos(a)

def math_sin(a):
    import math
    return math.sin(a)
