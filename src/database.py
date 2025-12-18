import aiosqlite
import os

DB_PATH = "data/dedup.db"

async def init_db():
    # Pastikan folder data ada
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    async with aiosqlite.connect(DB_PATH) as db:
        # Tabel untuk menyimpan event unik yang berhasil diproses
        await db.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                event_id TEXT,
                topic TEXT,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (event_id, topic)
            )
        """)
        await db.commit()

async def is_duplicate(topic: str, event_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM processed_events WHERE topic = ? AND event_id = ?",
            (topic, event_id)
        )
        result = await cursor.fetchone()
        return result is not None

async def mark_as_processed(topic: str, event_id: str):
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO processed_events (topic, event_id) VALUES (?, ?)",
                (topic, event_id)
            )
            await db.commit()
    except aiosqlite.IntegrityError:
        # Menangani race condition jika dua proses mencoba insert bersamaan
        pass

async def get_all_events():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT * FROM processed_events ORDER BY processed_at DESC")
        return await cursor.fetchall()