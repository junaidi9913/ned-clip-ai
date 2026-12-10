# Private single-owner deployment

This guide is for one owner running NED Clip AI on a trusted computer/server and accessing it privately. It is not a public hosting recipe.

## Requirements

- Docker Engine with the Docker Compose plugin.
- Enough RAM, CPU, and free disk for FFmpeg and the selected faster-whisper model.
- A persistent disk for Docker volumes.
- The Android phone and server must have a private, trusted way to reach each other if they are separate devices.

## Configure owner login

Authentication is enabled by default in Docker Compose. Create a local `.env` file beside `docker-compose.yml` and set:

```dotenv
NED_REQUIRE_AUTH=true
NED_AUTH_PASSWORD=use-a-unique-password-at-least-14-characters
NED_AUTH_SECRET=replace-with-a-random-secret-at-least-32-characters
NED_COOKIE_SECURE=true
```

Use a password that is not reused elsewhere. Generate the secret with a password manager or a cryptographically secure generator; do not commit `.env` to Git. For plain local HTTP testing only, set `NED_COOKIE_SECURE=false`. On an HTTPS deployment, keep it `true`. If auth is enabled and either secret is missing or too short, the app refuses to start.

The login session is stored in an HttpOnly, SameSite=Strict cookie and expires after 12 hours. Login attempts are throttled in-process. `/health` is the only application route left public; all app pages, uploads, job APIs, and MP4 downloads require the owner session. State-changing requests must carry a same-origin Origin header.

## Start locally

From the repository directory, after creating `.env`:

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
- It adds a single-owner password gate when `NED_REQUIRE_AUTH=true` (the Docker Compose default). Keep the password and signing secret private. This is not a multi-user account system.
- It does not provide unlimited free compute or storage.
- CI validates the image build and software tests, but a real persistent-volume power-loss/restart test and physical Android end-to-end test are still required before calling the app ready.
