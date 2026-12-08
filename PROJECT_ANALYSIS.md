# STICKDOWN — Analisis Keseluruhan, Evaluasi & Laporan Teknis

> **Genre:** Fast-Paced Cyberpunk FPS Wave Survival Arena  
> **Engine:** Ursina Engine (Panda3D Python Backend)  
> **Filosofi Inti:** Zero External Assets (100% Procedural 3D Primitives & Algorithmic Audio)

---

## 1. Deskripsi Keseluruhan Proyek

**STICKDOWN** adalah game tembak-menembak orang pertama (*First-Person Shooter*) bergaya survival gelombang musuh (*wave survival*) dengan nuansa retro-futuristik neon cyberpunk. Proyek ini mengusung filosofi **Zero External Assets**, artinya tidak menggunakan file model 3D (`.obj`, `.fbx`, `.gltf`), file tekstur (`.png`, `.jpg`), maupun sampel suara eksternal (`.wav`, `.mp3`). Seluruh visual dibangun dari geometri primitif Ursina (kubus, bola, silinder, quad) dan seluruh audio (22 sound effect serta musik synth) digenerate secara algoritmik menggunakan sintesis gelombang matematika murni (sinusoida, derau/noise, eksponensial envelope) ke dalam format WAV saat inisialisasi.

### Arsitektur Codebase
```
STICKDOWN/
├── main.py                     # Entry point, konfigurasi High-DPI, global update & error logging
├── highscore.json              # Penyimpanan persisten rekor skor, kills, wave, dan rank
├── assets/audio/*.wav          # 22 file audio prosedural hasil komputasi matematika
├── audio/
│   └── audio_manager.py        # Sintesis waveform, sound manager, dan pencegah leak entitas
├── game/
│   ├── display.py              # DisplayManager (DPI awareness, fullscreen toggle aman)
│   ├── player.py               # FPS Controller, sway, bobbing, sniper zoom, HP/shield, callback mati
│   ├── weapons.py              # Sistem senjata (Pistol, SMG, Sniper), raycast, tracer, selongsong
│   ├── enemies.py              # AI Stickman (Runner, Skirmisher, Commander), pose senjata, navigasi
│   ├── arena.py                # Arena 80x80, tangga tunggal bolong, barel taktis, jump pad neon
│   ├── wave_manager.py         # Siklus gelombang musuh, interval jeda 5 detik, scaling kesulitan
│   ├── drops.py                # Drop pickup cerdas (Medkit auto-shield, Ammo refill)
│   └── lootbox.py              # Peti lootbox interaktif dan sistem granat fisik
└── ui/
    ├── hud.py                  # HUD Cyberpunk: Health bar, Shield, Ammo, Scope Sniper, Hitmarker
    ├── main_menu.py            # Menu utama interaktif, setting audio/sensitivitas, kamera orbit
    ├── pause_menu.py           # Menu jeda modal dengan dukungan ESC ganda
    └── game_over.py            # Scorecard akhir, kalkulator Combat Rank (S/A/B/C), tombol navigasi
```

---

## 2. Riwayat Audit & Perbaikan Bug Krusial (Error Elimination)

Setelah dilakukan audit komprehensif dari level bytecode hingga runtime loop, seluruh error berikut telah diidentifikasi dan dituntaskan:

| No | Komponen | Masalah yang Ditemukan | Dampak | Solusi & Status |
|:---:|---|---|---|---|
| **1** | `game_manager.py` | `check_jump_pads` dipanggil dengan 2 argumen padahal hanya menerima 1 | Silent crash di setiap frame `update()`, menyebabkan pengecekan kematian pemain terlewati | **FIXED:** Memperbaiki pemanggilan & menambahkan `*args` defensif pada fungsi. |
| **2** | `player.py` & `game_over.py` | Ketiadaan callback instan saat HP pemain 0 | Saat pemain tewas, layar Game Over dan badge rating tidak muncul | **FIXED:** Ditambahkan `on_death_callback` instan di `Player.die()`. |
| **3** | `audio_manager.py` | Entitas `Audio` diinstansiasi dengan bawaan `auto_destroy=False` | Memory leak ribuan zombie audio entities di scene graph Ursina | **FIXED:** Mengaktifkan `auto_destroy=True` pada semua SFX. |
| **4** | `audio_manager.py` | Penggunaan string relatif pada loader audio Panda3D | Muncul peringatan `warning: missing audio clip` dan suara tidak bersuara | **FIXED:** Menggunakan objek `pathlib.Path` absolut langsung ke disk. |
| **5** | `player.py` | Dry fire (`empty_click`) dipanggil setiap frame saat peluru SMG habis | Suara klik kering berbunyi 60 kali per detik merusak telinga | **FIXED:** Ditambahkan jeda throttling `last_empty_click_time` (0.22s). |
| **6** | `audio_manager.py` | Perhitungan volume `snd.volume = vol * self.sfx_volume` saat `vol=None` | Volume SFX terkuadratkan (misal `0.7 * 0.7 = 0.49`), suara terlalu redup | **FIXED:** Ditetapkan `vol_mult = 1.0 if volume is None else volume`. |
| **7** | `arena.py` | Lantai mezzanine membentang utuh di atas tanjakan tangga | Karakter dan AI menabrak plafon saat berjalan menaiki tangga | **FIXED:** Slab lantai di atas jalur tanjakan dibelah dan dibuat 100% BOLONG. |
| **8** | `arena.py` & `enemies.py` | Terdapat 2 tangga terpisah yang membuat AI bingung dan terpecah | AI sering mondar-mandir ragu memilih rute naik ke lantai 2 | **FIXED:** Dikonsolidasi menjadi 1 tangga tunggal di sisi Barat (`x = -25`). |
| **9** | `enemies.py` | Posisi AI melayang atau amblas saat berada di tanjakan / lantai 2 | AI terlihat mengambang di udara saat mengejar pemain di atas | **FIXED:** Sinkronisasi fungsi lereng `get_enemy_ground_y` secara matematis. |
| **10** | `wave_manager.py` | Jumlah musuh melonjak terlalu drastis (`4 + wave * 3`) | Arena terlalu padat dan kacau di wave-wave awal | **FIXED:** Dibalans ulang dengan kurva halus `3 + (wave * 2)`. |

