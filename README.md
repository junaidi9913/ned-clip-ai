# NED Clip AI

Aplikasi pemilih momen cerita dan pembuat klip vertikal dari video yang diunggah pengguna.

## Fitur saat ini
- Unggah video MP4, MOV, MKV, WEBM, atau M4V.
- Transkripsi audio dengan Faster-Whisper.
- Penilaian momen berdasarkan sinyal hook, konflik, reveal, dan payoff.
- Pembuatan klip vertikal 9:16 dengan FFmpeg.
- Subtitle tertanam pada hasil klip.
- UI dapat berjalan pada Render (frontend dan API satu origin) atau GitHub Pages dengan URL backend yang dikonfigurasi.

## Menjalankan lokal
1. Pasang FFmpeg.
2. Buat virtual environment dan jalankan `pip install -r requirements.txt`.
3. Jalankan `uvicorn app:app --reload --port 8000`.
4. Buka `http://localhost:8000`.

## Deploy Render
Repository ini menyediakan `render.yaml` dan `Dockerfile`. Deploy sebagai Docker Web Service. Health check: `/health`.

## Konfigurasi
- `WHISPER_MODEL`: model Faster-Whisper, default `base`.
- `CORS_ORIGINS`: daftar origin frontend dipisahkan koma. Default mengizinkan GitHub Pages milik repository ini dan localhost.

## Catatan
- Analisis saat ini bekerja dari file video yang diunggah. URL YouTube belum diunduh atau diproses.
- Pemilihan momen berbasis transkrip dan kata kunci, bukan penilaian semantik sempurna; tinjau hasil sebelum dipublikasikan.
- Hasil disimpan pada `static/clips` di server. Gunakan penyimpanan persisten dan kebijakan pembersihan untuk penggunaan produksi.
- File sementara dihapus setelah proses selesai. Jangan unggah video yang tidak memiliki izin untuk diproses.
