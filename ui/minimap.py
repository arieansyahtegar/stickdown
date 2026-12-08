"""
=============================================================================
STICKDOWN — Multi-Layer Tactical Radar / Minimap
Cyberpunk Head-Up Display Component
Zero External Assets — All procedural Ursina primitives and math.
=============================================================================
"""

import math
import time
from ursina import Entity, Text, color, Vec2, Vec3, Mesh, destroy

class Minimap:
    """
    Minimap Taktis Multi-Layer STICKDOWN:
    - Menampilkan orientasi dan posisi pemain secara real-time.
    - Multi-Layer Floor Badge: [LT 1 - GROUND], [LT 2 - CATWALK], [LT 3 - SKY-DECK].
    - Blip Musuh Biasa: Hijau (Runner) dan Kuning (Skirmisher).
    - Musuh yang Sedang Menyerang (Attacking / Aggro): Berdenyut merah terang (pulsing threat alert).
    - Musuh Kuat (Commander & Elite Boss): Ikon Diamond merah-oranye / magenta dengan radar flare.
    - Indikator Elevasi Musuh:
        ▲ : Musuh di lantai lebih tinggi dari pemain
        ▼ : Musuh di lantai lebih rendah dari pemain
        ● : Musuh di lantai yang sama dengan pemain
    - Titik Taktis: Lootbox (Kuning) dan Jump Pad (Cyan).
    - Radar Sweep Beam berputar halus 360 derajat.
    - Menggunakan entity pooling (zero memory allocation di update loop).
    """

    FLOOR_HEIGHT_LT1 = 2.0
    FLOOR_HEIGHT_LT2 = 5.8

    def __init__(self, parent_ui=None, position=(0.70, 0.25), radius=0.105):
        self.radius = radius
        self.arena_world_size = 40.0  # Arena bounds -40 .. +40
        self.root = Entity(parent=parent_ui, position=position, enabled=True)

        # 1. Panel Belakang Dark Cyberpunk Glass
        self.bg = Entity(
            parent=self.root,
            model='circle',
            scale=self.radius * 2.14,
            color=color.rgba(0.02, 0.04, 0.07, 0.82),
            z=0.04
        )

        # 2. Cincin Border Luar Neon Cyan & Lingkaran Rentang (Range Rings)
        self.border_ring = Entity(
            parent=self.root,
            model='circle',
            scale=self.radius * 2.16,
            color=color.rgba(0, 0.9, 1.0, 0.4),
            mode='line',
            thickness=2,
            z=0.03
        )
        self.inner_ring = Entity(
            parent=self.root,
            model='circle',
            scale=self.radius * 1.15,
            color=color.rgba(0, 0.7, 0.9, 0.18),
            mode='line',
            thickness=1,
            z=0.03
        )

        # 3. Salib Bidik Taktis (Crosshairs)
        self.cross_h = Entity(
            parent=self.root,
            model='quad',
            scale=(self.radius * 2.0, 0.0012),
            color=color.rgba(0, 0.9, 1.0, 0.22),
            z=0.025
        )
        self.cross_v = Entity(
            parent=self.root,
            model='quad',
            scale=(0.0012, self.radius * 2.0),
            color=color.rgba(0, 0.9, 1.0, 0.22),
            z=0.025
        )

        # 4. Schematic Blueprint Garis Lantai 2 Mezzanine (Square outline di radar)
        self.schematic_box = Entity(
            parent=self.root,
            model='quad',
            scale=(self.radius * 1.45, self.radius * 1.45),
            color=color.rgba(0, 0.5, 0.8, 0.12),
            mode='line',
            thickness=1,
            z=0.025
        )

        # 5. Radar Sweep Line (Garis Pemindai Berputar)
        self.sweep_pivot = Entity(parent=self.root, position=(0, 0), z=0.02)
        self.sweep_line = Entity(
            parent=self.sweep_pivot,
            model='quad',
            scale=(0.0014, self.radius),
            origin=(0, -0.5),
            position=(0, 0),
            color=color.rgba(0, 1, 1, 0.35)
        )

        # 6. Header Badge & Floor Elevation Text
        self.header_title = Text(
            parent=self.root,
            text="TACTICAL RADAR",
            origin=(0, -0.5),
            position=(0, self.radius + 0.042),
            scale=0.85,
            color=color.cyan
        )
        self.floor_badge = Text(
            parent=self.root,
            text="[ LT 1 - GROUND ]",
            origin=(0, 0.5),
            position=(0, -self.radius - 0.015),
            scale=0.82,
            color=color.yellow
        )

        # 7. Player Marker: Segitiga Panah Berputar sesuai Camera Rotation
        player_arrow_mesh = Mesh(
            vertices=[(0, 0.014, 0), (-0.009, -0.009, 0), (0, -0.004, 0), (0.009, -0.009, 0)],
            triangles=[(0, 1, 2), (0, 2, 3)],
            mode='triangle'
        )
        self.player_marker = Entity(
            parent=self.root,
            model=player_arrow_mesh,
            color=color.cyan,
            scale=(1.2, 1.2, 1.0),
            position=(0, 0, -0.01)
        )
        self.player_pulse = Entity(
            parent=self.root,
            model='circle',
            scale=0.018,
            color=color.rgba(0, 1, 1, 0.35),
            z=0.0
        )

        # 8. Enemy Blip Pool (35 Blip entities pra-dibuat untuk zero-alloc)
        self.max_blips = 35
        self.blip_pool = []
        for _ in range(self.max_blips):
            # Base icon quad / diamond
            b_icon = Entity(
                parent=self.root,
                model='circle',
                scale=0.011,
                color=color.lime,
                enabled=False,
                z=-0.005
            )
            # Pulse ring for attacking enemies
            b_pulse = Entity(
                parent=b_icon,
                model='circle',
                scale=1.6,
                color=color.rgba(1, 0, 0, 0.5),
                enabled=False,
                z=0.001
            )
            # Elevation arrow label (▲ / ▼ / ●)
            b_elev = Text(
                parent=b_icon,
                text="",
                origin=(0, 0),
                position=(0, 0.012),
                scale=0.75,
                color=color.white,
                enabled=False
            )
            self.blip_pool.append({
                'icon': b_icon,
                'pulse': b_pulse,
                'elev': b_elev
            })

        # 9. POI Blip Pool (Lootbox & Jump Pads - 10 blips)
        self.max_poi = 10
        self.poi_pool = []
        for _ in range(self.max_poi):
            p_icon = Entity(
                parent=self.root,
                model='quad',
                scale=0.008,
                color=color.yellow,
                enabled=False,
                z=-0.004
            )
            self.poi_pool.append(p_icon)

        self.sweep_angle = 0.0

    def get_floor_name(self, y_pos):
        if y_pos < self.FLOOR_HEIGHT_LT1:
            return 1, "[ LT 1 - GROUND ]"
        elif y_pos < self.FLOOR_HEIGHT_LT2:
            return 2, "[ LT 2 - CATWALK ]"
        else:
            return 3, "[ LT 3 - SKY-DECK ]"

    def world_to_radar(self, world_x, world_z):
        """Konversi koordinat 3D arena (-40..40) ke koordinat 2D radar (-radius..radius)."""
        nx = max(-1.0, min(1.0, world_x / self.arena_world_size))
        nz = max(-1.0, min(1.0, world_z / self.arena_world_size))
        rx = nx * (self.radius * 0.90)
        rz = nz * (self.radius * 0.90)
        dist = math.sqrt(rx * rx + rz * rz)
        if dist > self.radius * 0.94:
            scale = (self.radius * 0.94) / dist
            rx *= scale
            rz *= scale
        return rx, rz

    def update(self, player, enemies=None, lootboxes=None, jump_pads=None):
        if not self.root.enabled:
            return

        # 1. Animasi Sweep Beam Berputar
        from ursina import time as ursina_time
        dt = getattr(ursina_time, 'dt', 0.016)
        self.sweep_angle = (self.sweep_angle - 140.0 * dt) % 360.0
        self.sweep_pivot.rotation_z = self.sweep_angle

        # 2. Player Position & Orientation
        if player and hasattr(player, 'position'):
            px, pz = self.world_to_radar(player.x, player.z)
            self.player_marker.position = (px, pz, -0.01)
            self.player_pulse.position = (px, pz, 0.0)

            # Player Facing Angle: -rotation_y
            rot_y = getattr(player, 'rotation_y', 0.0)
            self.player_marker.rotation_z = -rot_y

            # Player Pulse Animation
            t = time.time() * 4.0
            p_scale = 0.016 + 0.005 * math.sin(t)
            self.player_pulse.scale = p_scale

            # Update Floor Badge
            p_floor, p_floor_str = self.get_floor_name(player.y)
            self.floor_badge.text = p_floor_str
            if p_floor == 1:
                self.floor_badge.color = color.cyan
            elif p_floor == 2:
                self.floor_badge.color = color.yellow
            else:
                self.floor_badge.color = color.magenta
        else:
            p_floor = 1

        # 3. Update Enemy Blips
        blip_idx = 0
        if enemies:
            now = time.time()
            for enemy in enemies:
                if not getattr(enemy, 'alive', False):
                    continue
                if blip_idx >= self.max_blips:
                    break

                ex, ez = self.world_to_radar(enemy.x, enemy.z)
                e_floor, _ = self.get_floor_name(enemy.y)
                is_attacker = getattr(enemy, 'is_attacking', False) or (now - getattr(enemy, 'last_attack_time', 0) < 0.8)
                is_boss = getattr(enemy, 'is_boss', False)
                is_commander = getattr(enemy, 'is_commander', False)

                blip_entry = self.blip_pool[blip_idx]
                icon = blip_entry['icon']
                pulse = blip_entry['pulse']
                elev = blip_entry['elev']

                icon.position = (ex, ez, -0.005)
                icon.enabled = True

                # Tentukan Tipe Ikon & Warna
                if is_boss:
                    icon.model = 'quad'
                    icon.rotation_z = 45
                    icon.scale = 0.018
                    icon.color = color.magenta
                elif is_commander:
                    icon.model = 'quad'
                    icon.rotation_z = 45
                    icon.scale = 0.015
                    icon.color = color.red
                else:
                    icon.model = 'circle'
                    icon.rotation_z = 0
                    icon.scale = 0.010
                    e_type = getattr(enemy, 'enemy_type', 'runner')
                    if e_type == 'skirmisher' or e_type == 'sniper':
                        icon.color = color.yellow
                    else:
                        icon.color = color.lime

                # Pulsing Threat Alert saat Menyerang
                if is_attacker:
                    pulse.enabled = True
                    pulse_val = 1.6 + 0.6 * math.sin(now * 16.0)
                    pulse.scale = pulse_val
                    pulse.color = color.rgba(1.0, 0.1, 0.1, 0.75)
                    icon.color = color.red
                else:
                    pulse.enabled = False

                # Elevation Indicator
                if e_floor > p_floor:
                    elev.enabled = True
                    elev.text = "^"
                    elev.color = color.cyan
                elif e_floor < p_floor:
                    elev.enabled = True
                    elev.text = "v"
                    elev.color = color.red
                else:
                    elev.enabled = False

                blip_idx += 1

        # Nonaktifkan blip yang tidak terpakai
        for i in range(blip_idx, self.max_blips):
            b = self.blip_pool[i]
            if b['icon'].enabled:
                b['icon'].enabled = False
                b['pulse'].enabled = False
                b['elev'].enabled = False

        # 4. Update POI (Lootboxes)
        poi_idx = 0
        if lootboxes:
            for box in lootboxes:
                if not getattr(box, 'enabled', True):
                    continue
                if poi_idx >= self.max_poi:
                    break
                bx, bz = self.world_to_radar(box.x, box.z)
                p_icon = self.poi_pool[poi_idx]
                p_icon.position = (bx, bz, -0.004)
                p_icon.color = color.yellow
                p_icon.scale = 0.007
                p_icon.enabled = True
                poi_idx += 1

        for i in range(poi_idx, self.max_poi):
            p = self.poi_pool[i]
            if p.enabled:
                p.enabled = False

    def show(self):
        self.root.enabled = True

    def hide(self):
        self.root.enabled = False

    def destroy(self):
        try:
            destroy(self.root)
        except Exception:
            pass
