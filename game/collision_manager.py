"""
=============================================================================
STICKDOWN — Collision Manager & Physics Utilities
Ground snapping, wall sliding, ceiling checking, and collision debug view.
Zero External Assets — Ursina Built-in Colliders & Raycasting.
=============================================================================
"""

import math
from ursina import Entity, color, raycast, Vec3, destroy, application

class CollisionManager:
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = CollisionManager()
        return cls._instance

    def __init__(self):
        self.debug_mode = False
        self.debug_entities = []

    def toggle_debug(self):
        """Toggle F3 collision wireframe / visualizer."""
        self.debug_mode = not self.debug_mode
        if not self.debug_mode:
            self.clear_debug()
        return self.debug_mode

    def clear_debug(self):
        """Clear all active debug collider representations."""
        for e in self.debug_entities:
            try:
                destroy(e)
            except Exception:
                pass
        self.debug_entities.clear()

    def snap_to_ground(self, position, ray_len=2.5, ignore_list=None):
        """
        Performs downward raycast from position + Vec3(0, 0.5, 0) downward.
        Returns (is_grounded, ground_y, hit_normal).
        """
        if ignore_list is None:
            ignore_list = []

        hit = raycast(
            origin=position + Vec3(0, 0.5, 0),
            direction=Vec3(0, -1, 0),
            distance=ray_len,
            ignore=ignore_list
        )
        if hit.hit:
            return True, hit.world_point.y, hit.world_normal
        return False, position.y, Vec3(0, 1, 0)

    def check_ceiling(self, position, clearance=2.0, ignore_list=None):
        """
        Checks if ceiling is immediately above head.
        Returns (has_ceiling, ceiling_y).
        """
        if ignore_list is None:
            ignore_list = []

        hit = raycast(
            origin=position,
            direction=Vec3(0, 1, 0),
            distance=clearance,
            ignore=ignore_list
        )
        if hit.hit:
            return True, hit.world_point.y
        return False, 999.0

    def compute_wall_slide(self, current_pos, desired_move, radius=0.6, ignore_list=None):
        """
        Predicts forward collision in desired movement direction.
        If wall hit, projects desired movement along the wall surface normal (sliding).
        Returns adjusted_movement vector.
        """
        if desired_move.length() < 0.0001:
            return desired_move

        if ignore_list is None:
            ignore_list = []

        move_dir = desired_move.normalized()
        move_dist = desired_move.length()

        # Check raycast slightly above feet (waist level)
        check_origin = current_pos + Vec3(0, 0.8, 0)
        hit = raycast(
            origin=check_origin,
            direction=move_dir,
            distance=move_dist + radius,
            ignore=ignore_list
        )

        if hit.hit and hit.world_normal:
            n = hit.world_normal
            # Only treat near-vertical surfaces as walls (dot product with up is small)
            if abs(n.y) < 0.6:
                # Project desired_move onto wall plane: V_slide = V - (V . N) * N
                dot = desired_move.x * n.x + desired_move.z * n.z
                slide_x = desired_move.x - dot * n.x
                slide_z = desired_move.z - dot * n.z
                return Vec3(slide_x, desired_move.y, slide_z)

        return desired_move

    def get_obstacle_steering(self, enemy_pos, target_pos, look_ahead=1.6, ignore_list=None):
        """
        Used by enemy navigation: Raycasts in front to detect walls.
        Returns a deflection force perpendicular to wall normal to slide around corners.
        """
        if ignore_list is None:
            ignore_list = []

        direction = (target_pos - enemy_pos)
        direction.y = 0
        if direction.length() < 0.1:
            return Vec3(0, 0, 0)

        fwd = direction.normalized()
        hit = raycast(
            origin=enemy_pos + Vec3(0, 0.8, 0),
            direction=fwd,
            distance=look_ahead,
            ignore=ignore_list
        )

        if hit.hit and hit.world_normal:
            n = hit.world_normal
            if abs(n.y) < 0.6:
                # Calculate perpendicular vector to normal in horizontal plane
                perp = Vec3(-n.z, 0, n.x).normalized()
                # Choose side closest to target direction
                if perp.dot(fwd) < 0:
                    perp = -perp
                return perp * 1.5

        return Vec3(0, 0, 0)
