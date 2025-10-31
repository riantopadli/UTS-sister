# Gunakan base image python slim
FROM python:3.11-slim

# Tetapkan direktori kerja di dalam container
WORKDIR /app

# Buat non-root user dan berikan kepemilikan
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser:appuser /app

# Salin file dependensi
COPY requirements.txt ./

# Install dependensi (cache-dir dinonaktifkan untuk image yang lebih kecil)
RUN pip install --no-cache-dir -r requirements.txt

# Salin kode aplikasi (src)
COPY src/ ./src/

# Buat direktori untuk data persisten (SQLite) dan berikan kepemilikan
# Ini penting agar non-root user bisa menulis ke database
RUN mkdir persistent_data && chown -R appuser:appuser ./persistent_data

# Ganti ke non-root user
USER appuser

# Expose port yang digunakan aplikasi
EXPOSE 8080

# Perintah untuk menjalankan aplikasi menggunakan Uvicorn
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
