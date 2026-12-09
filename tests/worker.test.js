import test from "node:test";
import assert from "node:assert/strict";
import { parseYouTubeUrl } from "../worker/index.js";

test("accepts supported YouTube link forms", () => {
  for (const link of [
    "https://www.youtube.com/watch?v=AbCdEf123_-",
    "https://m.youtube.com/shorts/AbCdEf123_-",
    "https://youtube.com/embed/AbCdEf123_-",
    "https://youtu.be/AbCdEf123_-"
  ]) assert.equal(parseYouTubeUrl(link).videoId, "AbCdEf123_-");
});

test("rejects lookalike domains and unsafe URL forms", () => {
  for (const link of [
    "http://youtu.be/AbCdEf123_-",
    "https://youtube.com.attacker.example/watch?v=AbCdEf123_-",
    "https://user@youtube.com/watch?v=AbCdEf123_-",
    "https://youtube.com:8443/watch?v=AbCdEf123_-",
    "https://youtu.be/invalid"
  ]) assert.throws(() => parseYouTubeUrl(link));
});


import worker from "../worker/index.js";

test("health endpoint responds without a backend server", async () => {
  const response = await worker.fetch(new Request("https://ned-clip-ai-api.test/health"), {});
  assert.equal(response.status, 200);
  assert.equal((await response.json()).status, "ok");
});

test("metadata endpoint uses public oEmbed and returns title", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({
    title: "Permitted sample",
    author_name: "Sample Channel",
    thumbnail_url: "https://i.ytimg.com/vi/AbCdEf123_-/hqdefault.jpg"
  }), { status: 200, headers: { "content-type": "application/json" } });
  try {
    const form = new FormData();
    form.set("youtube_url", "https://youtu.be/AbCdEf123_-");
    const response = await worker.fetch(new Request("https://ned-clip-ai-api.test/api/inspect-youtube", {
      method: "POST", body: form
    }), {});
    assert.equal(response.status, 200);
    const payload = await response.json();
    assert.equal(payload.title, "Permitted sample");
    assert.equal(payload.video_id, "AbCdEf123_-");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
