// Parity test for source/_static/vangrail-kernel.js and vangrail_kernel.wasm
// against the maintained Vangrail FNV-1a bucket and linear kernel rules.
"use strict";

const assert = require("assert");
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const wasmPath = path.join(root, "source", "_static", "vangrail_kernel.wasm");
const kernel = require(path.join(root, "source", "_static", "vangrail-kernel.js"));

const FNV_OFFSET = 2166136261;
const FNV_PRIME = 16777619;

function fnv1aFrom(hash, bytes) {
  let h = hash >>> 0;
  for (let i = 0; i < bytes.length; i++) {
    h ^= bytes[i];
    h = Math.imul(h, FNV_PRIME) >>> 0;
  }
  return h;
}

function refBucket(feature, buckets) {
  if (!Number.isInteger(buckets) || buckets <= 0) return -1;
  const bytes = Buffer.from(String(feature), "utf8");
  return fnv1aFrom(FNV_OFFSET, bytes) % buckets;
}

function refScore(weights, bias, buckets, stride, words, normalised) {
  if (
    !Number.isInteger(buckets) ||
    buckets <= 0 ||
    !Number.isInteger(stride) ||
    stride <= 0 ||
    !weights ||
    weights.length !== buckets
  ) {
    return NaN;
  }
  const acc = new Map();
  const add = (idx) => acc.set(idx, (acc.get(idx) || 0) + 1);

  const wordCounts = new Map();
  for (const w of words) {
    const c = wordCounts.get(w) || 0;
    if (c < 3) {
      wordCounts.set(w, c + 1);
      add(refBucket(w, buckets));
    }
  }

  const pairCounts = new Map();
  for (let i = 0; i + 1 < words.length; i++) {
    const key = words[i] + "\0" + words[i + 1];
    const c = pairCounts.get(key) || 0;
    if (c < 3) {
      pairCounts.set(key, c + 1);
      let h = fnv1aFrom(FNV_OFFSET, Buffer.from(words[i], "utf8"));
      h = fnv1aFrom(h, Buffer.from(" ", "utf8"));
      h = fnv1aFrom(h, Buffer.from(words[i + 1], "utf8"));
      add(h % buckets);
    }
  }

  const chars = Array.from(normalised);
  if (chars.length > 4) {
    const gramCounts = new Map();
    for (let i = 0; i + 4 <= chars.length; i += stride) {
      const gram = chars.slice(i, i + 4).join("");
      const c = gramCounts.get(gram) || 0;
      if (c < 3) {
        gramCounts.set(gram, c + 1);
        let h = fnv1aFrom(FNV_OFFSET, Buffer.from("c:", "utf8"));
        h = fnv1aFrom(h, Buffer.from(gram, "utf8"));
        add(h % buckets);
      }
    }
  }

  let total = bias;
  for (const [idx, val] of acc.entries()) {
    total += weights[idx] * val;
  }
  return total;
}

async function main() {
  const bytes = fs.readFileSync(wasmPath);
  assert.strictEqual(
    bytes.slice(0, 4).toString("hex"),
    "0061736d",
    "invalid wasm magic header"
  );
  await kernel.load(bytes);

  const features = [
    "",
    "ignore",
    "easybuild",
    "start_dir",
    "foss-2025a",
    "c:tool",
    "caf\u00e9",
    "\u03b1\u03b2\u03b3\u03b4",
  ];
  for (const b of [1, 7, 64, 256, 4096]) {
    for (const f of features) {
      assert.strictEqual(
        kernel.bucket(f, b),
        refBucket(f, b),
        `bucket mismatch for ${JSON.stringify(f)} mod ${b}`
      );
    }
  }
  assert.strictEqual(kernel.bucket("ignore", 0), -1);

  const buckets = 128;
  const weights = Array.from({ length: buckets }, (_, i) => ((i * 17) % 29 - 14) / 10);

  const cases = [
    { bias: 1.5, stride: 2, words: [], normalised: "" },
    { bias: -0.25, stride: 1, words: ["easyconfig", "toolchain"], normalised: "abcd" },
    {
      bias: 0.75,
      stride: 2,
      words: ["patch", "patch", "patch", "patch", "patch", "strip", "patch", "strip", "patch", "strip", "patch", "strip"],
      normalised: "patch patch patch patch strip",
    },
    {
      bias: -1.1,
      stride: 3,
      words: ["caf\u00e9", "na\u00efve", "r\u00e9sum\u00e9", "caf\u00e9"],
      normalised: "caf\u00e9 na\u00efve r\u00e9sum\u00e9 \u03b1\u03b2\u03b3\u03b4\u03b5",
    },
  ];
  for (const tc of cases) {
    const got = kernel.score(weights, tc.bias, buckets, tc.stride, tc.words, tc.normalised);
    const want = refScore(weights, tc.bias, buckets, tc.stride, tc.words, tc.normalised);
    assert(
      Math.abs(got - want) <= 1e-12,
      `score mismatch: got=${got} want=${want} case=${JSON.stringify(tc)}`
    );
  }

  assert(Number.isNaN(kernel.score(weights, 0, buckets, 0, ["a"], "abcde")));
  assert(Number.isNaN(kernel.score(weights.slice(0, 4), 0, buckets, 1, ["a"], "abcde")));
  assert(Number.isNaN(kernel.score(weights, 0, 0, 1, ["a"], "abcde")));

  console.log("ok: Vangrail browser kernel matches reference bucket and score rules");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
