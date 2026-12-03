# dbt Lineage Explorer

Aplikasi web lokal untuk melihat **lineage tabel dan lineage kolom** dari sebuah proyek
dbt, digambar sebagai grafik node interaktif bergaya dark mode.

Semuanya berjalan di komputer Anda sendiri: tidak ada data yang dikirim ke server luar.

---

## 1. Apa yang bisa dilakukan

- **Melihat seluruh pipeline dbt** sebagai grafik: source di kiri, model di kanan,
  panah menunjukkan arah data mengalir.
- **Menelusuri lineage per kolom**: arahkan kursor ke sebuah kolom, seluruh rantai
  upstream → downstream kolom itu menyala biru, sisanya meredup.
- **Melihat metadata kolom**: tipe data, deskripsi dari `schema.yml`, daftar `dbt test`
  (not_null, unique, accepted_values, relationships), dan kolom asalnya.
- **Mencari tabel/kolom** dengan `Ctrl + K`, lalu kanvas otomatis pan & zoom ke sana.
- **Memuat proyek** lewat pilih folder dari browser, lewat path folder lokal, atau lewat
  proyek demo bawaan.
- **Menata tampilan sendiri**: kartu tabel bisa digeser ke posisi yang kamu mau, dan
  tombol **Tata ulang** mengembalikan posisi otomatis.

---

## 2. Yang perlu disiapkan

| Kebutuhan | Keterangan |
|---|---|
| Python 3.10+ | Untuk backend FastAPI |
| Node.js 18+ | Untuk frontend Vite |
| `target/manifest.json` | Hasil `dbt compile` (lihat bagian di bawah) |

### Penting: manifest harus berisi `compiled_code`

Aplikasi membaca SQL hasil compile (`compiled_code`) untuk menelusuri lineage kolom.
Kalau manifest Anda belum punya bagian itu, jalankan dulu:

```bash
dbt compile          # di folder proyek dbt Anda
```

