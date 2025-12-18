FROM python:3.11-slim

WORKDIR /app

# Buat user non-root demi keamanan
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser:appuser /app

# Install dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ ./src/

# Buat folder data dan ubah kepemilikan agar appuser bisa menulis DB
RUN mkdir -p /app/data && chown -R appuser:appuser /app/data

USER appuser

EXPOSE 8080

# Jalankan aplikasi
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]