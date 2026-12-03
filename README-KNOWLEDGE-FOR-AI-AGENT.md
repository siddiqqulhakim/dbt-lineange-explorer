# Knowledge file untuk AI Agent — dbt Lineage Explorer

> Dokumen ini dibuat untuk sesi AI agent berikutnya. Isinya: arsitektur, kontrak data,
> jebakan yang sudah pernah ditemukan, dan titik sambung untuk pengembangan lanjutan.

---

## 1. Apa aplikasi ini

Aplikasi web **lokal** (tidak ada cloud) untuk memvisualisasi lineage tabel dan kolom
dari proyek dbt. Berjalan penuh di mesin user.

- `backend/` - FastAPI + sqlglot, parses `target/manifest.json` (+ `catalog.json`,
  `run_results.json`, `dbt_project.yml`) lalu mengembalikan graf lineage sebagai JSON.
- `web/` - Vite + React 18 + TypeScript + Tailwind + `@xyflow/react` (React Flow v12)
  + `@dagrejs/dagre` untuk layout Left-to-Right.

Dua-duanya independen: frontend memanggil backend lewat proxy Vite (`/api` -> `:8000`)
saat dev, atau lewat path relatif yang sama saat production build disajikan backend.

---

## 2. Keputusan produk yang sudah dikunci

Putusan ini came dari sesi brainstorming bersama user. Jangan diubah tanpa tanya.

