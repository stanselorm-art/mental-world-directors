// This helper can run directly in a local browser composition or a Node worker.
const clean = raw => raw.normalize("NFKC").toLowerCase().replace(/[‘’]/gu, "'")
  .replace(/[‐‑]/gu, "-").replace(/(?<!\p{N})[.,]|[.,](?!\p{N})/gu, "")
  .replace(/(?<![\p{L}\p{N}])['-]|['-](?![\p{L}\p{N}])/gu, "")
  .replace(/[^\p{L}\p{N}'.,-]/gu, "");
export function wordClock(input, rate = 30) {
  const fps = typeof rate === "object" ? rate.numerator / rate.denominator
    : String(rate).split("/").map(Number).reduce((a,b) => a/b);
  const words = input.words ?? input;
  if (!(fps > 0 && Number.isFinite(fps)) || !words.length) throw Error("Missing timing");
  const starts = [], ends = [], names = new Map(), gaps = [];
  words.forEach((w,i) => {
    const name = clean(w.text ?? w.word), a = w.start ?? w.start_seconds, b = w.end ?? w.end_seconds;
    if (!name || !Number.isFinite(a+b) || a < (ends.at(-1) ?? 0) || b <= a) throw Error("Invalid alignment");
    if (i && a - ends[i-1] >= .15 - 1e-10)
      gaps.push([Math.ceil(ends[i-1]*fps-1e-10), Math.ceil(a*fps-1e-10)-1]);
    starts.push(a); ends.push(b);
    if (!names.has(name)) names.set(name, []);
    names.get(name).push(i);
  });
  function index(key) {
    if (Number.isInteger(key) && key >= 0 && key < words.length) return key;
    const [name, n = "1"] = String(key).split("#");
    const i = names.get(clean(name))?.[Number(n)-1];
    if (i === undefined) throw Error("Unknown spoken word " + key);
    return i;
  }
  const cue = key => Math.round(starts[index(key)]*fps + 1e-10);
  return {cue, reveal:key=>Math.max(0, cue(key)-Math.round(.08*fps)),
    ends_on(key,duration) {
      if (!Number.isInteger(duration) || duration<0) throw Error("Expected frames");
      return cue(key)-duration;
    },
    counter_end:key=>Math.ceil(ends[index(key)]*fps-1e-10)-1,
    snap(frame,low=1,high=Infinity) {
      const candidates = gaps.map(([a,b])=>[Math.max(a,low),Math.min(b,high)])
        .filter(([a,b])=>b>=a).map(([a,b])=>Math.min(b,Math.max(a,frame)))
        .filter(f=>Math.abs(f-frame)<=fps/2);
      return candidates.sort((a,b)=>Math.abs(a-frame)-Math.abs(b-frame)||a-b)[0] ?? frame;
    },
    prepare: cut=>Math.max(0,cut-6)};
}
