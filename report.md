Laporan Desain: Layanan Aggregator Event

Laporan ini merinci desain arsitektur dan keputusan implementasi untuk layanan aggregator event, sesuai dengan spesifikasi UTS.

1. Pendahuluan

Tujuan proyek ini adalah membangun layanan aggregator event yang reliable dan idempotent. Layanan harus mampu menerima event dalam jumlah besar, memvalidasinya, memprosesnya secara asinkron, dan memastikan bahwa setiap event unik (berdasarkan topic dan event_id) hanya diproses satu kali, bahkan jika diterima berkali-kali atau jika layanan di-restart.

2. Desain Arsitektur

Arsitektur sistem ini dirancang untuk memisahkan ingestion (penerimaan) dari processing (pengolahan).

FastAPI (Ingestion): Berfungsi sebagai entrypoint API. Endpoint POST /publish menerima event, melakukan validasi skema (via Pydantic) dengan sangat cepat, dan langsung memasukkan event ke asyncio.Queue (antrian in-memory).

Asyncio Queue (Buffer): Berfungsi sebagai buffer internal. Ini memungkinkan endpoint /publish merespon dengan cepat (status 202 Accepted) tanpa harus menunggu pemrosesan selesai.

Background Worker (Processing): Sebuah background task (asyncio.create_task) berjalan terus-menerus, mengambil event satu per satu dari antrian.

SQLite (Persistence): Worker berinteraksi dengan database SQLite untuk melakukan dua hal:
a.  Deduplikasi: Mengecek dan mencatat di tabel dedup_store.
b.  Penyimpanan: Menyimpan event unik di tabel processed_events.

3. Model Event & API

Model Event: Didefinisikan dalam src/models.py menggunakan Pydantic. Ini memberlakukan validasi tipe data dan keberadaan field (seperti topic, event_id, timestamp). Jika event gagal validasi, FastAPI otomatis mengembalikan HTTP 422.

API Endpoints:

POST /publish: Menerima Event tunggal atau List[Event]. Didesain asinkron agar bisa langsung memasukkan ke antrian tanpa blocking.

GET /events: Mengambil data langsung dari tabel processed_events di SQLite, memastikan data yang dikembalikan adalah data yang sudah pasti unik dan tersimpan.

GET /stats: Menggabungkan data:

received & duplicate_dropped: Diambil dari state in-memory (dikelola oleh worker dan endpoint /publish).

unique_processed & topics: Diambil dari database SQLite (SELECT COUNT(*) dan SELECT DISTINCT). Ini memastikan statistik ini akurat bahkan setelah restart.

uptime: Dihitung saat runtime.

4. Idempotency & Deduplication

Ini adalah inti dari reliability sistem.

Strategi: Kunci unik adalah komposit dari (topic, event_id).

Implementasi: Kami menggunakan tabel dedup_store di SQLite dengan PRIMARY KEY (topic, event_id).

Alur Kerja Worker:

Worker mengambil event E dari antrian.

Worker mencoba menjalankan: INSERT INTO dedup_store (topic, event_id) VALUES (E.topic, E.event_id).

Kasus 1 (Unik): INSERT berhasil. Worker melanjutkan untuk menyimpan E ke tabel processed_events.

Kasus 2 (Duplikat): INSERT gagal karena Primary Key constraint (sqlite3.IntegrityError). Worker mencatat ini sebagai duplikat (duplicate_dropped++) dan tidak memproses event lebih lanjut.

Logging: Duplikasi yang terdeteksi dicatat sebagai logging.WARNING untuk visibilitas.

5. Reliability & Ordering

a. At-least-once Delivery & Crash Tolerance

Sistem ini dirancang untuk skenario at-least-once. Publisher (klien) mungkin mengirim event yang sama dua kali.

Reliability: Dijamin oleh deduplikasi idempotent di sisi aggregator. Tidak peduli berapa kali event (T1, E1) dikirim, ia hanya akan disimpan satu kali di processed_events.

Crash Tolerance: Ini adalah keunggulan utama penggunaan SQLite (file-based) daripada in-memory set.

Saat worker memproses event (T1, E1), INSERT ke dedup_store bersifat atomic dan durable (persisten ke disk).

Jika aggregator crash dan di-restart (misalnya, docker restart my-aggregator), state dedup_store tetap ada (karena di-mount via volume Docker).

Jika publisher mengirim ulang (T1, E1) setelah restart, worker akan mengecek ke dedup_store, menemukan entry yang sudah ada, dan menolaknya sebagai duplikat. Reprocessing berhasil dicegah.

b. Ordering (Urutan)

Total Ordering: Tidak Dibutuhkan dan Tidak Dijamin.

Penjelasan: Dalam konteks aggregator ini, total ordering (memastikan event diproses sesuai urutan timestamp global) tidak diperlukan. Yang terpenting adalah eventual consistency dan idempotency—bahwa akhirnya semua event unik tercatat, dan duplikat dibuang.

Jaminan yang Diberikan:

asyncio.Queue bersifat FIFO (First-In, First-Out). Ini memberikan jaminan ordering pada saat ingestion.

Namun, karena pemrosesan bersifat asinkron (misalnya, satu task worker mungkin sedikit tertunda oleh I/O), ordering yang ketat saat penulisan ke DB tidak dijamin 100%.

Kesimpulan: Untuk kasus penggunaan aggregator (misalnya, menghitung statistik, menyimpan log unik), jaminan ordering tidak sekritis jaminan idempotency. Desain ini mengutamakan throughput dan reliability (deduplikasi) di atas strict ordering.

6. Desain Docker

Base Image: python:3.11-slim digunakan untuk ukuran yang kecil.

Non-Root User: appuser dibuat dan digunakan (USER appuser). Ini adalah praktik keamanan standar untuk mencegah privilege escalation jika terjadi celah keamanan di aplikasi.

Persistensi: Bagian krusial adalah RUN mkdir persistent_data && chown -R appuser:appuser ./persistent_data. Ini memastikan appuser (yang non-root) memiliki izin tulis ke direktori tempat SQLite akan menyimpan file .db-nya.

Volume: Di docker-compose.yml (dan di docker run), volume -v ./persistent_data:/app/persistent_data adalah wajib untuk menjamin crash tolerance.

7. Unit Tests

Test suite (tests/test_main.py) menggunakan pytest dan httpx untuk menguji aplikasi secara asinkron.

Cakupan Tes:

Validasi Skema: Memastikan event buruk ditolak (HTTP 422).

Validasi Dedup: Mengirim 3 event (A, B, A) dan memastikan stats akhir: received=3, unique=2, dropped=1.

Konsistensi Endpoint: Memastikan GET /events?topic=... hanya mengembalikan event unik yang benar.

Persistensi Dedup (PENTING): test_dedup_persistence mensimulasikan restart dengan mengirim event A, mereset state in-memory, lalu mengirim event A lagi. Tes ini memastikan bahwa unique_processed tetap 1 dan duplicate_dropped menjadi 1, membuktikan bahwa dedup_store SQLite bekerja pasca-restart.

Stress Kecil: Mengirim 100 event (20% duplikat) untuk memastikan performa tetap wajar.