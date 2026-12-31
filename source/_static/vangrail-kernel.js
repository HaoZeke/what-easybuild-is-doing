/**
 * Browser front for the Vangrail linear kernel.
 *
 * The WebAssembly module computes the hashed feature bag and dot product from
 * scripts/vangrail_kernel.rs. Stemming and Unicode folding stay in the caller
 * so training and scoring cannot drift.
 */
(function (root) {
  "use strict";

  var instance = null;
  var memory = null;
  var exports = null;

  function wasmUrl() {
    var self = document.querySelector('script[src*="vangrail-kernel.js"]');
    var src = self ? self.getAttribute("src") : "_static/vangrail-kernel.js";
    return src.replace(/vangrail-kernel\.js.*$/, "vangrail_kernel.wasm");
  }

  function loadBytes(source) {
    if (source instanceof ArrayBuffer) {
      return Promise.resolve(source);
    }
    if (ArrayBuffer.isView(source)) {
      return Promise.resolve(
        source.buffer.slice(source.byteOffset, source.byteOffset + source.byteLength)
      );
    }
    var url = typeof source === "string" ? source : wasmUrl();
    return fetch(url, { credentials: "same-origin" }).then(function (response) {
      if (!response.ok) {
        throw new Error("vangrail wasm: HTTP " + response.status);
      }
      return response.arrayBuffer();
    });
  }

  function load(source) {
    if (instance && source === undefined) {
      return Promise.resolve(instance);
    }
    return loadBytes(source)
      .then(function (buf) {
        return WebAssembly.instantiate(buf, {});
      })
      .then(function (result) {
        instance = result.instance;
        exports = instance.exports;
        memory = exports.memory;
        return instance;
      });
  }

  function encodeInput(weights, buckets, words, normalised) {
    var encoder = new TextEncoder();
    var list = Array.isArray(words) ? words : [];
    var encodedWords = new Array(list.length);
    var total = buckets * 8 + 4;
    for (var i = 0; i < list.length; i++) {
      var bytes = encoder.encode(String(list[i]));
      encodedWords[i] = bytes;
      total += 4 + bytes.length;
    }
    var normBytes = encoder.encode(String(normalised == null ? "" : normalised));
    total += normBytes.length;

    var ptr = exports.reserve(total);
    var view = new DataView(memory.buffer, ptr, total);
    var out = new Uint8Array(memory.buffer, ptr, total);
    var offset = 0;

    for (var w = 0; w < buckets; w++) {
      view.setFloat64(offset, Number(weights[w]), true);
      offset += 8;
    }
    view.setUint32(offset, encodedWords.length, true);
    offset += 4;
    for (var k = 0; k < encodedWords.length; k++) {
      var wordBytes = encodedWords[k];
      view.setUint32(offset, wordBytes.length, true);
      offset += 4;
      out.set(wordBytes, offset);
      offset += wordBytes.length;
    }
    out.set(normBytes, offset);
  }

  function score(weights, bias, buckets, stride, words, normalised) {
    if (!exports) {
      throw new Error("vangrail wasm is not loaded");
    }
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
    encodeInput(weights, buckets, words, normalised);
    return exports.score(Number(bias), buckets, stride);
  }

  function bucket(feature, buckets) {
    if (!exports) {
      throw new Error("vangrail wasm is not loaded");
    }
    if (!Number.isInteger(buckets) || buckets <= 0) {
      return -1;
    }
    var encoded = new TextEncoder().encode(String(feature == null ? "" : feature));
    var ptr = exports.reserve(encoded.length);
    new Uint8Array(memory.buffer, ptr, encoded.length).set(encoded);
    return exports.bucket(buckets) >>> 0;
  }

  var api = { load: load, score: score, bucket: bucket };
  root.VangrailKernel = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
