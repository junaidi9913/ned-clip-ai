# NED Clip AI — implementation notes

## Product contract
- Primary user input is a YouTube URL.
- Target client: responsive mobile web app/PWA for Android.
- The app is for videos the user owns or has explicit permission to process.
- The app must not claim a video is analyzed or rendered until media/transcript processing has actually completed.
- Viral-potential scores are editorial estimates, never guarantees.

## Current branch milestone: YouTube link inspection
- Adds `POST /api/inspect-youtube`.
- Validates HTTPS YouTube URLs and extracts the 11-character video ID.
- Calls the fixed YouTube oEmbed endpoint for public title, channel name, and thumbnail metadata.
- Does not download video, bypass restrictions, retrieve private captions, or create MP4.
- Replaces the misleading microphone/upload-oriented home screen with a link-first Android UI.
- The old upload-based analysis route has been removed from this link-first lightweight MVP.

## Next engineering stages
1. Authorized transcript acquisition: determine an official/permission-based source for captions or transcript. YouTube Data API metadata alone is not a general transcript endpoint.
2. Moment intelligence: segment transcript, score context and narrative arcs, then return timestamped candidate clips with explanations.
3. Authorized media source: define a compliant path for original media bytes. A YouTube URL by itself does not guarantee that the application can obtain an editable source file.
4. Rendering: use server-side FFmpeg to create vertical 9:16 MP4 with synchronized word-level captions and selectable subtitle themes.
5. Job management: persistent job status, progress polling, retention limits, and cleanup suitable for mobile use.
6. Free deployment: host static UI on Cloudflare Pages and only lightweight API routes on Cloudflare Workers. Do not attempt long-running video rendering inside Workers free CPU limits.
7. Drive output: implement Google OAuth with the narrowest practical Drive scope, then use resumable Drive uploads for generated MP4s. The user must authorize the app; Drive is storage, not compute.
8. Validation: deploy from the user's Cloudflare account after explicit account-side setup, then test on Android Chrome with authorized sample media.

## Security and reliability
- The backend only requests metadata from a fixed YouTube oEmbed URL, not arbitrary user-supplied URLs.
- Do not add unofficial download/bypass flows.
- Keep API keys server-side; never put secrets in frontend JavaScript or Git.
- Free hosting may sleep and impose CPU, RAM, disk, and execution limits. Do not promise unlimited processing.

## YouTube captions API authorization constraint
- `captions.list` returns caption-track metadata, not caption text. For private/unlisted videos or non-public tracks, the caller needs OAuth access from a user who can access the video's captions.
- `captions.download` returns the caption file, but YouTube requires permission to edit that video's captions and OAuth scope `youtube.force-ssl` or `youtubepartner`.
- A verbal statement that the user has permission to edit/reuse the footage is not the same as technical OAuth authorization. The video owner must explicitly authorize the app if this route is used.
- Even a successfully retrieved transcript does not provide the original video frames/audio for rendering an MP4. A separate authorized media source is still needed for final clip export.
- Official references: https://developers.google.com/youtube/data/reference/rest/v3/captions/list and https://developers.google.com/youtube/data/reference/rest/v3/captions/download