| Topik | Putusan |
|---|---|
| Sumber SQL | **Hanya `compiled_code`**. Manifest tanpa itu ditolak dengan pesan "jalankan `dbt compile`". |
| Konsep layer | **Dihapus**. Tidak ada klasifikasi SRC/STG/INT/MRT. Badge node = `resource_type` dbt (source/model/seed/snapshot). |
| Edge | Default **level tabel**. Level kolom muncul saat sebuah kolom di-hover atau diklik (focus mode), sisanya redup 0.25. |
| Badge test | Hijau **hanya** bila `run_results.json` membuktikan test lulus. Tanpa itu: badge netral "N tests". |
| Bahasa UI | **Bahasa Indonesia**; istilah dbt/tabel/kolom tetap English. |
| Nama kolom pada edge | Harus **sama persis** dengan nama kolom di node (lihat jebakan #3). |
| Zoom awal | Tidak boleh lebih kecil dari **45%**; grafik besar dibuka di anchor kiri-atas, bukan dipaksakan muat layar (lihat jebakan #10). |
| Drag kartu | Kartu **tetap** di posisi yang dipakai user; ada tombol "Tata ulang" untuk mengembalikan layout otomatis. |

---

## 3. Alur data

```
manifest.json (+ catalog.json, run_results.json, dbt_project.yml)
   │
   ├─ parser.build_graph()
   │    ├─ node/column metadata  : manifest columns + catalog columns + CAST inference
   │    ├─ table edges            : depends_on.nodes antar model
   │    ├─ dbt tests              : manifest node resource_type=test -> column_name
   │    └─ column edges           : lineage.analyse_sql() -> sqlglot
   │
   └─ ParseResponse (JSON) ──► cache (backend/.cache) ──► frontend React Flow
```

### 3.1 Kontrak API (backend/app/schemas.py)

```
ParseResponse
├── project { name, dialect, dbt_version, source, root_path, has_catalog, has_run_results, has_project_yml }
├── nodes[] { id, name, resource_type, database, schema, alias, relation, description,
│             materialized, path, tags[], columns[], tests{total,passed,failed,unknown},
│             parents[], children[], has_compiled_code, column_count }
│   └── columns[] { name, data_type, description, tags[], tests[], upstream[], inferred }
│        └── upstream[] { node_id, node_name, column }
├── edges[]        { id, source, target, kind:"table" }
├── column_edges[] { id, source, target, kind:"column", source_column, target_column }
├── stats { nodes, models, sources, seeds, snapshots, columns, table_edges, column_edges, tests }
└── warnings[]
```

`id` node = `unique_id` dbt mentah (mis. `model.data_platform.tbl_dp_x`,
`source.data_platform.bronze.component_amt`). Dipakai juga sebagai `sourceHandle`/
`targetHandle` React Flow.

---

## 4. Jebakan yang sudah ditemukan (penting!)

### #1 `compiled_code` hilang di dbt 1.9+
`dbt parse` menulis manifest **tanpa** `compiled_code`; `dbt compile` baru mengisinya.
Proyek user (`Data Platform`) memakai dbt 1.9.11. Karena itu ada
`backend/scripts/offline_compile.py` yang merender `raw_code` secara offline.

### #2 API `sqlglot.lineage` berubah di sqlglot 30
- `lineage(column, sql, schema, ...)` - `schema` kini **positional wajib** (boleh `None`).
- `column=None` mengembalikan **dict semua kolom** sekaligus (jauh lebih cepat).
- `Scope.columns` kini **list** `exp.Column`, bukan dict. `Scope.sources` = dict alias -> Table|Scope.
- `scope.expression.selects` = list of string (nama alias).

Kode di `backend/app/lineage.py` sudah mengikuti. Jangan turunkan sqlglot ke < 25 tanpa
menyesuaikan ulang.

### #3 Nama kolom harus identik antara edge dan node
SQL Snowflake menormalkan identifier jadi HURUF BESAR (`ORDER_ID`), sedangkan `schema.yml`
biasanya menulis `order_id`. React Flow membuang edge jika `sourceHandle` tidak ada.
Solusi yang dipakai:
- backend `parser._canonical_column()` mengembalikan nama kolom **persis seperti node
  mendeklarasikannya**;
- frontend `App.tsx` memetakan nama kolom secara case-insensitive ke nama node, dan
  melewati edge yang tidak ketemu.

### #4 `SELECT *` + UNION + `EXCLUDE`
`sqlglot.lineage` berhenti di ekspresi antara (bukan tabel) untuk pola
`CLEAN_COMPONENTS.* exclude (...)` dan CTE berbentuk UNION. Karena itu ada resolver
sendiri: `lineage.trace_column(scope, name)` yang menelusuri `Scope.sources`,
`Scope.columns`, `set_operation_scopes`, dan `subquery_scopes` sampai ke tabel dasar.

### #5 Hati-hati dengan `_matching_columns`
Kalau satu scope punya banyak kolom bernama sama (hasil ekspansi `*`), iterasi per kolom
menggandakan hasil secara eksponen. Resolver memakai **daftar alias unik** per referensi,
dan semua edge di-de-dupe (`_dedupe_edges`).

### #6 Pydantic: field bernama `schema`
`BaseModel` punya atribut `schema` (deprecated) sehingga muncul warning. Solusinya field
`db_schema` dengan `alias="schema"` + `populate_by_name=True`. FastAPI tetap
menyeriakan JSON sebagai `"schema"` (karena `by_alias=True`).

### #7 Cache disk bisa basi
`backend/.cache` menyimpan hasil parse berdasarkan hash file. Kalau logika parser
berubah, **naikkan `PARSER_VERSION` di `backend/app/cache.py`**.

### #8 React Flow v12: objek node baru menghapus `measured`
`adoptUserNodes` di @xyflow/system mengambil ukuran node **dari objek user**, bukan dari
node internal sebelumnya:

```js
measured: { width: userNode.measured?.width, height: userNode.measured?.height }
```

Kalau objek node dibuat ulang (mis. setiap hover()), `measured` jadi `undefined`, dan
`nodeHasDimensions()` mengembalikan false -> node dirender dengan
`visibility: hidden` dan bounds-nya jadi tidak valid (fitView menghasilkan viewport
aneh). **Solusi: sertakan `width` dan `height` eksplisit di setiap node**
(`nodeHasDimensions` memakai `measured?.width ?? node.width`).

### #9 Node yang di-drag harus dikendalikan lewat `useNodesState`
Kalau `nodes` dikirim sebagai prop tanpa `onNodesChange`, posisi node tidak pernah
disimpan: tiap render node kembali ke posisi layout, sehingga drag terasa "melompat"
dan node bisa meleset jauh. Pola yang dipakai sekarang:

- `useNodesState` + `onNodesChange` (React Flow menerapkan perubahan posisi).
- Posisi manual disimpan di state terpisah (`manualPositions`) saat `onNodeDragStop`,
  lalu digabung dengan hasil layout dagre.
- Efek pemicu `data` (dimming/depth filter) **tidak boleh** menulis ulang `position`.

### #10 Zoom awal jangan `fitView` polos
`fitView` pada graf besar (39 source bertumpuk -> tinggi ~16.000 px) menghasilkan zoom
di bawah 10% sehingga kartu jadi 24x3 px dan terlihat "blank". Aplikasi memakai
`MIN_READABLE_ZOOM = 0.45` dan menganchor viewport per sumbu (pusat kalau muat, tepi
atas/kiri kalau tidak). Lihat `applyReadableViewport()` di `web/src/App.tsx`.

---

## 5. Titik sambung untuk pengembangan

| Ingin menambahkan | Buka |
|---|---|
| Endpoint / cara muat proyek baru | `backend/app/main.py` |
| Aturan ekstraksi metadata kolom | `backend/app/parser.py` (`_merge_columns`, `_apply_sql_columns`) |
| Algoritma lineage kolom | `backend/app/lineage.py` (`analyse_sql`, `trace_column`) |
| Proyek demo | `backend/app/sample_project.py` (SQL per model ada di `MODEL_SQL`) |
| Node/edge React Flow | `web/src/App.tsx` (`nodes`, `flowEdges`, `applyReadableViewport`) |
| Posisi node & viewport awal | `web/src/App.tsx` (`layoutPositions`, `manualPositions`) |
| Tampilan kartu tabel | `web/src/components/TableNode.tsx` |
| Tooltip | `web/src/components/Tooltip.tsx` |
| Layout dagre + batas graph | `web/src/layout.ts` (`layoutGraph`, `graphBounds`) |
| Rantai lineage kolom (frontend) | `web/src/lineageContext.ts` (`computeColumnChain`) |

### Menambah dialect
1. Tambah ke `DIALECTS` di `backend/app/main.py`.
2. Tambah ke daftar di `web/src/components/ProjectPickerModal.tsx` (fallback ada di `App.tsx`).

### Menambah sumber metadata
Misal menambah `run_results.json` untuk status test -> sudah ada di
`parser._test_status_map()`.

---

## 6. Cara menjalankan & menguji

```bash
# backend
cd backend
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# frontend
cd web
npm install
npm run dev          # http://localhost:5173
npm run build        # tsc --noEmit && vite build  (harus bersih)
```

Backend punya venv sendiri di `backend/.venv` (fastapi, uvicorn, pydantic, pyyaml,
sqlglot, jinja2, python-multipart). **Jangan** memakai `.venv` root repo - itu venv
dbt/snow-domain dan tidak punya fastapi/sqlglot.

### Uji cepat tanpa browser
```bash
curl -s http://127.0.0.1:8000/api/sample-project | head -c 200
curl -s -X POST http://127.0.0.1:8000/api/parse-path -H "Content-Type: application/json" \
  -d '{"path":"C:/.../offline-target","dialect":"snowflake"}'
```

### Uji tampilan
Chrome terpasang di `C:/Program Files/Google/Chrome/Application/chrome.exe`. Pola yang
dipakai: `puppeteer-core` (tanpa download Chromium) di folder sementara, buka
`http://127.0.0.1:8000` setelah `npm run build` (backend menyajikan `web/dist`), klik
"Load Demo Project", lalu periksa `.react-flow__edge.animated` untuk cek focus mode.

---

## 7. Data contoh yang sudah dipakai

- **Demo** (`backend/app/sample_project.py`): 4 source (raw_orders, raw_customers,
  raw_products, raw_payments), 4 model staging, 1 intermediate, 2 mart. 11 node,
  55 column edge, 19 test.
- **Proyek asli user**: `Data Platform/build/dev/dbt` (dbt_project.yml `name:
  data_platform`, 17 model `tbl_dp_*` di `models/silver/`, 39 source di schema bronze).
  Manifest hasil `dbt parse` (tidak ada `compiled_code`) -> butuh `dbt compile` dengan
  kredensial Snowflake, atau `scripts/offline_compile.py`.
  Hasil offline: 57 node, 344 column edge, 328 test.
