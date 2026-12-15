#!/usr/bin/env bash
set -euo pipefail

if ! command -v tailscale >/dev/null 2>&1; then
  echo "Memasang Tailscale dari repositori resmi..."
  curl -fsSL https://tailscale.com/install.sh | sudo sh
fi

sudo systemctl enable --now tailscaled
echo "Masuk ke Tailscale. Buka URL login yang ditampilkan dan otorisasi perangkat server."
sudo tailscale up
echo "Menerbitkan aplikasi hanya ke perangkat dalam tailnet melalui HTTPS..."
sudo tailscale serve --bg 8088
echo
sudo tailscale serve status
echo
echo "Pasang aplikasi Tailscale di Android dan masuk dengan akun yang sama."
echo "Buka URL https://...ts.net yang ditampilkan di atas."
