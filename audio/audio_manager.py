import os
import math
import wave
import struct
import random
from pathlib import Path
from ursina import Audio, destroy

class AudioManager:
    """
    Mengelola audio game dan men-generate sound effect & musik procedural (.wav)
    secara otomatis. Menggunakan relative path yang kompatibel dengan Ursina Audio loader.
    """
    _instance = None

    def __init__(self, assets_dir=None):
        AudioManager._instance = self
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assets_dir = os.path.join(base_path, 'assets', 'audio')
        os.makedirs(self.assets_dir, exist_ok=True)
        self.ensure_sound_effects()

        self.music_entity = None
        self.sfx_volume = 0.7
        self.music_volume = 0.65
        self._sound_path_cache = {}
        self.current_menu_track_idx = 0
        self.auto_cycle_menu_bgm = True
        self.menu_music_timer = 0.0
        self.menu_track_duration = 32.0

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = AudioManager()
        return cls._instance

    def _generate_wav(self, filename, samples, sample_rate=44100):
        filepath = os.path.join(self.assets_dir, filename)
        if os.path.exists(filepath):
            return filepath

        with wave.open(filepath, 'w') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)

            packed_frames = bytearray()
            for s in samples:
                val = max(-1.0, min(1.0, s))
                int_val = int(val * 32767)
                packed_frames.extend(struct.pack('<h', int_val))
            wav_file.writeframes(packed_frames)
        return filepath

    def ensure_sound_effects(self):
        sr = 44100

        # Version check: upgrade to v4 (Menu Cyberpunk Theme + 4 Dynamic Combat Wave Tracks)
        _music_version_file = os.path.join(self.assets_dir, '.music_v4')
        if not os.path.exists(_music_version_file):
            for old_ver in ['.music_v2', '.music_v3']:
                old_ver_path = os.path.join(self.assets_dir, old_ver)
                if os.path.exists(old_ver_path):
                    try:
                        os.remove(old_ver_path)
                    except Exception:
                        pass
            with open(_music_version_file, 'w') as f:
                f.write('v4')

        # 1. Pistol shot
        pistol_file = os.path.join(self.assets_dir, 'pistol_shot.wav')
        if not os.path.exists(pistol_file):
            samples = []
            dur = 0.18
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-22 * t)
                freq = 420 * math.exp(-25 * t) + 60
                noise = (random.random() * 2 - 1) * 0.4
                sample = (math.sin(2 * math.pi * freq * t) + noise) * env
                samples.append(sample)
            self._generate_wav('pistol_shot.wav', samples, sr)

        # 2. SMG shot
        smg_file = os.path.join(self.assets_dir, 'smg_shot.wav')
        if not os.path.exists(smg_file):
            samples = []
            dur = 0.12
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-35 * t)
                freq = 550 * math.exp(-30 * t) + 90
                noise = (random.random() * 2 - 1) * 0.5
                sample = (math.sin(2 * math.pi * freq * t) * 0.6 + noise * 0.4) * env
                samples.append(sample)
            self._generate_wav('smg_shot.wav', samples, sr)

        # 3. Shotgun shot
        shotgun_file = os.path.join(self.assets_dir, 'shotgun_shot.wav')
        if not os.path.exists(shotgun_file):
            samples = []
            dur = 0.35
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-12 * t)
                freq = 220 * math.exp(-15 * t) + 40
                noise = (random.random() * 2 - 1) * 0.7
                sample = (math.sin(2 * math.pi * freq * t) * 0.5 + noise * 0.5) * env
                samples.append(sample)
            self._generate_wav('shotgun_shot.wav', samples, sr)

        # 3b. High-Powered Sniper Shot (Booming Sub-Bass + Supersonic Crack)
        sniper_file = os.path.join(self.assets_dir, 'sniper_shot.wav')
        if not os.path.exists(sniper_file):
            samples = []
            dur = 0.65
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                # Initial supersonic sharp crack
                crack_env = math.exp(-60 * t)
                crack = (random.random() * 2 - 1) * crack_env * 0.8
                # Heavy sub-bass body thump
                bass_env = math.exp(-9 * t)
                bass_freq = 160 * math.exp(-14 * t) + 35
                bass = math.sin(2 * math.pi * bass_freq * t) * bass_env * 0.9
                # Long echoing industrial reverb tail
                tail_env = math.exp(-4 * t) * (1 - math.exp(-30 * t))
                tail_freq = 110 + 20 * math.sin(2 * math.pi * 12 * t)
                tail = (math.sin(2 * math.pi * tail_freq * t) * 0.3 + (random.random() * 2 - 1) * 0.25) * tail_env * 0.5
                sample = crack * 0.4 + bass * 0.5 + tail * 0.35
                samples.append(sample)
            self._generate_wav('sniper_shot.wav', samples, sr)

        # 4. Reload sound
        reload_file = os.path.join(self.assets_dir, 'reload.wav')
        if not os.path.exists(reload_file):
            samples = []
            dur = 0.4
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                sample = 0
                if 0.05 <= t <= 0.12:
                    dt = t - 0.05
                    sample += math.sin(2 * math.pi * 1200 * dt) * math.exp(-50 * dt)
                if 0.25 <= t <= 0.32:
                    dt = t - 0.25
                    sample += math.sin(2 * math.pi * 1800 * dt) * math.exp(-60 * dt)
                samples.append(sample * 0.8)
            self._generate_wav('reload.wav', samples, sr)

        # 5. Hit marker
        hit_file = os.path.join(self.assets_dir, 'hit_marker.wav')
        if not os.path.exists(hit_file):
            samples = []
            dur = 0.07
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-40 * t)
                sample = math.sin(2 * math.pi * 1600 * t) * env
                samples.append(sample * 0.6)
            self._generate_wav('hit_marker.wav', samples, sr)

        # 6. Enemy die
        die_file = os.path.join(self.assets_dir, 'enemy_die.wav')
        if not os.path.exists(die_file):
            samples = []
            dur = 0.25
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-14 * t)
                freq = 300 * (1 - t / dur) + 80
                noise = (random.random() * 2 - 1) * 0.5
                sample = (math.sin(2 * math.pi * freq * t) * 0.5 + noise * 0.5) * env
                samples.append(sample * 0.7)
            self._generate_wav('enemy_die.wav', samples, sr)

        # 7. Player hurt
        hurt_file = os.path.join(self.assets_dir, 'player_hurt.wav')
        if not os.path.exists(hurt_file):
            samples = []
            dur = 0.2
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-20 * t)
                freq = 110 * math.exp(-10 * t)
                sample = math.sin(2 * math.pi * freq * t) * env
                samples.append(sample * 0.9)
            self._generate_wav('player_hurt.wav', samples, sr)

        # 8. Pickup
        pickup_file = os.path.join(self.assets_dir, 'pickup.wav')
        if not os.path.exists(pickup_file):
            samples = []
            dur = 0.22
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-12 * t)
                freq = 660 if t < 0.1 else 990
                sample = math.sin(2 * math.pi * freq * t) * env
                samples.append(sample * 0.7)
            self._generate_wav('pickup.wav', samples, sr)

        # 9. UI Click
        click_file = os.path.join(self.assets_dir, 'ui_click.wav')
        if not os.path.exists(click_file):
            samples = []
            dur = 0.05
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-60 * t)
                sample = math.sin(2 * math.pi * 1400 * t) * env
                samples.append(sample * 0.5)
            self._generate_wav('ui_click.wav', samples, sr)

        # 10. Cyberpunk Atmospheric Main Menu Theme ("NIGHT CITY TERMINAL" - 96 BPM, 16s Loop)
        menu_file = os.path.join(self.assets_dir, 'music_menu.wav')
        if not os.path.exists(menu_file):
            dur = 16.0
            total = int(dur * sr)
            dt = 1.0 / sr
            beat_dur = 60.0 / 96.0
            chord_roots = [65.41, 51.91, 58.27, 48.99]
            pad_chords = [
                [130.81, 155.56, 196.00, 261.63],
                [103.83, 130.81, 155.56, 207.65],
                [116.54, 146.83, 174.61, 233.08],
                [97.99, 116.54, 146.83, 196.00]
            ]
            arp_notes_map = [
                [261.63, 311.13, 392.00, 523.25, 392.00, 311.13, 392.00, 523.25],
                [207.65, 261.63, 311.13, 415.30, 311.13, 261.63, 311.13, 415.30],
                [233.08, 293.66, 349.23, 466.16, 349.23, 293.66, 349.23, 466.16],
                [196.00, 233.08, 293.66, 392.00, 293.66, 233.08, 293.66, 392.00]
            ]
            pad_phases = [0.0, 0.0, 0.0, 0.0]
            arp_phase = 0.0
            bass_phase = 0.0
            samples = []
            for i in range(total):
                t = i * dt
                beat_t = t / beat_dur
                bar_idx = int(beat_t // 4) % 4
                cur_pad = pad_chords[bar_idx]
                pad_sum = 0.0
                chorus = 1.0 + 0.003 * math.sin(2 * math.pi * 0.3 * t)
                for k in range(4):
                    pad_phases[k] = (pad_phases[k] + 2 * math.pi * cur_pad[k] * chorus * dt) % (2 * math.pi)
                    pad_sum += (math.sin(pad_phases[k]) + 0.3 * math.sin(2 * pad_phases[k])) * 0.08
                pad_lfo = 0.75 + 0.25 * math.sin(2 * math.pi * 0.25 * t)
                pad_val = pad_sum * pad_lfo
                sixteenth_idx = int(beat_t * 4.0) % 8
                cur_arp_freq = arp_notes_map[bar_idx][sixteenth_idx]
                arp_phase = (arp_phase + 2 * math.pi * cur_arp_freq * dt) % (2 * math.pi)
                sub_16_t = (beat_t * 4.0) % 1.0
                arp_env = math.exp(-8.0 * sub_16_t * (beat_dur / 4.0))
                arp_val = (math.sin(arp_phase) + 0.4 * math.sin(2 * arp_phase) + 0.15 * math.sin(3 * arp_phase)) * arp_env * 0.24
                bass_root = chord_roots[bar_idx]
                bass_phase = (bass_phase + 2 * math.pi * bass_root * dt) % (2 * math.pi)
                sub_8_t = (beat_t * 2.0) % 1.0
                bass_env = math.exp(-5.0 * sub_8_t * (beat_dur / 2.0))
                bass_val = (math.sin(bass_phase) + 0.4 * math.sin(2 * bass_phase)) * bass_env * 0.42
                k_t = (beat_t % 2.0) * beat_dur
                kick = 0.0
                if k_t < 0.25:
                    k_env = math.exp(-18.0 * k_t)
                    k_pitch = 110.0 * math.exp(-28.0 * k_t) + 38.0
                    kick = math.sin(2 * math.pi * k_pitch * k_t) * k_env * 0.45
                rain = (random.random() * 2 - 1) * 0.02 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.1 * t))
                mix = (pad_val + arp_val + bass_val + kick + rain) * 0.85
                samples.append(mix)
            self._generate_wav('music_menu.wav', samples, sr)

        # 10b. Combat Track 1: "NEON OVERDRIVE" (128 BPM Fast Darksynth - Wave 1, 5, 9...)
        c1_file = os.path.join(self.assets_dir, 'combat_wave_1.wav')
        if not os.path.exists(c1_file):
            dur = 15.0
            total = int(dur * sr)
            dt = 1.0 / sr
            beat_dur = 0.46875
            bass_prog = [82.41, 82.41, 65.41, 73.42]
            lead_notes = [
                329.63, 392.00, 493.88, 587.33, 493.88, 392.00, 329.63, 293.66,
                329.63, 392.00, 523.25, 587.33, 523.25, 392.00, 329.63, 392.00
            ]
            bass_phase = 0.0
            lead_phase = 0.0
            samples = []
            for i in range(total):
                t = i * dt
                beat_time = t / beat_dur
                beat_idx = int(beat_time)
                bar_idx = (beat_idx // 4) % 4
                k_t = (beat_time % 1.0) * beat_dur
                kick = 0.0
                if k_t < 0.22:
                    k_env = math.exp(-24.0 * k_t)
                    k_pitch = 145.0 * math.exp(-32.0 * k_t) + 42.0
                    k_click = (random.random() * 2 - 1) * math.exp(-120.0 * k_t) * 0.3
                    kick = (math.sin(2 * math.pi * k_pitch * k_t) + k_click) * k_env * 0.72
                snare = 0.0
                if (beat_idx % 4) in (1, 3):
                    s_t = (beat_time % 1.0) * beat_dur
                    if s_t < 0.20:
                        s_env = math.exp(-18.0 * s_t)
                        s_body = math.sin(2 * math.pi * 180.0 * math.exp(-15.0 * s_t) * s_t) * 0.4
                        s_noise = (random.random() * 2 - 1) * 0.6
                        snare = (s_body + s_noise) * s_env * 0.55
                hat_t = ((beat_time * 4.0) % 1.0) * (beat_dur / 4.0)
                hat = (random.random() * 2 - 1) * math.exp(-90.0 * hat_t) * 0.22 if hat_t < 0.04 else 0.0
                bass_root = bass_prog[bar_idx]
                sixteenth_idx = int(beat_time * 4.0) % 16
                bass_f = bass_root * 2.0 if (sixteenth_idx % 4 == 2) else bass_root
                bass_phase = (bass_phase + 2 * math.pi * bass_f * dt) % (2 * math.pi)
                b_env = math.exp(-10.0 * (((beat_time * 4.0) % 1.0) * 0.117))
                bass = (math.sin(bass_phase) + 0.5 * math.sin(2 * bass_phase)) * b_env * 0.48
                lead_note = lead_notes[int(beat_time * 2.0) % len(lead_notes)]
                lead_phase = (lead_phase + 2 * math.pi * lead_note * dt) % (2 * math.pi)
                l_env = math.exp(-6.0 * (((beat_time * 2.0) % 1.0) * 0.234))
                lead = (math.sin(lead_phase) + 0.4 * math.sin(2 * lead_phase)) * l_env * 0.35
                mix = (kick + snare + hat + bass + lead) * 0.82
                samples.append(mix)
            self._generate_wav('combat_wave_1.wav', samples, sr)
            self._generate_wav('game_music.wav', samples, sr)

        # 10c. Combat Track 2: "GRID RUNNER" (135 BPM Synthwave Chase - Wave 2, 6, 10...)
        c2_file = os.path.join(self.assets_dir, 'combat_wave_2.wav')
        if not os.path.exists(c2_file):
            dur = 14.222
            total = int(dur * sr)
            dt = 1.0 / sr
            beat_dur = 60.0 / 135.0
            roots = [55.0, 43.65, 48.99, 41.20]
            lead_melody = [
                440.0, 523.25, 659.25, 523.25, 587.33, 523.25, 440.0, 392.00,
                440.0, 659.25, 783.99, 659.25, 587.33, 659.25, 523.25, 440.0
            ]
            bass_phase = 0.0
            lead_phase = 0.0
            samples = []
            for i in range(total):
                t = i * dt
                beat_time = t / beat_dur
                beat_idx = int(beat_time)
                bar_idx = (beat_idx // 4) % 4
                sub_b = beat_time % 1.0
                kick = 0.0
                if (sub_b < 0.2) or (sub_b >= 0.75 and sub_b < 0.95):
                    k_t = (sub_b if sub_b < 0.2 else sub_b - 0.75) * beat_dur
                    k_env = math.exp(-22.0 * k_t)
                    k_pitch = 160.0 * math.exp(-35.0 * k_t) + 48.0
                    kick = math.sin(2 * math.pi * k_pitch * k_t) * k_env * 0.7
                snare = 0.0
                if (beat_idx % 4) in (1, 3):
                    s_t = (beat_time % 1.0) * beat_dur
                    if s_t < 0.22:
                        s_env = math.exp(-16.0 * s_t)
                        s_body = math.sin(2 * math.pi * 210.0 * math.exp(-18.0 * s_t) * s_t) * 0.4
                        s_noise = (random.random() * 2 - 1) * 0.65
                        snare = (s_body + s_noise) * s_env * 0.58
                hat_t = ((beat_time * 2.0) % 1.0) * (beat_dur / 2.0)
                hat = (random.random() * 2 - 1) * math.exp(-70.0 * hat_t) * 0.24 if hat_t < 0.05 else 0.0
                root = roots[bar_idx]
                eighth_idx = int(beat_time * 2.0) % 2
                cur_bass_f = root if (eighth_idx == 0) else root * 2.0
                bass_phase = (bass_phase + 2 * math.pi * cur_bass_f * dt) % (2 * math.pi)
                b_env = math.exp(-8.0 * hat_t)
                bass = (math.sin(bass_phase) + 0.5 * math.sin(2 * bass_phase) + 0.3 * math.sin(3 * bass_phase)) * b_env * 0.46
                cur_lead_f = lead_melody[int(beat_time * 2.0) % len(lead_melody)]
                mod = math.sin(2 * math.pi * cur_lead_f * 2.0 * t) * 1.5
                lead_phase = (lead_phase + 2 * math.pi * cur_lead_f * dt) % (2 * math.pi)
                l_env = math.exp(-4.5 * ((beat_time * 2.0) % 1.0) * (beat_dur / 2.0))
                lead = math.sin(lead_phase + mod) * l_env * 0.32
                mix = (kick + snare + hat + bass + lead) * 0.82
                samples.append(mix)
            self._generate_wav('combat_wave_2.wav', samples, sr)

        # 10d. Combat Track 3: "CYBER INDUSTRIAL" (118 BPM Industrial Darksynth - Wave 3, 7, 11...)
        c3_file = os.path.join(self.assets_dir, 'combat_wave_3.wav')
        if not os.path.exists(c3_file):
            dur = 16.271
            total = int(dur * sr)
            dt = 1.0 / sr
            beat_dur = 60.0 / 118.0
            roots = [73.42, 58.27, 65.41, 55.00]
            alarm_pitches = [587.33, 622.25, 587.33, 466.16]
            reese_phase1 = 0.0
            reese_phase2 = 0.0
            lead_phase = 0.0
            samples = []
            for i in range(total):
                t = i * dt
                beat_time = t / beat_dur
                beat_idx = int(beat_time)
                bar_idx = (beat_idx // 4) % 4
                sub_b = beat_time % 2.0
                kick = 0.0
                if (sub_b < 0.22) or (sub_b >= 1.5 and sub_b < 1.72):
                    k_t = (sub_b if sub_b < 0.22 else sub_b - 1.5) * beat_dur
                    k_env = math.exp(-20.0 * k_t)
                    k_pitch = 135.0 * math.exp(-25.0 * k_t) + 36.0
                    kick = math.sin(2 * math.pi * k_pitch * k_t) * k_env * 0.8
                snare = 0.0
                if (beat_idx % 4) in (1, 3):
                    s_t = (beat_time % 1.0) * beat_dur
                    if s_t < 0.26:
                        s_env = math.exp(-14.0 * s_t)
                        clang = math.sin(2 * math.pi * 380.0 * s_t) * 0.3 + math.sin(2 * math.pi * 820.0 * s_t) * 0.25
                        noise = (random.random() * 2 - 1) * 0.6
                        snare = (clang + noise) * s_env * 0.65
                root = roots[bar_idx]
                reese_phase1 = (reese_phase1 + 2 * math.pi * (root - 0.8) * dt) % (2 * math.pi)
                reese_phase2 = (reese_phase2 + 2 * math.pi * (root + 0.8) * dt) % (2 * math.pi)
                r1 = (reese_phase1 / math.pi) - 1.0
                r2 = (reese_phase2 / math.pi) - 1.0
                reese_dist = math.tanh((r1 + r2) * 1.1) * 0.48
                alarm_idx = int(beat_time * 2.0) % 4
                cur_alarm = alarm_pitches[alarm_idx]
                lead_phase = (lead_phase + 2 * math.pi * cur_alarm * dt) % (2 * math.pi)
                sub_16 = (beat_time * 4.0) % 1.0
                is_stab = (int(beat_time * 4.0) % 4) in (0, 3)
                lead = 0.0
                if is_stab:
                    l_env = math.exp(-14.0 * sub_16 * (beat_dur / 4.0))
                    lead = (math.sin(lead_phase) + 0.5 * math.sin(2 * lead_phase)) * l_env * 0.32
                mix = (kick + snare + reese_dist + lead) * 0.8
                samples.append(mix)
            self._generate_wav('combat_wave_3.wav', samples, sr)

        # 10e. Combat Track 4: "NEURO-BREAKS" (150 BPM Fast Breakbeat - Wave 4, 8, 12...)
        c4_file = os.path.join(self.assets_dir, 'combat_wave_4.wav')
        if not os.path.exists(c4_file):
            dur = 12.8
            total = int(dur * sr)
            dt = 1.0 / sr
            beat_dur = 60.0 / 150.0
            roots = [92.50, 73.42, 82.41, 69.30]
            laser_pitches = [370.0, 440.0, 554.37, 740.0, 880.0, 740.0, 554.37, 440.0]
            sub_phase = 0.0
            synth_phase = 0.0
            samples = []
            for i in range(total):
                t = i * dt
                beat_time = t / beat_dur
                bar_idx = (int(beat_time) // 4) % 4
                sub_bar = beat_time % 4.0
                kick = 0.0
                snare = 0.0
                for k_pos in (0.0, 1.75, 2.5):
                    k_dist = sub_bar - k_pos
                    if 0.0 <= k_dist < 0.18:
                        kt = k_dist * beat_dur
                        kick += math.sin(2 * math.pi * (150.0 * math.exp(-35.0 * kt) + 40.0) * kt) * math.exp(-22.0 * kt) * 0.72
                for s_pos in (1.0, 3.0, 3.75):
                    s_dist = sub_bar - s_pos
                    if 0.0 <= s_dist < 0.16:
                        st = s_dist * beat_dur
                        snare += ((random.random() * 2 - 1) * 0.65 + math.sin(2 * math.pi * 220.0 * st) * 0.35) * math.exp(-24.0 * st) * 0.6
                hat_t = ((beat_time * 4.0) % 1.0) * (beat_dur / 4.0)
                hat = (random.random() * 2 - 1) * math.exp(-85.0 * hat_t) * 0.20 if hat_t < 0.04 else 0.0
                root = roots[bar_idx]
                sub_phase = (sub_phase + 2 * math.pi * root * dt) % (2 * math.pi)
                sub_env = 0.65 + 0.35 * math.sin(2 * math.pi * 4.0 * t)
                sub_bass = math.sin(sub_phase) * sub_env * 0.52
                cur_laser = laser_pitches[int(beat_time * 2.0) % len(laser_pitches)]
                synth_phase = (synth_phase + 2 * math.pi * cur_laser * dt) % (2 * math.pi)
                synth_env = math.exp(-7.0 * ((beat_time * 2.0) % 1.0) * (beat_dur / 2.0))
                laser = (math.sin(synth_phase) + 0.35 * math.sin(3 * synth_phase)) * synth_env * 0.3
                mix = (kick + snare + hat + sub_bass + laser) * 0.82
                samples.append(mix)
            self._generate_wav('combat_wave_4.wav', samples, sr)

        # 11. Calm Ambient Music Loop (Blade Runner / Cyberpunk 2077 Style - 24s)
        calm_file = os.path.join(self.assets_dir, 'music_calm.wav')
        if not os.path.exists(calm_file):
            samples = []
            dur = 24.0
            total = int(dur * sr)
            dt = 1.0 / sr
            # Lush Cyberpunk Pads (Em9, Cmaj7, Dadd9, G/B)
            chord_freqs = [
                (82.41, 164.81, 196.00, 246.94),  # Em9 pad
                (65.41, 130.81, 164.81, 246.94),  # Cmaj7 pad
                (73.42, 146.83, 220.00, 293.66),  # Dadd9 pad
                (98.00, 146.83, 196.00, 246.94)   # G/B pad
            ]
            pad_phases = [0.0, 0.0, 0.0, 0.0]

            for i in range(total):
                t = i * dt
                segment = int((t / dur) * len(chord_freqs)) % len(chord_freqs)
                c_freqs = chord_freqs[segment]

                pad_sum = 0.0
                for k in range(4):
                    pad_phases[k] = (pad_phases[k] + 2 * math.pi * c_freqs[k] * dt) % (2 * math.pi)
                    pad_sum += math.sin(pad_phases[k]) * (0.32 if k < 2 else 0.22)

                # Shimmer chorus LFO
                shimmer = 0.85 + 0.15 * math.sin(2 * math.pi * 1.2 * t)
                # Sub-bass drone hangat di 41.2 Hz
                drone = math.sin(2 * math.pi * 41.2 * t) * 0.28
                val = (pad_sum * shimmer + drone) * 0.68
                samples.append(max(-1.0, min(1.0, val)))
            self._generate_wav('music_calm.wav', samples, sr)

        # 12. Ambient Hum / Cyber Drone
        hum_file = os.path.join(self.assets_dir, 'ambient_hum.wav')
        if not os.path.exists(hum_file):
            samples = []
            dur = 6.0
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                drone = math.sin(2 * math.pi * 50 * t) * 0.4 + math.sin(2 * math.pi * 100 * t) * 0.2
                hiss = (random.random() * 2 - 1) * 0.05
                samples.append((drone + hiss) * 0.3)
            self._generate_wav('ambient_hum.wav', samples, sr)

        # 13. Massive Grenade Explosion
        exp_file = os.path.join(self.assets_dir, 'explosion.wav')
        if not os.path.exists(exp_file):
            samples = []
            dur = 1.1
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                # Sub-bass rumble
                sub_env = math.exp(-4.5 * t)
                sub_freq = 90 * math.exp(-12 * t) + 28
                sub = math.sin(2 * math.pi * sub_freq * t) * sub_env * 0.8
                # Crack blast
                blast_env = math.exp(-18 * t)
                blast = (random.random() * 2 - 1) * blast_env * 0.9
                # Fiery noise debris tail
                tail_env = math.exp(-2.8 * t) * (1.0 - math.exp(-40 * t))
                tail = (random.random() * 2 - 1) * tail_env * 0.45
                sample = (sub * 0.45 + blast * 0.45 + tail * 0.3)
                samples.append(sample)
            self._generate_wav('explosion.wav', samples, sr)

        # 14. Knife Slash (Runner attack)
        slash_file = os.path.join(self.assets_dir, 'knife_slash.wav')
        if not os.path.exists(slash_file):
            samples = []
            dur = 0.18
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.sin(math.pi * (t / dur))
                freq = 800 + (t / dur) * 1400
                noise = (random.random() * 2 - 1) * 0.6
                sample = (math.sin(2 * math.pi * freq * t) * 0.4 + noise * 0.6) * env * 0.7
                samples.append(sample)
            self._generate_wav('knife_slash.wav', samples, sr)

        # 15. Commander War Rally (Red Stickman aura cry)
        rally_file = os.path.join(self.assets_dir, 'commander_rally.wav')
        if not os.path.exists(rally_file):
            samples = []
            dur = 0.75
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-3.5 * t)
                f1 = 110.0 + 30.0 * math.sin(2 * math.pi * 5.0 * t)
                f2 = 165.0
                f3 = 220.0
                horn = (math.sin(2 * math.pi * f1 * t) * 0.4 +
                        math.sin(2 * math.pi * f2 * t) * 0.35 +
                        math.sin(2 * math.pi * f3 * t) * 0.25)
                pulse = horn * env * 0.8
                samples.append(pulse)
            self._generate_wav('commander_rally.wav', samples, sr)

        # 16. Metallic Headshot "Dink"
        headshot_file = os.path.join(self.assets_dir, 'headshot.wav')
        if not os.path.exists(headshot_file):
            samples = []
            dur = 0.22
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-22 * t)
                metal1 = math.sin(2 * math.pi * 2400 * t) * 0.5
                metal2 = math.sin(2 * math.pi * 3600 * t) * 0.3
                metal3 = math.sin(2 * math.pi * 5200 * t) * 0.2
                sample = (metal1 + metal2 + metal3) * env * 0.85
                samples.append(sample)
            self._generate_wav('headshot.wav', samples, sr)

        # 17. Empty Click (Dry Fire saat amunisi habis)
        empty_file = os.path.join(self.assets_dir, 'empty_click.wav')
        if not os.path.exists(empty_file):
            samples = []
            dur = 0.08
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-80 * t)
                click1 = math.sin(2 * math.pi * 1800 * t) * 0.6
                click2 = math.sin(2 * math.pi * 3200 * t) * 0.4
                noise = (random.random() * 2 - 1) * 0.2
                samples.append((click1 + click2 + noise) * env * 0.6)
            self._generate_wav('empty_click.wav', samples, sr)

        # 18. Grenade Throw Whoosh
        throw_file = os.path.join(self.assets_dir, 'grenade_throw.wav')
        if not os.path.exists(throw_file):
            samples = []
            dur = 0.22
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.sin(math.pi * (t / dur))
                freq = 240 + math.sin(math.pi * (t / dur)) * 380
                noise = (random.random() * 2 - 1) * 0.4
                sample = (math.sin(2 * math.pi * freq * t) * 0.5 + noise * 0.5) * env * 0.75
                samples.append(sample)
            self._generate_wav('grenade_throw.wav', samples, sr)

        # 19. Launch Pad Sci-Fi Boost Whoosh
        pad_file = os.path.join(self.assets_dir, 'launch_pad.wav')
        if not os.path.exists(pad_file):
            samples = []
            dur = 0.45
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.sin(math.pi * (t / dur))
                freq = 150 + (t / dur) * 900
                pulse = math.sin(2 * math.pi * freq * t) * 0.6
                sub = math.sin(2 * math.pi * (freq * 0.5) * t) * 0.4
                samples.append((pulse + sub) * env * 0.85)
            self._generate_wav('launch_pad.wav', samples, sr)

        # 20. Critical Low HP Heartbeat Thump
        heart_file = os.path.join(self.assets_dir, 'heartbeat.wav')
        if not os.path.exists(heart_file):
            samples = []
            dur = 0.35
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                sample = 0.0
                # Lub (first thump at t=0.0)
                if t < 0.14:
                    t1 = t
                    env1 = math.exp(-25 * t1)
                    sample += math.sin(2 * math.pi * (65 * math.exp(-15 * t1) + 35) * t1) * env1 * 0.9
                # Dub (second thump at t=0.15)
                elif 0.15 <= t < 0.32:
                    t2 = t - 0.15
                    env2 = math.exp(-22 * t2)
                    sample += math.sin(2 * math.pi * (55 * math.exp(-12 * t2) + 30) * t2) * env2 * 0.85
                samples.append(sample)
            self._generate_wav('heartbeat.wav', samples, sr)

        # 21. Player Footstep Tap
        step_file = os.path.join(self.assets_dir, 'footstep.wav')
        if not os.path.exists(step_file):
            samples = []
            dur = 0.09
            total = int(dur * sr)
            for i in range(total):
                t = i / sr
                env = math.exp(-45 * t)
                thud = math.sin(2 * math.pi * (120 * math.exp(-30 * t) + 45) * t) * 0.6
                scrape = (random.random() * 2 - 1) * 0.4
                samples.append((thud + scrape) * env * 0.35)
            self._generate_wav('footstep.wav', samples, sr)

    def _get_sound_path(self, name):
        """
        Mengembalikan Path objek absolut agar Ursina Panda3D meload audio 100% presisi.
        Mendukung file .mp3, .ogg, .wav dan auto-discovery kustom BGM.
        """
        clean_name = str(name).replace('\\', '/')
        if clean_name in self._sound_path_cache:
            return self._sound_path_cache[clean_name]

        for ext in ['.wav', '.mp3', '.ogg']:
            if clean_name.endswith(ext):
                clean_name = clean_name[:-len(ext)]
                break

        if clean_name.startswith('assets/audio/'):
            clean_name = clean_name[len('assets/audio/'):]

        # Prioritas 1: Auto-discovery custom BGM jika user menaruh file audio sendiri
        candidates = [clean_name]
        if clean_name in ('music_menu', 'menu'):
            candidates = ['menu', 'music_menu', 'music_calm']
        elif clean_name.startswith('combat_wave_'):
            num = clean_name.split('_')[-1]
            candidates = [f'wave_{num}', f'wave{num}', f'combat_{num}', clean_name, 'game_music']
        elif clean_name in ('game_music', 'combat', 'bgm'):
            candidates = ['bgm', 'combat', 'game_music', 'combat_wave_1']
        elif clean_name in ('music_calm', 'calm'):
            candidates = ['calm', 'music_calm']

        # Cek setiap kandidat dengan ekstensi .mp3, .ogg, lalu .wav
        for cand in candidates:
            for ext in ['.mp3', '.ogg', '.wav']:
                full_path = os.path.join(self.assets_dir, f"{cand}{ext}")
                if os.path.exists(full_path):
                    res = Path(full_path)
                    self._sound_path_cache[str(name).replace('\\', '/')] = res
                    return res

        # Fallback format string jika dicari di asset_folder bawaan
        res = f"assets/audio/{clean_name}.wav"
        self._sound_path_cache[str(name).replace('\\', '/')] = res
        return res

    def set_sfx_volume(self, val):
        self.sfx_volume = max(0.0, min(1.0, val))

    def set_music_volume(self, val):
        self.music_volume = max(0.0, min(1.0, val))
        if self.music_entity:
            try:
                self.music_entity.volume = self.music_volume
            except Exception:
                pass

    def play_sfx(self, name, volume=None, pitch=1.0):
        if self.sfx_volume <= 0.001:
            return None

        vol_mult = 1.0 if volume is None else volume
        final_volume = vol_mult * self.sfx_volume
        if final_volume <= 0.001:
            return None

        sound_path = self._get_sound_path(name)
        try:
            # auto_destroy=True sangat krusial agar Entity audio tidak menumpuk ribuan di memori scene Ursina!
            snd = Audio(sound_path, autoplay=True, loop=False, auto_destroy=True)
            snd.volume = final_volume
            snd.pitch = pitch + random.uniform(-0.04, 0.04)
            return snd
        except Exception:
            return None

    def play_music(self, name='game_music', loop=True):
        if self.music_entity and hasattr(self, '_current_music_name') and self._current_music_name == name:
            return
        self.stop_music()
        self._current_music_name = name
        sound_path = self._get_sound_path(name)
        try:
            self.music_entity = Audio(sound_path, autoplay=True, loop=loop)
            self.music_entity.volume = self.music_volume
        except Exception:
            pass

    MENU_TRACKS = [
        ('music_menu', 'NIGHT CITY TERMINAL'),
        ('music_calm', 'INTERMISSION CHILL'),
        ('combat_wave_2', 'GRID RUNNER (SYNTH)'),
        ('combat_wave_1', 'NEON OVERDRIVE'),
        ('combat_wave_3', 'CYBER INDUSTRIAL'),
        ('combat_wave_4', 'NEURO-BREAKS')
    ]

    def get_current_menu_track_name(self):
        idx = getattr(self, 'current_menu_track_idx', 0)
        return self.MENU_TRACKS[idx][0]

    def get_current_menu_track_title(self):
        idx = getattr(self, 'current_menu_track_idx', 0)
        return self.MENU_TRACKS[idx][1]

    def cycle_menu_music(self, delta=1):
        """Cycle between available menu music tracks."""
        if not hasattr(self, 'current_menu_track_idx'):
            self.current_menu_track_idx = 0
        self.current_menu_track_idx = (self.current_menu_track_idx + delta) % len(self.MENU_TRACKS)
        chosen_track = self.MENU_TRACKS[self.current_menu_track_idx][0]
        self.play_music(chosen_track, loop=True)
        self.menu_music_timer = 0.0
        return self.get_current_menu_track_title()

    def update_menu_music(self, dt):
        """Auto-advance BGM menu secara otomatis jika auto-cycle aktif."""
        if not getattr(self, 'auto_cycle_menu_bgm', True):
            return None
        self.menu_music_timer += dt
        if self.menu_music_timer >= getattr(self, 'menu_track_duration', 32.0):
            self.menu_music_timer = 0.0
            return self.cycle_menu_music(1)
        return None

    def toggle_auto_cycle(self):
        self.auto_cycle_menu_bgm = not getattr(self, 'auto_cycle_menu_bgm', True)
        return self.auto_cycle_menu_bgm

    TRACK_TITLES = {
        'combat_wave_1': 'NEON OVERDRIVE',
        'combat_wave_2': 'GRID RUNNER',
        'combat_wave_3': 'CYBER INDUSTRIAL',
        'combat_wave_4': 'NEURO-BREAKS',
        'music_menu': 'NIGHT CITY TERMINAL',
        'music_calm': 'INTERMISSION'
    }

    def get_current_track_title(self):
        cur = getattr(self, '_current_music_name', 'music_menu')
        return self.TRACK_TITLES.get(cur, str(cur).replace('_', ' ').upper())

    def play_wave_music(self, wave_number=1):
        """
        Memainkan musik pertempuran yang berganti dinamis setiap wave.
        Track berotasi melalui 4 variasi cyberpunk darksynth yang unik:
        Wave 1: "Neon Overdrive" (128 BPM Fast Darksynth)
        Wave 2: "Grid Runner" (135 BPM 80s Synthwave Chase)
        Wave 3: "Cyber Industrial" (118 BPM Heavy Industrial Saw Reese)
        Wave 4: "Neuro-Breaks" (150 BPM Breakbeat Cyber Assault)
        dan berulang/berkembang untuk wave-wave berikutnya.
        """
        try:
            wn = int(wave_number)
            if wn < 1:
                wn = 1
        except Exception:
            wn = 1
        track_idx = ((wn - 1) % 4) + 1
        track_name = f'combat_wave_{track_idx}'
        self.play_music(track_name, loop=True)

    def stop_music(self):
        if self.music_entity:
            try:
                self.music_entity.stop()
                destroy(self.music_entity)
            except Exception:
                pass
            self.music_entity = None
            self._current_music_name = None
