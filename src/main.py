import asyncio
import logging
import os
from fastapi import FastAPI, HTTPException, Body, Query
from contextlib import asynccontextmanager
from typing import List, Union, Dict, Any
from .models import Event, StatsResponse
from .database import init_db, DB_PATH, get_events_by_topic, get_db_stats
from .worker import process_event_queue
from datetime import datetime, timezone
import aiosqlite

# Konfigurasi logging dasar
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# State aplikasi yang akan di-share
# 'queue' untuk antrian event in-memory
# 'stats' untuk statistik runtime (received & duplicate_dropped)
# 'topics_set' untuk daftar topic unik (in-memory, di-refresh dari DB di /stats)
# 'start_time' untuk menghitung uptime
app_state: Dict[str, Any] = {
    "queue": asyncio.Queue(),
    "worker_task": None,
    "stats": {
        "received": 0,
        "unique_processed": 0, # Akan disinkronkan dari DB
        "duplicate_dropped": 0
    },
    "topics_set": set(),
    "start_time": datetime.now(timezone.utc)
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manajemen startup dan shutdown aplikasi.
    """
    logging.info("Application startup...")
    
    # Pastikan direktori untuk database ada
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    # Inisialisasi database
    await init_db()
    
    # Muat stats 'unique_processed' dan 'topics' dari DB jika restart
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            unique_count, topics = await get_db_stats(db)
            app_state["stats"]["unique_processed"] = unique_count
            app_state["topics_set"] = set(topics)
            logging.info(f"Loaded persistent stats: {unique_count} unique events, {len(topics)} topics.")
    except Exception as e:
        logging.error(f"Could not load persistent stats: {e}")

    # Mulai background worker
    app_state["worker_task"] = asyncio.create_task(process_event_queue())
    
    yield # Aplikasi berjalan
    
    # Logika shutdown
    logging.info("Application shutdown...")
    if app_state["worker_task"]:
        app_state["worker_task"].cancel()
        try:
            await app_state["worker_task"]
        except asyncio.CancelledError:
            logging.info("Worker task cancelled.")
    
    # Tunggu sisa antrian diproses (opsional, bisa di-skip untuk shutdown cepat)
    # await app_state["queue"].join()
    # logging.info("Remaining queue processed.")

# Inisialisasi aplikasi FastAPI dengan lifespan manager
app = FastAPI(
    title="Event Aggregator Service",
    description="Menerima, memvalidasi, dan melakukan deduplikasi event.",
    lifespan=lifespan
)

@app.post("/publish", status_code=202)
async def publish_events(
    events: Union[Event, List[Event]] = Body(...)
):
    """
    Endpoint untuk menerima satu atau batch event.
    Event divalidasi dan dimasukkan ke antrian in-memory untuk diproses.
    """
    if not isinstance(events, list):
        events = [events]

    for event in events:
        await app_state["queue"].put(event)
        app_state["stats"]["received"] += 1
        
    return {"message": "Events queued for processing", "count": len(events)}

@app.get("/events", response_model=List[Event])
async def get_events(
    topic: str = Query(..., description="Topic event yang ingin diambil")
):
    """
    Mengembalikan daftar event unik yang telah diproses untuk topic tertentu.
    Data diambil langsung dari database persisten.
    """
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            events = await get_events_by_topic(db, topic)
            return events
    except Exception as e:
        logging.error(f"Error getting events for topic {topic}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/stats", response_model=StatsResponse)
async def get_statistics():
    """
    Menampilkan statistik operasional aggregator.
    'unique_processed' dan 'topics' diambil dari DB untuk konsistensi.
    'received' dan 'duplicate_dropped' dari memori runtime.
    """
    uptime = (datetime.now(timezone.utc) - app_state["start_time"]).total_seconds()
    
    # Sinkronisasi stats dari DB untuk akurasi setelah restart
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            unique_count, topics_list = await get_db_stats(db)
            # Update state in-memory
            app_state["stats"]["unique_processed"] = unique_count
            app_state["topics_set"] = set(topics_list)
    except Exception as e:
        logging.error(f"Could not refresh stats from DB: {e}")
        # Gunakan nilai in-memory jika DB gagal
        topics_list = list(app_state["topics_set"])

    return StatsResponse(
        received=app_state["stats"]["received"],
        unique_processed=app_state["stats"]["unique_processed"],
        duplicate_dropped=app_state["stats"]["duplicate_dropped"],
        topics=topics_list,
        uptime_seconds=uptime
    )

if __name__ == "__main__":
    # Perintah ini hanya untuk development. 
    # Gunakan Uvicorn secara langsung untuk produksi (seperti di Dockerfile).
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)
