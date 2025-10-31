import requests
import time
import random
from datetime import datetime, timezone
import logging
import os

# Konfigurasi logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Target URL aggregator (menggunakan nama service dari docker-compose)
AGGREGATOR_URL = os.environ.get("AGGREGATOR_URL", "http://aggregator:8080/publish")

# Skala Uji
TOTAL_EVENTS = 5000
DUPLICATE_PERCENTAGE = 0.2
BATCH_SIZE = 100

def create_event(event_id: str, topic: str) -> dict:
    """Helper untuk membuat event."""
    return {
        "topic": topic,
        "event_id": event_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "compose_publisher",
        "payload": {"data": f"payload for {event_id}", "random_val": random.random()}
    }

def generate_events():
    """Menghasilkan 5000 event dengan ~20% duplikasi."""
    events = []
    num_unique = int(TOTAL_EVENTS * (1 - DUPLICATE_PERCENTAGE))
    num_duplicates = TOTAL_EVENTS - num_unique
    
    unique_events = []
    
    logging.info(f"Generating {num_unique} unique events...")
    for i in range(num_unique):
        topic = f"topic_{(i % 5)}" # 5 topic berbeda
        event = create_event(f"event-id-{i}", topic)
        events.append(event)
        unique_events.append(event)
        
    logging.info(f"Generating {num_duplicates} duplicate events...")
    for _ in range(num_duplicates):
        # Ambil event acak dari yang sudah unik untuk diduplikasi
        events.append(random.choice(unique_events))
        
    random.shuffle(events) # Acak urutan
    return events

def run_publisher():
    """Menjalankan publisher untuk mengirim data ke aggregator."""
    logging.info(f"Waiting for aggregator at {AGGREGATOR_URL}...")
    
    # Tunggu aggregator siap (sederhana)
    retries = 10
    while retries > 0:
        try:
            requests.get(AGGREGATOR_URL.replace("/publish", "/stats"))
            logging.info("Aggregator is up!")
            break
        except requests.ConnectionError:
            retries -= 1
            logging.info(f"Aggregator not ready. Retrying in 3s... ({retries} left)")
            time.sleep(3)
    
    if retries == 0:
        logging.error("Aggregator service not found. Exiting.")
        return

    all_events = generate_events()
    logging.info(f"Total {len(all_events)} events generated. Sending in batches of {BATCH_SIZE}...")
    
    start_time = time.time()
    
    for i in range(0, len(all_events), BATCH_SIZE):
        batch = all_events[i:i+BATCH_SIZE]
        try:
            response = requests.post(AGGREGATOR_URL, json=batch, timeout=10)
            if response.status_code == 202:
                logging.info(f"Sent batch {i//BATCH_SIZE + 1}/{(len(all_events)//BATCH_SIZE)}. Count: {len(batch)}")
            else:
                logging.warning(f"Failed to send batch: {response.status_code} - {response.text}")
        except requests.RequestException as e:
            logging.error(f"Error sending batch: {e}")
        
        time.sleep(0.1) # Jeda sedikit antar batch
        
    end_time = time.time()
    logging.info(f"--- Publisher Finished ---")
    logging.info(f"Sent {len(all_events)} events in {end_time - start_time:.2f} seconds.")
    
    # Beri waktu aggregator memproses
    logging.info("Waiting 10s for aggregator to process...")
    time.sleep(10)
    
    # Cek stats akhir
    try:
        stats_res = requests.get(AGGREGATOR_URL.replace("/publish", "/stats"))
        stats = stats_res.json()
        logging.info("--- Final Aggregator Stats ---")
        logging.info(f"Received: {stats['received']}")
        logging.info(f"Unique Processed: {stats['unique_processed']}")
        logging.info(f"Duplicate Dropped: {stats['duplicate_dropped']}")
        logging.info(f"Topics: {stats['topics']}")
        logging.info(f"Uptime: {stats['uptime_seconds']:.0f}s")
        
        expected_unique = int(TOTAL_EVENTS * (1 - DUPLICATE_PERCENTAGE))
        expected_duplicates = TOTAL_EVENTS - expected_unique
        
        assert stats['received'] == TOTAL_EVENTS
        assert stats['unique_processed'] == expected_unique
        assert stats['duplicate_dropped'] == expected_duplicates
        logging.info("Stats VALIDATED!")
        
    except Exception as e:
        logging.error(f"Failed to get or validate final stats: {e}")

if __name__ == "__main__":
    run_publisher()