`dbt compile` butuh koneksi ke warehouse (Snowflake/BigQuery/dsb). Kalau Anda tidak
punya koneksi di mesin ini, ada cara alternatif yang dijelaskan di
[Bagian 6](#6-kalau-tidak-bisa-dbt-compile-di-mesin-ini).

---

## 3. Menjalankan aplikasi

### Windows (PowerShell)

```powershell
cd dbt-lineage-explorer
.\start.ps1
```

### Linux / macOS (bash)

```bash
cd dbt-lineage-explorer
./start.sh
```

Script di atas akan membuat virtual environment, memasang dependensi, lalu
menjalankan dua proses sekaligus:

- Backend API: <http://localhost:8000> (dokumentasi interaktif: `/docs`)
- Frontend: <http://localhost:5173> ← **buka yang ini di browser**

Buka <http://localhost:5173> setelah script berjalan.

### Menjalankan manual (kalau mau pisah terminal)

```bash
# terminal 1 - backend
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# terminal 2 - frontend
cd web
npm install
npm run dev
```

---

## 4. Cara memakai

Saat pertama dibuka, muncul jendela **Pilih proyek dbt**. Ada tiga cara memuat proyek:

### A. Pilih Folder (dari browser)

Klik **Select dbt Project Folder**, lalu pilih folder proyek dbt Anda.

Aplikasi hanya mengambil 4 file dari folder tersebut:

| File | Wajib? | Isinya |
|---|---|---|
| `dbt_project.yml` | tidak | nama proyek |
| `target/manifest.json` | **ya** | definisi model, source, test, SQL hasil compile |
| `target/catalog.json` | tidak | tipe data kolom (dari warehouse) |
| `target/run_results.json` | tidak | hasil test dbt (hijau = lulus) |

Folder besar seperti `.venv` atau `dbt_packages` **tidak pernah** diunggah - penyaringan
happening di sisi browser sebelum file dikirim.

### B. Local Folder Path

Ketik path folder proyek dbt, misalnya:

```
C:\work\my-dbt-project
```

Path boleh menunjuk langsung ke folder `target/` juga. Pilih SQL dialect yang sesuai
(Snowflake, BigQuery, Postgres, DuckDB), lalu klik **Load Project**.

> Untuk proyek dbt 1.9 yang dijalankan di Snowflake, pilih **Snowflake**.

### C. Proyek Terakhir / Demo

Proyek yang pernah dimuat tersimpan di browser Anda (`localStorage`) dan bisa dibuka
kembali dengan satu klik. Tombol **Load Demo Project** memuat pipeline e-commerce
sintetis untuk mencoba semua fitur tanpa perlu proyek sungguhan.

### Cara membaca grafik

| Elemen | Arti |
|---|---|
| Badge abu-abu `source` | tabel sumber (raw / bronze) |
| Badge biru `model` | model dbt |
| Panah tipis | aliran antar tabel |
| Arahkan ke kolom | rantai lineage kolom menyala, tabel lain meredup |
| Klik kolom | rantai dikunci (klik area kosong untuk melepas) |
| Badge centang hijau | semua `dbt test` tabel itu lulus (butuh `run_results.json`) |
| Dropdown Depth | batasi tingkat lineage yang ditampilkan (`+1`, `+2`, atau semua) |
| Tombol `+` / `-` | perbesar / perkecil tampilan |
| Tombol ⛶ | pas ke layar (lihat seluruh grafik sekaligus, jadi zoom-nya kecil) |
| Tombol ▦ | tata ulang posisi kartu ke layout otomatis |
| MiniMap (kanan bawah) | peta kecil seluruh grafik; klik/drag untuk berpindah tampilan |

> Grafik yang besar dibuka pada zoom yang masih terbaca (±45%), bukan diperkecil sampai
> muat seluruh layar. Kalau seluruh grafik mau dilihat sekaligus, pakai tombol ⛶ atau
> MiniMap.

---

## 5. Membuat versi produksi (opsional)

```bash
cd web
npm run build
```

Hasilnya ada di `web/dist`. Backend FastAPI sudah otomatis menyajikan folder tersebut,
jadi seluruh aplikasi bisa dijalankan dari satu port:

```bash
cd backend
.venv/Scripts/python -m uvicorn app.main:app --port 8000
```

 lalu buka <http://localhost:8000>.

---

## 6. Kalau tidak bisa `dbt compile` di mesin ini

`dbt compile` memerlukan koneksi ke warehouse. Untuk_machine yang tidak punya
kredensial, tersedia kompilasi offline:

```bash
cd backend
.venv/Scripts/python scripts/offline_compile.py "C:\path\ke\proyek-dbt"
```

Script ini merender `raw_code` setiap model menjadi `compiled_code` dengan meniru
konteks dbt (`ref`, `source`, `var`, `this`), lalu menulis hasilnya ke
`<proyek>/offline-target/manifest.json`.

Setelah itu, muat folder `offline-target` tersebut lewat **Local Folder Path**.

> Hasil offline adalah perkiraan, bukan hasil `dbt compile` sungguhan. Kalau Anda
> punya akses ke warehouse, selalu utamakan manifest asli.

---

## 7. Kalau ada masalah

| Gejala | Penyebab & solusi |
|---|---|
| `manifest.json tidak memiliki compiled_code` | Jalankan `dbt compile`, atau pakai `scripts/offline_compile.py` |
| `manifest.json tidak ditemukan` | Path salah, atau folder belum pernah di-`dbt compile` |
| Layar terlihat kosong setelah digeser | Geser pakai MiniMap, lalu tekan ⛶ untuk pas ke layar |
| Kartu ikut tergeser sendiri | Tekan ▦ (Tata ulang) untuk mengembalikan posisi otomatis |
| Kolom tidak punya garis lineage | SQL memakai macro yang tidak bisa di-parse; kolom dengan nama sama antar tabel tetap dicocokkan |
| Tipe data kolom kosong | `catalog.json` belum ada (butuh `dbt docs generate`); sebagian tipe disimpulkan dari `CAST(...)` |
| Badge hijau tidak muncul | `run_results.json` belum ada, jadi status lulus belum diketahui |
| Frontend tidak bisa menghubungi backend | Pastikan backend jalan di port 8000 (`http://localhost:8000/docs` harus terbuka) |

---

## 8. Isi folder

```
dbt-lineage-explorer/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI: endpoint, CORS, sajikan frontend hasil build
│   │   ├── parser.py        # manifest + catalog -> graf lineage
│   │   ├── lineage.py       # lineage kolom dengan sqlglot
│   │   ├── sample_project.py# proyek demo e-commerce
│   │   ├── schemas.py       # model data API
│   │   └── cache.py         # cache hasil parse di disk
│   ├── scripts/
│   │   └── offline_compile.py  # kompilasi dbt tanpa koneksi warehouse
│   └── requirements.txt
├── web/
│   └── src/                 # React + TypeScript + Tailwind + React Flow
├── start.ps1
├── start.sh
├── README.md
└── README-KNOWLEDGE-FOR-AI-AGENT.md   # arsitektur & jebakan untuk sesi AI agent berikutnya
```

---

## 9. Ringkasan API

| Method | Endpoint | Fungsi |
|---|---|---|
| `POST` | `/api/parse-files` | Upload `manifest.json`, `catalog.json`, `dbt_project.yml`, `run_results.json` |
| `POST` | `/api/parse-path` | Baca proyek dari path folder lokal |
| `GET` | `/api/sample-project` | Proyek demo bawaan |
| `GET` | `/api/dialects` | Daftar SQL dialect yang didukung |
| `GET` | `/api/health` | Pengecek hidup server |
