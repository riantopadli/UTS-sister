import aiosqlite
import logging
import json
from .models import Event
from sqlite3 import IntegrityError

# Path ke database. Disimpan di direktori terpisah agar mudah di-mount di Docker.
DB_PATH = "/app/persistent_data/aggregator.db"

async def init_db():
    """
    Menginisialisasi tabel database jika belum ada.
    Dua tabel dibuat:
    1. dedup_store: Untuk mencatat (topic, event_id) yang unik.
    2. processed_events: Untuk menyimpan event lengkap yang telah diproses.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        # Tabel ini menggunakan composite PRIMARY KEY untuk deduplikasi
        await db.execute("""
            CREATE TABLE IF NOT EXISTS dedup_store (
                topic TEXT NOT NULL,
                event_id TEXT NOT NULL,
                processed_at TEXT DEFAULT (STRFTIME('%Y-%m-%dT%H:%M:%fZ', 'NOW')),
                PRIMARY KEY (topic, event_id)
            )
        """)
        
        # Tabel ini menyimpan event yang lolos dedup
        await db.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                event_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                source TEXT NOT NULL,
                payload TEXT NOT NULL
            )
        """)
        await db.commit()
    logging.info(f"Database initialized at {DB_PATH}")

async def check_and_mark_processed(db: aiosqlite.Connection, event: Event) -> bool:
    """
    Mencoba memasukkan event ke dedup_store.
    Jika berhasil, event ini baru (return False).
    Jika gagal karena PRIMARY KEY constraint (IntegrityError), event ini duplikat (return True).
    """
    try:
        await db.execute(
            "INSERT INTO dedup_store (topic, event_id) VALUES (?, ?)",
            (event.topic, event.event_id)
        )
        await db.commit()
        # Berhasil insert, berarti event ini BARU
        return False
    except IntegrityError:
        # Gagal insert karena (topic, event_id) sudah ada
        return True
    except Exception as e:
        logging.error(f"Error checking duplicate: {e}")
        # Asumsikan duplikat jika ada error lain untuk keamanan
        return True

async def store_event(db: aiosqlite.Connection, event: Event):
    """
    Menyimpan event yang telah divalidasi ke tabel processed_events.
    Payload disimpan sebagai JSON string.
    """
    try:
        await db.execute(
            """
            INSERT INTO processed_events (topic, event_id, timestamp, source, payload)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                event.topic,
                event.event_id,
                event.timestamp.isoformat(),
                event.source,
                json.dumps(event.payload)
            )
        )
        await db.commit()
    except Exception as e:
        logging.error(f"Error storing event {event.event_id}: {e}")
        await db.rollback()

async def get_events_by_topic(db: aiosqlite.Connection, topic: str) -> list[dict]:
    """
    Mengambil semua event yang unik berdasarkan topic dari tabel processed_events.
    """
    cursor = await db.execute(
        "SELECT topic, event_id, timestamp, source, payload FROM processed_events WHERE topic = ?",
        (topic,)
    )
    rows = await cursor.fetchall()
    
    # Konversi rows (tuples) ke list of dicts
    events = []
    for row in rows:
        events.append({
            "topic": row[0],
            "event_id": row[1],
            "timestamp": row[2],
            "source": row[3],
            "payload": json.loads(row[4]) # Parse JSON string kembali ke dict
        })
    return events

async def get_db_stats(db: aiosqlite.Connection) -> tuple[int, list[str]]:
    """
    Mengambil statistik unique_processed dan daftar topics dari database.
    """
    # Hitung event unik
    cursor = await db.execute("SELECT COUNT(*) FROM processed_events")
    unique_count = (await cursor.fetchone())[0]
    
    # Ambil daftar topic unik
    cursor = await db.execute("SELECT DISTINCT topic FROM processed_events")
    topics = [row[0] for row in await cursor.fetchall()]
    
    return unique_count, topics
