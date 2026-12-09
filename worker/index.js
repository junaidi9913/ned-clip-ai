const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;

export function parseYouTubeUrl(input) {
  let url;
  try { url = new URL(input); } catch { throw new Error("Format tautan tidak valid."); }
  if (url.protocol !== "https:" || url.username || url.password || (url.port && url.port !== "443")) {
    throw new Error("Gunakan tautan YouTube HTTPS yang valid.");
  }
  const host = url.hostname.toLowerCase();
  let id = "";
  if (["youtube.com", "www.youtube.com", "m.youtube.com"].includes(host)) {
    if (url.pathname === "/watch") id = url.searchParams.get("v") || "";
    else {
      const match = url.pathname.match(/^\/(?:shorts|embed|live)\/([A-Za-z0-9_-]{11})\/?$/);
      id = match?.[1] || "";
    }
  } else if (host === "youtu.be" && /^\/[A-Za-z0-9_-]{11}\/?$/.test(url.pathname)) {
    id = url.pathname.split("/")[1];
  } else {
    throw new Error("Tautan harus berasal dari YouTube.");
  }
  if (!VIDEO_ID.test(id)) throw new Error("ID video YouTube tidak valid.");
  return { videoId: id, canonicalUrl: `https://www.youtube.com/watch?v=${id}` };
}

function json(data, status, origin) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": origin,
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "Content-Type",
      "vary": "Origin"
    }
  });
}

export default {
  async fetch(request, env) {
    const requestOrigin = request.headers.get("Origin") || "*";
    const allowed = (env.ALLOWED_ORIGINS || "*").split(",").map(x => x.trim()).filter(Boolean);
    const origin = allowed.includes("*") ? "*" : (allowed.includes(requestOrigin) ? requestOrigin : "null");
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: {
      "access-control-allow-origin": origin,
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "Content-Type",
      "access-control-max-age": "86400",
      "vary": "Origin"
    }});
    const url = new URL(request.url);
    if (url.pathname === "/health" && request.method === "GET") {
      return json({ status: "ok", app: "NED Clip AI", runtime: "Cloudflare Workers" }, 200, origin);
    }
    if (url.pathname !== "/api/inspect-youtube" || request.method !== "POST") {
      return json({ detail: "Endpoint tidak ditemukan." }, 404, origin);
    }
    if (origin === "null") return json({ detail: "Origin tidak diizinkan." }, 403, "null");
    let input = "";
    try {
      const form = await request.formData();
      input = String(form.get("youtube_url") || "");
    } catch {
      return json({ detail: "Kirim tautan sebagai youtube_url." }, 400, origin);
    }
    let parsed;
    try { parsed = parseYouTubeUrl(input); }
    catch (error) { return json({ detail: error.message }, 400, origin); }

    const endpoint = new URL("https://www.youtube.com/oembed");
    endpoint.searchParams.set("url", parsed.canonicalUrl);
    endpoint.searchParams.set("format", "json");
    try {
      const response = await fetch(endpoint, { headers: { "User-Agent": "NED-Clip-AI/0.2" } });
      if (!response.ok) return json({ detail: "Metadata video tidak tersedia. Video mungkin privat, dihapus, atau membatasi embed." }, 404, origin);
      const metadata = await response.json();
      return json({
        status: "metadata_ready",
        video_id: parsed.videoId,
        canonical_url: parsed.canonicalUrl,
        title: metadata.title || "Judul tidak tersedia",
        author: metadata.author_name || "Kanal tidak tersedia",
        thumbnail_url: metadata.thumbnail_url || null,
        message: "Tautan berhasil diperiksa. Tahap analisis momen membutuhkan transkrip atau sumber media yang dapat diakses secara sah.",
        next_step: "authorized_transcript_or_media"
      }, 200, origin);
    } catch {
      return json({ detail: "Tidak dapat menghubungi layanan metadata YouTube saat ini." }, 502, origin);
    }
  }
};
