import asyncio
import httpx
import random
import time

# Konfigurasi
URL = "http://localhost:8080/publish"
TOTAL_EVENTS = 5000
DUPLICATE_RATIO = 0.2  # 20% duplikasi
BATCH_SIZE = 50  # Kirim per batch kecil agar tidak membebani network OS lokal

async def send_event(client, event_id, topic):
    payload = {
        "topic": topic,
        "event_id": event_id,
        "timestamp": "2025-12-19T10:00:00Z",
        "source": "simulation-script",
        "payload": {"data": f"content for {event_id}"}
    }
    try:
        await client.post(URL, json=payload)
    except Exception as e:
        print(f"Error sending {event_id}: {e}")

async def main():
    print(f"🚀 Memulai simulasi: {TOTAL_EVENTS} events (Target ~{int(TOTAL_EVENTS * DUPLICATE_RATIO)} duplikat)...")
    
    unique_ids = []
    tasks = []
    
    async with httpx.AsyncClient() as client:
        start_time = time.time()
        
        for i in range(TOTAL_EVENTS):
            # Tentukan apakah ini event baru atau duplikat
            is_duplicate = False
            if unique_ids and random.random() < DUPLICATE_RATIO:
                # Ambil ID lama (DUPLIKASI)
                event_id = random.choice(unique_ids)
                is_duplicate = True
            else:
                # Buat ID baru
                event_id = f"evt_{i}_{random.randint(1000,9999)}"
                unique_ids.append(event_id)
            
            topic = "topic-A" if i % 2 == 0 else "topic-B"
            
            # Tambahkan ke antrian kirim
            tasks.append(send_event(client, event_id, topic))
            
            # Eksekusi per batch agar port tidak exhausted
            if len(tasks) >= BATCH_SIZE:
                await asyncio.gather(*tasks)
                tasks = []
                print(f"Progress: {i+1}/{TOTAL_EVENTS}...", end="\r")
        
        # Kirim sisa batch
        if tasks:
            await asyncio.gather(*tasks)

        duration = time.time() - start_time
        print(f"\n✅ Selesai! Dikirim dalam {duration:.2f} detik.")
        print("Silakan cek http://localhost:8080/stats untuk hasil.")

if __name__ == "__main__":
    # Pastikan server Docker/Uvicorn sudah jalan di port 8080 sebelum run ini
    asyncio.run(main())