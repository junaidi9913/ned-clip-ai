# NED Clip AI

Mobile-first AI clip discovery project for Android.

## Current milestone
This branch changes the first screen to a YouTube-link-first workflow and adds a safe public-metadata inspection endpoint.

### What works in this milestone
- Accepts HTTPS YouTube watch, Shorts, embed, and youtu.be links.
- Validates the video ID.
- Reads public title, channel name, and thumbnail through YouTube oEmbed.
- Displays the result in a responsive mobile interface.

### What does not work yet
- It does not download YouTube videos.
- It does not yet retrieve or transcribe captions.
- It does not yet identify funny, surprising, emotional, or educational moments.
- It does not yet render MP4 clips.

The interface deliberately labels these as upcoming pipeline stages. A YouTube URL and permission from the owner do not, by themselves, guarantee that the backend can access editable media bytes. The next stage must use a transcript/media source the user is authorized to process.

## No-cost Cloudflare setup
1. In Cloudflare Pages, connect this GitHub repository and select the `feat/youtube-link-first-mvp` branch for a preview deployment (or `main` after the PR is accepted).
2. Set the Pages output directory to `web`; no build command is required. The static page is in `web/index.html`.
3. Deploy the API from the repository root with Wrangler: `npx wrangler@4 deploy` after signing in to the Cloudflare account in the Wrangler CLI.
4. Copy the deployed Worker HTTPS URL into **Pengaturan koneksi** in the app. For production, set `ALLOWED_ORIGINS` in the Worker to the exact Cloudflare Pages origin.
5. Static Pages requests are free; Worker API usage is subject to the Free plan's daily request and CPU quotas. This API only inspects public metadata; it does not analyze or render video.

## Automatic Cloudflare Worker deployment

The repository includes a GitHub Actions workflow at `.github/workflows/deploy-worker.yml`. It deploys the Worker when Worker code or Wrangler configuration changes on `feat/youtube-link-first-mvp`, and it can also be started manually from the GitHub Actions tab.

Before deployment can run, add these two repository Actions secrets in **Settings → Secrets and variables → Actions → New repository secret**:

- `CLOUDFLARE_API_TOKEN`: a Cloudflare API token created for deploying Workers (use Cloudflare's **Edit Cloudflare Workers** token template and keep the token private).
- `CLOUDFLARE_ACCOUNT_ID`: the Cloudflare account ID for the account where the Worker should be deployed.

Do not paste either value into chat, source files, or commit history. The workflow does not deploy until these secrets exist. After adding them, open **Actions → Deploy NED Clip AI Worker → Run workflow** to start the first deployment. A successful run will publish the Worker using the name in `wrangler.toml` (currently `ned-clip-ai-api`). The GitHub Pages/Cloudflare Pages site is a separate deployment and must be connected/configured in Cloudflare Pages.

## Run locally
Use Python 3.11 and install dependencies:

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 10000
```

Open `http://localhost:10000`. The UI and API are served from the same FastAPI app.

## Deploy
The current FastAPI container is for local testing and conventional hosting only; it is not deployed. The intended no-subscription deployment path is a static frontend on Cloudflare Pages plus lightweight API endpoints on Cloudflare Workers, subject to the free-plan quotas. Workers are not a video-rendering server. Google Drive is planned as optional output storage through the user's explicit Google OAuth consent; Drive itself does not run the application or keep a backend alive.

## Safety and privacy
Only process videos that you own or have explicit permission to process. This project does not implement a YouTube download bypass. Keep credentials and API keys on the server, never in browser JavaScript or committed files. Free hosting can have sleep, compute, memory, and storage limits.


## No-cost deployment direction
- Static UI: Cloudflare Pages free static hosting.
- Lightweight API: Cloudflare Workers free tier; current documented limits include 100,000 requests/day and 10 ms CPU per request. These limits make it unsuitable for FFmpeg or long-running AI jobs.
- Output storage: Google Drive API after the user completes Google's OAuth consent. Never ask for a Google password or OTP in chat.
- This is a quota-limited free architecture, not unlimited compute or a guarantee of 24/7 video processing.

## Connecting the Android web page to the API
- If opening the app from the Render FastAPI service, leave the optional API address blank.
- If opening the static GitHub Pages page, expand **Pengaturan koneksi**, enter the HTTPS URL of the deployed FastAPI service, and save. The backend CORS allowlist can be restricted with the `CORS_ORIGINS` environment variable (comma-separated origins); the default `*` is suitable only for this unauthenticated public demo endpoint.
- The saved API address is stored locally in that browser on the Android device.
