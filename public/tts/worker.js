// 사주냥이 읽어 주기 — 풀잎TTS(PulipTTS) 합성 일꾼. 글은 기기 밖으로 나가지 않고 모든 합성이 여기서 이루어진다.
// 원본: https://github.com/heavyrain39/PulipTTS (Apache-2.0) 의 web demo worker.js 를 고친 것. NOTICE.txt 참고.
import * as ort from "./ort.wasm.min.mjs?v=1";
import "./korean-g2p.js?v=1";

const FILES = { model: ["model.bin", 6641374], wasm: ["ort.bin", 2961275] };   // 둘 다 gzip
const TOTAL = FILES.model[1] + FILES.wasm[1];
const CACHE = "nyang-tts-1";
const G2P = self.PulipG2P || globalThis.PulipG2P;
let session = null, latest = 0, got = 0, tell = 0;

ort.env.wasm.numThreads = 1;
ort.env.wasm.wasmPaths = { mjs: new URL("./ort-wasm-simd-threaded.mjs?v=1", import.meta.url).href };

async function unzip(bytes) {   // 서버가 이미 풀어서 주기도 하므로 앞 두 바이트로 확인한다
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
  return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
}
async function load([name, size]) {
  const url = new URL(`./${name}`, import.meta.url).href;
  const cache = await caches.open(CACHE).catch(() => null);
  const hit = await cache?.match(url).catch(() => null);
  if (hit) { const b = new Uint8Array(await hit.arrayBuffer()); if (b.length > 1e6) { got += size; return unzip(b); } }
  const res = await fetch(url);
  if (!res.ok) throw new Error("download");
  const parts = [];
  for (const r = res.body.getReader(); ;) {
    const { done, value } = await r.read();
    if (done) break;
    parts.push(value); got += value.length;
    if (Date.now() - tell > 120) { tell = Date.now(); postMessage({ type: "progress", value: Math.min(0.99, got / TOTAL) }); }
  }
  const bytes = new Uint8Array(await new Blob(parts).arrayBuffer());
  await cache?.put(url, new Response(bytes)).catch(() => {});
  return unzip(bytes);
}
async function init() {
  try {
    const [wasm, model] = await Promise.all([load(FILES.wasm), load(FILES.model)]);
    ort.env.wasm.wasmBinary = wasm;
    session = await ort.InferenceSession.create(model, { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
    postMessage({ type: "ready" });
  } catch (e) { postMessage({ type: "error", message: String(e?.message || e) }); }
}
function trim(x) {
  let a = 0, b = x.length - 1;
  while (a < x.length && Math.abs(x[a]) < 0.008) a++;
  if (a >= x.length) return new Float32Array(0);
  while (b > a && Math.abs(x[b]) < 0.008) b--;
  const out = x.slice(Math.max(0, a - 600), Math.min(x.length, b + 1320)), n = Math.min(192, out.length);
  for (let i = 0; i < n; i++) out[out.length - 1 - i] *= i / n;
  return out;
}
async function speak({ id, lines, voice, speed, pitch, range }) {
  const i64 = (a) => BigInt64Array.from(a, BigInt), f32 = (v) => new ort.Tensor("float32", Float32Array.of(v), [1]);
  for (let i = 0; i < lines.length; i++) {
    await new Promise((r) => setTimeout(r));   // 새 요청이나 멈춤이 와 있으면 이 요청은 버린다
    if (id !== latest) return;
    const ph = G2P.phonemize(lines[i]);
    let pcm = new Float32Array(0);
    if (ph.ids.length > 2) {
      const out = await session.run({
        tokens: new ort.Tensor("int64", i64(ph.ids), [1, ph.ids.length]), stress: new ort.Tensor("int64", i64(ph.stress), [1, ph.ids.length]),
        voice: new ort.Tensor("int64", i64([voice]), [1]), speed: f32(speed), pitch_shift: f32(pitch * 0.057762265), pitch_range: f32(range),
      });
      pcm = trim(Float32Array.from(out.audio.data));
    }
    postMessage({ type: "chunk", id, i, last: i === lines.length - 1, pcm }, [pcm.buffer]);
  }
}
onmessage = ({ data }) => {
  latest = data.id;
  if (data.type === "speak") speak(data).catch((e) => postMessage({ type: "error", id: data.id, message: String(e?.message || e) }));
  if (data.type === "init") init();
};
