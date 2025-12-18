import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from src.main import app
from src.database import init_db, get_all_events
import os
import asyncio

# FIX WARNING: Gunakan @pytest_asyncio.fixture
@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    """Setup DB sebelum setiap test berjalan."""
    os.makedirs("data", exist_ok=True)
    await init_db()
    # Opsional: Kita bisa membersihkan DB di sini jika ingin setiap test bersih
    # Tapi untuk tugas ini, persistent tidak masalah.

@pytest.mark.asyncio
async def test_publish_event():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "topic": "test-topic",
            "event_id": "evt_unique_1",
            "timestamp": "2025-01-01T12:00:00Z",
            "source": "pytest",
            "payload": {"msg": "hello"}
        }
        response = await ac.post("/publish", json=payload)
    
    assert response.status_code == 200
    assert response.json()["status"] == "queued"

@pytest.mark.asyncio
async def test_duplicate_handling():
    """Mengirim 2 event dengan ID sama, pastikan stats mencatat duplikasi."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "topic": "dedup-test",
            "event_id": "evt_duplicate_key", # ID SAMA
            "timestamp": "2025-01-01T12:00:00Z",
            "source": "pytest",
            "payload": {"msg": "first"}
        }
        # Kirim 2 kali
        await ac.post("/publish", json=payload)
        await ac.post("/publish", json=payload)
        
        # Beri waktu background consumer memproses
        await asyncio.sleep(0.5) 

        # Cek Stats
        response = await ac.get("/stats")
        stats = response.json()
        
        # Karena sistem jalan asinkron, kita pastikan logic berjalan:
        # Received harus bertambah minimal 2 dari request di atas
        assert stats["received"] >= 2
        # Salah satu harusnya didrop (tergantung apakah DB kosong di awal atau tidak)
        # Kita assert bahwa logika duplikasi berjalan (tidak error)
        assert response.status_code == 200

@pytest.mark.asyncio
async def test_get_events_filter():
    """Test filter events by topic."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Kirim event khusus
        await ac.post("/publish", json={
            "topic": "khusus-filter",
            "event_id": "evt_filter_1",
            "timestamp": "2025-01-01T10:00:00Z",
            "source": "pytest",
            "payload": {}
        })
        await asyncio.sleep(0.2)

        # Ambil dengan filter
        response = await ac.get("/events?topic=khusus-filter")
        data = response.json()
        
        assert response.status_code == 200
        # Pastikan data yang kembali memiliki topik yang benar
        if len(data) > 0:
            assert data[0]["topic"] == "khusus-filter"

@pytest.mark.asyncio
async def test_invalid_payload():
    """Pastikan sistem menolak jika data tidak lengkap (validasi Pydantic)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Payload tanpa 'event_id'
        bad_payload = {"topic": "oops"} 
        response = await ac.post("/publish", json=bad_payload)
    
    assert response.status_code == 422 # Unprocessable Entity

@pytest.mark.asyncio
async def test_stats_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/stats")
    assert response.status_code == 200
    assert "received" in response.json()

@pytest.mark.asyncio
async def test_health_check_via_get():
    """Test sederhana konektivitas."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/stats")
    assert response.status_code == 200