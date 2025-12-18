import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks
from src.models import Event
from src.database import init_db, is_duplicate, mark_as_processed, get_all_events

# Internal In-Memory Queue
event_queue = asyncio.Queue()

# Statistik in-memory (reset saat restart, tapi DB tetap persisten)
stats = {
    "received": 0,
    "unique_processed": 0,
    "duplicate_dropped": 0
}

async def event_consumer():
    """Background task yang memproses event dari queue (Subscriber)."""
    print("Consumer started...")
    while True:
        event: Event = await event_queue.get()
        
        # Cek Deduplikasi (Idempotency Check)
        if await is_duplicate(event.topic, event.event_id):
            print(f"[DROP] Duplicate event: {event.topic} - {event.event_id}")
            stats["duplicate_dropped"] += 1
        else:
            # Proses Event (Simulasi processing)
            await mark_as_processed(event.topic, event.event_id)
            print(f"[PROCESS] Event processed: {event.topic} - {event.event_id}")
            stats["unique_processed"] += 1
        
        event_queue.task_done()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Init DB dan jalankan consumer
    await init_db()
    consumer_task = asyncio.create_task(event_consumer())
    yield
    # Shutdown
    consumer_task.cancel()

app = FastAPI(title="UTS Pub-Sub Aggregator", lifespan=lifespan)

@app.post("/publish")
async def publish_event(event: Event):
    """Endpoint Publisher: Menerima event dan taruh di queue."""
    stats["received"] += 1
    await event_queue.put(event)
    return {"status": "queued", "message": "Event received"}

@app.get("/events")
async def read_events(topic: str = None):
    """Mengembalikan daftar event yang sudah diproses (dari DB)."""
    raw_events = await get_all_events()
    # Filter simpel by topic jika diminta
    results = []
    for evt in raw_events:
        if topic and evt[1] != topic:
            continue
        results.append({"event_id": evt[0], "topic": evt[1], "processed_at": evt[2]})
    return results

@app.get("/stats")
async def get_stats():
    return stats