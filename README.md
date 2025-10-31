Layanan Aggregator Event (UTS)

Proyek ini adalah implementasi layanan aggregator event berbasis Python (FastAPI) yang memenuhi spesifikasi Ujian Tengah Semester. Layanan ini menerima event, melakukan validasi skema, memprosesnya secara asinkron, melakukan deduplikasi yang persisten, dan menyediakan endpoint untuk statistik dan pengambilan data.

Fitur Utama

API (FastAPI): Endpoint POST /publish, GET /events, dan GET /stats.

Validasi Skema: Menggunakan Pydantic untuk memastikan semua event yang masuk sesuai format.

Pemrosesan Asinkron: Event yang masuk (ingestion) dipisah dari pemrosesan (processing) menggunakan asyncio.Queue.

Idempotency & Deduplikasi: Hanya memproses event dengan (topic, event_id) unik.

Persistensi: Deduplikasi tahan restart menggunakan database SQLite (dedup_store). Event unik juga disimpan secara persisten.

Dockerized: Dockerfile disediakan untuk build image yang siap produksi (non-root user, slim base image).

Testing: Unit test (pytest) mencakup validasi, deduplikasi, dan persistensi.

Bonus (Docker Compose): Termasuk docker-compose.yml yang menjalankan aggregator dan publisher (skrip load test) dalam satu jaringan.

Struktur Proyek

.
├── src/
│   ├── main.py           # Aplikasi FastAPI (endpoints, startup/shutdown)
│   ├── models.py         # Model Pydantic (Event, StatsResponse)
│   ├── database.py       # Logika interaksi database (aiosqlite)
│   ├── worker.py         # Background worker (pemroses antrian)
│   └── publisher_script.py # (Bonus) Skrip untuk load testing
├── tests/
│   └── test_main.py      # Unit tests (pytest)
├── persistent_data/      # (Dibuat saat runtime) Menyimpan file .db
├── .gitignore
├── Dockerfile            # Wajib
├── docker-compose.yml    # Bonus
├── requirements.txt      # Dependensi Python
├── README.md             # (File ini)
└── report.md             # Laporan Desain


Cara Build dan Run (Wajib: Docker)

Prasyarat: Docker Engine terinstal.

Build Image Docker:
Buka terminal di root proyek dan jalankan:

docker build -t uts-aggregator .


Run Container Docker:
Jalankan perintah berikut untuk menjalankan container.

docker run --name my-aggregator -p 8080:8080 \
       -v ./persistent_data:/app/persistent_data \
       -d uts-aggregator


Penjelasan Perintah:

--name my-aggregator: Memberi nama container.

-p 8080:8080: Memetakan port 8080 di host Anda ke port 8080 di container.

-v ./persistent_data:/app/persistent_data: (SANGAT PENTING) Ini me-mount direktori persistent_data di host Anda ke direktori /app/persistent_data di container. Ini adalah cara database SQLite bertahan (persistent) bahkan jika container dihentikan atau dihapus.

-d: Menjalankan container di detached mode (background).

uts-aggregator: Nama image yang akan dijalankan.

Cara Build dan Run (Bonus: Docker Compose)

Prasyarat: Docker dan docker-compose terinstal.

Metode ini akan menjalankan layanan aggregator DAN skrip publisher yang akan mengirimkan 5.000 event (dengan 20% duplikasi) secara otomatis.

Build dan Run:
Cukup jalankan perintah berikut di root proyek:

docker-compose up --build


Melihat Log:
Anda akan melihat log interleaved dari aggregator_service (menerima event) dan publisher_load_test (mengirim event).

Menghentikan:
Tekan Ctrl+C di terminal, lalu jalankan:

docker-compose down


Data akan tetap tersimpan di ./persistent_data di host Anda.

Endpoint API

(Asumsi berjalan di http://localhost:8080)

1. POST /publish

Menerima satu atau batch event.

Contoh (Single Event):

curl -X POST "http://localhost:8080/publish" -H "Content-Type: application/json" -d \
'{
  "topic": "user_logins",
  "event_id": "evt_12345",
  "timestamp": "2025-10-31T10:00:00Z",
  "source": "web_app",
  "payload": { "user_id": "u-abc", "ip": "192.168.1.1" }
}'


Contoh (Batch Event):

curl -X POST "http://localhost:8080/publish" -H "Content-Type: application/json" -d \
'[
  {
    "topic": "user_logins",
    "event_id": "evt_12346",
    "timestamp": "2025-10-31T10:01:00Z",
    "source": "web_app",
    "payload": { "user_id": "u-xyz" }
  },
  {
    "topic": "payments",
    "event_id": "pay_567",
    "timestamp": "2025-10-31T10:02:00Z",
    "source": "payment_gw",
    "payload": { "amount": 50000, "status": "success" }
  }
]'


2. GET /events?topic=...

Mengambil event unik yang telah diproses untuk topic tertentu.

Contoh:

curl -X GET "http://localhost:8080/events?topic=user_logins"


Respon:

[
  {
    "topic": "user_logins",
    "event_id": "evt_12345",
    "timestamp": "2025-10-31T10:00:00Z",
    "source": "web_app",
    "payload": { "user_id": "u-abc", "ip": "192.168.1.1" }
  },
  {
    "topic": "user_logins",
    "event_id": "evt_12346",
    "timestamp": "2025-10-31T10:01:00Z",
    "source": "web_app",
    "payload": { "user_id": "u-xyz" }
  }
]


3. GET /stats

Melihat statistik operasional.

Contoh:

curl -X GET "http://localhost:8080/stats"


Respon:

{
  "received": 5000,
  "unique_processed": 4000,
  "duplicate_dropped": 1000,
  "topics": [
    "topic_1",
    "topic_0",
    "topic_3",
    "topic_2",
    "topic_4"
  ],
  "uptime_seconds": 120.5
}


Menjalankan Unit Tests

Prasyarat: Sudah meng-install requirements.txt (terutama pytest, pytest-asyncio, httpx).

Pastikan Anda berada di direktori root proyek.

Jalankan pytest:

# Menginstall dependensi (jika belum)
pip install -r requirements.txt

# Menjalankan tes
python -m pytest -v
