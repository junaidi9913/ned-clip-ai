import { pipeline, env } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.5.2";

const LABELS = [
  "a person reacting with a surprised or shocked facial expression",
  "a person laughing or making a funny expression",
  "an exciting action scene with fast movement",
  "a person explaining something directly to the camera",
  "a close-up of an important object or demonstration",
  "a group of people interacting or having fun",
  "an emotional moment with a strong facial expression",
  "a calm landscape or static establishing shot",
  "a screen recording or presentation with text",
  "a sports highlight or physical achievement",
  "a cooking or hands-on tutorial demonstration",
  "an animal doing something interesting or funny"
];

const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

async function seek(video, time) {
  if (Math.abs(video.currentTime - time) < 0.05) return;
  await new Promise((resolve, reject) => {
    const done = () => { cleanup(); resolve(); };
    const fail = () => { cleanup(); reject(new Error("Gagal membaca frame video.")); };
    const cleanup = () => {
      video.removeEventListener("seeked", done);
      video.removeEventListener("error", fail);
    };
    video.addEventListener("seeked", done, { once: true });
    video.addEventListener("error", fail, { once: true });
    video.currentTime = time;
  });
}

export async function analyzeVisual(videoFile, onProgress = () => {}) {
  env.allowLocalModels = false;
  env.useBrowserCache = true;
  env.backends.onnx.wasm.numThreads = 1;

  onProgress("Mengunduh/memuat model visi komputer CLIP (pertama kali bisa besar)...", 0);
  const classify = await pipeline(
    "zero-shot-image-classification",
    "Xenova/clip-vit-base-patch32",
    { dtype: "q8", device: "wasm" }
  );

  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.preload = "auto";
  const url = URL.createObjectURL(videoFile);

  try {
    const metadataReady = new Promise((resolve, reject) => {
      video.onloadedmetadata = resolve;
      video.onerror = () => reject(new Error("Video tidak dapat dibuka untuk analisis visual."));
    });
    video.src = url;
    await metadataReady;
    const duration = video.duration;
    const step = Math.max(5, duration / 55);
    const times = [];
    for (let t = 1; t < duration - 0.5 && times.length < 60; t += step) times.push(t);
    if (!times.length) times.push(Math.min(0.5, duration / 2));

    const canvas = document.createElement("canvas");
    canvas.width = 224;
    canvas.height = 224;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    const frames = [];
    let previousPixels = null;

    for (let i = 0; i < times.length; i++) {
      await seek(video, times[i]);
      const scale = Math.max(224 / video.videoWidth, 224 / video.videoHeight);
      const width = video.videoWidth * scale;
      const height = video.videoHeight * scale;
      ctx.fillStyle = "#111";
      ctx.fillRect(0, 0, 224, 224);
      ctx.drawImage(video, (224 - width) / 2, (224 - height) / 2, width, height);
      const pixels = ctx.getImageData(0, 0, 224, 224).data;
      let visualChange = 0;
      if (previousPixels) {
        let total = 0;
        for (let p = 0; p < pixels.length; p += 4) {
          total += Math.abs(pixels[p] - previousPixels[p]) + Math.abs(pixels[p + 1] - previousPixels[p + 1]) + Math.abs(pixels[p + 2] - previousPixels[p + 2]);
        }
        visualChange = total / (224 * 224 * 3 * 255);
      }
      previousPixels = new Uint8ClampedArray(pixels);
      const predictions = await classify(canvas, LABELS);
      const best = Array.isArray(predictions) ? predictions[0] : null;
      frames.push({
        time: times[i],
        score: Number(best?.score || 0),
        label: String(best?.label || "adegan umum"),
        visualChange
      });
      onProgress("AI memahami adegan visual: frame " + (i + 1) + "/" + times.length, (i + 1) / times.length * 100);
      await wait(10);
    }

    const ranked = frames.map((frame, index) => {
      const neighborhood = frames.filter(item => Math.abs(item.time - frame.time) <= step * 1.1);
      const consistency = neighborhood.reduce((sum, item) => sum + item.score, 0) / Math.max(1, neighborhood.length);
      const label = frame.label.toLowerCase();
      const weight = /laugh|funny|surprised|shocked|exciting action|sports highlight|animal doing/.test(label) ? 1.18
        : /calm landscape|static establishing/.test(label) ? 0.68
        : /screen recording|presentation/.test(label) ? 0.82 : 1;
      const sceneChangeBonus = Math.min(0.08, frame.visualChange * 0.12);
      return { ...frame, score: (consistency * 0.8 + frame.score * 0.2) * weight + sceneChangeBonus };
    }).sort((a, b) => b.score - a.score);

    const best = ranked[0];
    return {
      frames,
      best,
      start: Math.max(0, best.time - 15),
      end: Math.min(duration, best.time + 15),
      label: best.label,
      confidence: best.score
    };
  } finally {
    URL.revokeObjectURL(url);
    video.removeAttribute("src");
    video.load();
    if (typeof classify.dispose === "function") {
      try { await classify.dispose(); } catch {}
    }
  }
}
