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
