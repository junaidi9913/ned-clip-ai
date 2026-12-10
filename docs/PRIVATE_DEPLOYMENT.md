# Private single-owner deployment

This guide is for one owner running NED Clip AI on a trusted computer/server and accessing it privately. It is not a public hosting recipe.

## Requirements

- Docker Engine with the Docker Compose plugin.
- Enough RAM, CPU, and free disk for FFmpeg and the selected faster-whisper model.
- A persistent disk for Docker volumes.
- The Android phone and server must have a private, trusted way to reach each other if they are separate devices.

## Start locally

From the repository directory:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f ned-clip-ai
```

Open `http://127.0.0.1:10000` on the same computer. The published port binds to loopback by default, so it is not exposed to the LAN or public internet.

## Android access

If the server and Android phone are different devices, do not simply expose port 10000 to the public internet. Use a private VPN or a firewall-restricted private access path, and configure the app's API address to the server URL reachable through that private path. The current compose default is intentionally local-only; changing the bind address requires the operator to configure network/firewall access safely.

## Persistence and backups

- `ned_data` stores the SQLite job database, uploaded source videos, analysis results, and rendered MP4 files.
- `ned_models` stores downloaded Hugging Face model files so container recreation does not repeatedly download them.
- Back up both volumes before upgrades or migration. Do not delete them when removing/recreating the container.
- Job files are subject to the configured retention cleanup; download important MP4 outputs before expiry.

## Useful commands

```bash
docker compose ps
docker compose logs --tail=200 ned-clip-ai
docker compose restart ned-clip-ai
docker compose down
```

`docker compose down` preserves named volumes. Do not use `docker compose down -v` unless you intentionally want to erase stored jobs, uploaded videos, outputs, and cached models.

## Limitations

- This configuration does not create a public URL or a hosted service.
- It does not add login/authentication. Keep access private.
- It does not provide unlimited free compute or storage.
- CI validates the image build and software tests, but a real persistent-volume power-loss/restart test and physical Android end-to-end test are still required before calling the app ready.
