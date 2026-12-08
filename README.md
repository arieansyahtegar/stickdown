# STICKDOWN — Dokumentasi Lengkap & Analisis Teknis Proyek

> **Game First-Person Shooter (FPS) Bertema Retro Cyber-Stickman dengan Python & Ursina Engine**  
> *Zero External Assets • Procedural 3D & Audio • Dual-Layer Arena • High Ground Advantage*

---

## 1. Ikhtisar Proyek (Project Overview)

* **Nama Game:** STICKDOWN
* **Engine:** [Ursina Engine](https://www.ursinaengine.org/) (Backend: Panda3D)
* **Bahasa Pemrograman:** Python 3.10+ (Diuji pada Python 3.12 64-bit Windows)
* **Lokasi Direktori:** `E:\Project_AG\BanyakinRepo\Game\FPS\STICKDOWN`
* **Genre:** Fast-Paced FPS Wave Survival Arena
* **Gaya Visual:** Neon Cyberpunk Wireframe di atas Arena Industrial Gelap.

### Filosofi Desain: "Zero External Assets"
Game ini tidak memerlukan download aset model 3D (`.obj`/`.gltf`) ataupun file audio eksternal (`.mp3`/`.wav`):
1. **Model 3D Prosedural:** Seluruh karakter stickman musuh, model viewmodel senjata (Pistol, SMG, Shotgun), granat, peti lootbox, dan arena dibangun secara matematis dari hierarki primitif 3D (`cube`, `sphere`, `circle`, `quad`).
2. **Audio Sintesis Prosedural:** Seluruh 10 file audio sound effect dan musik tema synthwave dihasilkan secara otomatis pada saat inisialisasi pertama lewat modul bawaan Python (`wave`, `struct`, `math`, dan `random`) tanpa memerlukan library audio tambahan.

---

## 2. Struktur Direktori & Tanggung Jawab Modul

```
STICKDOWN/
│
├── main.py                      # Titik masuk utama aplikasi, konfigurasi jendela, loop global & crash logger
├── .vscode/
│   └── launch.json              # Konfigurasi Run & Debug 1-klik (F5) untuk Visual Studio Code
│
├── game/
│   ├── __init__.py
│   ├── arena.py                 # Pembangunan arena 80x80, lantai 2 (catwalk), open ramps, dan 2 jump pad
│   ├── player.py                # Kontroler FPS, sistem HP & Shield, lempar granat [G], dan buff duration
│   ├── weapons.py               # 3 Tipe Senjata (Pistol, SMG, Shotgun), raycast shooting, recoil & reload
│   ├── enemies.py               # AI 4 varian stickman (Runner, Tank, Sniper, Elite Boss) & limb animation
│   ├── lootbox.py               # Peti lootbox acak & proyektil bom granat ledakan area (AoE)
│   ├── drops.py                 # Sistem pickup amunisi & medkit darah + floating combat text
│   ├── wave_manager.py          # Logika gelombang musuh, penskalaan tingkat kesulitan, dan interval jeda
│   └── game_manager.py          # State machine game (MENU -> PLAYING -> GAME_OVER) & spawner koordinasi
│
├── ui/
│   ├── __init__.py
│   ├── hud.py                   # HUD: Crosshair, Damage Indicator Arrow, HP Bar, Shield Bar, Ammo, Buffs
│   ├── main_menu.py             # Layar menu utama (Judul Neon, Start Survival, dan Quit Game)
│   └── game_over.py             # Layar game over (Statistik skor, survive wave, Restart, Menu, Quit)
│
├── audio/
│   ├── __init__.py
│   └── audio_manager.py         # Generator WAV prosedural (10 file) dan audio controller Ursina
│
└── assets/
    └── audio/                   # Direktori output file WAV otomatis (SFX tembakan, granat, pickup, music)
```

---

## 3. Sistem Gameplay & Fitur Utama

### A. Arena Bertingkat (Dual-Layer 80x80 & High Ground)
Arena dirancang dengan skala luas **80x80** unit untuk memberikan ruang bermanuver taktis:
* **Lantai 1 (Ground Floor):** Dilengkapi pilar-pilar pelindung dan peti-peti cover taktis.
* **Lantai 2 (Elevated Catwalk Mezzanine):** Berada di ketinggian `y = 3.6` (permukaan `3.8`), membentang mengelilingi 4 sisi arena dengan pagar pengaman semi-terbuka (*railing*). Pemain dapat menembak kawanan stickman musuh di bawah dari posisi aman (*sniping vantage point*).
* **2 Tanjakan Open-Air (Ramps):** Tanjakan sisi barat dan timur dengan sudut kemiringan landai (~10.2°) dan langit terbuka tanpa atap penghalang, sehingga pemain dapat langsung berlari naik menggunakan tombol `W`.
* **2x Jump Pads Neon (Launch Pads):** Terletak di lantai dasar (warna Cyan dan Magenta). Saat diinjak, pemain seketika **dilontarkan terbang ke udara setinggi 5.2 unit** dan mendarat mulus di lantai 2 dalam hitungan 0.5 detik.

### B. Arsenal Senjata & Karakteristik

| Senjata | Damage | Fire Rate | Magazine | Reserve Ammo | Mekanika Tembak | Keunggulan Taktis |
|---|---|---|---|---|---|---|
| **[1] PISTOL** | 28 | 0.28s | 12 | 48 | Semi-Automatic | Sangat akurat, starter andal untuk jarak menengah |
| **[2] SMG** | 16 | 0.10s | 32 | 96 | Full-Automatic | Rate of fire tinggi, menyapu musuh cepat dalam jarak dekat |
| **[3] SNIPER RIFLE** | 120 | 1.10s | 5 | 20 | Bolt-Action + Scope Zoom | One-shot kill akurat dari jarak jauh, Scope Zoom via Klik Kanan |

*Fitur Senjata:*
- **Right-Click Scope Zoom:** Saat membidik dengan Sniper Rifle (Klik Kanan), kamera melakukan zoom in tajam (`FOV = 32.0`), menyembunyikan viewmodel senjata untuk pandangan bersih, dan menurunkan sensitivitas mouse agar bidikan presisi.
- **Weapon Sway & Idle Breathing:** Model senjata berayun dinamis mengikuti gerakan mouse dan bernapas halus saat pemain diam.
- **Physical Shell Casings:** Selongsong peluru kuningan 3D terlempar ke samping atas saat menembak, berputar secara fisik, memantul di lantai, dan dibersihkan otomatis.
- **Multi-Burst Muzzle Flash:** Kilatan moncong senjata multi-bidang dengan rotasi dan skala dinamis.

### C. Bom Granat Tangan (Mekanika Tombol `G`)
* Pemain membawa pasokan granat (starter 2 granat, dapat ditambah dari Lootbox).
* Saat tombol **`G`** ditekan, granat dilontarkan secara parabola mengikuti arah bidikan kamera, memantul di lantai, dan meledak setelah 1.5 detik.
* Menghasilkan **ledakan bola api kuning-merah radius 8 unit dengan Damage 130 AoE**, memusnahkan segerombolan stickman di sekitar titik ledakan.

### D. Sistem Pertahanan: HP & Shield (Armor)
* **Health (HP):** Nilai dasar 100 HP (bar hijau/merah dinamis).
* **Shield (Perisai Energi):** Ditampilkan sebagai bar **Cyan** di atas HP (kapasitas hingga 100 Shield).
* **Mekanisme Penyerapan:** Saat musuh menyerang, **Shield akan menyerap 100% damage terlebih dahulu**. Jika Shield habis tergerus, sisa damage baru mengurangi HP pemain.
* **Bar Damage Punch:** Bar HP dan Shield bergetar (*shake/punch*) saat pemain menerima serangan.

### E. Item Drop & Floating Combat Text
Musuh yang mati meninggalkan item pickup yang berputar dan mengambang di udara:
1. **Medkit Darah:** Kotak putih dengan palang merah neon dan cincin aura berputar. Menyembuhkan **+40 HP** disertai teks melayang **`+40 HP`**.
2. **Kotak Amunisi:** Kotak emas bergaris hitam, mengisi penuh cadangan peluru semua senjata disertai teks melayang **`+AMMO`**.

### F. Peti Misteri (Lootbox Supply Drop)
* Peti neon emas-ungu yang spawn secara berkala di lantai 1 dan lantai 2.
* Di awal permainan (Wave 1), langsung tersedia **2 Lootbox gratis** (1 di lantai bawah, 1 di lantai atas).
* Hadiah yang bisa diperoleh:
  * **+3 Bom Granat [G]**
  * **+50 Shield Energi**
  * **Buff 2X Damage (15 Detik):** Menggandakan damage peluru menjadi 2x lipat!
  * **Buff Speed Boost (15 Detik):** Meningkatkan kelincahan lari 1.5x lipat!
* Status durasi buff aktif ditampilkan secara real-time di sisi kiri layar.

### G. Varian Musuh Stickman 3D & AI Taktis (Overhauled)

| Tipe Musuh | HP | Kecepatan | Damage | Jarak Serang | Karakteristik & Senjata Khusus |
|---|---|---|---|---|---|
| **[1] Runner** | 45 | 5.4 (Sangat Lincah) | 14 | 1.7 (Melee) | Stickman hijau neon bersenjatakan **Pisau Tempur**. Menyerang dengan animasi tebasan (*swing slash*) cepat jarak dekat |
| **[2] Skirmisher** | 65 | 3.4 (Sedang) | 13 | 6 - 16 unit (Mid-Range) | Stickman kuning neon bersenjatakan **Blaster Taktis**. Bergerak menyamping (*strafe flank*) agar musuh tidak berkumpul, menembak laser mid-range dengan verifikasi Line-of-Sight |
| **[3] Commander** | 180 | 2.7 (Tangguh) | Melee 32 / Ranged 22 | Multi-Range (0 - 28 unit) | Stickman merah bertanduk emas dengan **Heavy Plasma Cannon + Bayonet**. Paling berbahaya; mampu **mengkoordinir pasukan** lewat *War Rally Aura* yang memberi buff kecepatan gerak +30% ke kawan di sekitar |
| **[4] Elite Boss** | 380 | 2.6 | 38 | 2.8 (Melee AoE) | Raksasa magenta raksasa yang muncul tiap Wave 3; dijamin 100% drop Medkit + Ammo |

*Fitur AI & Arena Terbuka:*
- **Navigasi Memanjat Ramp ke Lantai 2:** Pintu masuk dan keluar tanjakan ramp dibuat plong terbuka (tanpa pagar pembatas yang menghalangi). Saat pemain berada di lantai 2, musuh berlari menuju tanjakan terdekat dan mendaki ramp hingga ke catwalk lantai 2 untuk mengejar pemain.
- **Tembok Tipis Taktis Lantai 2 (Sniper Cover):** Dilengkapi dinding pelindung tipis setinggi dada dengan celah intip (*peek slit*) di balkon lantai 2, tempat pemain bersembunyi saat membidik musuh dengan Sniper Rifle.
- **Line-of-Sight Raycasting:** Musuh tidak bisa menembak menembus dinding, lantai, atau pilar beton.
- **Soft Separation (Anti-Clumping):** Musuh memiliki gaya tolak-menolak halus (*boid steering*) sehingga tidak menyatu menjadi gumpalan tunggal.

### H. Indikator Arah Panah Saat Di-Hit (Damage Direction Indicator)
* Saat terkena serangan, **panah segitiga merah neon** di sekeliling crosshair seketika menyala dan **berputar otomatis mengarah tepat ke lokasi musuh yang menyerang** (baik dari depan, samping, maupun belakang).
* Panah memudar (*fade out*) secara halus dalam waktu 1 detik.

### I. UX, Audio Prosedural, Pause System & High Score Persistence
* **Menu Pause Sebenarnya (Tombol ESC):** Menekan `ESC` saat bermain tidak menghapus sesi, melainkan membuka Menu Pause (Resume Game, Settings, Quit to Menu) dengan mouse unlocked.
* **Jeda 5 Detik Antar Wave & Countdown:** Teks banner di layar menampilkan hitung mundur persiapan `"WAVE X CLEARED! NEXT WAVE IN 5s... 4s..."`.
* **Tata Letak HUD Rapi:** Alokasi baris HP, baris Shield, dan durasi Buff dipisahkan secara terstruktur dalam panel grid kiri bawah tanpa saling bertabrakan.
* **Persistensi Skor Tertinggi (highscore.json):** Merekam Best Wave, Best Score, Best Kills, dan Best Rank ke penyimpanan lokal, ditampilkan di Main Menu.
* **Gunplay Juice:** Garis neon *Bullet Tracer* melesat dari moncong ke sasaran, percikan api (*impact sparks*) saat peluru mengenai dinding, serta suara dentingan logam (*headshot dink*) saat mengenai kepala musuh.
* **Audio Prosedural Adaptif:** Sintesis 16 file audio termasuk `explosion.wav`, `knife_slash.wav`, `commander_rally.wav`, dan `headshot.wav`.

---

## 4. Panduan Kontrol (How to Play)

| Aksi | Tombol Keyboard / Mouse | Keterangan |
|---|---|---|
| **Gerak Navigasi** | **W, A, S, D** | Maju, Kiri, Mundur, Kanan |
| **Lari Cepat (Sprint)** | **Left Shift (Tahan)** | Efek dynamic FOV (terowongan angin berkecepatan tinggi) |
| **Melompat** | **Space** | Melompati rintangan/peti rendah |
| **Mengarahkan Bidikan** | **Gerakan Mouse** | Full 3D FPS Mouse Look (kursor otomatis terkunci) |
| **Menembak** | **Klik Kiri** | Semi-auto (Pistol/Sniper), Full-auto (SMG) |
| **Scope Zoom (Sniper)** | **Klik Kanan (Tahan)** | Zoom in tajam untuk membidik musuh jarak jauh dari balik sniper cover |
| **Melempar Granat** | **G** | Melempar bom granat ledakan area (AoE) |
| **Reload Manual** | **R** | Mengisi ulang magasin senjata aktif |
| **Ganti Senjata** | **1, 2, 3** atau **Scroll Mouse** | [1] Pistol, [2] SMG, [3] Sniper Rifle |
| **Melontar ke Lantai 2** | **Injak Jump Pad** | Menginjak pad neon di lantai 1 langsung menerbangkan pemain ke atas |
| **Toggle Fullscreen** | **F11** atau **Menu Settings** | Beralih antara mode Jendela dan Fullscreen Layar Penuh secara instan |
| **Pause / Resume Game** | **ESC** | Membuka Menu Pause (Resume, Settings, Quit) tanpa merusak sesi bermain |
| **Keluar Game** | **Tombol QUIT GAME / ALT+F4** | Menutup game dengan aman |

---

## 5. Panduan Menjalankan Game di VS Code

1. **Buka Folder:** Buka Visual Studio Code, pilih **File** -> **Open Folder...** -> pilih folder:
   ```
   E:\Project_AG\BanyakinRepo\Game\FPS\STICKDOWN
   ```
2. **Jalankan:**
   * **Opsi 1 (Paling Praktis):** Tekan tombol **`F5`** di keyboard (konfigurasi `.vscode/launch.json` sudah aktif).
   * **Opsi 2:** Buka file `main.py` lalu klik tombol **▶ (Run Python File)** di pojok kanan atas editor.
   * **Opsi 3:** Lewat Terminal (`Ctrl + ~`):
     ```powershell
     python main.py
     ```

---

## 6. Riwayat Perbaikan & Optimasi Teknis (Bug Fixes History)

1. **Solusi Layar Terpotong (Fullscreen Cropping & High-DPI Scaling Laptop):** Mengaktifkan `SetProcessDpiAwareness(2)` (Per-Monitor DPI Aware) via ctypes sebelum inisialisasi Ursina untuk mencegah DWM Windows melakukan pembesaran virtual (125%/150%) yang memotong layar bawah dan kanan. Ditambah penanganan borderless yang mulus, toggle `F11`, serta HUD layout adaptif dinamis yang aman dari pemotongan di berbagai rasio layar (16:9, 16:10, 4:3, 21:9).
2. **Solusi Whiteout / Layar Putih Silau:** Normalisasi seluruh parameter warna `color.rgb()` dan `color.rgba()` ke rentang `0.0 - 1.0` (skala warna Ursina Engine), mencegah `AmbientLight` mengalami overexposure 7.000%.
3. **Solusi TypeError Recoil Animation:** Mengeliminasi parameter `curve=None` pada method `animate_position()` di `weapons.py` yang memicu error saat menembak.
4. **Solusi Player Jatuh ke Void:** Mengganti model lantai 2D `plane` dengan blok 3D padat `cube` tebal 2 unit, memastikan deteksi raycast kaki `FirstPersonController` stabil di `y = 0.0`.
5. **Akses Lantai 2 Mulus:** Menata ulang posisi balkon dan tanjakan ramp tanpa atap penghalang (open-air), serta melengkapinya dengan 2 unit Jump Pad berbasis `animate_y()` berkurva halus.
6. **Pemisahan Tombol Quit:** Menata ulang layout tombol Main Menu dan Game Over agar tombol `START SURVIVAL` dan `QUIT GAME` berjarak aman dari risiko salah klik pada touchpad laptop.
