# Laporan UTS Sistem Terdistribusi: Pub-Sub Log Aggregator

**Nama:** Rianto Padli
**NIM:** 11221049
**Mata Kuliah:** Sistem Terdistribusi  
**Link Repository:** https://github.com/riantopadli/UTS-sister 
**Link Video Demo:** [Isi Link YouTube Anda]

---

## 1. Ringkasan Sistem dan Arsitektur

Sistem ini adalah layanan **Log Aggregator** berbasis pola *Publish-Subscribe* yang dirancang untuk menangani aliran *event* dari berbagai sumber dengan jaminan pengiriman *at-least-once*. Sistem dibangun menggunakan bahasa pemrograman **Python** dengan framework **FastAPI** untuk antarmuka HTTP dan manajemen *concurrency*.

### Komponen Utama:
1.  **Publisher (Client):** Mengirimkan *log/event* melalui endpoint HTTP REST.
2.  **API Gateway (FastAPI):** Menerima *request*, memvalidasi skema data, dan menempatkan *event* ke dalam antrean internal (*In-Memory Queue*).
3.  **Broker/Queue (asyncio.Queue):** Bertindak sebagai *buffer* sementara untuk memisahkan proses penerimaan (*producing*) dan pemrosesan (*consuming*).
4.  **Idempotent Consumer:** Worker latar belakang yang mengambil *event* dari antrean, memeriksa duplikasi, dan memproses data.
5.  **Deduplication Store (SQLite):** Penyimpanan persisten lokal untuk mencatat `event_id` yang telah sukses diproses guna mencegah pemrosesan ganda.

### Diagram Arsitektur

```mermaid
graph LR
    P[Publisher] -->|POST /publish| A[API Endpoint]
    A -->|Validation| Q[(In-Memory Queue)]
    
    subgraph "Aggregator Service (Container)"
        Q -->|Dequeue| C[Consumer Worker]
        C -->|Check Existence| DB[(SQLite Dedup Store)]
        
        DB -- "Found (Duplicate)" --> C
        DB -- "Not Found" --> W[Process & Save]
        W --> DB
    end