---

## 3. Analisis Kelebihan (Strengths)

1. **Efisiensi Ekstrem & Zero Asset Overhead:**
   - Seluruh game berjalan mandiri tanpa file aset eksternal. Waktu cloning repo dan deployment instan, tidak ada risiko asset missing/corrupted.
2. **Gunplay Polish & "Game Juice":**
   - Dilengkapi *Weapon Sway*, *Idle Breathing*, *Head Bobbing*, lontaran selongsong peluru emas fisik, *muzzle flash multi-burst*, garis laser *bullet tracer*, serta *hitmarker* dan suara headshot (*dink metallic*) yang sangat memuaskan.
3. **Identifikasi Ancaman Instan (*Visual Readability*):**
   - Pemain bisa membedakan tipe musuh seketika dari jarak jauh:
     - **Runner (Hijau):** Membawa pisau tajam neon hijau dengan pose siap menikam.
     - **Skirmisher (Kuning):** Selalu mengangkat pistol blaster lurus ke depan membidik pemain.
     - **Commander (Merah):** Membawa senapan berat raksasa dua tangan dengan kumparan plasma merah menyala.
4. **Desain Arena Taktis (Choke-Point Defense):**
   - Dengan hanya 1 tangga utama di Barat, pemain dapat menerapkan taktik bertahan (*funneling*), memanfaatkan tong peledak di kaki tangga, atau melompat cepat menggunakan *Jump Pad Neon*.
5. **Kualitas Audio Prosedural yang Kaya:**
   - 22 suara prosedural mencakup tembakan berat sniper dengan sub-bass, deru ledakan granat, detak jantung saat HP kritis (<25 HP), dan musik santai di menu serta jeda wave.
6. **Integritas Sistem Teruji:**
   - Memiliki **11 modul Automated Test Suite** yang menguji seluruh logika inti (gravitasi, navigasi ramp, hitmarker, scope zoom, barel, smart medkit, wave scaling, dan kematian pemain) dengan tingkat kelulusan 100%.

---

## 4. Analisis Kelemahan & Keterbatasan (Weaknesses)

1. **Keterbatasan Performa Panda3D pada Entitas Primitif Berjumlah Besar:**
   - Karena setiap stickman dan senjata dirakit dari puluhan kubus primitif gabungan, jika jumlah musuh melebihi 25–30 entitas sekaligus dalam satu scene, overhead scenegraph Python/Panda3D dapat menurunkan framerate pada PC berspesifikasi rendah.
2. **Navigasi AI Berbasis Geometri Langsung (Bukan NavMesh Kompleks):**
   - AI saat ini mengandalkan kalkulasi vektor langsung, raycast Line-of-Sight, dan aturan zona koordinat untuk menaiki ramp. Ini sangat efisien dan mulus untuk arena terbuka, namun jika arena diubah menjadi labirin bersekat banyak, AI membutuhkan sistem A* Grid NavMesh penuh.
3. **Variasi Senjata Terbatas pada Tiga Tipe Pokok:**
   - Baru tersedia Pistol (starter), SMG (otomatis jarak dekat), dan Sniper (jarak jauh scope). Belum ada senjata tipe proyektil berat seperti Rocket Launcher atau Shotgun berlaras ganda.
4. **Waktu Sintesis Audio Awal (Cold Start):**
   - Saat game pertama kali dijalankan di komputer baru, `ensure_sound_effects()` memerlukan waktu sekitar 1–2 detik untuk menghitung dan menulis 22 file WAV ke disk.

---

## 5. Roadmap Fitur: Menjadikan Game Ini "BENERAN" (Commercial Grade)

Berikut adalah rekomendasi langkah lanjutan yang memiliki dampak visual dan gameplay tertinggi:

| Fitur | Deskripsi Teknis | Dampak pada Pemain |
|---|---|---|
| **Mekanik Sliding & Dash** | Input `Left Shift` + `Left Ctrl` saat berlari memicu slide cepat dengan penurunan tinggi kamera dan dorongan momentum. | Gerakan terasa modern dan lincah setara *Ultrakill* / *Titanfall*. |
| **Floating Damage Numbers** | Entitas Text kecil melayang warna kuning (body) / merah tebal (headshot) yang memudar ke atas saat mengenai musuh. | Memberikan kepuasan visual instan atas damage senjata. |
| **Animasi Reload Mag Drop** | Saat reload, model kotak magazin lama jatuh ke lantai dengan gaya gravitasi sebelum magazin baru dimasukkan. | Menghilangkan kesan kaku saat mengisi ulang peluru. |
| **Slow-Motion Wave Finisher** | Saat musuh terakhir pada wave mati, waktu diperlambat (`time.dt * 0.2`) selama 1.2 detik disertai audio bass-drop. | Memberikan klimaks emosional sebelum jeda wave dimulai. |
| **Upgrade Station / Cyber Perk Shop** | Di jeda 5 detik antar-wave, pemain bisa membelanjakan skor untuk membeli perk (Vampirism HP per kill, Piercing Ammo, Double Jump). | Meningkatkan replayability dan kedalaman strategi roguelite. |
