import asyncio
import logging
import aiosqlite
from .database import DB_PATH, check_and_mark_processed, store_event
from .main import app_state  # Mengimpor state dari main.py

async def process_event_queue():
    """
    Worker yang berjalan di background.
    Mengambil event dari asyncio.Queue, melakukan deduplikasi, dan menyimpan ke DB.
    """
    logging.info("Event processor worker started...")
    while True:
        try:
            # Mengambil event dari antrian
            event = await app_state["queue"].get()
            
            async with aiosqlite.connect(DB_PATH) as db:
                # 1. Cek dan tandai di dedup_store
                is_duplicate = await check_and_mark_processed(db, event)
                
                if is_duplicate:
                    # 2. Jika duplikat, update stats dan log
                    app_state["stats"]["duplicate_dropped"] += 1
                    logging.warning(f"Duplicate event detected and dropped: (topic={event.topic}, event_id={event.event_id})")
                else:
                    # 3. Jika unik, simpan event lengkap dan update stats
                    await store_event(db, event)
                    app_state["stats"]["unique_processed"] += 1
                    app_state["topics_set"].add(event.topic)
                    logging.info(f"New event processed: (topic={event.topic}, event_id={event.event_id})")

            # Menandai bahwa tugas dari antrian telah selesai
            app_state["queue"].task_done()

        except asyncio.CancelledError:
            logging.info("Event processor worker stopping...")
            break
        except Exception as e:
            logging.error(f"Error in event processor worker: {e}", exc_info=True)
            # Pastikan task_done() dipanggil agar antrian tidak stuck
            if 'event' in locals() and not app_state["queue"].empty():
                 app_state["queue"].task_done()
            await asyncio.sleep(1) # Hindari busy-loop jika ada error koneksi DB
