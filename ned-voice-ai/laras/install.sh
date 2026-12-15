#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker belum terpasang. Menjalankan installer resmi Docker untuk Ubuntu..."
  curl -fsSL https://get.docker.com -o /tmp/ned-install-docker.sh
  sudo sh /tmp/ned-install-docker.sh
  rm -f /tmp/ned-install-docker.sh
fi
if ! sudo docker compose version >/dev/null 2>&1; then
  echo "Docker Compose Plugin belum tersedia. Pasang docker-compose-plugin."
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
  LARAS_TOKEN="$(openssl rand -hex 32)"
  read -r -p "Nama pengguna login NED Voice AI [nedd]: " LOGIN_USER
  LOGIN_USER="${LOGIN_USER:-nedd}"
  read -r -s -p "Buat password login yang kuat: " LOGIN_PASSWORD
  echo
  if [[ ! "$LOGIN_USER" =~ ^[A-Za-z0-9_-]+$ ]]; then
    echo "Nama pengguna hanya boleh berisi huruf, angka, garis bawah, dan tanda minus."
    rm -f .env
    exit 1
  fi
  if [[ ! "$LOGIN_PASSWORD" =~ ^[A-Za-z0-9_-]{14,}$ ]]; then
    echo "Password minimal 14 karakter dan hanya boleh memakai huruf, angka, garis bawah, atau tanda minus."
    rm -f .env
    exit 1
  fi
  cat > .env <<EOF
LARAS_TOKEN=$LARAS_TOKEN
NED_LOGIN_USER=$LOGIN_USER
NED_LOGIN_PASSWORD=$LOGIN_PASSWORD
EOF
  chmod 600 .env
  echo "File .env dibuat dengan izin privat."
else
  echo "File .env sudah ada; tidak menimpa kredensial."
fi

sudo docker compose config >/dev/null
sudo docker compose up -d --build
echo
echo "NED Voice AI sedang disiapkan."
echo "Model Indonesia sekitar 160 MB sedang diunduh dan diverifikasi."
echo "Periksa status dengan: docker compose ps"
echo "Log awal: docker compose logs -f model-init laras web"
echo "Aplikasi hanya terikat ke 127.0.0.1:8088; jangan buka port ini ke internet langsung."
echo "Setelah siap, aktifkan akses privat HTTPS menggunakan Tailscale sesuai README."
