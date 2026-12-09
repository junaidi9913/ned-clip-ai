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

## Run locally
Use Python 3.11 and install dependencies:

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 10000
```

Open `http://localhost:10000`. The UI and API are served from the same FastAPI app.

## Deploy
The repository includes a Dockerfile and Render blueprint. Deploy the web service from this repository; then open the Render service URL on Android Chrome. GitHub Pages serves static files only and does not run the FastAPI endpoint, so the link-inspection form requires the FastAPI service origin.

## Safety and privacy
Only process videos that you own or have explicit permission to process. This project does not implement a YouTube download bypass. Keep credentials and API keys on the server, never in browser JavaScript or committed files. Free hosting can have sleep, compute, memory, and storage limits.


## Connecting the Android web page to the API
- If opening the app from the Render FastAPI service, leave the optional API address blank.
- If opening the static GitHub Pages page, expand **Pengaturan koneksi**, enter the HTTPS URL of the deployed FastAPI service, and save. The backend CORS allowlist can be restricted with the `CORS_ORIGINS` environment variable (comma-separated origins); the default `*` is suitable only for this unauthenticated public demo endpoint.
- The saved API address is stored locally in that browser on the Android device.
