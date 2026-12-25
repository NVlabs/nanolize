# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Zero-dependency Reference Execution Oracle (``ref_oracle``) for Node/TS, Go, Rust, and C/C++.

Follows the Single-Shared-Core architecture proven in ``ref_oracle_runtime.py`` (Python):
1. Live bilateral adjudication executes the test against ``Original`` in ``record`` mode
   (``NANOLIZE_REF_MODE=record``, ``NANOLIZE_REF_SNAPSHOT=<json>``), capturing 5 behavioral
   dimensions (return value, type/container metadata, exception/panic outcome, in-place
   argument/buffer/receiver mutation, and explicit state checkpoints) without hand-written
   expected values.
2. Live ``verify`` mode (``NANOLIZE_REF_MODE=verify``) replays against the recorded reference
   snapshot across ALL 4 languages (including interactive Challenger workspaces for Rust and C++)
   without ever overwriting the recorded snapshot, reporting standardized 5-dimensional error
   types: ``ReturnMismatchError``, ``MetadataMismatchError``, ``MutationMismatchError``,
   ``ExceptionMismatchError``, ``StateMismatchError``.
3. Before admission to the differential test suite, ``compile_standalone_test`` compiles the
   recorded reference steps + the language's ``SHARED_<LANG>_CORE`` into a 100% self-contained,
   zero-dependency test file (``.test.mjs``, ``_test.go``, ``.rs``, ``.cpp``) verified in a bare
   sandbox with no ``ref_oracle`` helper files present.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil

STANDARD_MISMATCH_ERRORS = (
    "ReferenceMismatchError",
    "ReturnMismatchError",
    "MetadataMismatchError",
    "MutationMismatchError",
    "ExceptionMismatchError",
    "StateMismatchError",
)

# ===========================================================================
# 1. Node.js / TypeScript Reference Oracle (ref_oracle.mjs)
# ===========================================================================

SHARED_NODE_CORE = r'''class ReferenceMismatchError extends Error {
  constructor(msg) { super(msg); this.name = "ReferenceMismatchError"; }
}
class ReturnMismatchError extends ReferenceMismatchError {
  constructor(msg) { super(msg); this.name = "ReturnMismatchError"; }
}
class MetadataMismatchError extends ReferenceMismatchError {
  constructor(msg) { super(msg); this.name = "MetadataMismatchError"; }
}
class MutationMismatchError extends ReferenceMismatchError {
  constructor(msg) { super(msg); this.name = "MutationMismatchError"; }
}
class ExceptionMismatchError extends ReferenceMismatchError {
  constructor(msg) { super(msg); this.name = "ExceptionMismatchError"; }
}
class StateMismatchError extends ReferenceMismatchError {
  constructor(msg) { super(msg); this.name = "StateMismatchError"; }
}

function roCandStackSuffix(err) {
  if (!err || typeof err.stack !== "string") return "";
  const msgFrames = new Set(
    String(err.message || "")
      .split("\n")
      .map((l) => l.trim())
      .filter((l) => /^at\s+/.test(l))
  );
  const frames = err.stack
    .split("\n")
    .filter((l) => /^\s*at\s+/.test(l) && !msgFrames.has(l.trim()))
    .slice(0, 6);
  return frames.length ? "\n" + frames.join("\n") : "";
}

function roFnv1aBytes(u8, startIdx = 0) {
  let h = 0x811c9dc5;
  for (let i = startIdx; i < u8.length; i++) {
    h ^= u8[i];
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

function roFnv1aStrings(strs, startIdx = 0) {
  let h = 0x811c9dc5;
  for (let i = startIdx; i < strs.length; i++) {
    const s = strs[i];
    for (let j = 0; j < s.length; j++) {
      h ^= s.charCodeAt(j) & 0xff;
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    h ^= 0x3b;
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

function roEncNum(v) {
  if (Number.isNaN(v)) return { k: "fspec", v: "nan" };
  if (!Number.isFinite(v)) return { k: "fspec", v: v > 0 ? "+inf" : "-inf" };
  if (Object.is(v, -0)) return { k: "fspec", v: "-0" };
  return { k: "num", v: Number(v) };
}

function roEncode(val, depth = 0) {
  if (depth >= 8) return { k: "max_depth" };
  if (val === undefined) return { k: "undef" };
  if (val === null) return { k: "null" };
  const tp = typeof val;
  if (tp === "boolean") return { k: "bool", v: val };
  if (tp === "number") return roEncNum(val);
  if (tp === "bigint") return { k: "bigint", v: String(val) };
  if (tp === "string") {
    if (val.length <= 8192) return { k: "str", v: val };
    const midHash = roFnv1aStrings([val.slice(4096, val.length - 2048)], 0);
    return { k: "str", v: val.slice(0, 4096) + "...<len=" + val.length + ",h=" + midHash + ">" + val.slice(-2048) };
  }
  if (tp === "symbol") return { k: "sym", v: String(val.description || "") };
  if (tp === "function") return { k: "fn", name: String(val.name || "") };
  if (val instanceof Date) {
    const t = val.getTime();
    return { k: "date", v: Number.isNaN(t) ? "InvalidDate" : val.toISOString() };
  }
  if (val instanceof RegExp) {
    return { k: "regexp", src: val.source, flags: val.flags };
  }
  if (ArrayBuffer.isView(val)) {
    const cls = (val.constructor && val.constructor.name) ? val.constructor.name : "ArrayBufferView";
    const fullBytes = new Uint8Array(val.buffer, val.byteOffset, val.byteLength);
    if (val instanceof DataView) {
      const lim = Math.min(val.byteLength, 2048);
      const tail = val.byteLength > 2048 ? roFnv1aBytes(fullBytes, 2048) : "";
      return { k: "typed", cls, byteLength: val.byteLength, isFloat: false, vals: Array.from(fullBytes.subarray(0, lim)), tail };
    }
    const isFloat = cls.startsWith("Float");
    const arr = Array.from(val.subarray(0, 2048));
    const vals = isFloat ? arr.map(roEncNum) : arr.map((x) => (typeof x === "bigint" ? String(x) : Number(x)));
    const tail = (!isFloat && val.length > 2048) ? roFnv1aBytes(fullBytes, 2048 * val.BYTES_PER_ELEMENT) : "";
    return { k: "typed", cls, len: val.length, byteLength: val.byteLength, isFloat, vals, tail };
  }
  if (val instanceof ArrayBuffer) {
    const fullBytes = new Uint8Array(val);
    const tail = val.byteLength > 2048 ? roFnv1aBytes(fullBytes, 2048) : "";
    return { k: "abuf", byteLength: val.byteLength, vals: Array.from(fullBytes.subarray(0, Math.min(val.byteLength, 2048))), tail };
  }
  if (Array.isArray(val)) {
    const items = val.slice(0, 512).map((x) => roEncode(x, depth + 1));
    let tail = "";
    if (val.length > 512) {
      const rest = [];
      for (let i = 512; i < Math.min(val.length, 8192); i++) rest.push(JSON.stringify(roEncode(val[i], depth + 1)));
      tail = roFnv1aStrings(rest, 0);
    }
    return { k: "arr", len: val.length, items, tail };
  }
  if (val instanceof Set) {
    const allEnc = Array.from(val).map((x) => {
      const e = roEncode(x, depth + 1);
      return [JSON.stringify(e), e];
    });
    allEnc.sort((a, b) => (a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0)));
    const tail = allEnc.length > 512 ? roFnv1aStrings(allEnc.map((r) => r[0]), 512) : "";
    return { k: "set", len: val.size, items: allEnc.slice(0, 512).map((r) => r[1]), tail };
  }
  if (val instanceof Map) {
    const allPairs = Array.from(val.entries()).map(([mk, mv]) => {
      const ek = roEncode(mk, depth + 1);
      const ev = roEncode(mv, depth + 1);
      const sk = JSON.stringify(ek);
      return [sk, JSON.stringify(ev), ek, ev];
    });
    allPairs.sort((a, b) => (a[0] < b[0] ? -1 : (a[0] > b[0] ? 1 : 0)));
    const tail = allPairs.length > 512 ? roFnv1aStrings(allPairs.map((r) => r[0] + "->" + r[1]), 512) : "";
    return { k: "map", len: val.size, pairs: allPairs.slice(0, 512).map((r) => [r[2], r[3]]), tail };
  }
  const cls = (val.constructor && val.constructor.name) ? val.constructor.name : "Object";
  const keys = Object.keys(val).filter((k) => !k.startsWith("_")).sort().slice(0, 128);
  const props = {};
  for (const k of keys) {
    try {
      const pv = val[k];
      if (typeof pv !== "function") props[k] = roEncode(pv, depth + 1);
    } catch {
      props[k] = { k: "getter_err" };
    }
  }
  return { k: "obj", cls, keys, props };
}

function roNumClose(en, an, rtol, atol) {
  if (en.k === "fspec" || an.k === "fspec") {
    if (en.v === "-0" || an.v === "-0") {
      if (rtol === 0 && atol === 0) return en.k === an.k && en.v === an.v;
      const ev = en.v === "-0" ? 0 : (en.k === "num" ? en.v : NaN);
      const av = an.v === "-0" ? 0 : (an.k === "num" ? an.v : NaN);
      if (!Number.isNaN(ev) && !Number.isNaN(av)) return Math.abs(ev - av) <= atol;
    }
    return en.k === an.k && en.v === an.v;
  }
  if (en.k !== "num" || an.k !== "num") return false;
  return Math.abs(en.v - an.v) <= (atol + rtol * Math.max(Math.abs(en.v), Math.abs(an.v)));
}

function roIso(exp, act, rtol = 1e-5, atol = 1e-6, Verr = ReturnMismatchError, Merr = MetadataMismatchError) {
  if ((exp.k === "num" || exp.k === "fspec") && (act.k === "num" || act.k === "fspec")) {
    if (!roNumClose(exp, act, rtol, atol)) throw new Verr("numeric mismatch: " + JSON.stringify(exp) + " vs " + JSON.stringify(act));
    return;
  }
  if (exp.k !== act.k) throw new Merr("type kind mismatch: " + exp.k + " vs " + act.k);
  if (exp.k === "undef" || exp.k === "null" || exp.k === "max_depth") return;
  if (exp.k === "bool" || exp.k === "bigint" || exp.k === "str" || exp.k === "sym" || exp.k === "date") {
    if (exp.v !== act.v) throw new Verr(exp.k + " value mismatch");
    return;
  }
  if (exp.k === "regexp") {
    if (exp.src !== act.src || exp.flags !== act.flags) throw new Verr("RegExp mismatch");
    return;
  }
  if (exp.k === "typed") {
    if (exp.cls !== act.cls || exp.len !== act.len || exp.byteLength !== act.byteLength) {
      throw new Merr("TypedArray metadata mismatch (" + exp.cls + " vs " + act.cls + ")");
    }
    for (let i = 0; i < exp.vals.length; i++) {
      if (exp.isFloat) {
        if (!roNumClose(exp.vals[i], act.vals[i], rtol, atol)) throw new Verr("TypedArray float element mismatch at " + i);
      } else if (exp.vals[i] !== act.vals[i]) {
        throw new Verr("TypedArray element mismatch at " + i);
      }
    }
    if ((exp.tail || "") !== (act.tail || "")) throw new Verr("TypedArray tail digest mismatch");
    return;
  }
  if (exp.k === "abuf") {
    if (exp.byteLength !== act.byteLength) throw new Merr("ArrayBuffer length mismatch");
    for (let i = 0; i < exp.vals.length; i++) {
      if (exp.vals[i] !== act.vals[i]) throw new Verr("ArrayBuffer byte mismatch at " + i);
    }
    if ((exp.tail || "") !== (act.tail || "")) throw new Verr("ArrayBuffer tail digest mismatch");
    return;
  }
  if (exp.k === "arr" || exp.k === "set") {
    if (exp.len !== act.len) throw new Verr(exp.k + " length mismatch (" + exp.len + " vs " + act.len + ")");
    for (let i = 0; i < exp.items.length; i++) roIso(exp.items[i], act.items[i], rtol, atol, Verr, Merr);
    if ((exp.tail || "") !== (act.tail || "")) throw new Verr(exp.k + " tail digest mismatch");
    return;
  }
  if (exp.k === "map") {
    if (exp.len !== act.len) throw new Verr("Map size mismatch");
    for (let i = 0; i < exp.pairs.length; i++) {
      roIso(exp.pairs[i][0], act.pairs[i][0], rtol, atol, Verr, Merr);
      roIso(exp.pairs[i][1], act.pairs[i][1], rtol, atol, Verr, Merr);
    }
    if ((exp.tail || "") !== (act.tail || "")) throw new Verr("Map tail digest mismatch");
    return;
  }
  if (exp.k === "obj") {
    if (exp.cls && act.cls && exp.cls !== act.cls) throw new Merr("object class mismatch (" + exp.cls + " vs " + act.cls + ")");
    const ek = exp.keys || Object.keys(exp.props || {}).sort();
    const ak = act.keys || Object.keys(act.props || {}).sort();
    if (ek.length !== ak.length || ek.some((k, idx) => k !== ak[idx])) {
      throw new Merr("object property keys mismatch");
    }
    for (const k of ek) roIso(exp.props[k], act.props[k], rtol, atol, Verr, Merr);
  }
}

function roEqExact(a, b) {
  try {
    roIso(a, b, 0, 0);
    roIso(b, a, 0, 0);
    return true;
  } catch {
    return false;
  }
}

function roApproxEq(a, b, rtol = 1e-7, atol = 1e-8) {
  try {
    roIso(a, b, rtol, atol);
    roIso(b, a, rtol, atol);
    return true;
  } catch {
    return false;
  }
}

function roTrackable(v) {
  return v !== null && typeof v === "object";
}

function roUnpackCall(a0, rest) {
  if (typeof a0 === "string") {
    if (rest.length >= 1 && typeof rest[0] === "function") {
      return { label: a0, recv: null, fn: rest[0], args: rest.slice(1) };
    }
    if (rest.length >= 2 && rest[0] && typeof rest[0] === "object" && typeof rest[1] === "string" && typeof rest[0][rest[1]] === "function") {
      return { label: a0, recv: rest[0], fn: rest[0][rest[1]].bind(rest[0]), args: rest.slice(2) };
    }
  }
  if (typeof a0 === "function") {
    return { label: "", recv: null, fn: a0, args: rest };
  }
  if (a0 && typeof a0 === "object" && rest.length >= 1 && typeof rest[0] === "string" && typeof a0[rest[0]] === "function") {
    return { label: rest[0], recv: a0, fn: a0[rest[0]].bind(a0), args: rest.slice(1) };
  }
  throw new TypeError("ref_oracle.check expects (fn, ...args), (label, fn, ...args), or (obj, 'method', ...args)");
}

function roBuildMutMap(pre) {
  const mut = {};
  const afterSigs = {};
  for (const [slot, ref, bsig] of pre) {
    const asig = roEncode(ref);
    const mflag = !roEqExact(bsig, asig);
    const jitter = mflag && roApproxEq(bsig, asig, 1e-7, 1e-8);
    afterSigs[slot] = asig;
    mut[slot] = mflag ? { mutated: true, after: asig, ...(jitter ? { jitter: true } : {}) } : { mutated: false };
  }
  return { mut, afterSigs };
}

function roVerifyMutMap(emut, amut, afterSigs) {
  const keys = Array.from(new Set([...Object.keys(emut || {}), ...Object.keys(amut || {})])).sort();
  for (const mk of keys) {
    const em = (emut && emut[mk]) || { mutated: false };
    const am = (amut && amut[mk]) || { mutated: false };
    const ef = Boolean(em.mutated);
    const af = Boolean(am.mutated);
    if (ef !== af) {
      if (ef && !af && em.jitter && afterSigs && afterSigs[mk] && roApproxEq(em.after, afterSigs[mk], 1e-5, 1e-6)) continue;
      if (af && !ef && am.jitter) continue;
      throw new MutationMismatchError("in-place mutation mismatch on " + mk);
    }
    if (ef && af) roIso(em.after, am.after, 1e-5, 1e-6, MutationMismatchError, MutationMismatchError);
  }
}

function roErrTags(err) {
  const tags = [];
  if (err && typeof err === "object") {
    if (err.name && err.name !== "Error") tags.push(String(err.name));
    if (err.code) tags.push(String(err.code));
    let proto = Object.getPrototypeOf(err);
    let guard = 0;
    while (proto && proto !== Object.prototype && guard < 16) {
      guard++;
      const cname = proto.constructor && proto.constructor.name ? String(proto.constructor.name) : "";
      if (cname && cname !== "Object" && cname !== "Error" && !tags.includes(cname)) {
        tags.push(cname);
      }
      proto = Object.getPrototypeOf(proto);
    }
  }
  if (!tags.includes("Error") && err instanceof Error) tags.push("Error");
  return tags.length ? tags : ["Error"];
}

function roErrTagsMatch(expTags, actTags) {
  const eList = Array.isArray(expTags) ? expTags : [];
  const aList = Array.isArray(actTags) ? actTags : [];
  const eSpec = eList.filter((t) => t && t !== "Error");
  const aSpec = aList.filter((t) => t && t !== "Error");
  if (eSpec.length > 0 || aSpec.length > 0) {
    return eSpec.length > 0 && aSpec.length > 0 && eSpec.some((t) => aSpec.includes(t));
  }
  return eList.some((t) => aList.includes(t));
}

class RoRng {
  constructor(seed = 0) {
    this.state = BigInt(seed) & 0xFFFFFFFFFFFFFFFFn;
  }
  nextU64() {
    let s = (this.state + 0x9E3779B97F4A7C15n) & 0xFFFFFFFFFFFFFFFFn;
    this.state = s;
    let z = s;
    z = ((z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n) & 0xFFFFFFFFFFFFFFFFn;
    z = ((z ^ (z >> 27n)) * 0x94D049BB133111EBn) & 0xFFFFFFFFFFFFFFFFn;
    return (z ^ (z >> 31n)) & 0xFFFFFFFFFFFFFFFFn;
  }
  nextU32() {
    return Number(this.nextU64() & 0xFFFFFFFFn) >>> 0;
  }
  int(low = 0, high = 100) {
    let lo = BigInt(Math.trunc(Number(low)));
    let hi = BigInt(Math.trunc(Number(high)));
    if (hi < lo) { const t = lo; lo = hi; hi = t; }
    const span = hi - lo + 1n;
    return Number(lo + (this.nextU64() % span));
  }
  float(low = 0.0, high = 1.0) {
    const lo = Number(low);
    const hi = Number(high);
    const unit = Number(this.nextU64() >> 11n) / 9007199254740992.0;
    return lo + (hi - lo) * unit;
  }
  bool(p = 0.5) {
    return this.float(0.0, 1.0) < Number(p);
  }
  choice(seq) {
    const arr = Array.from(seq);
    if (!arr.length) throw new Error("Rng.choice requires non-empty sequence");
    return arr[Number(this.nextU64() % BigInt(arr.length))];
  }
  bytes(length = 8) {
    const n = Math.max(0, Math.trunc(Number(length)));
    const out = new Uint8Array(n);
    for (let i = 0; i < n; i++) out[i] = Number(this.nextU64() & 0xFFn);
    return out;
  }
  ascii(length = 8, alphabet = "abcdefghijklmnopqrstuvwxyz0123456789_- ") {
    const n = Math.max(0, Math.trunc(Number(length)));
    const alpha = String(alphabet || "a");
    const m = BigInt(alpha.length);
    let s = "";
    for (let i = 0; i < n; i++) s += alpha[Number(this.nextU64() % m)];
    return s;
  }
}

function roMakeRng(seed = 0) {
  return new RoRng(seed);
}

function roParseFuzzArgs(a0, a1, a2) {
  let label = "fuzz";
  let fn = null;
  let opts = {};
  if (typeof a0 === "string" && typeof a1 === "function") {
    label = a0;
    fn = a1;
    opts = a2;
  } else if (typeof a0 === "function") {
    fn = a0;
    opts = a1;
  } else {
    throw new TypeError("ref_oracle.fuzz expects (fn, opts?) or (label, fn, opts?)");
  }
  if (typeof opts === "number") opts = { seeds: opts };
  else if (Array.isArray(opts)) opts = { seeds: opts };
  else if (!opts || typeof opts !== "object") opts = {};
  return { label, fn, opts };
}
'''

NODE_TS_LOADER_SOURCE = r"""import { register } from 'node:module';
const HOOK = `
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
function resolveTsFile(baseDir, spec) {
  if (!(spec.startsWith('./') || spec.startsWith('../'))) return null;
  const full = path.resolve(baseDir, spec);
  if (fs.existsSync(full) && fs.statSync(full).isFile()) return full;
  const m = spec.match(/^(.*)\\.(m?js|cjs)$/);
  if (m) {
    for (const ext of ['.ts', '.mts', '.cts']) {
      const cand = path.resolve(baseDir, m[1] + ext);
      if (fs.existsSync(cand) && fs.statSync(cand).isFile()) return cand;
    }
  }
  for (const sfx of ['.ts', '.mts', '/index.ts', '/index.mts', '/index.js', '/index.mjs']) {
    const cand = path.resolve(baseDir, spec + sfx);
    if (fs.existsSync(cand) && fs.statSync(cand).isFile()) return cand;
  }
  return null;
}
const TYPE_ONLY_CACHE = new Map();
function getPureTypes(tsPath, visited = new Set()) {
  if (TYPE_ONLY_CACHE.has(tsPath)) return TYPE_ONLY_CACHE.get(tsPath);
  if (visited.has(tsPath) || !fs.existsSync(tsPath)) return new Set();
  visited.add(tsPath);
  const src = fs.readFileSync(tsPath, 'utf8');
  const types = new Set(), localTypes = new Set(), vals = new Set();
  for (const m of src.matchAll(/^\\s*(?:export\\s+)?(?:type|interface)\\s+([A-Za-z_$][A-Za-z0-9_$]*)\\b/gm)) types.add(m[1]);
  for (const m of src.matchAll(/^\\s*(?:export\\s+)?(?:default\\s+)?(?:async\\s+)?(?:function|class|const|let|var|enum)\\s+([A-Za-z_$][A-Za-z0-9_$]*)\\b/gm)) vals.add(m[1]);
  for (const m of src.matchAll(/^\\s*export\\s+type\\s*\\{([^}]+)\\}/gm)) {
    for (const p of m[1].split(',')) { const s = p.trim(); if (s) types.add(s.split(/\\s+as\\s+/).pop().trim()); }
  }
  for (const m of src.matchAll(/^\\s*import\\s+type\\s*\\{([^}]+)\\}/gm)) {
    for (const p of m[1].split(',')) { const s = p.trim(); if (s) localTypes.add(s.split(/\\s+as\\s+/).pop().trim()); }
  }
  for (const m of src.matchAll(/^\\s*import\\s+(?!type\\b)(?:[A-Za-z_$][A-Za-z0-9_$]*\\s*,\\s*)?\\{([^}]+)\\}\\s*from\\s*['"]([^'"]+)['"]/gm)) {
    const dep = resolveTsFile(path.dirname(tsPath), m[2]);
    const depPure = dep ? getPureTypes(dep, visited) : new Set();
    for (const p of m[1].split(',')) {
      const s = p.trim(); if (!s) continue;
      if (s.startsWith('type ')) { localTypes.add(s.slice(5).trim().split(/\\s+as\\s+/).pop().trim()); continue; }
      const segs = s.split(/\\s+as\\s+/).map((x) => x.trim());
      if (depPure.has(segs[0])) localTypes.add(segs[segs.length - 1]);
    }
  }
  for (const m of src.matchAll(/^\\s*export\\s*(?!type\\b)\\{([^}]+)\\}(?:\\s*from\\s*['"]([^'"]+)['"])?/gm)) {
    const dep = m[2] ? resolveTsFile(path.dirname(tsPath), m[2]) : null;
    const refPure = m[2] ? (dep ? getPureTypes(dep, visited) : new Set()) : localTypes;
    for (const p of m[1].split(',')) {
      const s = p.trim(); if (!s) continue;
      if (s.startsWith('type ')) { types.add(s.slice(5).trim().split(/\\s+as\\s+/).pop().trim()); continue; }
      const segs = s.split(/\\s+as\\s+/).map((x) => x.trim());
      if (refPure.has(segs[0]) || (!m[2] && types.has(segs[0]))) types.add(segs[segs.length - 1]);
    }
  }
  for (const m of src.matchAll(/^\\s*export\\s*\\*\\s*from\\s*['"]([^'"]+)['"]/gm)) {
    const dep = resolveTsFile(path.dirname(tsPath), m[1]);
    if (dep) for (const t of getPureTypes(dep, visited)) types.add(t);
  }
  const pure = new Set([...types].filter((x) => !vals.has(x)));
  TYPE_ONLY_CACHE.set(tsPath, pure);
  return pure;
}
function prefixTypeSpecifiers(braceBody, pureSet) {
  if (!pureSet || pureSet.size === 0) return braceBody;
  return braceBody.split(',').map((part) => {
    const s = part.trim();
    if (!s || s.startsWith('type ')) return part;
    const base = s.split(/\\s+as\\s+/)[0].trim();
    return pureSet.has(base) ? part.replace(s, 'type ' + s) : part;
  }).join(',');
}
export async function resolve(specifier, context, nextResolve) {
  try { return await nextResolve(specifier, context); } catch (err) {
    if (context.parentURL && context.parentURL.startsWith('file:')) {
      const parentDir = path.dirname(fileURLToPath(context.parentURL));
      let hit = resolveTsFile(parentDir, specifier);
      if (!hit && specifier.startsWith('./') && (parentDir.includes('.nanolize_diff_probe') || parentDir.includes('.nanolize_diff_ratchet'))) {
        hit = resolveTsFile(path.dirname(parentDir), specifier);
      }
      if (hit) return nextResolve(pathToFileURL(hit).href, context);
    }
    throw err;
  }
}
export async function load(url, context, nextLoad) {
  if (!url.startsWith('file:') || !/\\.(?:ts|mts|cts)$/.test(url)) return nextLoad(url, context);
  const filePath = fileURLToPath(url), dir = path.dirname(filePath);
  let src = fs.readFileSync(filePath, 'utf8');
  const localPure = new Set(getPureTypes(filePath));
  src = src.replace(/(^\\s*import\\s+)([A-Za-z_$][A-Za-z0-9_$]*\\s*,\\s*)?(\\{)([^}]+)(\\}\\s*from\\s*['"]([^'"]+)['"])/gm, (all, impKw, defPart, openB, body, post, spec) => {
    const dep = resolveTsFile(dir, spec);
    if (!dep) return all;
    const depPure = getPureTypes(dep);
    const specs = body.split(',').map((p) => p.trim()).filter(Boolean);
    let allPure = specs.length > 0;
    for (const s of specs) {
      if (s.startsWith('type ')) continue;
      const segs = s.split(/\\s+as\\s+/).map((x) => x.trim());
      if (depPure.has(segs[0])) localPure.add(segs[segs.length - 1]);
      else allPure = false;
    }
    if (!defPart && allPure) {
      return impKw + 'type ' + openB + body.replace(/(^|,)\\s*type\\s+/g, '$1 ') + post;
    }
    return impKw + (defPart || '') + openB + prefixTypeSpecifiers(body, depPure) + post;
  });
  src = src.replace(/(^\\s*export\\s*)(\\{)([^}]+)(\\}\\s*from\\s*['"]([^'"]+)['"])/gm, (all, expKw, openB, body, post, spec) => {
    const dep = resolveTsFile(dir, spec);
    if (!dep) return all;
    const depPure = getPureTypes(dep);
    const specs = body.split(',').map((p) => p.trim()).filter(Boolean);
    const allPure = specs.length > 0 && specs.every((s) => s.startsWith('type ') || depPure.has(s.split(/\\s+as\\s+/)[0].trim()));
    if (allPure) return expKw + 'type ' + openB + body.replace(/(^|,)\\s*type\\s+/g, '$1 ') + post;
    return expKw + openB + prefixTypeSpecifiers(body, depPure) + post;
  });
  src = src.replace(/(^\\s*export\\s*)(\\{)([^}]+)(\\}(?!\\s*from\\b))/gm, (_all, expKw, openB, body, post) => {
    const specs = body.split(',').map((p) => p.trim()).filter(Boolean);
    const allPure = specs.length > 0 && specs.every((s) => s.startsWith('type ') || localPure.has(s.split(/\\s+as\\s+/)[0].trim()));
    if (allPure) return expKw + 'type ' + openB + body.replace(/(^|,)\\s*type\\s+/g, '$1 ') + post;
    return expKw + openB + prefixTypeSpecifiers(body, localPure) + post;
  });
  return { format: 'module-typescript', shortCircuit: true, source: src };
}
`;
register('data:text/javascript,' + encodeURIComponent(HOOK));
"""

NODE_LIVE_RUNTIME_SOURCE = (
    SHARED_NODE_CORE
    + r'''
import fs from "node:fs";
import path from "node:path";
import { performance as roPerf } from "node:perf_hooks";
import { spawnSync } from "node:child_process";
import { after as roAfterHook } from "node:test";
import { fileURLToPath } from "node:url";

const RO_DEFAULT_FUZZ_MAX_SEEDS = 256;
const RO_DEFAULT_FUZZ_BUDGET_SECONDS = 1.5;
const RO_MAX_FUZZ_BYTES = 262144;

const roSteps = [];
let roCursor = 0;
let roVerifyCache = null;
let roVerifyFailed = false;
let roCompletionChecked = false;
let roInFuzzBatch = 0;

function roMode() {
  const m = String(process.env.NANOLIZE_REF_MODE || "").trim().toLowerCase();
  if (m === "record" || m === "verify") return m;
  return roSnapPath() ? "verify" : "passthrough";
}

function roSnapPath() {
  return String(process.env.NANOLIZE_REF_SNAPSHOT || "").trim();
}

function roFlush() {
  if (roMode() !== "record") return;
  const sp = roSnapPath();
  if (!sp) return;
  fs.mkdirSync(path.dirname(sp), { recursive: true });
  fs.writeFileSync(sp, JSON.stringify({ schema: 1, lang: "node", steps: roSteps }), "utf8");
}

function roLoadSteps() {
  if (roVerifyCache === null) {
    const sp = roSnapPath();
    if (!sp || !fs.existsSync(sp)) throw new ReferenceMismatchError("ref_oracle missing NANOLIZE_REF_SNAPSHOT");
    const parsed = JSON.parse(fs.readFileSync(sp, "utf8"));
    roVerifyCache = Array.isArray(parsed.steps) ? parsed.steps : [];
  }
  return roVerifyCache;
}

function roVerifyComplete() {
  if (roCompletionChecked || roMode() !== "verify" || roVerifyFailed || process.exitCode) return;
  roCompletionChecked = true;
  const steps = roLoadSteps();
  if (roCursor !== steps.length) {
    roVerifyFailed = true;
    throw new ReferenceMismatchError(
      "ref_oracle step trace truncated: expected " + steps.length + " steps, executed " + roCursor
    );
  }
}

if (roMode() === "verify") {
  try {
    roAfterHook(() => { roVerifyComplete(); });
  } catch (_) {}
  process.on("beforeExit", () => { roVerifyComplete(); });
}

function roAdjudicateStep(stepRec, afterSigs = null, caughtErr = null) {
  const mode = roMode();
  if (mode === "passthrough") return;
  if (mode === "record") {
    roSteps.push(stepRec);
    if (roInFuzzBatch === 0) roFlush();
    return;
  }
  let stepIdx = -1;
  try {
    const steps = roLoadSteps();
    if (roCursor >= steps.length) throw new ReferenceMismatchError("ref_oracle step trace desynchronized at " + roCursor);
    stepIdx = roCursor;
    const exp = steps[roCursor++];
    if (exp.kind !== stepRec.kind) throw new ReferenceMismatchError("[ro_step=" + stepIdx + "] step kind mismatch");
    if (exp.kind === "state") {
      if (exp.label !== stepRec.label) throw new StateMismatchError("[ro_step=" + stepIdx + "] state label mismatch");
      roIso(exp.val, stepRec.val, 1e-5, 1e-6, StateMismatchError, MetadataMismatchError);
      return;
    }
    if (exp.outcome !== stepRec.outcome) {
      const ctag = (stepRec.outcome === "threw" && Array.isArray(stepRec.tags) && stepRec.tags.length > 0) ? " (cand_tag=" + stepRec.tags[0] + ")" : "";
      throw new ExceptionMismatchError("[ro_step=" + stepIdx + "] outcome mismatch: original=" + exp.outcome + " vs candidate=" + stepRec.outcome + ctag);
    }
    if (stepRec.outcome === "threw") {
      const overlap = roErrTagsMatch(exp.tags, stepRec.tags);
      if (!overlap) {
        const ctag = (Array.isArray(stepRec.tags) && stepRec.tags.length > 0) ? " (cand_tag=" + stepRec.tags[0] + ")" : "";
        throw new ExceptionMismatchError("[ro_step=" + stepIdx + "] exception family mismatch: " + JSON.stringify(exp.tags) + " vs " + JSON.stringify(stepRec.tags) + ctag);
      }
      return;
    }
    roIso(exp.ret, stepRec.ret, 1e-5, 1e-6, ReturnMismatchError, MetadataMismatchError);
    roVerifyMutMap(exp.mut, stepRec.mut, afterSigs);
  } catch (err) {
    roVerifyFailed = true;
    if (stepIdx >= 0 && err && typeof err === "object" && typeof err.message === "string" && !err.message.includes("[ro_step=")) {
      err.message = "[ro_step=" + stepIdx + "] " + err.message;
    }
    if (caughtErr && err && typeof err === "object") {
      const sfx = roCandStackSuffix(caughtErr);
      if (sfx) err.stack = String(err.stack || "") + sfx;
    }
    throw err;
  }
}

export function check(a0, ...rest) {
  const { label, recv, fn, args } = roUnpackCall(a0, rest);
  const pre = [];
  if (recv && roTrackable(recv)) pre.push(["self", recv, roEncode(recv)]);
  for (let i = 0; i < args.length; i++) {
    if (roTrackable(args[i])) pre.push(["arg[" + i + "]", args[i], roEncode(args[i])]);
  }
  let outcome = "returned";
  let result = undefined;
  let tags = [];
  let caughtErr = null;
  try {
    result = fn(...args);
  } catch (err) {
    if (err instanceof ReferenceMismatchError) throw err;
    outcome = "threw";
    tags = roErrTags(err);
    caughtErr = err;
  }
  let mut = {};
  let afterSigs = null;
  if (outcome === "returned") {
    const built = roBuildMutMap(pre);
    mut = built.mut;
    afterSigs = built.afterSigs;
  }
  roAdjudicateStep({
    kind: "call",
    label,
    outcome,
    ...(outcome === "threw" ? { tags } : { ret: roEncode(result), mut }),
  }, afterSigs, caughtErr);
  return result;
}

export async function checkAsync(a0, ...rest) {
  const { label, recv, fn, args } = roUnpackCall(a0, rest);
  const pre = [];
  if (recv && roTrackable(recv)) pre.push(["self", recv, roEncode(recv)]);
  for (let i = 0; i < args.length; i++) {
    if (roTrackable(args[i])) pre.push(["arg[" + i + "]", args[i], roEncode(args[i])]);
  }
  let outcome = "returned";
  let result = undefined;
  let tags = [];
  let caughtErr = null;
  try {
    result = await fn(...args);
  } catch (err) {
    if (err instanceof ReferenceMismatchError) throw err;
    outcome = "threw";
    tags = roErrTags(err);
    caughtErr = err;
  }
  let mut = {};
  let afterSigs = null;
  if (outcome === "returned") {
    const built = roBuildMutMap(pre);
    mut = built.mut;
    afterSigs = built.afterSigs;
  }
  roAdjudicateStep({
    kind: "call",
    label,
    outcome,
    ...(outcome === "threw" ? { tags } : { ret: roEncode(result), mut }),
  }, afterSigs, caughtErr);
  return result;
}

export function state(label, value) {
  roAdjudicateStep({ kind: "state", label: String(label), val: roEncode(value) });
  return value;
}

function roResolveFuzzPlan(opts) {
  let seedSeq = [];
  if (Array.isArray(opts.seeds)) {
    seedSeq = opts.seeds.slice(0, 5000).map((x) => Math.trunc(Number(x)));
  } else {
    const envSeeds = parseInt(String(process.env.NANOLIZE_REF_FUZZ_MAX_SEEDS || ""), 10);
    const rawN = opts.seeds !== undefined ? Number(opts.seeds) : (Number.isFinite(envSeeds) && envSeeds > 0 ? envSeeds : RO_DEFAULT_FUZZ_MAX_SEEDS);
    const n = Math.max(1, Math.min(5000, Math.trunc(rawN || RO_DEFAULT_FUZZ_MAX_SEEDS)));
    const start = Math.trunc(Number(opts.startSeed || 0));
    for (let i = 0; i < n; i++) seedSeq.push(start + i);
  }
  const envB = parseFloat(String(process.env.NANOLIZE_REF_FUZZ_BUDGET_SECONDS || ""));
  const rawB = opts.timeBudgetSeconds !== undefined ? Number(opts.timeBudgetSeconds) : (Number.isFinite(envB) && envB > 0 ? envB : RO_DEFAULT_FUZZ_BUDGET_SECONDS);
  const budgetMs = Math.max(10, (rawB > 0 ? rawB : RO_DEFAULT_FUZZ_BUDGET_SECONDS) * 1000.0);
  return { seedSeq, budgetMs };
}

export function fuzz(a0, a1, a2) {
  const { label, fn, opts } = roParseFuzzArgs(a0, a1, a2);
  const { seedSeq, budgetMs } = roResolveFuzzPlan(opts);
  const mode = roMode();
  const hdrLabel = "__fuzz_n__:" + label;
  if (mode === "passthrough") {
    const sub = seedSeq.slice(0, 8);
    for (const s of sub) check(label + "#seed=" + s, () => fn(new RoRng(s)));
    return sub.length;
  }
  if (mode === "record") {
    const hdrIdx = roSteps.length;
    const execSeeds = [];
    roSteps.push({ kind: "state", label: hdrLabel, val: roEncode(0), seeds: execSeeds });
    const t0 = roPerf.now();
    let approxBytes = 0;
    roInFuzzBatch++;
    try {
      for (const s of seedSeq) {
        const beforeN = roSteps.length;
        check(label + "#seed=" + s, () => fn(new RoRng(s)));
        execSeeds.push(s);
        for (let k = beforeN; k < roSteps.length; k++) approxBytes += JSON.stringify(roSteps[k]).length;
        if ((roPerf.now() - t0) >= budgetMs || approxBytes >= RO_MAX_FUZZ_BYTES) break;
      }
    } finally {
      roInFuzzBatch--;
      roSteps[hdrIdx] = { kind: "state", label: hdrLabel, val: roEncode(execSeeds.length), seeds: execSeeds };
      if (roInFuzzBatch === 0) roFlush();
    }
    return execSeeds.length;
  }
  const steps = roLoadSteps();
  if (roCursor >= steps.length) { roVerifyFailed = true; throw new ReferenceMismatchError("fuzz trace desynchronized"); }
  const expHdr = steps[roCursor++];
  if (expHdr.kind !== "state" || expHdr.label !== hdrLabel || !Array.isArray(expHdr.seeds)) {
    roVerifyFailed = true;
    throw new ReferenceMismatchError("expected fuzz header step for " + label);
  }
  for (const s of expHdr.seeds) {
    try {
      check(label + "#seed=" + s, () => fn(new RoRng(s)));
    } catch (err) {
      if (err && typeof err.message === "string" && !err.message.includes("[fuzz seed=")) {
        err.message = "[fuzz seed=" + s + "] " + err.message;
      }
      throw err;
    }
  }
  return expHdr.seeds.length;
}

export async function fuzzAsync(a0, a1, a2) {
  const { label, fn, opts } = roParseFuzzArgs(a0, a1, a2);
  const { seedSeq, budgetMs } = roResolveFuzzPlan(opts);
  const mode = roMode();
  const hdrLabel = "__fuzz_n__:" + label;
  if (mode === "passthrough") {
    const sub = seedSeq.slice(0, 8);
    for (const s of sub) await checkAsync(label + "#seed=" + s, async () => await fn(new RoRng(s)));
    return sub.length;
  }
  if (mode === "record") {
    const hdrIdx = roSteps.length;
    const execSeeds = [];
    roSteps.push({ kind: "state", label: hdrLabel, val: roEncode(0), seeds: execSeeds });
    const t0 = roPerf.now();
    let approxBytes = 0;
    roInFuzzBatch++;
    try {
      for (const s of seedSeq) {
        const beforeN = roSteps.length;
        await checkAsync(label + "#seed=" + s, async () => await fn(new RoRng(s)));
        execSeeds.push(s);
        for (let k = beforeN; k < roSteps.length; k++) approxBytes += JSON.stringify(roSteps[k]).length;
        if ((roPerf.now() - t0) >= budgetMs || approxBytes >= RO_MAX_FUZZ_BYTES) break;
      }
    } finally {
      roInFuzzBatch--;
      roSteps[hdrIdx] = { kind: "state", label: hdrLabel, val: roEncode(execSeeds.length), seeds: execSeeds };
      if (roInFuzzBatch === 0) roFlush();
    }
    return execSeeds.length;
  }
  const steps = roLoadSteps();
  if (roCursor >= steps.length) { roVerifyFailed = true; throw new ReferenceMismatchError("fuzzAsync trace desynchronized"); }
  const expHdr = steps[roCursor++];
  if (expHdr.kind !== "state" || expHdr.label !== hdrLabel || !Array.isArray(expHdr.seeds)) {
    roVerifyFailed = true;
    throw new ReferenceMismatchError("expected fuzzAsync header step for " + label);
  }
  for (const s of expHdr.seeds) {
    try {
      await checkAsync(label + "#seed=" + s, async () => await fn(new RoRng(s)));
    } catch (err) {
      if (err && typeof err.message === "string" && !err.message.includes("[fuzz seed=")) {
        err.message = "[fuzz seed=" + s + "] " + err.message;
      }
      throw err;
    }
  }
  return expHdr.seeds.length;
}

export const sweep = fuzz;
export const sweepAsync = fuzzAsync;
export { RoRng as Rng, roMakeRng as rng };
export default { check, checkAsync, state, fuzz, fuzzAsync, sweep, sweepAsync, Rng: RoRng, rng: roMakeRng };

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url))) {
  const probe = process.argv[2];
  const origDir = path.resolve(process.argv[3] || "original");
  const candDir = path.resolve(process.argv[4] || "candidate");
  if (!probe) {
    process.stderr.write("Usage: node ref_oracle.mjs <probe.test.mjs> [original_dir] [candidate_dir]\n");
    process.exit(2);
  }
  const os = await import("node:os");
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ref-oracle-node-"));
  try {
    const snap = path.join(tmpDir, "snap.json");
    const rawProbeSrc = fs.readFileSync(probe, "utf8");
    const stagedProbeSrc = rawProbeSrc.replace(
      /(from\s+|import\s*\(\s*)(['"])\.\/(?!ref_oracle\.mjs)/g,
      "$1$2../",
    );
    const [maj, min] = process.versions.node.split(".").map((x) => parseInt(x, 10) || 0);
    const tsFlags = [];
    if (maj > 22 || (maj === 22 && min >= 6)) tsFlags.push("--experimental-strip-types");
    if (maj > 22 || (maj === 22 && min >= 7)) tsFlags.push("--experimental-transform-types");
    const selfPath = fileURLToPath(import.meta.url);
    const tsLoaderSrc = '''
    + json.dumps(NODE_TS_LOADER_SOURCE)
    + r''';
    const runSide = (treeDir, mode) => {
      const pDir = path.join(treeDir, ".nanolize_diff_probe");
      const rootOracle = path.join(treeDir, "ref_oracle.mjs");
      const hadRootOracle = fs.existsSync(rootOracle);
      fs.mkdirSync(pDir, { recursive: true });
      fs.copyFileSync(selfPath, path.join(pDir, "ref_oracle.mjs"));
      if (!hadRootOracle) fs.copyFileSync(selfPath, rootOracle);
      const loaderArgs = [];
      if (tsFlags.length > 0) {
        const loaderPath = path.join(pDir, "_ts_loader.mjs");
        fs.writeFileSync(loaderPath, tsLoaderSrc, "utf8");
        loaderArgs.push("--import", loaderPath);
      }
      const targetProbe = path.join(pDir, "probe.test.mjs");
      fs.writeFileSync(targetProbe, stagedProbeSrc, "utf8");
      const res = spawnSync(
        process.execPath,
        [...tsFlags, ...loaderArgs, "--test", targetProbe],
        {
          cwd: treeDir,
          env: { ...process.env, NANOLIZE_REF_MODE: mode, NANOLIZE_REF_SNAPSHOT: snap },
          encoding: "utf8",
        },
      );
      fs.rmSync(pDir, { recursive: true, force: true });
      if (!hadRootOracle) fs.rmSync(rootOracle, { force: true });
      return res;
    };
    const rOrig = runSide(origDir, "record");
    process.stdout.write(rOrig.stdout || "");
    process.stderr.write(rOrig.stderr || "");
    if (rOrig.status !== 0) {
      process.stdout.write("[ref_oracle] Original FAILED; fix probe inputs.\n");
      process.exit(rOrig.status || 1);
    }
    const rCand = runSide(candDir, "verify");
    process.stdout.write(rCand.stdout || "");
    process.stderr.write(rCand.stderr || "");
    if (rCand.status === 0) {
      process.stdout.write("[ref_oracle] RESULT: EQUIVALENT (Original PASS, Candidate PASS).\n");
    } else {
      process.stdout.write("[ref_oracle] RESULT: DIFFERENCE CONFIRMED (Original PASS, Candidate DIVERGED)!\n");
    }
    process.exit(0);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}
'''
)

NODE_SEALED_RUNTIME_SUFFIX = r'''
function roMakeSealed(sealedSteps) {
  let cursor = 0;
  let failed = false;
  let checked = false;
  function checkComplete() {
    if (checked || failed || process.exitCode) return;
    checked = true;
    if (cursor !== sealedSteps.length) {
      failed = true;
      throw new ReferenceMismatchError(
        "step trace truncated: expected " + sealedSteps.length + " steps, executed " + cursor
      );
    }
  }
  try {
    roAfterHook(() => { checkComplete(); });
  } catch (_) {}
  process.on("beforeExit", () => { checkComplete(); });
  function verifyStep(actual, afterSigs = null, caughtErr = null) {
    try {
      if (cursor >= sealedSteps.length) throw new ReferenceMismatchError("step trace desynchronized");
      const stepIdx = cursor;
      const exp = sealedSteps[cursor++];
      if (exp.kind !== actual.kind) throw new ReferenceMismatchError("[ro_step=" + stepIdx + "] step kind mismatch");
      if (exp.kind === "state") {
        if (exp.label !== actual.label) throw new StateMismatchError("[ro_step=" + stepIdx + "] state label mismatch");
        roIso(exp.val, actual.val, 1e-5, 1e-6, StateMismatchError, MetadataMismatchError);
        return;
      }
      if (exp.outcome !== actual.outcome) {
        const ctag = (actual.outcome === "threw" && Array.isArray(actual.tags) && actual.tags.length > 0) ? " (cand_tag=" + actual.tags[0] + ")" : "";
        throw new ExceptionMismatchError("[ro_step=" + stepIdx + "] outcome mismatch: original=" + exp.outcome + " vs candidate=" + actual.outcome + ctag);
      }
      if (actual.outcome === "threw") {
        const ok = roErrTagsMatch(exp.tags, actual.tags);
        if (!ok) {
          const ctag = (Array.isArray(actual.tags) && actual.tags.length > 0) ? " (cand_tag=" + actual.tags[0] + ")" : "";
          throw new ExceptionMismatchError("[ro_step=" + stepIdx + "] exception family mismatch" + ctag);
        }
        return;
      }
      roIso(exp.ret, actual.ret, 1e-5, 1e-6, ReturnMismatchError, MetadataMismatchError);
      roVerifyMutMap(exp.mut, actual.mut, afterSigs);
    } catch (err) {
      failed = true;
      if (caughtErr && err && typeof err === "object") {
        const sfx = roCandStackSuffix(caughtErr);
        if (sfx) err.stack = String(err.stack || "") + sfx;
      }
      throw err;
    }
  }
  function check(a0, ...rest) {
    const { label, recv, fn, args } = roUnpackCall(a0, rest);
    const pre = [];
    if (recv && roTrackable(recv)) pre.push(["self", recv, roEncode(recv)]);
    for (let i = 0; i < args.length; i++) {
      if (roTrackable(args[i])) pre.push(["arg[" + i + "]", args[i], roEncode(args[i])]);
    }
    let outcome = "returned", result = undefined, tags = [], caughtErr = null;
    try { result = fn(...args); } catch (err) { if (err instanceof ReferenceMismatchError) throw err; outcome = "threw"; tags = roErrTags(err); caughtErr = err; }
    let mut = {}, afterSigs = null;
    if (outcome === "returned") {
      const built = roBuildMutMap(pre);
      mut = built.mut;
      afterSigs = built.afterSigs;
    }
    verifyStep({ kind: "call", label, outcome, ...(outcome === "threw" ? { tags } : { ret: roEncode(result), mut }) }, afterSigs, caughtErr);
    roAssert.ok(true);
    return result;
  }
  async function checkAsync(a0, ...rest) {
    const { label, recv, fn, args } = roUnpackCall(a0, rest);
    const pre = [];
    if (recv && roTrackable(recv)) pre.push(["self", recv, roEncode(recv)]);
    for (let i = 0; i < args.length; i++) {
      if (roTrackable(args[i])) pre.push(["arg[" + i + "]", args[i], roEncode(args[i])]);
    }
    let outcome = "returned", result = undefined, tags = [], caughtErr = null;
    try { result = await fn(...args); } catch (err) { if (err instanceof ReferenceMismatchError) throw err; outcome = "threw"; tags = roErrTags(err); caughtErr = err; }
    let mut = {}, afterSigs = null;
    if (outcome === "returned") {
      const built = roBuildMutMap(pre);
      mut = built.mut;
      afterSigs = built.afterSigs;
    }
    verifyStep({ kind: "call", label, outcome, ...(outcome === "threw" ? { tags } : { ret: roEncode(result), mut }) }, afterSigs, caughtErr);
    roAssert.ok(true);
    return result;
  }
  function state(label, value) {
    verifyStep({ kind: "state", label: String(label), val: roEncode(value) });
    roAssert.ok(true);
    return value;
  }
  function fuzz(a0, a1, a2) {
    const { label, fn } = roParseFuzzArgs(a0, a1, a2);
    const hdrLabel = "__fuzz_n__:" + label;
    if (cursor >= sealedSteps.length) { failed = true; throw new ReferenceMismatchError("fuzz trace desynchronized"); }
    const expHdr = sealedSteps[cursor++];
    if (expHdr.kind !== "state" || expHdr.label !== hdrLabel || !Array.isArray(expHdr.seeds)) {
      failed = true;
      throw new ReferenceMismatchError("expected sealed fuzz header step for " + label);
    }
    for (const s of expHdr.seeds) {
      try {
        check(label + "#seed=" + s, () => fn(new RoRng(s)));
      } catch (err) {
        if (err && typeof err.message === "string" && !err.message.includes("[fuzz seed=")) {
          err.message = "[fuzz seed=" + s + "] " + err.message;
        }
        throw err;
      }
    }
    roAssert.ok(true);
    return expHdr.seeds.length;
  }
  async function fuzzAsync(a0, a1, a2) {
    const { label, fn } = roParseFuzzArgs(a0, a1, a2);
    const hdrLabel = "__fuzz_n__:" + label;
    if (cursor >= sealedSteps.length) { failed = true; throw new ReferenceMismatchError("fuzzAsync trace desynchronized"); }
    const expHdr = sealedSteps[cursor++];
    if (expHdr.kind !== "state" || expHdr.label !== hdrLabel || !Array.isArray(expHdr.seeds)) {
      failed = true;
      throw new ReferenceMismatchError("expected sealed fuzzAsync header step for " + label);
    }
    for (const s of expHdr.seeds) {
      try {
        await checkAsync(label + "#seed=" + s, async () => await fn(new RoRng(s)));
      } catch (err) {
        if (err && typeof err.message === "string" && !err.message.includes("[fuzz seed=")) {
          err.message = "[fuzz seed=" + s + "] " + err.message;
        }
        throw err;
      }
    }
    roAssert.ok(true);
    return expHdr.seeds.length;
  }
  return { check, checkAsync, state, fuzz, fuzzAsync, sweep: fuzz, sweepAsync: fuzzAsync, Rng: RoRng, rng: roMakeRng };
}
'''

# ===========================================================================
# 2. Go Reference Oracle (nanolize_ref_oracle_test.go)
# ===========================================================================

SHARED_GO_CORE = r'''type roVal struct {
	K      string           `json:"k"`
	T      string           `json:"t,omitempty"`
	V      any              `json:"v,omitempty"`
	S      string           `json:"s,omitempty"`
	Nil    bool             `json:"nil,omitempty"`
	Len    int              `json:"len,omitempty"`
	Tail   string           `json:"tail,omitempty"`
	Items  []roVal          `json:"items,omitempty"`
	Fields map[string]roVal `json:"fields,omitempty"`
}

type roMut struct {
	Mutated bool   `json:"mutated"`
	Jitter  bool   `json:"jitter,omitempty"`
	After   *roVal `json:"after,omitempty"`
}

type roStep struct {
	Case       string           `json:"case,omitempty"`
	Kind       string           `json:"kind"`
	Label      string           `json:"label"`
	Outcome    string           `json:"outcome,omitempty"`
	ErrTag     string           `json:"err_tag,omitempty"`
	Tail       string           `json:"tail,omitempty"`
	Ret        *roVal           `json:"ret,omitempty"`
	Val        *roVal           `json:"val,omitempty"`
	Mut        map[string]roMut `json:"mut,omitempty"`
	GlobalIdx  int              `json:"-"`
	PanicStack string           `json:"-"`
}

func roFnv1aGo(chunks []string) string {
	var h uint64 = 14695981039346656037
	for _, s := range chunks {
		for i := 0; i < len(s); i++ {
			h ^= uint64(s[i])
			h *= 1099511628211
		}
		h ^= 0x3b
		h *= 1099511628211
	}
	return fmt.Sprintf("%016x", h)
}

func roEncFloat(f float64, tp string) roVal {
	if math.IsNaN(f) {
		return roVal{K: "fspec", T: tp, V: "nan"}
	}
	if math.IsInf(f, 1) {
		return roVal{K: "fspec", T: tp, V: "+inf"}
	}
	if math.IsInf(f, -1) {
		return roVal{K: "fspec", T: tp, V: "-inf"}
	}
	return roVal{K: "float", T: tp, V: f}
}

func roEncode(v any, depth int) roVal {
	if depth >= 8 {
		return roVal{K: "max_depth"}
	}
	if v == nil {
		return roVal{K: "nil"}
	}
	rv := reflect.ValueOf(v)
	return roEncodeRV(rv, depth)
}

func roEncodeRV(rv reflect.Value, depth int) roVal {
	if depth >= 8 {
		return roVal{K: "max_depth"}
	}
	if !rv.IsValid() {
		return roVal{K: "nil"}
	}
	tname := rv.Type().Name()
	if tname == "" {
		tname = rv.Type().String()
	}
	switch rv.Kind() {
	case reflect.Interface, reflect.Pointer:
		if rv.IsNil() {
			return roVal{K: "nil_ptr", T: tname, Nil: true}
		}
		return roEncodeRV(rv.Elem(), depth+1)
	case reflect.Bool:
		return roVal{K: "bool", T: tname, V: rv.Bool()}
	case reflect.Int, reflect.Int8, reflect.Int16, reflect.Int32, reflect.Int64:
		iv := rv.Int()
		return roVal{K: "int", T: tname, S: strconv.FormatInt(iv, 10), V: float64(iv)}
	case reflect.Uint, reflect.Uint8, reflect.Uint16, reflect.Uint32, reflect.Uint64, reflect.Uintptr:
		uv := rv.Uint()
		return roVal{K: "uint", T: tname, S: strconv.FormatUint(uv, 10), V: float64(uv)}
	case reflect.Float32, reflect.Float64:
		return roEncFloat(rv.Float(), tname)
	case reflect.String:
		s := rv.String()
		if len(s) > 8192 {
			h := roFnv1aGo([]string{s[4096 : len(s)-2048]})
			s = s[:4096] + "...<h=" + h + ">..." + s[len(s)-2048:]
		}
		return roVal{K: "str", T: tname, V: s}
	case reflect.Slice, reflect.Array:
		isNil := rv.Kind() == reflect.Slice && rv.IsNil()
		n := rv.Len()
		lim := n
		if lim > 512 {
			lim = 512
		}
		items := make([]roVal, 0, lim)
		for i := 0; i < lim; i++ {
			items = append(items, roEncodeRV(rv.Index(i), depth+1))
		}
		tail := ""
		if n > 512 {
			capEnd := n
			if capEnd > 8192 {
				capEnd = 8192
			}
			rest := make([]string, 0, capEnd-512)
			for i := 512; i < capEnd; i++ {
				eb, _ := json.Marshal(roEncodeRV(rv.Index(i), depth+1))
				rest = append(rest, string(eb))
			}
			tail = roFnv1aGo(rest)
		}
		return roVal{K: "seq", T: rv.Type().String(), Nil: isNil, Len: n, Tail: tail, Items: items}
	case reflect.Map:
		isNil := rv.IsNil()
		n := rv.Len()
		keys := rv.MapKeys()
		type kvRow struct {
			s  string
			vs string
			k  roVal
			v  roVal
		}
		rows := make([]kvRow, 0, len(keys))
		for _, mk := range keys {
			ek := roEncodeRV(mk, depth+1)
			ev := roEncodeRV(rv.MapIndex(mk), depth+1)
			kb, _ := json.Marshal(ek)
			vb, _ := json.Marshal(ev)
			rows = append(rows, kvRow{s: string(kb), vs: string(vb), k: ek, v: ev})
		}
		sort.Slice(rows, func(i, j int) bool { return rows[i].s < rows[j].s })
		tail := ""
		if len(rows) > 512 {
			rest := make([]string, 0, len(rows)-512)
			for i := 512; i < len(rows); i++ {
				rest = append(rest, rows[i].s+"->"+rows[i].vs)
			}
			tail = roFnv1aGo(rest)
			rows = rows[:512]
		}
		items := make([]roVal, 0, len(rows)*2)
		for _, r := range rows {
			items = append(items, r.k, r.v)
		}
		return roVal{K: "map", T: rv.Type().String(), Nil: isNil, Len: n, Tail: tail, Items: items}
	case reflect.Struct:
		rt := rv.Type()
		fields := make(map[string]roVal)
		for i := 0; i < rt.NumField(); i++ {
			sf := rt.Field(i)
			if sf.PkgPath != "" {
				continue
			}
			fields[sf.Name] = roEncodeRV(rv.Field(i), depth+1)
		}
		return roVal{K: "struct", T: tname, Fields: fields}
	default:
		return roVal{K: "other", T: tname, V: fmt.Sprintf("%v", rv.Interface())}
	}
}

func roAsFloat(v any) (float64, bool) {
	switch x := v.(type) {
	case float64:
		return x, true
	case int64:
		return float64(x), true
	case int:
		return float64(x), true
	case string:
		f, err := strconv.ParseFloat(x, 64)
		return f, err == nil
	default:
		return 0, false
	}
}

func roCompare(exp, act roVal, rtol, atol float64, valKind, metaKind string) (string, string) {
	if (exp.K == "float" || exp.K == "fspec") && (act.K == "float" || act.K == "fspec") {
		if exp.T != "" && act.T != "" && exp.T != act.T {
			return metaKind, fmt.Sprintf("float type mismatch (%s vs %s)", exp.T, act.T)
		}
		if exp.K == "fspec" || act.K == "fspec" {
			if exp.K != act.K || fmt.Sprintf("%v", exp.V) != fmt.Sprintf("%v", act.V) {
				return valKind, "special float mismatch"
			}
			return "", ""
		}
		ev, _ := roAsFloat(exp.V)
		av, _ := roAsFloat(act.V)
		if math.Abs(ev-av) > atol+rtol*math.Max(math.Abs(ev), math.Abs(av)) {
			return valKind, fmt.Sprintf("float mismatch (%v vs %v)", ev, av)
		}
		return "", ""
	}
	if exp.K != act.K {
		return metaKind, fmt.Sprintf("kind mismatch (%s vs %s)", exp.K, act.K)
	}
	if exp.K == "nil" || exp.K == "max_depth" {
		return "", ""
	}
	if exp.T != "" && act.T != "" && exp.T != act.T {
		return metaKind, fmt.Sprintf("type mismatch (%s vs %s)", exp.T, act.T)
	}
	switch exp.K {
	case "nil_ptr":
		return "", ""
	case "bool", "str", "other":
		if fmt.Sprintf("%v", exp.V) != fmt.Sprintf("%v", act.V) {
			return valKind, fmt.Sprintf("%s mismatch (%v vs %v)", exp.K, exp.V, act.V)
		}
	case "int", "uint":
		if exp.S != "" && act.S != "" {
			if exp.S != act.S {
				return valKind, fmt.Sprintf("integer mismatch (%s vs %s)", exp.S, act.S)
			}
		} else {
			ev, _ := roAsFloat(exp.V)
			av, _ := roAsFloat(act.V)
			if ev != av {
				return valKind, fmt.Sprintf("integer mismatch (%v vs %v)", ev, av)
			}
		}
	case "seq", "map":
		if exp.Nil != act.Nil {
			return metaKind, fmt.Sprintf("%s nilness mismatch (%v vs %v)", exp.K, exp.Nil, act.Nil)
		}
		if exp.Len != act.Len {
			return valKind, fmt.Sprintf("%s length mismatch (%d vs %d)", exp.K, exp.Len, act.Len)
		}
		for i := range exp.Items {
			if i >= len(act.Items) {
				return valKind, "item count mismatch"
			}
			if ek, msg := roCompare(exp.Items[i], act.Items[i], rtol, atol, valKind, metaKind); ek != "" {
				return ek, msg
			}
		}
		if exp.Tail != act.Tail {
			return valKind, fmt.Sprintf("%s tail digest mismatch", exp.K)
		}
	case "struct":
		if len(exp.Fields) != len(act.Fields) {
			return metaKind, "struct exported field count mismatch"
		}
		for fk, fv := range exp.Fields {
			av, ok := act.Fields[fk]
			if !ok {
				return metaKind, "missing struct field " + fk
			}
			if ek, msg := roCompare(fv, av, rtol, atol, valKind, metaKind); ek != "" {
				return ek, fk + ": " + msg
			}
		}
	}
	return "", ""
}

func roEqExact(a, b roVal) bool {
	ek1, _ := roCompare(a, b, 0, 0, "V", "M")
	ek2, _ := roCompare(b, a, 0, 0, "V", "M")
	return ek1 == "" && ek2 == ""
}

func roApproxEq(a, b roVal, rtol, atol float64) bool {
	ek1, _ := roCompare(a, b, rtol, atol, "V", "M")
	ek2, _ := roCompare(b, a, rtol, atol, "V", "M")
	return ek1 == "" && ek2 == ""
}

func roCheckStepMatch(t *testing.T, exp, actual roStep, afterSigs map[string]roVal) {
	t.Helper()
	if exp.Kind != actual.Kind {
		t.Fatalf("ReferenceMismatchError: step kind mismatch")
	}
	if exp.Kind == "state" {
		if exp.Label != actual.Label {
			t.Fatalf("StateMismatchError: label mismatch (%s vs %s)", exp.Label, actual.Label)
		}
		if ek, msg := roCompare(*exp.Val, *actual.Val, 1e-5, 1e-6, "StateMismatchError", "MetadataMismatchError"); ek != "" {
			t.Fatalf("%s: %s", ek, msg)
		}
		return
	}
	if exp.Label != actual.Label {
		t.Fatalf("ReferenceMismatchError: call label mismatch (%s vs %s)", exp.Label, actual.Label)
	}
	if exp.Outcome != actual.Outcome {
		if actual.Outcome == "panic" && actual.PanicStack != "" {
			t.Log("\n" + actual.PanicStack)
		}
		t.Fatalf("ExceptionMismatchError [%s] [ro_step=%d]: outcome mismatch (original=%s, candidate=%s)", actual.Label, exp.GlobalIdx, exp.Outcome, actual.Outcome)
	}
	if actual.Outcome != "returned" {
		return
	}
	if ek, msg := roCompare(*exp.Ret, *actual.Ret, 1e-5, 1e-6, "ReturnMismatchError", "MetadataMismatchError"); ek != "" {
		t.Fatalf("%s [%s] [ro_step=%d]: %s", ek, actual.Label, exp.GlobalIdx, msg)
	}
	seenSlots := make(map[string]bool)
	for slot := range exp.Mut {
		seenSlots[slot] = true
	}
	for slot := range actual.Mut {
		seenSlots[slot] = true
	}
	for slot := range seenSlots {
		em := exp.Mut[slot]
		am := actual.Mut[slot]
		if em.Mutated != am.Mutated {
			if em.Mutated && !am.Mutated && em.Jitter && em.After != nil {
				if cur, ok := afterSigs[slot]; ok && roApproxEq(*em.After, cur, 1e-5, 1e-6) {
					continue
				}
			}
			if am.Mutated && !em.Mutated && am.Jitter {
				continue
			}
			t.Fatalf("MutationMismatchError [%s]: mutation presence mismatch on %s", actual.Label, slot)
		}
		if em.Mutated && am.Mutated && em.After != nil && am.After != nil {
			if ek, msg := roCompare(*em.After, *am.After, 1e-5, 1e-6, "MutationMismatchError", "MutationMismatchError"); ek != "" {
				t.Fatalf("%s [%s]: %s (%s)", ek, actual.Label, msg, slot)
			}
		}
	}
}

type roRng struct {
	state uint64
}

func newRefRng(seed uint64) *roRng {
	return &roRng{state: seed}
}

func (r *roRng) NextU64() uint64 {
	r.state += 0x9E3779B97F4A7C15
	z := r.state
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	return z ^ (z >> 31)
}

func (r *roRng) Int(lo, hi int) int {
	if hi < lo {
		lo, hi = hi, lo
	}
	ulo := uint64(lo)
	uhi := uint64(hi)
	span := uhi - ulo + 1
	var off uint64
	if span == 0 {
		off = r.NextU64()
	} else {
		off = r.NextU64() % span
	}
	return int(ulo + off)
}

func (r *roRng) Float(lo, hi float64) float64 {
	unit := float64(r.NextU64()>>11) / 9007199254740992.0
	return lo + (hi-lo)*unit
}

func (r *roRng) Bool() bool {
	return (r.NextU64() & 1) == 1
}

func (r *roRng) Bytes(n int) []byte {
	if n <= 0 {
		return []byte{}
	}
	out := make([]byte, n)
	for i := 0; i < n; i++ {
		out[i] = byte(r.NextU64() & 0xFF)
	}
	return out
}

func (r *roRng) ASCII(n int) string {
	const alpha = "abcdefghijklmnopqrstuvwxyz0123456789_- "
	if n <= 0 {
		return ""
	}
	buf := make([]byte, n)
	for i := 0; i < n; i++ {
		buf[i] = alpha[r.NextU64()%uint64(len(alpha))]
	}
	return string(buf)
}

func roParseFuzzSeeds(spec string) ([]uint64, bool) {
	if strings.HasPrefix(spec, "@") {
		raw := spec[1:]
		if raw == "" {
			return []uint64{}, true
		}
		parts := strings.Split(raw, ",")
		out := make([]uint64, 0, len(parts))
		for _, p := range parts {
			v, err := strconv.ParseUint(strings.TrimSpace(p), 10, 64)
			if err != nil {
				return nil, false
			}
			out = append(out, v)
		}
		return out, true
	}
	count, err := strconv.Atoi(spec)
	if err != nil || count < 0 {
		return nil, false
	}
	out := make([]uint64, count)
	for i := 0; i < count; i++ {
		out[i] = uint64(i)
	}
	return out, true
}
'''

GO_LIVE_HELPER_TEMPLATE = r'''package __PKG_TEST__

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"reflect"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

const roDefaultFuzzMaxSeeds = 256
const roDefaultFuzzBudgetSeconds = 1.5
const roMaxFuzzBytes = 262144

__SHARED_GO_CORE__

var (
	roMu            sync.Mutex
	roLiveSteps     []roStep
	roVerifyByKey   map[string][]roStep
	roCursorByKey   map[string]int
	roBoundTests    map[string]bool
	roHasCaseKey    bool
	roExpectedTotal int
	roConsumedTotal int
	roCacheLoaded   bool
	roInFuzzBatch   int
)

func roLiveSnapPath() string {
	return os.Getenv("NANOLIZE_REF_SNAPSHOT")
}

func roLiveMode() string {
	m := os.Getenv("NANOLIZE_REF_MODE")
	if m == "record" || m == "verify" {
		return m
	}
	if roLiveSnapPath() != "" {
		return "verify"
	}
	return "passthrough"
}

func roFlushLive() {
	sp := roLiveSnapPath()
	if sp == "" {
		return
	}
	payload := map[string]any{"schema": 1, "lang": "go", "steps": roLiveSteps}
	raw, err := json.Marshal(payload)
	if err == nil {
		_ = os.WriteFile(sp, raw, 0644)
	}
}

func roLoadVerifyLocked() error {
	if !roCacheLoaded {
		sp := roLiveSnapPath()
		raw, err := os.ReadFile(sp)
		if err != nil {
			return fmt.Errorf("ReferenceMismatchError: missing snapshot: %v", err)
		}
		var doc struct {
			Steps []roStep `json:"steps"`
		}
		if err := json.Unmarshal(raw, &doc); err != nil {
			return fmt.Errorf("ReferenceMismatchError: invalid snapshot: %v", err)
		}
		roVerifyByKey = make(map[string][]roStep)
		roCursorByKey = make(map[string]int)
		roBoundTests = make(map[string]bool)
		roExpectedTotal = len(doc.Steps)
		roConsumedTotal = 0
		roHasCaseKey = false
		for _, st := range doc.Steps {
			if st.Case != "" {
				roHasCaseKey = true
				break
			}
		}
		for idx, st := range doc.Steps {
			st.GlobalIdx = idx
			bk := st.Case
			if !roHasCaseKey {
				bk = ""
			}
			roVerifyByKey[bk] = append(roVerifyByKey[bk], st)
		}
		roCacheLoaded = true
	}
	return nil
}

func roEnsureVerifyLoaded(t *testing.T) {
	if err := roLoadVerifyLocked(); err != nil {
		t.Fatalf("%v", err)
	}
}

func roCheckAllConsumedLocked() string {
	if err := roLoadVerifyLocked(); err != nil {
		return err.Error()
	}
	if roConsumedTotal != roExpectedTotal {
		return fmt.Sprintf("ReferenceMismatchError: step trace truncated (expected %d steps, executed %d)", roExpectedTotal, roConsumedTotal)
	}
	return ""
}

func roHandleStep(t *testing.T, actual roStep, afterSigs map[string]roVal) {
	t.Helper()
	actual.Case = t.Name()
	roMu.Lock()
	defer roMu.Unlock()
	mode := roLiveMode()
	if mode == "passthrough" {
		return
	}
	if mode == "record" {
		roLiveSteps = append(roLiveSteps, actual)
		if roInFuzzBatch == 0 {
			roFlushLive()
		}
		return
	}
	roEnsureVerifyLoaded(t)
	bk := t.Name()
	if !roHasCaseKey {
		bk = ""
	}
	if !roBoundTests[bk] {
		roBoundTests[bk] = true
		t.Cleanup(func() {
			roMu.Lock()
			defer roMu.Unlock()
			if !t.Failed() && roCursorByKey[bk] != len(roVerifyByKey[bk]) {
				t.Fatalf("ReferenceMismatchError: step trace truncated for %q (expected %d, executed %d)", bk, len(roVerifyByKey[bk]), roCursorByKey[bk])
			}
		})
	}
	bucket := roVerifyByKey[bk]
	cur := roCursorByKey[bk]
	if cur >= len(bucket) {
		t.Fatalf("ReferenceMismatchError: step trace desynchronized for %q at %d", actual.Label, cur)
	}
	exp := bucket[cur]
	roCursorByKey[bk] = cur + 1
	roConsumedTotal++
	roCheckStepMatch(t, exp, actual, afterSigs)
}

func refOracleCheck(t *testing.T, label string, fn func() (any, error), muts ...any) any {
	t.Helper()
	pre := make([]roVal, len(muts))
	for i, m := range muts {
		pre[i] = roEncode(m, 0)
	}
	var ret any
	var err error
	panicked := false
	panicStack := ""
	func() {
		defer func() {
			if r := recover(); r != nil {
				panicked = true
				var sbuf [4096]byte
				sn := runtime.Stack(sbuf[:], false)
				panicStack = string(sbuf[:sn])
			}
		}()
		ret, err = fn()
	}()
	outcome := "returned"
	if panicked {
		outcome = "panic"
	} else if err != nil {
		outcome = "error"
	}
	step := roStep{Kind: "call", Label: label, Outcome: outcome, PanicStack: panicStack}
	var afterSigs map[string]roVal
	if outcome == "returned" {
		enc := roEncode(ret, 0)
		step.Ret = &enc
		if len(muts) > 0 {
			step.Mut = make(map[string]roMut, len(muts))
			afterSigs = make(map[string]roVal, len(muts))
			for i, m := range muts {
				slot := fmt.Sprintf("arg[%d]", i)
				after := roEncode(m, 0)
				afterSigs[slot] = after
				changed := !roEqExact(pre[i], after)
				if changed {
					ac := after
					jit := roApproxEq(pre[i], after, 1e-7, 1e-8)
					step.Mut[slot] = roMut{Mutated: true, Jitter: jit, After: &ac}
				} else {
					step.Mut[slot] = roMut{Mutated: false}
				}
			}
		}
	}
	roHandleStep(t, step, afterSigs)
	return ret
}

func refOracleCall(t *testing.T, label string, fn func() any, muts ...any) any {
	t.Helper()
	return refOracleCheck(t, label, func() (any, error) { return fn(), nil }, muts...)
}

func refOracleState(t *testing.T, label string, val any) any {
	t.Helper()
	enc := roEncode(val, 0)
	roHandleStep(t, roStep{Kind: "state", Label: label, Val: &enc}, nil)
	return val
}

func refOracleFuzz(t *testing.T, label string, maxSeeds int, fn func(rng *roRng) (any, error)) int {
	t.Helper()
	effN := maxSeeds
	if effN <= 0 {
		if envS := os.Getenv("NANOLIZE_REF_FUZZ_MAX_SEEDS"); envS != "" {
			if parsed, err := strconv.Atoi(envS); err == nil && parsed > 0 {
				effN = parsed
			}
		}
		if effN <= 0 {
			effN = roDefaultFuzzMaxSeeds
		}
	}
	if effN > 5000 {
		effN = 5000
	}
	budgetSec := roDefaultFuzzBudgetSeconds
	if envB := os.Getenv("NANOLIZE_REF_FUZZ_BUDGET_SECONDS"); envB != "" {
		if parsedB, err := strconv.ParseFloat(envB, 64); err == nil && parsedB > 0 {
			budgetSec = parsedB
		}
	}
	hdrLabel := "__fuzz_n__:" + label
	mode := roLiveMode()
	if mode == "passthrough" {
		limit := effN
		if limit > 8 {
			limit = 8
		}
		for i := 0; i < limit; i++ {
			seed := uint64(i)
			refOracleCheck(t, fmt.Sprintf("%s#seed=%d", label, i), func() (any, error) { return fn(newRefRng(seed)) })
		}
		return limit
	}
	if mode == "record" {
		roMu.Lock()
		hdrIdx := len(roLiveSteps)
		zeroEnc := roEncode(0, 0)
		roLiveSteps = append(roLiveSteps, roStep{Case: t.Name(), Kind: "state", Label: hdrLabel, Val: &zeroEnc})
		roInFuzzBatch++
		roMu.Unlock()

		count := 0
		defer func() {
			roMu.Lock()
			roInFuzzBatch--
			cntEnc := roEncode(count, 0)
			roLiveSteps[hdrIdx] = roStep{Case: t.Name(), Kind: "state", Label: hdrLabel, Val: &cntEnc, Tail: strconv.Itoa(count)}
			if roInFuzzBatch == 0 {
				roFlushLive()
			}
			roMu.Unlock()
		}()

		t0 := time.Now()
		approxBytes := 0
		for i := 0; i < effN; i++ {
			roMu.Lock()
			beforeN := len(roLiveSteps)
			roMu.Unlock()

			seed := uint64(i)
			refOracleCheck(t, fmt.Sprintf("%s#seed=%d", label, i), func() (any, error) { return fn(newRefRng(seed)) })
			count++

			roMu.Lock()
			for k := beforeN; k < len(roLiveSteps); k++ {
				if b, err := json.Marshal(roLiveSteps[k]); err == nil {
					approxBytes += len(b)
				}
			}
			roMu.Unlock()
			if time.Since(t0).Seconds() >= budgetSec || approxBytes >= roMaxFuzzBytes {
				break
			}
		}
		return count
	}
	roMu.Lock()
	roEnsureVerifyLoaded(t)
	bk := t.Name()
	if !roHasCaseKey {
		bk = ""
	}
	bucket := roVerifyByKey[bk]
	cur := roCursorByKey[bk]
	if cur >= len(bucket) {
		roMu.Unlock()
		t.Fatalf("ReferenceMismatchError: fuzz step trace desynchronized for %q at %d", hdrLabel, cur)
	}
	exp := bucket[cur]
	roCursorByKey[bk] = cur + 1
	roConsumedTotal++
	roMu.Unlock()
	if exp.Kind != "state" || exp.Label != hdrLabel {
		t.Fatalf("ReferenceMismatchError: expected fuzz header %q, got %q/%q", hdrLabel, exp.Kind, exp.Label)
	}
	seeds, ok := roParseFuzzSeeds(exp.Tail)
	if !ok {
		t.Fatalf("ReferenceMismatchError: invalid recorded fuzz count %q", exp.Tail)
	}
	for _, seed := range seeds {
		s := seed
		refOracleCheck(t, fmt.Sprintf("%s#seed=%d", label, s), func() (any, error) { return fn(newRefRng(s)) })
	}
	return len(seeds)
}

func refOracleSweep(t *testing.T, label string, maxSeeds int, fn func(rng *roRng) (any, error)) int {
	t.Helper()
	return refOracleFuzz(t, label, maxSeeds, fn)
}
'''

GO_SEALED_SUFFIX_TEMPLATE = r'''
__SHARED_GO_CORE__

var (
	roSealedMu      sync.Mutex
	roSealedOnce    bool
	roSealedHasCase bool
	roSealedBuckets map[string][]roStep
	roSealedCursors map[string]int
	roSealedBound   map[string]bool
)

const roSealedRawJSON = __SEALED_JSON_LITERAL__

func roEnsureSealedInitLocked(t *testing.T) {
	if !roSealedOnce {
		var doc struct {
			Steps []roStep `json:"steps"`
		}
		if err := json.Unmarshal([]byte(roSealedRawJSON), &doc); err != nil {
			t.Fatalf("ReferenceMismatchError: invalid embedded snapshot: %v", err)
		}
		roSealedBuckets = make(map[string][]roStep)
		roSealedCursors = make(map[string]int)
		roSealedBound = make(map[string]bool)
		roSealedHasCase = false
		for _, st := range doc.Steps {
			if st.Case != "" {
				roSealedHasCase = true
				break
			}
		}
		for idx, st := range doc.Steps {
			st.GlobalIdx = idx
			bk := st.Case
			if !roSealedHasCase {
				bk = ""
			}
			roSealedBuckets[bk] = append(roSealedBuckets[bk], st)
		}
		roSealedOnce = true
	}
}

func roBindTest(t *testing.T) {
	t.Helper()
	roSealedMu.Lock()
	defer roSealedMu.Unlock()
	roEnsureSealedInitLocked(t)
	bk := t.Name()
	if !roSealedHasCase {
		bk = ""
	}
	if !roSealedBound[bk] {
		roSealedBound[bk] = true
		t.Cleanup(func() {
			roSealedMu.Lock()
			defer roSealedMu.Unlock()
			if !t.Failed() && roSealedCursors[bk] != len(roSealedBuckets[bk]) {
				t.Fatalf("ReferenceMismatchError: step trace truncated for %q (expected %d, executed %d)", bk, len(roSealedBuckets[bk]), roSealedCursors[bk])
			}
		})
	}
}

func roVerifySealed(t *testing.T, actual roStep, afterSigs map[string]roVal) {
	t.Helper()
	actual.Case = t.Name()
	roBindTest(t)
	roSealedMu.Lock()
	defer roSealedMu.Unlock()
	bk := t.Name()
	if !roSealedHasCase {
		bk = ""
	}
	bucket := roSealedBuckets[bk]
	cur := roSealedCursors[bk]
	if cur >= len(bucket) {
		t.Fatalf("ReferenceMismatchError: step trace desynchronized for %q at %d", actual.Label, cur)
	}
	exp := bucket[cur]
	roSealedCursors[bk] = cur + 1
	roCheckStepMatch(t, exp, actual, afterSigs)
}

func refOracleCheck(t *testing.T, label string, fn func() (any, error), muts ...any) any {
	t.Helper()
	pre := make([]roVal, len(muts))
	for i, m := range muts {
		pre[i] = roEncode(m, 0)
	}
	var ret any
	var err error
	panicked := false
	panicStack := ""
	func() {
		defer func() {
			if r := recover(); r != nil {
				panicked = true
				var sbuf [4096]byte
				sn := runtime.Stack(sbuf[:], false)
				panicStack = string(sbuf[:sn])
			}
		}()
		ret, err = fn()
	}()
	outcome := "returned"
	if panicked {
		outcome = "panic"
	} else if err != nil {
		outcome = "error"
	}
	step := roStep{Kind: "call", Label: label, Outcome: outcome, PanicStack: panicStack}
	var afterSigs map[string]roVal
	if outcome == "returned" {
		enc := roEncode(ret, 0)
		step.Ret = &enc
		if len(muts) > 0 {
			step.Mut = make(map[string]roMut, len(muts))
			afterSigs = make(map[string]roVal, len(muts))
			for i, m := range muts {
				slot := fmt.Sprintf("arg[%d]", i)
				after := roEncode(m, 0)
				afterSigs[slot] = after
				changed := !roEqExact(pre[i], after)
				if changed {
					ac := after
					jit := roApproxEq(pre[i], after, 1e-7, 1e-8)
					step.Mut[slot] = roMut{Mutated: true, Jitter: jit, After: &ac}
				} else {
					step.Mut[slot] = roMut{Mutated: false}
				}
			}
		}
	}
	roVerifySealed(t, step, afterSigs)
	return ret
}

func refOracleCall(t *testing.T, label string, fn func() any, muts ...any) any {
	t.Helper()
	return refOracleCheck(t, label, func() (any, error) { return fn(), nil }, muts...)
}

func refOracleState(t *testing.T, label string, val any) any {
	t.Helper()
	enc := roEncode(val, 0)
	roVerifySealed(t, roStep{Kind: "state", Label: label, Val: &enc}, nil)
	return val
}

func refOracleFuzz(t *testing.T, label string, maxSeeds int, fn func(rng *roRng) (any, error)) int {
	t.Helper()
	_ = maxSeeds
	hdrLabel := "__fuzz_n__:" + label
	roBindTest(t)
	roSealedMu.Lock()
	bk := t.Name()
	if !roSealedHasCase {
		bk = ""
	}
	bucket := roSealedBuckets[bk]
	cur := roSealedCursors[bk]
	if cur >= len(bucket) {
		roSealedMu.Unlock()
		t.Fatalf("ReferenceMismatchError: sealed fuzz trace desynchronized for %q at %d", hdrLabel, cur)
	}
	exp := bucket[cur]
	roSealedCursors[bk] = cur + 1
	roSealedMu.Unlock()
	if exp.Kind != "state" || exp.Label != hdrLabel {
		t.Fatalf("ReferenceMismatchError: expected sealed fuzz header %q, got %q/%q", hdrLabel, exp.Kind, exp.Label)
	}
	seeds, ok := roParseFuzzSeeds(exp.Tail)
	if !ok {
		t.Fatalf("ReferenceMismatchError: invalid sealed fuzz count %q", exp.Tail)
	}
	for _, seed := range seeds {
		s := seed
		refOracleCheck(t, fmt.Sprintf("%s#seed=%d", label, s), func() (any, error) { return fn(newRefRng(s)) })
	}
	return len(seeds)
}

func refOracleSweep(t *testing.T, label string, maxSeeds int, fn func(rng *roRng) (any, error)) int {
	t.Helper()
	return refOracleFuzz(t, label, maxSeeds, fn)
}
'''

# ===========================================================================
# 3. Rust Reference Oracle (tests/ref_oracle/mod.rs -> inline mod ref_oracle)
# ===========================================================================

SHARED_RUST_CORE = r'''pub struct Rng {
    state: u64,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        Self { state: seed }
    }

    pub fn next_u64(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }

    pub fn int(&mut self, lo: i64, hi: i64) -> i64 {
        let (a, b) = if hi < lo { (hi, lo) } else { (lo, hi) };
        let ulo = a as u64;
        let uhi = b as u64;
        let span = uhi.wrapping_sub(ulo).wrapping_add(1);
        let off = if span == 0 {
            self.next_u64()
        } else {
            self.next_u64() % span
        };
        ulo.wrapping_add(off) as i64
    }

    pub fn usize(&mut self, lo: usize, hi: usize) -> usize {
        let (a, b) = if hi < lo { (hi, lo) } else { (lo, hi) };
        let span = b.wrapping_sub(a).wrapping_add(1);
        let off = if span == 0 {
            self.next_u64() as usize
        } else {
            (self.next_u64() as usize) % span
        };
        a.wrapping_add(off)
    }

    pub fn float(&mut self, lo: f64, hi: f64) -> f64 {
        let unit = ((self.next_u64() >> 11) as f64) / 9007199254740992.0;
        lo + (hi - lo) * unit
    }

    pub fn bool(&mut self) -> bool {
        (self.next_u64() & 1) == 1
    }

    pub fn bytes(&mut self, len: usize) -> Vec<u8> {
        let mut out = vec![0u8; len];
        for item in out.iter_mut() {
            *item = (self.next_u64() & 0xFF) as u8;
        }
        out
    }

    pub fn ascii(&mut self, len: usize) -> String {
        const ALPHA: &[u8] = b"abcdefghijklmnopqrstuvwxyz0123456789_- ";
        let mut out = String::with_capacity(len);
        for _ in 0..len {
            let idx = (self.next_u64() as usize) % ALPHA.len();
            out.push(ALPHA[idx] as char);
        }
        out
    }
}

fn ro_parse_fuzz_seeds(spec: &str) -> Option<Vec<u64>> {
    let s = spec.trim();
    if let Some(rest) = s.strip_prefix('@') {
        if rest.is_empty() {
            return Some(Vec::new());
        }
        let mut out = Vec::new();
        for part in rest.split(',') {
            out.push(part.trim().parse::<u64>().ok()?);
        }
        return Some(out);
    }
    let count = s.parse::<usize>().ok()?;
    Some((0..count as u64).collect())
}

#[derive(Clone, Debug, PartialEq)]
enum RoTok {
    Sym(String),
    Str(String),
    Char(String),
    Int(i128),
    UInt(u128),
    Float(f64),
    Nan,
    PosInf,
    NegInf,
    Punct(char),
}

fn ro_norm_type_name(raw: &str) -> String {
    let mut out = String::with_capacity(raw.len());
    let bytes = raw.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        let ch = bytes[i] as char;
        if ch.is_ascii_alphanumeric() || ch == '_' {
            let start = i;
            while i < bytes.len() && ((bytes[i] as char).is_ascii_alphanumeric() || bytes[i] == b'_') {
                i += 1;
            }
            let seg = &raw[start..i];
            if i + 1 < bytes.len() && bytes[i] == b':' && bytes[i + 1] == b':' {
                i += 2;
                continue;
            }
            out.push_str(seg);
        } else {
            out.push(ch);
            i += 1;
        }
    }
    out
}

fn ro_tokenize_debug(s: &str) -> Vec<RoTok> {
    let mut toks = Vec::new();
    let chars: Vec<char> = s.chars().collect();
    let n = chars.len();
    let mut i = 0;
    while i < n {
        let c = chars[i];
        if c.is_whitespace() {
            i += 1;
            continue;
        }
        if c == '\'' {
            if i + 2 < n && chars[i + 1] != '\\' && chars[i + 2] == '\'' {
                toks.push(RoTok::Char(chars[i + 1].to_string()));
                i += 3;
                continue;
            }
            if i + 2 < n && chars[i + 1] == '\\' {
                let mut j = i + 2;
                let mut cbuf = String::from("\\");
                while j < n && j < i + 10 && chars[j] != '\'' {
                    cbuf.push(chars[j]);
                    j += 1;
                }
                if j < n && chars[j] == '\'' {
                    toks.push(RoTok::Char(cbuf));
                    i = j + 1;
                    continue;
                }
            }
        }
        if c == '"' {
            let mut buf = String::new();
            i += 1;
            while i < n {
                if chars[i] == '\\' && i + 1 < n {
                    buf.push(chars[i]);
                    buf.push(chars[i + 1]);
                    i += 2;
                    continue;
                }
                if chars[i] == '"' {
                    i += 1;
                    break;
                }
                buf.push(chars[i]);
                i += 1;
            }
            toks.push(RoTok::Str(buf));
            continue;
        }
        if c.is_ascii_digit() || ((c == '-' || c == '+') && i + 1 < n && (chars[i + 1].is_ascii_digit() || chars[i + 1] == 'i' || chars[i + 1] == 'I' || chars[i + 1] == 'N')) {
            let start = i;
            if c == '-' || c == '+' {
                i += 1;
            }
            let mut has_dot_or_exp = false;
            while i < n && (chars[i].is_ascii_alphanumeric() || chars[i] == '.' || chars[i] == '_' || ((chars[i] == '+' || chars[i] == '-') && i > start && (chars[i - 1] == 'e' || chars[i - 1] == 'E'))) {
                if chars[i] == '.' || chars[i] == 'e' || chars[i] == 'E' {
                    has_dot_or_exp = true;
                }
                i += 1;
            }
            let lit: String = chars[start..i].iter().filter(|&&ch| ch != '_').collect();
            if lit == "-inf" || lit == "-infinity" {
                toks.push(RoTok::NegInf);
            } else if lit == "+inf" || lit == "inf" || lit == "infinity" {
                toks.push(RoTok::PosInf);
            } else if lit == "NaN" || lit == "-NaN" || lit == "+NaN" {
                toks.push(RoTok::Nan);
            } else if !has_dot_or_exp {
                if let Ok(iv) = lit.parse::<i128>() {
                    toks.push(RoTok::Int(iv));
                    continue;
                }
                if !lit.starts_with('-') {
                    if let Ok(uv) = lit.parse::<u128>() {
                        toks.push(RoTok::UInt(uv));
                        continue;
                    }
                }
                if let Ok(fv) = lit.parse::<f64>() {
                    toks.push(RoTok::Float(fv));
                    continue;
                }
                toks.push(RoTok::Sym(lit));
            } else if let Ok(fv) = lit.parse::<f64>() {
                toks.push(RoTok::Float(fv));
            } else {
                toks.push(RoTok::Sym(lit));
            }
            continue;
        }
        if c.is_ascii_alphabetic() || c == '_' {
            let start = i;
            while i < n && (chars[i].is_ascii_alphanumeric() || chars[i] == '_') {
                i += 1;
            }
            let word: String = chars[start..i].iter().collect();
            if word == "NaN" {
                toks.push(RoTok::Nan);
            } else if word == "inf" || word == "infinity" {
                toks.push(RoTok::PosInf);
            } else {
                toks.push(RoTok::Sym(word));
            }
            continue;
        }
        toks.push(RoTok::Punct(c));
        i += 1;
    }
    toks
}

fn ro_tok_sort_key(toks: &[RoTok]) -> String {
    let mut s = String::new();
    for t in toks {
        match t {
            RoTok::Float(x) => s.push_str(&format!("F({:.6})", x)),
            other => s.push_str(&format!("{:?};", other)),
        }
    }
    s
}

fn ro_canonicalize_toks(toks: &[RoTok]) -> Vec<RoTok> {
    let mut out = Vec::with_capacity(toks.len());
    let mut i = 0;
    while i < toks.len() {
        if let RoTok::Punct(open_ch) = toks[i] {
            if open_ch == '{' || open_ch == '[' || open_ch == '(' {
                let close_ch = match open_ch { '{' => '}', '[' => ']', _ => ')' };
                let is_struct_brace = open_ch == '{' && !out.is_empty() && matches!(out.last(), Some(RoTok::Sym(_)));
                let mut depth = 1usize;
                let mut j = i + 1;
                while j < toks.len() && depth > 0 {
                    if let RoTok::Punct(p) = toks[j] {
                        if p == open_ch { depth += 1; }
                        else if p == close_ch { depth -= 1; }
                    }
                    j += 1;
                }
                if depth == 0 {
                    let inner = &toks[i + 1 .. j - 1];
                    if open_ch == '{' && !is_struct_brace {
                        let mut entries: Vec<Vec<RoTok>> = Vec::new();
                        let mut cur_entry: Vec<RoTok> = Vec::new();
                        let mut sub_d = 0usize;
                        for tk in inner {
                            if let RoTok::Punct(p) = tk {
                                if *p == '{' || *p == '[' || *p == '(' { sub_d += 1; }
                                else if *p == '}' || *p == ']' || *p == ')' { sub_d = sub_d.saturating_sub(1); }
                                else if *p == ',' && sub_d == 0 {
                                    if !cur_entry.is_empty() {
                                        entries.push(ro_canonicalize_toks(&cur_entry));
                                        cur_entry.clear();
                                    }
                                    continue;
                                }
                            }
                            cur_entry.push(tk.clone());
                        }
                        if !cur_entry.is_empty() {
                            entries.push(ro_canonicalize_toks(&cur_entry));
                        }
                        entries.sort_by_key(|e| ro_tok_sort_key(e));
                        out.push(RoTok::Punct('{'));
                        for (eidx, ent) in entries.into_iter().enumerate() {
                            if eidx > 0 { out.push(RoTok::Punct(',')); }
                            out.extend(ent);
                        }
                        out.push(RoTok::Punct('}'));
                    } else {
                        let canon_inner = ro_canonicalize_toks(inner);
                        out.push(RoTok::Punct(open_ch));
                        out.extend(canon_inner);
                        out.push(RoTok::Punct(close_ch));
                    }
                    i = j;
                    continue;
                }
            }
        }
        out.push(toks[i].clone());
        i += 1;
    }
    out
}

fn ro_debug_matches(exp_s: &str, act_s: &str, rtol: f64, atol: f64) -> bool {
    if exp_s == act_s {
        return true;
    }
    let et = ro_canonicalize_toks(&ro_tokenize_debug(exp_s));
    let at = ro_canonicalize_toks(&ro_tokenize_debug(act_s));
    if et.len() != at.len() {
        return false;
    }
    for (a, b) in et.iter().zip(at.iter()) {
        match (a, b) {
            (RoTok::Float(x), RoTok::Float(y)) => {
                if (x - y).abs() > atol + rtol * x.abs().max(y.abs()) {
                    return false;
                }
            }
            (RoTok::Int(x), RoTok::Float(y)) => {
                let xf = *x as f64;
                if (xf - y).abs() > atol + rtol * xf.abs().max(y.abs()) {
                    return false;
                }
            }
            (RoTok::Float(x), RoTok::Int(y)) => {
                let yf = *y as f64;
                if (x - yf).abs() > atol + rtol * x.abs().max(yf.abs()) {
                    return false;
                }
            }
            (RoTok::Int(x), RoTok::UInt(y)) => {
                if *x < 0 || (*x as u128) != *y {
                    return false;
                }
            }
            (RoTok::UInt(x), RoTok::Int(y)) => {
                if *y < 0 || *x != (*y as u128) {
                    return false;
                }
            }
            _ => {
                if a != b {
                    return false;
                }
            }
        }
    }
    true
}

fn ro_top_variant(val: &str) -> &'static str {
    let t = val.trim();
    if t.starts_with("Ok(") || t == "Ok" {
        "Ok"
    } else if t.starts_with("Err(") || t == "Err" {
        "Err"
    } else if t.starts_with("Some(") || t == "Some" {
        "Some"
    } else if t == "None" {
        "None"
    } else {
        ""
    }
}
'''

RUST_LIVE_MODULE_SOURCE = (
    r'''#![allow(dead_code)]
use std::any::type_name;
use std::collections::HashMap;
use std::fmt::Debug;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

'''
    + SHARED_RUST_CORE
    + r'''
#[derive(Clone, Debug)]
struct RoStepRec {
    kind: String,
    label: String,
    outcome: String,
    meta: String,
    val: String,
    cand_bt: String,
}

struct RoVerifyBank {
    loaded: bool,
    failed: bool,
    first_tid: Option<std::thread::ThreadId>,
    multi_thread: bool,
    seq_steps: Vec<RoStepRec>,
    seq_cursor: usize,
    buckets: HashMap<String, Vec<RoStepRec>>,
    cursors: HashMap<String, usize>,
    total_expected: usize,
    total_consumed: usize,
}

static RO_STATE: Mutex<Vec<RoStepRec>> = Mutex::new(Vec::new());
static RO_VERIFY: Mutex<Option<RoVerifyBank>> = Mutex::new(None);
static RO_IN_FUZZ_BATCH: AtomicUsize = AtomicUsize::new(0);

struct RoFuzzBatchGuard;
impl Drop for RoFuzzBatchGuard {
    fn drop(&mut self) {
        RO_IN_FUZZ_BATCH.fetch_sub(1, Ordering::Relaxed);
    }
}

fn ro_snap_path() -> String {
    std::env::var("NANOLIZE_REF_SNAPSHOT").unwrap_or_default()
}

fn ro_mode() -> String {
    let m = std::env::var("NANOLIZE_REF_MODE").unwrap_or_default();
    if m == "record" || m == "verify" {
        return m;
    }
    if !ro_snap_path().is_empty() {
        return "verify".to_string();
    }
    "passthrough".to_string()
}

fn ro_json_esc(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn ro_parse_json_str(chars: &[char], pos: &mut usize) -> Option<String> {
    while *pos < chars.len() && chars[*pos].is_whitespace() { *pos += 1; }
    if *pos >= chars.len() || chars[*pos] != '"' { return None; }
    *pos += 1;
    let mut out = String::new();
    while *pos < chars.len() {
        let c = chars[*pos];
        *pos += 1;
        if c == '"' { return Some(out); }
        if c == '\\' && *pos < chars.len() {
            let esc = chars[*pos];
            *pos += 1;
            match esc {
                '"' => out.push('"'),
                '\\' => out.push('\\'),
                '/' => out.push('/'),
                'n' => out.push('\n'),
                'r' => out.push('\r'),
                't' => out.push('\t'),
                'u' if *pos + 4 <= chars.len() => {
                    let hex: String = chars[*pos .. *pos + 4].iter().collect();
                    *pos += 4;
                    if let Ok(cp) = u32::from_str_radix(&hex, 16) {
                        if let Some(uc) = char::from_u32(cp) { out.push(uc); }
                    }
                }
                other => out.push(other),
            }
        } else {
            out.push(c);
        }
    }
    None
}

fn ro_parse_snapshot_steps(raw: &str) -> Vec<RoStepRec> {
    let chars: Vec<char> = raw.chars().collect();
    let mut steps = Vec::new();
    let mut pos = 0usize;
    while pos < chars.len() {
        if chars[pos] == '{' {
            let mut cur = pos + 1;
            let mut fields: HashMap<String, String> = HashMap::new();
            let mut is_step_obj = false;
            while cur < chars.len() {
                while cur < chars.len() && (chars[cur].is_whitespace() || chars[cur] == ',') { cur += 1; }
                if cur < chars.len() && chars[cur] == '}' {
                    cur += 1;
                    break;
                }
                if cur < chars.len() && chars[cur] == '"' {
                    if let Some(k) = ro_parse_json_str(&chars, &mut cur) {
                        while cur < chars.len() && (chars[cur].is_whitespace() || chars[cur] == ':') { cur += 1; }
                        if cur < chars.len() && chars[cur] == '"' {
                            if let Some(v) = ro_parse_json_str(&chars, &mut cur) {
                                if k == "kind" && (v == "call" || v == "state") {
                                    is_step_obj = true;
                                }
                                fields.insert(k, v);
                                continue;
                            }
                        }
                    }
                }
                break;
            }
            if is_step_obj {
                steps.push(RoStepRec {
                    kind: fields.remove("kind").unwrap_or_default(),
                    label: fields.remove("label").unwrap_or_default(),
                    outcome: fields.remove("outcome").unwrap_or_default(),
                    meta: fields.remove("meta").unwrap_or_default(),
                    val: fields.remove("val").unwrap_or_default(),
                    cand_bt: String::new(),
                });
                pos = cur;
                continue;
            }
        }
        pos += 1;
    }
    steps
}

fn ro_flush(steps: &[RoStepRec]) {
    let sp = ro_snap_path();
    if sp.is_empty() {
        return;
    }
    let mut body = String::from("{\"schema\":1,\"lang\":\"rust\",\"steps\":[");
    for (idx, st) in steps.iter().enumerate() {
        if idx > 0 {
            body.push(',');
        }
        body.push_str(&format!(
            "{{\"kind\":{},\"label\":{},\"outcome\":{},\"meta\":{},\"val\":{}}}",
            ro_json_esc(&st.kind),
            ro_json_esc(&st.label),
            ro_json_esc(&st.outcome),
            ro_json_esc(&st.meta),
            ro_json_esc(&st.val),
        ));
    }
    body.push_str("]}");
    let _ = std::fs::write(sp, body);
}

fn ro_load_live_bank(guard: &mut Option<RoVerifyBank>) {
    if guard.is_none() {
        let sp = ro_snap_path();
        let raw = std::fs::read_to_string(&sp)
            .unwrap_or_else(|e| panic!("ReferenceMismatchError: missing snapshot {}: {}", sp, e));
        let parsed = ro_parse_snapshot_steps(&raw);
        let total_expected = parsed.len();
        let mut buckets: HashMap<String, Vec<RoStepRec>> = HashMap::new();
        for st in &parsed {
            let key = format!("{}\x00{}", st.kind, st.label);
            buckets.entry(key).or_default().push(st.clone());
        }
        *guard = Some(RoVerifyBank {
            loaded: true,
            failed: false,
            first_tid: None,
            multi_thread: false,
            seq_steps: parsed,
            seq_cursor: 0,
            buckets,
            cursors: HashMap::new(),
            total_expected,
            total_consumed: 0,
        });
    }
}

pub fn verify_complete() {
    if ro_mode() != "verify" {
        return;
    }
    let mut guard = RO_VERIFY.lock().unwrap_or_else(|e| e.into_inner());
    ro_load_live_bank(&mut guard);
    let bank = guard.as_ref().unwrap();
    if !bank.failed && bank.total_consumed != bank.total_expected {
        panic!(
            "ReferenceMismatchError: step trace truncated (expected {} steps, executed {})",
            bank.total_expected,
            bank.total_consumed
        );
    }
}

fn ro_verify_live(actual: &RoStepRec) {
    let mut guard = RO_VERIFY.lock().unwrap_or_else(|e| e.into_inner());
    ro_load_live_bank(&mut guard);
    let bank = guard.as_mut().unwrap();
    let tid = std::thread::current().id();
    match bank.first_tid {
        None => bank.first_tid = Some(tid),
        Some(prev) if prev != tid => bank.multi_thread = true,
        _ => {}
    }
    let key = format!("{}\x00{}", actual.kind, actual.label);
    let cur = *bank.cursors.get(&key).unwrap_or(&0);
    let (exp_cloned, step_idx) = if !bank.multi_thread {
        if bank.seq_cursor >= bank.seq_steps.len() {
            bank.failed = true;
            panic!("ReferenceMismatchError: step trace desynchronized for {} at {}", actual.label, bank.seq_cursor);
        }
        let idx = bank.seq_cursor;
        let st = bank.seq_steps[idx].clone();
        bank.seq_cursor += 1;
        bank.cursors.insert(key, cur + 1);
        bank.total_consumed += 1;
        (st, idx)
    } else {
        let bucket = match bank.buckets.get(&key) {
            Some(b) => b,
            None => {
                bank.failed = true;
                panic!("ReferenceMismatchError: unexpected step label {}", actual.label);
            }
        };
        if cur >= bucket.len() {
            bank.failed = true;
            panic!("ReferenceMismatchError: step trace desynchronized for {} at {}", actual.label, cur);
        }
        let st = bucket[cur].clone();
        let idx = bank.total_consumed;
        bank.cursors.insert(key, cur + 1);
        bank.total_consumed += 1;
        (st, idx)
    };
    let exp = &exp_cloned;
    if exp.kind != actual.kind {
        bank.failed = true;
        panic!("ReferenceMismatchError [ro_step={}]: step kind mismatch ({} vs {})", step_idx, exp.kind, actual.kind);
    }
    if actual.kind == "state" {
        if exp.label != actual.label {
            bank.failed = true;
            panic!("StateMismatchError [ro_step={}]: state label mismatch ({} vs {})", step_idx, exp.label, actual.label);
        }
        if !exp.meta.is_empty() && exp.meta != actual.meta {
            bank.failed = true;
            panic!("MetadataMismatchError [ro_step={}]: state type mismatch for {}", step_idx, actual.label);
        }
        if !ro_debug_matches(&exp.val, &actual.val, 1e-5, 1e-6) {
            bank.failed = true;
            panic!("StateMismatchError [ro_step={}]: state value mismatch for {}", step_idx, actual.label);
        }
        return;
    }
    if exp.label != actual.label {
        bank.failed = true;
        panic!("ReferenceMismatchError [ro_step={}]: call label mismatch ({} vs {})", step_idx, exp.label, actual.label);
    }
    if exp.outcome != actual.outcome {
        bank.failed = true;
        if actual.outcome == "panicked" && !actual.cand_bt.is_empty() {
            println!("stack backtrace:\n{}", actual.cand_bt);
        }
        panic!("ExceptionMismatchError [ro_step={}]: outcome mismatch (original={}, candidate={}) for {}", step_idx, exp.outcome, actual.outcome, actual.label);
    }
    if actual.outcome == "returned" {
        if !exp.meta.is_empty() && exp.meta != actual.meta {
            bank.failed = true;
            panic!("MetadataMismatchError [ro_step={}]: return type mismatch for {} ({} vs {})", step_idx, actual.label, exp.meta, actual.meta);
        }
        if !ro_debug_matches(&exp.val, &actual.val, 1e-5, 1e-6) {
            bank.failed = true;
            let ev = ro_top_variant(&exp.val);
            let av = ro_top_variant(&actual.val);
            let vtag = if !ev.is_empty() && !av.is_empty() && ev != av {
                format!("[ro_variant={}/{}]", ev, av)
            } else {
                String::new()
            };
            panic!("ReturnMismatchError [ro_step={}]{}: return value mismatch for {}", step_idx, vtag, actual.label);
        }
    }
}

fn ro_panic_msg<'a>(payload: &'a (dyn std::any::Any + Send)) -> Option<&'a str> {
    if let Some(s) = payload.downcast_ref::<&'static str>() {
        Some(*s)
    } else if let Some(s) = payload.downcast_ref::<String>() {
        Some(s.as_str())
    } else {
        None
    }
}

pub fn check<T: Debug, F: FnOnce() -> T>(label: &str, f: F) -> Option<T> {
    let meta = ro_norm_type_name(type_name::<T>());
    let res = catch_unwind(AssertUnwindSafe(f));
    let (outcome, val_str, ret_opt, cand_bt) = match res {
        Ok(v) => ("returned".to_string(), format!("{:?}", v), Some(v), String::new()),
        Err(payload) => {
            if ro_panic_msg(&*payload).map_or(false, |m| m.contains("MismatchError")) {
                std::panic::resume_unwind(payload);
            }
            let bt = format!("{}", std::backtrace::Backtrace::force_capture());
            ("panicked".to_string(), String::new(), None, bt)
        }
    };
    let rec = RoStepRec {
        kind: "call".to_string(),
        label: label.to_string(),
        outcome,
        meta,
        val: val_str,
        cand_bt,
    };
    let mode = ro_mode();
    if mode == "record" {
        let mut guard = RO_STATE.lock().unwrap_or_else(|e| e.into_inner());
        guard.push(rec);
        if RO_IN_FUZZ_BATCH.load(Ordering::Relaxed) == 0 {
            ro_flush(&guard);
        }
    } else if mode == "verify" {
        ro_verify_live(&rec);
    }
    ret_opt
}

pub fn check_debug<T: Debug, F: FnOnce() -> T>(label: &str, f: F) -> Option<T> {
    check(label, f)
}

pub fn state<T: Debug + ?Sized>(label: &str, value: &T) {
    let meta = ro_norm_type_name(type_name::<T>());
    let val_str = format!("{:?}", value);
    let rec = RoStepRec {
        kind: "state".to_string(),
        label: label.to_string(),
        outcome: "returned".to_string(),
        meta,
        val: val_str,
        cand_bt: String::new(),
    };
    let mode = ro_mode();
    if mode == "record" {
        let mut guard = RO_STATE.lock().unwrap_or_else(|e| e.into_inner());
        guard.push(rec);
        if RO_IN_FUZZ_BATCH.load(Ordering::Relaxed) == 0 {
            ro_flush(&guard);
        }
    } else if mode == "verify" {
        ro_verify_live(&rec);
    }
}

const RO_DEFAULT_FUZZ_MAX_SEEDS: usize = 256;
const RO_DEFAULT_FUZZ_BUDGET_SECONDS: f64 = 1.5;
const RO_MAX_FUZZ_BYTES: usize = 262144;

pub fn fuzz<T: Debug, F: FnMut(&mut Rng) -> T>(label: &str, max_seeds: usize, mut f: F) -> usize {
    let mut eff_n = max_seeds;
    if eff_n == 0 {
        eff_n = std::env::var("NANOLIZE_REF_FUZZ_MAX_SEEDS")
            .ok()
            .and_then(|s| s.parse::<usize>().ok())
            .filter(|&v| v > 0)
            .unwrap_or(RO_DEFAULT_FUZZ_MAX_SEEDS);
    }
    if eff_n > 5000 {
        eff_n = 5000;
    }
    let budget_sec = std::env::var("NANOLIZE_REF_FUZZ_BUDGET_SECONDS")
        .ok()
        .and_then(|s| s.parse::<f64>().ok())
        .filter(|&v| v > 0.0)
        .unwrap_or(RO_DEFAULT_FUZZ_BUDGET_SECONDS);
    let hdr_label = format!("__fuzz_n__:{}", label);
    let mode = ro_mode();
    if mode == "record" {
        let hdr_idx = {
            let mut guard = RO_STATE.lock().unwrap_or_else(|e| e.into_inner());
            let idx = guard.len();
            guard.push(RoStepRec {
                kind: "state".to_string(),
                label: hdr_label.clone(),
                outcome: "returned".to_string(),
                meta: "usize".to_string(),
                val: "0".to_string(),
                cand_bt: String::new(),
            });
            idx
        };
        let t0 = std::time::Instant::now();
        let mut approx_bytes = 0usize;
        let mut count = 0usize;
        {
            RO_IN_FUZZ_BATCH.fetch_add(1, Ordering::Relaxed);
            let _batch_guard = RoFuzzBatchGuard;
            for seed in 0..eff_n {
                let before_n = RO_STATE.lock().unwrap_or_else(|e| e.into_inner()).len();
                let step_lbl = format!("{}#seed={}", label, seed);
                let mut rng = Rng::new(seed as u64);
                let _ = check(&step_lbl, || f(&mut rng));
                count += 1;
                {
                    let guard = RO_STATE.lock().unwrap_or_else(|e| e.into_inner());
                    for item in &guard[before_n..] {
                        approx_bytes += item.label.len() + item.val.len() + item.meta.len() + 48;
                    }
                }
                if t0.elapsed().as_secs_f64() >= budget_sec || approx_bytes >= RO_MAX_FUZZ_BYTES {
                    break;
                }
            }
        }
        let mut guard = RO_STATE.lock().unwrap_or_else(|e| e.into_inner());
        guard[hdr_idx].val = count.to_string();
        if RO_IN_FUZZ_BATCH.load(Ordering::Relaxed) == 0 {
            ro_flush(&guard);
        }
        return count;
    }
    if mode == "verify" {
        let seeds = {
            let mut guard = RO_VERIFY.lock().unwrap_or_else(|e| e.into_inner());
            ro_load_live_bank(&mut guard);
            let bank = guard.as_mut().unwrap();
            let tid = std::thread::current().id();
            match bank.first_tid {
                None => bank.first_tid = Some(tid),
                Some(prev) if prev != tid => bank.multi_thread = true,
                _ => {}
            }
            let key = format!("state\x00{}", hdr_label);
            let cur = *bank.cursors.get(&key).unwrap_or(&0);
            let st = if !bank.multi_thread {
                if bank.seq_cursor >= bank.seq_steps.len() {
                    bank.failed = true;
                    panic!("ReferenceMismatchError: fuzz step trace desynchronized for {}", hdr_label);
                }
                let s = bank.seq_steps[bank.seq_cursor].clone();
                bank.seq_cursor += 1;
                bank.cursors.insert(key, cur + 1);
                bank.total_consumed += 1;
                s
            } else {
                let bucket = match bank.buckets.get(&key) {
                    Some(b) => b,
                    None => {
                        bank.failed = true;
                        panic!("ReferenceMismatchError: missing fuzz header {}", hdr_label);
                    }
                };
                if cur >= bucket.len() {
                    bank.failed = true;
                    panic!("ReferenceMismatchError: fuzz step trace desynchronized for {} at {}", hdr_label, cur);
                }
                let s = bucket[cur].clone();
                bank.cursors.insert(key, cur + 1);
                bank.total_consumed += 1;
                s
            };
            if st.kind != "state" || st.label != hdr_label {
                bank.failed = true;
                panic!("ReferenceMismatchError: expected fuzz header {}", hdr_label);
            }
            ro_parse_fuzz_seeds(&st.val).unwrap_or_else(|| {
                bank.failed = true;
                panic!("ReferenceMismatchError: invalid fuzz count {}", st.val);
            })
        };
        for seed in seeds.iter().copied() {
            let step_lbl = format!("{}#seed={}", label, seed);
            let mut rng = Rng::new(seed);
            if let Err(payload) = catch_unwind(AssertUnwindSafe(|| {
                let _ = check(&step_lbl, || f(&mut rng));
            })) {
                if let Some(m) = ro_panic_msg(&*payload) {
                    if m.contains("MismatchError") && !m.contains("#seed=") && !m.contains("[fuzz seed=") {
                        panic!("{} [fuzz seed={}]", m, seed);
                    }
                }
                std::panic::resume_unwind(payload);
            }
        }
        return seeds.len();
    }
    let limit = eff_n.min(8);
    for seed in 0..limit {
        let step_lbl = format!("{}#seed={}", label, seed);
        let mut rng = Rng::new(seed as u64);
        let _ = check(&step_lbl, || f(&mut rng));
    }
    limit
}

pub fn sweep<T: Debug, F: FnMut(&mut Rng) -> T>(label: &str, max_seeds: usize, f: F) -> usize {
    fuzz(label, max_seeds, f)
}
'''
)

RUST_SEALED_MODULE_TEMPLATE = (
    r'''#[allow(dead_code)]
mod ref_oracle {
    use std::any::type_name;
    use std::collections::HashMap;
    use std::fmt::Debug;
    use std::panic::{catch_unwind, AssertUnwindSafe};
    use std::sync::Mutex;

'''
    + "\n".join("    " + ln if ln else "" for ln in SHARED_RUST_CORE.splitlines())
    + r'''

    struct RoSealedStep {
        kind: &'static str,
        label: &'static str,
        outcome: &'static str,
        meta: &'static str,
        val: &'static str,
    }

    const RO_SEALED_STEPS: &[RoSealedStep] = &[
__SEALED_RUST_STEPS__
    ];

    struct RoSealedState {
        failed: bool,
        first_tid: Option<std::thread::ThreadId>,
        multi_thread: bool,
        seq_cursor: usize,
        consumed: usize,
        by_key: HashMap<String, usize>,
    }

    static RO_CURSORS: Mutex<Option<RoSealedState>> = Mutex::new(None);

    fn ro_mark_failed() {
        let mut guard = RO_CURSORS.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(st) = guard.as_mut() {
            st.failed = true;
        }
    }

    pub fn verify_complete() {
        let guard = RO_CURSORS.lock().unwrap_or_else(|e| e.into_inner());
        let (failed, consumed) = match guard.as_ref() {
            Some(st) => (st.failed, st.consumed),
            None => (false, 0usize),
        };
        if !failed && consumed != RO_SEALED_STEPS.len() {
            panic!(
                "ReferenceMismatchError: step trace truncated (expected {} steps, executed {})",
                RO_SEALED_STEPS.len(),
                consumed
            );
        }
    }

    fn ro_next_expected(kind: &str, label: &str) -> (&'static RoSealedStep, usize) {
        let mut guard = RO_CURSORS.lock().unwrap_or_else(|e| e.into_inner());
        let st = guard.get_or_insert_with(|| RoSealedState {
            failed: false,
            first_tid: None,
            multi_thread: false,
            seq_cursor: 0,
            consumed: 0,
            by_key: HashMap::new(),
        });
        let tid = std::thread::current().id();
        match st.first_tid {
            None => st.first_tid = Some(tid),
            Some(prev) if prev != tid => st.multi_thread = true,
            _ => {}
        }
        let key = format!("{}\x00{}", kind, label);
        let occ = *st.by_key.get(&key).unwrap_or(&0);
        if !st.multi_thread {
            if st.seq_cursor >= RO_SEALED_STEPS.len() {
                st.failed = true;
                panic!("ReferenceMismatchError: step trace desynchronized for {} ({})", label, st.seq_cursor);
            }
            let idx = st.seq_cursor;
            st.seq_cursor += 1;
            st.consumed += 1;
            st.by_key.insert(key, occ + 1);
            let exp = &RO_SEALED_STEPS[idx];
            if exp.kind != kind {
                st.failed = true;
                panic!("ReferenceMismatchError [ro_step={}]: step kind mismatch ({} vs {})", idx, exp.kind, kind);
            }
            return (exp, idx);
        }
        st.by_key.insert(key, occ + 1);
        let mut seen = 0usize;
        for (idx, step_item) in RO_SEALED_STEPS.iter().enumerate() {
            if step_item.kind == kind && step_item.label == label {
                if seen == occ {
                    st.consumed += 1;
                    return (step_item, idx);
                }
                seen += 1;
            }
        }
        st.failed = true;
        panic!("ReferenceMismatchError: step trace desynchronized for {} ({})", label, occ);
    }

    fn ro_panic_msg<'a>(payload: &'a (dyn std::any::Any + Send)) -> Option<&'a str> {
        if let Some(s) = payload.downcast_ref::<&'static str>() {
            Some(*s)
        } else if let Some(s) = payload.downcast_ref::<String>() {
            Some(s.as_str())
        } else {
            None
        }
    }

    pub fn check<T: Debug, F: FnOnce() -> T>(label: &str, f: F) -> Option<T> {
        let meta = ro_norm_type_name(type_name::<T>());
        let res = catch_unwind(AssertUnwindSafe(f));
        let (outcome, val_str, ret_opt, cand_bt) = match res {
            Ok(v) => ("returned", format!("{:?}", v), Some(v), String::new()),
            Err(payload) => {
                if ro_panic_msg(&*payload).map_or(false, |m| m.contains("MismatchError")) {
                    std::panic::resume_unwind(payload);
                }
                let bt = format!("{}", std::backtrace::Backtrace::force_capture());
                ("panicked", String::new(), None, bt)
            }
        };
        let (exp, step_idx) = ro_next_expected("call", label);
        if exp.label != label {
            ro_mark_failed();
            panic!("ReferenceMismatchError [ro_step={}]: call label mismatch ({} vs {})", step_idx, exp.label, label);
        }
        if exp.outcome != outcome {
            ro_mark_failed();
            if outcome == "panicked" && !cand_bt.is_empty() {
                println!("stack backtrace:\n{}", cand_bt);
            }
            panic!("ExceptionMismatchError [ro_step={}]: outcome mismatch (original={}, candidate={}) for {}", step_idx, exp.outcome, outcome, label);
        }
        if outcome == "returned" {
            if !exp.meta.is_empty() && exp.meta != meta {
                ro_mark_failed();
                panic!("MetadataMismatchError [ro_step={}]: return type mismatch for {} ({} vs {})", step_idx, label, exp.meta, meta);
            }
            if !ro_debug_matches(exp.val, &val_str, 1e-5, 1e-6) {
                ro_mark_failed();
                let ev = ro_top_variant(exp.val);
                let av = ro_top_variant(&val_str);
                let vtag = if !ev.is_empty() && !av.is_empty() && ev != av {
                    format!("[ro_variant={}/{}]", ev, av)
                } else {
                    String::new()
                };
                panic!("ReturnMismatchError [ro_step={}]{}: return value mismatch for {}", step_idx, vtag, label);
            }
        }
        ret_opt
    }

    pub fn check_debug<T: Debug, F: FnOnce() -> T>(label: &str, f: F) -> Option<T> {
        check(label, f)
    }

    pub fn state<T: Debug + ?Sized>(label: &str, value: &T) {
        let meta = ro_norm_type_name(type_name::<T>());
        let val_str = format!("{:?}", value);
        let (exp, step_idx) = ro_next_expected("state", label);
        if exp.label != label {
            ro_mark_failed();
            panic!("StateMismatchError [ro_step={}]: state label mismatch ({} vs {})", step_idx, exp.label, label);
        }
        if !exp.meta.is_empty() && exp.meta != meta {
            ro_mark_failed();
            panic!("MetadataMismatchError [ro_step={}]: state type mismatch for {}", step_idx, label);
        }
        if !ro_debug_matches(exp.val, &val_str, 1e-5, 1e-6) {
            ro_mark_failed();
            panic!("StateMismatchError [ro_step={}]: state value mismatch for {}", step_idx, label);
        }
    }

    pub fn fuzz<T: Debug, F: FnMut(&mut Rng) -> T>(label: &str, _max_seeds: usize, mut f: F) -> usize {
        let hdr_label = format!("__fuzz_n__:{}", label);
        let (exp, _) = ro_next_expected("state", &hdr_label);
        if exp.label != hdr_label {
            ro_mark_failed();
            panic!("ReferenceMismatchError: sealed fuzz header mismatch ({} vs {})", exp.label, hdr_label);
        }
        let seeds = ro_parse_fuzz_seeds(exp.val).unwrap_or_else(|| {
            ro_mark_failed();
            panic!("ReferenceMismatchError: invalid sealed fuzz count {}", exp.val);
        });
        for seed in seeds.iter().copied() {
            let step_lbl = format!("{}#seed={}", label, seed);
            let mut rng = Rng::new(seed);
            if let Err(payload) = catch_unwind(AssertUnwindSafe(|| {
                let _ = check(&step_lbl, || f(&mut rng));
            })) {
                if let Some(m) = ro_panic_msg(&*payload) {
                    if m.contains("MismatchError") && !m.contains("#seed=") && !m.contains("[fuzz seed=") {
                        panic!("{} [fuzz seed={}]", m, seed);
                    }
                }
                std::panic::resume_unwind(payload);
            }
        }
        seeds.len()
    }

    pub fn sweep<T: Debug, F: FnMut(&mut Rng) -> T>(label: &str, max_seeds: usize, f: F) -> usize {
        fuzz(label, max_seeds, f)
    }
}
'''
)

# ===========================================================================
# 4. C / C++17 Single-Header Reference Oracle (ref_oracle.hpp)
# ===========================================================================

SHARED_CPP_CORE = r'''namespace ref_oracle {

class Rng {
    std::uint64_t state_;
public:
    explicit Rng(std::uint64_t seed = 0) : state_(seed) {}

    std::uint64_t next_u64() {
        state_ += 0x9E3779B97F4A7C15ULL;
        std::uint64_t z = state_;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }

    std::int64_t next_int(std::int64_t lo, std::int64_t hi) {
        if (hi < lo) std::swap(lo, hi);
        std::uint64_t ulo = static_cast<std::uint64_t>(lo);
        std::uint64_t uhi = static_cast<std::uint64_t>(hi);
        std::uint64_t span = uhi - ulo + 1ULL;
        std::uint64_t off = (span == 0ULL) ? next_u64() : (next_u64() % span);
        return static_cast<std::int64_t>(ulo + off);
    }

    double next_double(double lo = 0.0, double hi = 1.0) {
        double unit = static_cast<double>(next_u64() >> 11) / 9007199254740992.0;
        return lo + (hi - lo) * unit;
    }

    bool next_bool() {
        return (next_u64() & 1ULL) != 0ULL;
    }

    std::vector<unsigned char> bytes(std::size_t n) {
        std::vector<unsigned char> out(n);
        for (std::size_t i = 0; i < n; ++i) {
            out[i] = static_cast<unsigned char>(next_u64() & 0xFFULL);
        }
        return out;
    }

    std::string ascii(std::size_t n) {
        static const char ALPHA[] = "abcdefghijklmnopqrstuvwxyz0123456789_- ";
        constexpr std::size_t M = sizeof(ALPHA) - 1;
        std::string out(n, '\0');
        for (std::size_t i = 0; i < n; ++i) {
            out[i] = ALPHA[next_u64() % M];
        }
        return out;
    }
};

struct ByteBuf {
    const unsigned char* data;
    std::size_t size;
};

template <typename T>
inline ByteBuf buf(const T* ptr, std::size_t count) {
    if (!ptr || count == 0) return ByteBuf{nullptr, 0};
    return ByteBuf{reinterpret_cast<const unsigned char*>(ptr), count * sizeof(T)};
}

inline ByteBuf buf(const void* ptr, std::size_t byte_count) {
    if (!ptr || byte_count == 0) return ByteBuf{nullptr, 0};
    return ByteBuf{static_cast<const unsigned char*>(ptr), byte_count};
}

inline std::string ro_fnv1a_bytes(const unsigned char* ptr, std::size_t len) {
    unsigned long long h = 14695981039346656037ULL;
    for (std::size_t i = 0; i < len; ++i) {
        h ^= static_cast<unsigned long long>(ptr[i]);
        h *= 1099511628211ULL;
    }
    char out[20];
    std::snprintf(out, sizeof(out), "%016llx", h);
    return std::string(out);
}

inline std::string ro_bytes_to_hex(const unsigned char* ptr, std::size_t len) {
    static const char hex[] = "0123456789abcdef";
    std::string out;
    out.reserve(len * 2);
    for (std::size_t i = 0; i < len; ++i) {
        unsigned char c = ptr[i];
        out.push_back(hex[(c >> 4) & 0xF]);
        out.push_back(hex[c & 0xF]);
    }
    return out;
}

struct EncVal {
    std::string meta;
    std::string val;
};

inline EncVal ro_encode(bool v) { return {"bool", v ? "true" : "false"}; }
inline EncVal ro_encode(char v) { return {"int", std::to_string(static_cast<long long>(v))}; }
inline EncVal ro_encode(signed char v) { return {"int", std::to_string(static_cast<long long>(v))}; }
inline EncVal ro_encode(unsigned char v) { return {"uint", std::to_string(static_cast<unsigned long long>(v))}; }
inline EncVal ro_encode(short v) { return {"int", std::to_string(static_cast<long long>(v))}; }
inline EncVal ro_encode(unsigned short v) { return {"uint", std::to_string(static_cast<unsigned long long>(v))}; }
inline EncVal ro_encode(int v) { return {"int", std::to_string(static_cast<long long>(v))}; }
inline EncVal ro_encode(unsigned int v) { return {"uint", std::to_string(static_cast<unsigned long long>(v))}; }
inline EncVal ro_encode(long v) { return {"int", std::to_string(static_cast<long long>(v))}; }
inline EncVal ro_encode(unsigned long v) { return {"uint", std::to_string(static_cast<unsigned long long>(v))}; }
inline EncVal ro_encode(long long v) { return {"int", std::to_string(v)}; }
inline EncVal ro_encode(unsigned long long v) { return {"uint", std::to_string(v)}; }

inline EncVal ro_enc_fp(double v, const char* tag) {
    if (std::isnan(v)) return {tag, "nan"};
    if (std::isinf(v)) return {tag, v > 0 ? "+inf" : "-inf"};
    std::ostringstream oss;
    oss << std::setprecision(17) << v;
    return {tag, oss.str()};
}
inline EncVal ro_encode(float v) { return ro_enc_fp(static_cast<double>(v), "f32"); }
inline EncVal ro_encode(double v) { return ro_enc_fp(v, "f64"); }
inline EncVal ro_encode(long double v) { return ro_enc_fp(static_cast<double>(v), "f64"); }

inline EncVal ro_encode(const std::string& s) {
    bool has_bin = false;
    for (unsigned char c : s) {
        if ((c < 0x20 && c != '\n' && c != '\r' && c != '\t') || c >= 0x7f) {
            has_bin = true;
            break;
        }
    }
    const auto* raw = reinterpret_cast<const unsigned char*>(s.data());
    if (has_bin) {
        std::size_t lim = s.size() > 4096 ? 4096 : s.size();
        std::string out = "len=" + std::to_string(s.size()) + ":fnv=" + ro_fnv1a_bytes(raw, s.size()) + ":hex=" + ro_bytes_to_hex(raw, lim);
        return {"str_bin", out};
    }
    if (s.size() > 8192) {
        std::string h = ro_fnv1a_bytes(raw, s.size());
        return {"str", s.substr(0, 4096) + "...<h=" + h + ">..." + s.substr(s.size() - 2048)};
    }
    return {"str", s};
}
inline EncVal ro_encode(const char* s) {
    if (s == nullptr) return {"cstr_null", "null"};
    return ro_encode(std::string(s));
}
inline EncVal ro_encode(char* s) { return ro_encode(static_cast<const char*>(s)); }
inline EncVal ro_encode(std::string_view sv) { return ro_encode(std::string(sv)); }
inline EncVal ro_encode(std::nullptr_t) { return {"null", "null"}; }

inline EncVal ro_encode(const ByteBuf& b) {
    std::size_t lim = b.size > 4096 ? 4096 : b.size;
    std::string fnv = (b.data && b.size > 0) ? ro_fnv1a_bytes(b.data, b.size) : "0000000000000000";
    std::string hex_part = (b.data && lim > 0) ? ro_bytes_to_hex(b.data, lim) : "";
    return {"bytes", "len=" + std::to_string(b.size) + ":fnv=" + fnv + ":" + hex_part};
}

template <typename T>
EncVal ro_encode(const std::vector<T>& vec);
template <typename T, std::size_t N>
EncVal ro_encode(const std::array<T, N>& arr);
template <typename A, typename B>
EncVal ro_encode(const std::pair<A, B>& p);
template <typename T>
EncVal ro_encode(const std::optional<T>& opt);
template <typename K, typename V>
EncVal ro_encode(const std::map<K, V>& mp);
template <typename... Ts>
EncVal ro_encode(const std::tuple<Ts...>& tup);

template <typename T, typename = void>
struct ro_has_ostream : std::false_type {};
template <typename T>
struct ro_has_ostream<T, std::void_t<decltype(std::declval<std::ostream&>() << std::declval<const T&>())>> : std::true_type {};

template <typename T, typename std::enable_if<std::is_enum<T>::value, int>::type = 0>
inline EncVal ro_encode(T v) {
    using U = typename std::underlying_type<T>::type;
    return {"enum", std::to_string(static_cast<long long>(static_cast<U>(v)))};
}

template <typename T, typename std::enable_if<std::is_pointer<T>::value && !std::is_same<T, const char*>::value && !std::is_same<T, char*>::value, int>::type = 0>
inline EncVal ro_encode(T ptr) {
    return {"ptr_nonnull", ptr == nullptr ? "null" : "nonnull"};
}

template <typename T, typename std::enable_if<std::is_class<T>::value && ro_has_ostream<T>::value && !std::is_convertible<T, std::string_view>::value, int>::type = 0>
inline EncVal ro_encode(const T& obj) {
    std::ostringstream oss;
    oss << std::setprecision(17) << obj;
    return {"ostrm", oss.str()};
}

template <typename T, typename std::enable_if<std::is_class<T>::value && !ro_has_ostream<T>::value && std::is_trivially_copyable<T>::value && !std::is_convertible<T, std::string_view>::value, int>::type = 0>
inline EncVal ro_encode(const T& pod) {
    const auto* raw = reinterpret_cast<const unsigned char*>(&pod);
    return {"pod", "sz=" + std::to_string(sizeof(T)) + ":" + ro_bytes_to_hex(raw, sizeof(T))};
}

template <typename T>
inline EncVal ro_encode(const std::vector<T>& vec) {
    std::string out = "n=" + std::to_string(vec.size()) + "[";
    std::size_t lim = vec.size() > 512 ? 512 : vec.size();
    for (std::size_t i = 0; i < lim; ++i) {
        if (i > 0) out += ";";
        EncVal e = ro_encode(vec[i]);
        out += e.meta + ":" + e.val;
    }
    out += "]";
    if (vec.size() > 512) {
        std::string tail_acc;
        std::size_t cap_end = vec.size() > 8192 ? 8192 : vec.size();
        for (std::size_t i = 512; i < cap_end; ++i) {
            EncVal e = ro_encode(vec[i]);
            tail_acc += e.meta + ":" + e.val + ";";
        }
        out += "#tail=" + ro_fnv1a_bytes(reinterpret_cast<const unsigned char*>(tail_acc.data()), tail_acc.size());
    }
    return {"vec", out};
}

template <typename T, std::size_t N>
inline EncVal ro_encode(const std::array<T, N>& arr) {
    std::string out = "n=" + std::to_string(N) + "[";
    std::size_t lim = N > 512 ? 512 : N;
    for (std::size_t i = 0; i < lim; ++i) {
        if (i > 0) out += ";";
        EncVal e = ro_encode(arr[i]);
        out += e.meta + ":" + e.val;
    }
    out += "]";
    if (N > 512) {
        std::string tail_acc;
        std::size_t cap_end = N > 8192 ? 8192 : N;
        for (std::size_t i = 512; i < cap_end; ++i) {
            EncVal e = ro_encode(arr[i]);
            tail_acc += e.meta + ":" + e.val + ";";
        }
        out += "#tail=" + ro_fnv1a_bytes(reinterpret_cast<const unsigned char*>(tail_acc.data()), tail_acc.size());
    }
    return {"arr", out};
}

template <typename A, typename B>
inline EncVal ro_encode(const std::pair<A, B>& p) {
    EncVal ea = ro_encode(p.first);
    EncVal eb = ro_encode(p.second);
    return {"pair", "(" + ea.meta + ":" + ea.val + "," + eb.meta + ":" + eb.val + ")"};
}

template <typename... Ts>
inline EncVal ro_encode(const std::tuple<Ts...>& tup) {
    std::string out = "(";
    std::size_t idx = 0;
    std::apply([&](const auto&... elems) {
        auto add_e = [&](const auto& el) {
            if (idx++ > 0) out += ",";
            EncVal e = ro_encode(el);
            out += e.meta + ":" + e.val;
        };
        (add_e(elems), ...);
    }, tup);
    out += ")";
    return {"tuple", out};
}

template <typename T>
inline EncVal ro_encode(const std::optional<T>& opt) {
    if (!opt.has_value()) return {"opt", "none"};
    EncVal e = ro_encode(*opt);
    return {"opt", "some(" + e.meta + ":" + e.val + ")"};
}

template <typename K, typename V>
inline EncVal ro_encode(const std::map<K, V>& mp) {
    std::string out = "n=" + std::to_string(mp.size()) + "{";
    std::size_t idx = 0;
    std::string tail_acc;
    for (const auto& kv : mp) {
        EncVal ek = ro_encode(kv.first);
        EncVal ev = ro_encode(kv.second);
        if (idx < 512) {
            if (idx > 0) out += ";";
            out += ek.val + "->" + ev.meta + ":" + ev.val;
        } else if (idx < 8192) {
            tail_acc += ek.val + "->" + ev.meta + ":" + ev.val + ";";
        }
        ++idx;
    }
    out += "}";
    if (!tail_acc.empty()) {
        out += "#tail=" + ro_fnv1a_bytes(reinterpret_cast<const unsigned char*>(tail_acc.data()), tail_acc.size());
    }
    return {"map", out};
}

inline bool ro_float_close(const std::string& es, const std::string& as, double rtol = 1e-5, double atol = 1e-6) {
    if (es == as) return true;
    if (es == "nan" || as == "nan" || es == "+inf" || as == "+inf" || es == "-inf" || as == "-inf") {
        return es == as;
    }
    try {
        std::size_t epos = 0, apos = 0;
        double ev = std::stod(es, &epos);
        double av = std::stod(as, &apos);
        if (epos != es.size() || apos != as.size()) return false;
        return std::fabs(ev - av) <= (atol + rtol * std::max(std::fabs(ev), std::fabs(av)));
    } catch (...) {
        return false;
    }
}

inline bool ro_is_num_char(char c) {
    return (c >= '0' && c <= '9') || c == '.' || c == '+' || c == '-' || c == 'e' || c == 'E';
}

inline bool ro_composite_matches(
    const std::string& ev,
    const std::string& av,
    double rtol = 1e-5,
    double atol = 1e-6,
    bool allow_untagged_floats = false
) {
    if (ev == av) return true;
    std::size_t i = 0, j = 0;
    while (i < ev.size() && j < av.size()) {
        bool e_TaggedFp = (i + 4 <= ev.size() && (ev.compare(i, 4, "f32:") == 0 || ev.compare(i, 4, "f64:") == 0));
        bool a_TaggedFp = (j + 4 <= av.size() && (av.compare(j, 4, "f32:") == 0 || av.compare(j, 4, "f64:") == 0));
        if (e_TaggedFp && a_TaggedFp) {
            if (ev.compare(i, 4, av, j, 4) != 0) return false;
            bool is_f32 = ev.compare(i, 4, "f32:") == 0;
            i += 4; j += 4;
            std::size_t ie = i, je = j;
            while (ie < ev.size() && ev[ie] != ';' && ev[ie] != ',' && ev[ie] != ']' && ev[ie] != ')' && ev[ie] != '}' && ev[ie] != '|') ++ie;
            while (je < av.size() && av[je] != ';' && av[je] != ',' && av[je] != ']' && av[je] != ')' && av[je] != '}' && av[je] != '|') ++je;
            double rt = is_f32 ? std::max(rtol, 1e-4) : rtol;
            double at = is_f32 ? std::max(atol, 1e-5) : atol;
            if (!ro_float_close(ev.substr(i, ie - i), av.substr(j, je - j), rt, at)) return false;
            i = ie; j = je;
            continue;
        }
        if (allow_untagged_floats &&
            ((ev[i] >= '0' && ev[i] <= '9') || ((ev[i] == '-' || ev[i] == '+') && i + 1 < ev.size() && ev[i + 1] >= '0' && ev[i + 1] <= '9')) &&
            ((av[j] >= '0' && av[j] <= '9') || ((av[j] == '-' || av[j] == '+') && j + 1 < av.size() && av[j + 1] >= '0' && av[j + 1] <= '9'))) {
            std::size_t ie = i + 1, je = j + 1;
            bool e_fp = false, a_fp = false;
            while (ie < ev.size() && ro_is_num_char(ev[ie])) {
                if (ev[ie] == '.' || ev[ie] == 'e' || ev[ie] == 'E') e_fp = true;
                ++ie;
            }
            while (je < av.size() && ro_is_num_char(av[je])) {
                if (av[je] == '.' || av[je] == 'e' || av[je] == 'E') a_fp = true;
                ++je;
            }
            std::string esub = ev.substr(i, ie - i);
            std::string asub = av.substr(j, je - j);
            if (e_fp || a_fp) {
                if (!ro_float_close(esub, asub, rtol, atol)) return false;
            } else if (esub != asub) {
                return false;
            }
            i = ie; j = je;
            continue;
        }
        if (ev[i] != av[j]) return false;
        ++i; ++j;
    }
    return i == ev.size() && j == av.size();
}

inline bool ro_values_match(const std::string& meta, const std::string& ev, const std::string& av) {
    if (meta == "f32") return ro_float_close(ev, av, 1e-4, 1e-5);
    if (meta == "f64") return ro_float_close(ev, av, 1e-5, 1e-6);
    if (meta == "ostrm") return ro_composite_matches(ev, av, 1e-5, 1e-6, true);
    if (meta == "vec" || meta == "arr" || meta == "pair" || meta == "tuple" || meta == "opt" || meta == "map") {
        return ro_composite_matches(ev, av, 1e-5, 1e-6, false);
    }
    return ev == av;
}

template <typename... Muts>
inline std::string ro_join_muts(const Muts&... muts) {
    if constexpr (sizeof...(Muts) == 0) {
        return "";
    } else {
        std::string acc;
        std::size_t i = 0;
        auto add_one = [&](const auto& m) {
            if (i++ > 0) acc += "|";
            EncVal e = ro_encode(m);
            acc += e.meta + ":" + e.val;
        };
        (add_one(muts), ...);
        return acc;
    }
}

inline std::string ro_diff_mut_sig(const std::string& pre, const std::string& post) {
    if (pre.empty() && post.empty()) return "";
    if (pre == post) return "unchanged";
    if (ro_composite_matches(pre, post, 1e-7, 1e-8)) return "unchanged";
    return "mutated:" + post;
}

inline bool ro_mut_matches(const std::string& exp_mut, const std::string& act_mut) {
    if (exp_mut == act_mut) return true;
    if (exp_mut.rfind("mutated:", 0) == 0 && act_mut.rfind("mutated:", 0) == 0) {
        return ro_composite_matches(exp_mut.substr(8), act_mut.substr(8), 1e-5, 1e-6);
    }
    return false;
}

inline std::vector<std::size_t> ro_parse_fuzz_seeds(const std::string& spec, bool& ok) {
    ok = true;
    std::vector<std::size_t> out;
    if (!spec.empty() && spec[0] == '@') {
        std::size_t pos = 1;
        while (pos < spec.size()) {
            std::size_t comma = spec.find(',', pos);
            std::string tok = (comma == std::string::npos) ? spec.substr(pos) : spec.substr(pos, comma - pos);
            if (!tok.empty()) {
                try {
                    out.push_back(static_cast<std::size_t>(std::stoull(tok)));
                } catch (...) {
                    ok = false;
                    return {};
                }
            }
            if (comma == std::string::npos) break;
            pos = comma + 1;
        }
        return out;
    }
    try {
        std::size_t count = static_cast<std::size_t>(std::stoull(spec));
        out.resize(count);
        for (std::size_t i = 0; i < count; ++i) out[i] = i;
        return out;
    } catch (...) {
        ok = false;
        return {};
    }
}

inline const char* ro_std_exc_tag(const std::exception& e) {
    if (dynamic_cast<const std::out_of_range*>(&e)) return "out_of_range";
    if (dynamic_cast<const std::invalid_argument*>(&e)) return "invalid_argument";
    if (dynamic_cast<const std::domain_error*>(&e)) return "domain_error";
    if (dynamic_cast<const std::length_error*>(&e)) return "length_error";
    if (dynamic_cast<const std::overflow_error*>(&e)) return "overflow_error";
    if (dynamic_cast<const std::underflow_error*>(&e)) return "underflow_error";
    if (dynamic_cast<const std::range_error*>(&e)) return "range_error";
    if (dynamic_cast<const std::bad_alloc*>(&e)) return "bad_alloc";
    if (dynamic_cast<const std::runtime_error*>(&e)) return "runtime_error";
    if (dynamic_cast<const std::logic_error*>(&e)) return "logic_error";
    return "exception";
}

#if defined(__linux__) && defined(__GLIBC__)
inline void ro_crash_sig_handler(int sig) {
    const char hdr[] = "\n__RO_CRASH_BT_BEGIN__\n";
    const char ftr[] = "\n__RO_CRASH_BT_END__\n";
    void* frames[32];
    int n = ::backtrace(frames, 32);
    auto ign1 = ::write(2, hdr, sizeof(hdr) - 1);
    (void)ign1;
    if (n > 0) ::backtrace_symbols_fd(frames, n, 2);
    auto ign2 = ::write(2, ftr, sizeof(ftr) - 1);
    (void)ign2;
    std::signal(sig, SIG_DFL);
    std::raise(sig);
}

struct RoCrashBtInstaller {
    RoCrashBtInstaller() {
        void* warm[2];
        (void)::backtrace(warm, 2);
        std::signal(SIGSEGV, ro_crash_sig_handler);
        std::signal(SIGABRT, ro_crash_sig_handler);
        std::signal(SIGFPE, ro_crash_sig_handler);
    }
};
static RoCrashBtInstaller ro_crash_bt_installer_inst;
#endif

} // namespace ref_oracle
'''

CPP_LIVE_HEADER_SOURCE = (
    r'''#ifndef NANOLIZE_REF_ORACLE_HPP
#define NANOLIZE_REF_ORACLE_HPP

#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <csignal>
#include <exception>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <new>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>
#if defined(__linux__) && defined(__GLIBC__)
#include <execinfo.h>
#include <unistd.h>
#endif

'''
    + SHARED_CPP_CORE
    + r'''
namespace ref_oracle {

struct RoLiveStep {
    std::string kind;
    std::string label;
    std::string outcome;
    std::string meta;
    std::string val;
    std::string mut_sig;
};

inline std::vector<RoLiveStep>& ro_live_steps() {
    static std::vector<RoLiveStep> steps;
    return steps;
}

inline std::string ro_snap_path() {
    const char* sp = std::getenv("NANOLIZE_REF_SNAPSHOT");
    return (sp && *sp) ? std::string(sp) : std::string();
}

inline std::string ro_live_mode() {
    const char* m = std::getenv("NANOLIZE_REF_MODE");
    if (m && std::string(m) == "record") return "record";
    if (m && std::string(m) == "verify") return "verify";
    return ro_snap_path().empty() ? "passthrough" : "verify";
}

inline std::string ro_json_esc(const std::string& s) {
    std::string out = "\"";
    std::size_t k = 0;
    while (k < s.size()) {
        unsigned char c = static_cast<unsigned char>(s[k]);
        if (c == '"') { out += "\\\""; ++k; }
        else if (c == '\\') { out += "\\\\"; ++k; }
        else if (c == '\n') { out += "\\n"; ++k; }
        else if (c == '\r') { out += "\\r"; ++k; }
        else if (c == '\t') { out += "\\t"; ++k; }
        else if (c >= 0x20 && c < 0x7f) { out.push_back(static_cast<char>(c)); ++k; }
        else if (c >= 0xC2 && c <= 0xDF && k + 1 < s.size() && (static_cast<unsigned char>(s[k + 1]) & 0xC0) == 0x80) {
            out.append(s, k, 2); k += 2;
        } else if (c >= 0xE0 && c <= 0xEF && k + 2 < s.size() &&
                   (static_cast<unsigned char>(s[k + 1]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(s[k + 2]) & 0xC0) == 0x80) {
            out.append(s, k, 3); k += 3;
        } else if (c >= 0xF0 && c <= 0xF4 && k + 3 < s.size() &&
                   (static_cast<unsigned char>(s[k + 1]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(s[k + 2]) & 0xC0) == 0x80 &&
                   (static_cast<unsigned char>(s[k + 3]) & 0xC0) == 0x80) {
            out.append(s, k, 4); k += 4;
        } else {
            char b[8];
            std::snprintf(b, sizeof(b), "\\u%04x", static_cast<unsigned>(c));
            out += b;
            ++k;
        }
    }
    out += "\"";
    return out;
}

inline bool ro_parse_json_str(const std::string& src, std::size_t& pos, std::string& out) {
    while (pos < src.size() && (src[pos] == ' ' || src[pos] == '\t' || src[pos] == '\r' || src[pos] == '\n')) ++pos;
    if (pos >= src.size() || src[pos] != '"') return false;
    ++pos;
    out.clear();
    while (pos < src.size()) {
        char c = src[pos++];
        if (c == '"') return true;
        if (c == '\\' && pos < src.size()) {
            char e = src[pos++];
            if (e == '"') out.push_back('"');
            else if (e == '\\') out.push_back('\\');
            else if (e == '/') out.push_back('/');
            else if (e == 'n') out.push_back('\n');
            else if (e == 'r') out.push_back('\r');
            else if (e == 't') out.push_back('\t');
            else if (e == 'u' && pos + 4 <= src.size()) {
                unsigned cp = static_cast<unsigned>(std::strtoul(src.substr(pos, 4).c_str(), nullptr, 16));
                pos += 4;
                if (cp < 0x80) {
                    out.push_back(static_cast<char>(cp));
                } else if (cp < 0x800) {
                    out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
                    out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
                } else {
                    out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
                    out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
                    out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
                }
            } else out.push_back(e);
        } else {
            out.push_back(c);
        }
    }
    return false;
}

inline std::vector<RoLiveStep> ro_load_verify_steps() {
    std::string sp = ro_snap_path();
    std::ifstream in(sp, std::ios::in | std::ios::binary);
    if (!in) {
        std::cerr << "ReferenceMismatchError: missing snapshot " << sp << std::endl;
        std::exit(1);
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    std::string raw = ss.str();
    std::vector<RoLiveStep> steps;
    std::size_t pos = 0;
    while (pos < raw.size()) {
        if (raw[pos] == '{') {
            std::size_t cur = pos + 1;
            std::map<std::string, std::string> fields;
            bool is_step = false;
            while (cur < raw.size()) {
                while (cur < raw.size() && (raw[cur] == ' ' || raw[cur] == '\t' || raw[cur] == '\r' || raw[cur] == '\n' || raw[cur] == ',')) ++cur;
                if (cur < raw.size() && raw[cur] == '}') { ++cur; break; }
                std::string k, v;
                if (cur < raw.size() && raw[cur] == '"' && ro_parse_json_str(raw, cur, k)) {
                    while (cur < raw.size() && (raw[cur] == ' ' || raw[cur] == '\t' || raw[cur] == ':')) ++cur;
                    if (cur < raw.size() && raw[cur] == '"' && ro_parse_json_str(raw, cur, v)) {
                        if (k == "kind" && (v == "call" || v == "state")) is_step = true;
                        fields[k] = v;
                        continue;
                    }
                }
                break;
            }
            if (is_step) {
                steps.push_back({fields["kind"], fields["label"], fields["outcome"], fields["meta"], fields["val"], fields["mut"]});
                pos = cur;
                continue;
            }
        }
        ++pos;
    }
    return steps;
}

inline bool& ro_live_failed_flag() {
    static bool f = false;
    return f;
}

inline std::size_t& ro_live_cursor() {
    static std::size_t c = 0;
    return c;
}

inline const std::vector<RoLiveStep>& ro_verify_steps_cache() {
    static std::vector<RoLiveStep> cached = ro_load_verify_steps();
    return cached;
}

[[noreturn]] inline void ro_fail_live(const char* err_kind, const char* label, const std::string& detail) {
    ro_live_failed_flag() = true;
    std::cerr << err_kind << " [" << (label ? label : "") << "]: " << detail << std::endl;
    std::_Exit(1);
}

struct RoLiveCompletionGuard {
    ~RoLiveCompletionGuard() {
        if (ro_live_mode() == "verify" && !ro_live_failed_flag() && std::uncaught_exceptions() == 0) {
            const auto& expected = ro_verify_steps_cache();
            if (ro_live_cursor() != expected.size()) {
                ro_live_failed_flag() = true;
                std::cerr << "ReferenceMismatchError [eof]: step trace truncated (expected "
                          << expected.size() << " steps, executed " << ro_live_cursor() << ")" << std::endl;
                std::_Exit(1);
            }
        }
    }
};

static RoLiveCompletionGuard ro_live_completion_guard_inst;

inline void ro_flush_live() {
    if (ro_live_mode() != "record") return;
    std::string sp = ro_snap_path();
    if (sp.empty()) return;
    std::ofstream out(sp, std::ios::out | std::ios::trunc);
    if (!out) return;
    out << "{\"schema\":1,\"lang\":\"cpp\",\"steps\":[";
    const auto& steps = ro_live_steps();
    for (std::size_t i = 0; i < steps.size(); ++i) {
        if (i > 0) out << ",";
        out << "{\"kind\":" << ro_json_esc(steps[i].kind)
            << ",\"label\":" << ro_json_esc(steps[i].label)
            << ",\"outcome\":" << ro_json_esc(steps[i].outcome)
            << ",\"meta\":" << ro_json_esc(steps[i].meta)
            << ",\"val\":" << ro_json_esc(steps[i].val)
            << ",\"mut\":" << ro_json_esc(steps[i].mut_sig) << "}";
    }
    out << "]}";
}

inline std::size_t& ro_fuzz_batch_depth() {
    static std::size_t d = 0;
    return d;
}

inline void ro_handle_live_step(const RoLiveStep& act) {
    std::string mode = ro_live_mode();
    if (mode == "passthrough") return;
    if (mode == "record") {
        ro_live_steps().push_back(act);
        if (ro_fuzz_batch_depth() == 0) ro_flush_live();
        return;
    }
    const auto& cached = ro_verify_steps_cache();
    std::size_t& cursor = ro_live_cursor();
    if (cursor >= cached.size()) {
        ro_fail_live("ReferenceMismatchError", act.label.c_str(), "step trace desynchronized");
    }
    const std::size_t step_idx = cursor;
    const RoLiveStep& exp = cached[cursor++];
    const std::string spfx = "[ro_step=" + std::to_string(step_idx) + "] ";
    if (exp.kind != act.kind) ro_fail_live("ReferenceMismatchError", act.label.c_str(), spfx + "step kind mismatch");
    if (act.kind == "state") {
        if (exp.label != act.label) ro_fail_live("StateMismatchError", act.label.c_str(), spfx + "state label mismatch");
        if (exp.meta != act.meta) ro_fail_live("MetadataMismatchError", act.label.c_str(), spfx + "state type mismatch");
        if (!ro_values_match(act.meta, exp.val, act.val)) ro_fail_live("StateMismatchError", act.label.c_str(), spfx + "state value mismatch");
        return;
    }
    if (exp.label != act.label) ro_fail_live("ReferenceMismatchError", act.label.c_str(), spfx + "call label mismatch");
    if (exp.outcome != act.outcome) {
        std::string etag = (act.outcome == "threw" && !act.meta.empty()) ? (" (cand_exc=" + act.meta + ")") : "";
        ro_fail_live("ExceptionMismatchError", act.label.c_str(), spfx + "outcome mismatch (original=" + exp.outcome + ", candidate=" + act.outcome + ")" + etag);
    }
    if (act.outcome != "returned") {
        if (exp.meta != act.meta) {
            std::string etag = !act.meta.empty() ? (" (cand_exc=" + act.meta + ")") : "";
            ro_fail_live("ExceptionMismatchError", act.label.c_str(), spfx + "exception family mismatch" + etag);
        }
        return;
    }
    if (exp.meta != act.meta) {
        std::string ptag;
        if ((exp.meta == "str" && act.meta == "cstr_null") || (exp.meta == "cstr_null" && act.meta == "str")) {
            ptag = std::string(" [ro_ptr original=") + (exp.meta == "cstr_null" ? "nullptr" : "string") + ", candidate=" + (act.meta == "cstr_null" ? "nullptr" : "string") + "]";
        }
        ro_fail_live("MetadataMismatchError", act.label.c_str(), spfx + "return metadata mismatch" + ptag);
    }
    if (!ro_values_match(act.meta, exp.val, act.val)) {
        std::string ptag;
        if (act.meta == "ptr_nonnull" && ((exp.val == "null") != (act.val == "null"))) {
            ptag = std::string(" [ro_ptr original=") + (exp.val == "null" ? "nullptr" : "pointer") + ", candidate=" + (act.val == "null" ? "nullptr" : "pointer") + "]";
        } else if (act.meta == "opt" && ((exp.val == "none") != (act.val == "none"))) {
            ptag = std::string(" [ro_ptr original=") + (exp.val == "none" ? "nullopt" : "optional") + ", candidate=" + (act.val == "none" ? "nullopt" : "optional") + "]";
        }
        ro_fail_live("ReturnMismatchError", act.label.c_str(), spfx + "return value mismatch" + ptag);
    }
    if (!exp.mut_sig.empty() || !act.mut_sig.empty()) {
        if (!ro_mut_matches(exp.mut_sig, act.mut_sig)) {
            ro_fail_live("MutationMismatchError", act.label.c_str(), spfx + "in-place argument/buffer mutation mismatch");
        }
    }
}

template <typename Fn, typename... Muts>
auto check(const char* label, Fn&& fn, const Muts&... muts) -> std::decay_t<decltype(fn())> {
    using R = std::decay_t<decltype(fn())>;
    std::string pre_mut = ro_join_muts(muts...);
    if constexpr (std::is_void<R>::value) {
        try {
            fn();
        } catch (const std::exception& e) {
            ro_handle_live_step({"call", label ? label : "", "threw", ro_std_exc_tag(e), "", ""});
            return;
        } catch (...) {
            ro_handle_live_step({"call", label ? label : "", "threw", "exception", "", ""});
            return;
        }
        std::string msig = ro_diff_mut_sig(pre_mut, ro_join_muts(muts...));
        ro_handle_live_step({"call", label ? label : "", "returned", "void", "", msig});
        return;
    } else {
        try {
            R res = fn();
            EncVal e = ro_encode(res);
            std::string msig = ro_diff_mut_sig(pre_mut, ro_join_muts(muts...));
            ro_handle_live_step({"call", label ? label : "", "returned", e.meta, e.val, msig});
            return res;
        } catch (const std::exception& e) {
            ro_handle_live_step({"call", label ? label : "", "threw", ro_std_exc_tag(e), "", ""});
            if constexpr (std::is_default_constructible<R>::value) return R{};
            std::abort();
        } catch (...) {
            ro_handle_live_step({"call", label ? label : "", "threw", "exception", "", ""});
            if constexpr (std::is_default_constructible<R>::value) return R{};
            std::abort();
        }
    }
}

template <typename T>
const T& state(const char* label, const T& val) {
    EncVal e = ro_encode(val);
    ro_handle_live_step({"state", label ? label : "", "returned", e.meta, e.val, ""});
    return val;
}

static constexpr std::size_t RO_DEFAULT_FUZZ_MAX_SEEDS = 256;
static constexpr double RO_DEFAULT_FUZZ_BUDGET_SECONDS = 1.5;
static constexpr std::size_t RO_MAX_FUZZ_BYTES = 262144;

template <typename Fn>
std::size_t fuzz(const char* label, std::size_t max_seeds, Fn&& fn) {
    std::size_t eff_n = max_seeds;
    if (eff_n == 0) {
        if (const char* es = std::getenv("NANOLIZE_REF_FUZZ_MAX_SEEDS")) {
            long long pv = std::atoll(es);
            if (pv > 0) eff_n = static_cast<std::size_t>(pv);
        }
        if (eff_n == 0) eff_n = RO_DEFAULT_FUZZ_MAX_SEEDS;
    }
    if (eff_n > 5000) eff_n = 5000;
    double budget_sec = RO_DEFAULT_FUZZ_BUDGET_SECONDS;
    if (const char* eb = std::getenv("NANOLIZE_REF_FUZZ_BUDGET_SECONDS")) {
        double pb = std::atof(eb);
        if (pb > 0.0) budget_sec = pb;
    }
    std::string base_lbl = label ? label : "fuzz";
    std::string hdr_lbl = "__fuzz_n__:" + base_lbl;
    std::string mode = ro_live_mode();
    if (mode == "passthrough") {
        std::size_t lim = eff_n < 8 ? eff_n : 8;
        for (std::size_t s = 0; s < lim; ++s) {
            std::string sl = base_lbl + "#seed=" + std::to_string(s);
            check(sl.c_str(), [&]() { Rng r(s); return fn(r); });
        }
        return lim;
    }
    if (mode == "record") {
        auto& steps = ro_live_steps();
        std::size_t hdr_idx = steps.size();
        steps.push_back({"state", hdr_lbl, "returned", "u64", "0", ""});
        auto t0 = std::chrono::steady_clock::now();
        std::size_t approx_bytes = 0;
        std::size_t count = 0;
        {
            struct RoFuzzBatchScope {
                RoFuzzBatchScope() { ++ro_fuzz_batch_depth(); }
                ~RoFuzzBatchScope() { --ro_fuzz_batch_depth(); }
            } batch_scope;
            for (std::size_t s = 0; s < eff_n; ++s) {
                std::size_t before_n = steps.size();
                std::string sl = base_lbl + "#seed=" + std::to_string(s);
                check(sl.c_str(), [&]() { Rng r(s); return fn(r); });
                ++count;
                for (std::size_t k = before_n; k < steps.size(); ++k) {
                    approx_bytes += steps[k].label.size() + steps[k].val.size() + steps[k].mut_sig.size() + 48;
                }
                double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                if (elapsed >= budget_sec || approx_bytes >= RO_MAX_FUZZ_BYTES) break;
            }
        }
        steps[hdr_idx].val = std::to_string(count);
        if (ro_fuzz_batch_depth() == 0) ro_flush_live();
        return count;
    }
    const auto& cached = ro_verify_steps_cache();
    std::size_t& cursor = ro_live_cursor();
    if (cursor >= cached.size()) {
        ro_fail_live("ReferenceMismatchError", hdr_lbl.c_str(), "fuzz step trace desynchronized");
    }
    const RoLiveStep& exp = cached[cursor++];
    if (exp.kind != "state" || exp.label != hdr_lbl) {
        ro_fail_live("ReferenceMismatchError", hdr_lbl.c_str(), "expected fuzz header step");
    }
    bool seeds_ok = false;
    std::vector<std::size_t> seeds = ro_parse_fuzz_seeds(exp.val, seeds_ok);
    if (!seeds_ok) {
        ro_fail_live("ReferenceMismatchError", hdr_lbl.c_str(), "invalid fuzz seed spec");
    }
    for (std::size_t s : seeds) {
        std::string sl = base_lbl + "#seed=" + std::to_string(s);
        check(sl.c_str(), [&]() { Rng r(s); return fn(r); });
    }
    return seeds.size();
}

template <typename Fn, typename = std::enable_if_t<!std::is_integral_v<std::decay_t<Fn>>>>
std::size_t fuzz(const char* label, Fn&& fn, std::size_t max_seeds = 0) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

template <typename Fn>
std::size_t sweep(const char* label, std::size_t max_seeds, Fn&& fn) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

template <typename Fn, typename = std::enable_if_t<!std::is_integral_v<std::decay_t<Fn>>>>
std::size_t sweep(const char* label, Fn&& fn, std::size_t max_seeds = 0) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

} // namespace ref_oracle
#endif
'''
)

CPP_SEALED_PREAMBLE_TEMPLATE = (
    r'''#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <csignal>
#include <exception>
#include <iomanip>
#include <iostream>
#include <map>
#include <new>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>
#if defined(__linux__) && defined(__GLIBC__)
#include <execinfo.h>
#include <unistd.h>
#endif

'''
    + SHARED_CPP_CORE
    + r'''
namespace ref_oracle {

struct RoSealedStep {
    const char* kind;
    const char* label;
    const char* outcome;
    const char* meta;
    const char* val;
    std::size_t val_len;
    const char* mut_sig;
    std::size_t mut_len;
};

static const RoSealedStep RO_SEALED_STEPS[] = {
__SEALED_CPP_STEPS__
};
static const std::size_t RO_SEALED_COUNT = __SEALED_CPP_COUNT__;

inline bool& ro_sealed_failed_flag() {
    static bool f = false;
    return f;
}

inline std::size_t& ro_cursor() {
    static std::size_t idx = 0;
    return idx;
}

[[noreturn]] inline void ro_fail(const char* err_kind, const char* label, const std::string& detail) {
    ro_sealed_failed_flag() = true;
    std::cerr << err_kind << " [" << (label ? label : "") << "]: " << detail << std::endl;
    std::_Exit(1);
}

struct RoSealedCompletionGuard {
    ~RoSealedCompletionGuard() {
        if (!ro_sealed_failed_flag() && std::uncaught_exceptions() == 0) {
            if (ro_cursor() != RO_SEALED_COUNT) {
                ro_sealed_failed_flag() = true;
                std::cerr << "ReferenceMismatchError [eof]: step trace truncated (expected "
                          << RO_SEALED_COUNT << " steps, executed " << ro_cursor() << ")" << std::endl;
                std::_Exit(1);
            }
        }
    }
};

static RoSealedCompletionGuard ro_sealed_completion_guard_inst;

inline void ro_verify_step(const char* kind, const char* label, const char* outcome, const std::string& meta, const std::string& val, const std::string& mut_sig = "") {
    std::size_t idx = ro_cursor()++;
    if (idx >= RO_SEALED_COUNT) {
        ro_fail("ReferenceMismatchError", label, "step trace desynchronized");
    }
    const RoSealedStep& exp = RO_SEALED_STEPS[idx];
    const std::string spfx = "[ro_step=" + std::to_string(idx) + "] ";
    std::string exp_val(exp.val ? exp.val : "", exp.val ? exp.val_len : 0);
    std::string exp_mut(exp.mut_sig ? exp.mut_sig : "", exp.mut_sig ? exp.mut_len : 0);
    if (std::string(exp.kind) != kind) {
        ro_fail("ReferenceMismatchError", label, (spfx + "step kind mismatch").c_str());
    }
    if (std::string(kind) == "state") {
        if (std::string(exp.label) != (label ? label : "")) {
            ro_fail("StateMismatchError", label, (spfx + "state label mismatch").c_str());
        }
        if (std::string(exp.meta) != meta) {
            ro_fail("MetadataMismatchError", label, (spfx + "state type mismatch").c_str());
        }
        if (!ro_values_match(meta, exp_val, val)) {
            ro_fail("StateMismatchError", label, (spfx + "state value mismatch").c_str());
        }
        return;
    }
    if (std::string(exp.label) != (label ? label : "")) {
        ro_fail("ReferenceMismatchError", label, (spfx + "call label mismatch").c_str());
    }
    if (std::string(exp.outcome) != outcome) {
        std::string etag = (std::string(outcome) == "threw" && !meta.empty()) ? (" (cand_exc=" + meta + ")") : "";
        ro_fail("ExceptionMismatchError", label, (spfx + "outcome mismatch (original=" + std::string(exp.outcome) + ", candidate=" + std::string(outcome) + ")" + etag).c_str());
    }
    if (std::string(outcome) != "returned") {
        if (std::string(exp.meta) != meta) {
            std::string etag = !meta.empty() ? (" (cand_exc=" + meta + ")") : "";
            ro_fail("ExceptionMismatchError", label, (spfx + "exception family mismatch" + etag).c_str());
        }
        return;
    }
    if (std::string(exp.meta) != meta) {
        std::string ptag;
        if ((std::string(exp.meta) == "str" && meta == "cstr_null") || (std::string(exp.meta) == "cstr_null" && meta == "str")) {
            ptag = std::string(" [ro_ptr original=") + (std::string(exp.meta) == "cstr_null" ? "nullptr" : "string") + ", candidate=" + (meta == "cstr_null" ? "nullptr" : "string") + "]";
        }
        ro_fail("MetadataMismatchError", label, (spfx + "return metadata mismatch" + ptag).c_str());
    }
    if (!ro_values_match(meta, exp_val, val)) {
        std::string ptag;
        if (meta == "ptr_nonnull" && ((exp_val == "null") != (val == "null"))) {
            ptag = std::string(" [ro_ptr original=") + (exp_val == "null" ? "nullptr" : "pointer") + ", candidate=" + (val == "null" ? "nullptr" : "pointer") + "]";
        } else if (meta == "opt" && ((exp_val == "none") != (val == "none"))) {
            ptag = std::string(" [ro_ptr original=") + (exp_val == "none" ? "nullopt" : "optional") + ", candidate=" + (val == "none" ? "nullopt" : "optional") + "]";
        }
        ro_fail("ReturnMismatchError", label, (spfx + "return value mismatch" + ptag).c_str());
    }
    if (!exp_mut.empty() || !mut_sig.empty()) {
        if (!ro_mut_matches(exp_mut, mut_sig)) {
            ro_fail("MutationMismatchError", label, (spfx + "in-place argument/buffer mutation mismatch").c_str());
        }
    }
}

template <typename Fn, typename... Muts>
auto check(const char* label, Fn&& fn, const Muts&... muts) -> std::decay_t<decltype(fn())> {
    using R = std::decay_t<decltype(fn())>;
    std::string pre_mut = ro_join_muts(muts...);
    if constexpr (std::is_void<R>::value) {
        try {
            fn();
        } catch (const std::exception& e) {
            ro_verify_step("call", label ? label : "", "threw", ro_std_exc_tag(e), "");
            return;
        } catch (...) {
            ro_verify_step("call", label ? label : "", "threw", "exception", "");
            return;
        }
        std::string msig = ro_diff_mut_sig(pre_mut, ro_join_muts(muts...));
        ro_verify_step("call", label ? label : "", "returned", "void", "", msig);
        return;
    } else {
        try {
            R res = fn();
            EncVal e = ro_encode(res);
            std::string msig = ro_diff_mut_sig(pre_mut, ro_join_muts(muts...));
            ro_verify_step("call", label ? label : "", "returned", e.meta, e.val, msig);
            return res;
        } catch (const std::exception& e) {
            ro_verify_step("call", label ? label : "", "threw", ro_std_exc_tag(e), "");
            if constexpr (std::is_default_constructible<R>::value) return R{};
            std::abort();
        } catch (...) {
            ro_verify_step("call", label ? label : "", "threw", "exception", "");
            if constexpr (std::is_default_constructible<R>::value) return R{};
            std::abort();
        }
    }
}

template <typename T>
const T& state(const char* label, const T& val) {
    EncVal e = ro_encode(val);
    ro_verify_step("state", label ? label : "", "returned", e.meta, e.val);
    return val;
}

template <typename Fn>
std::size_t fuzz(const char* label, std::size_t /*max_seeds*/, Fn&& fn) {
    std::string base_lbl = label ? label : "fuzz";
    std::string hdr_lbl = "__fuzz_n__:" + base_lbl;
    std::size_t idx = ro_cursor()++;
    if (idx >= RO_SEALED_COUNT) {
        ro_fail("ReferenceMismatchError", hdr_lbl.c_str(), "sealed fuzz step trace desynchronized");
    }
    const RoSealedStep& exp = RO_SEALED_STEPS[idx];
    if (std::string(exp.kind) != "state" || std::string(exp.label) != hdr_lbl) {
        ro_fail("ReferenceMismatchError", hdr_lbl.c_str(), "expected sealed fuzz header step");
    }
    std::string exp_val(exp.val ? exp.val : "", exp.val ? exp.val_len : 0);
    bool seeds_ok = false;
    std::vector<std::size_t> seeds = ro_parse_fuzz_seeds(exp_val, seeds_ok);
    if (!seeds_ok) {
        ro_fail("ReferenceMismatchError", hdr_lbl.c_str(), "invalid sealed fuzz seed spec");
    }
    for (std::size_t s : seeds) {
        std::string sl = base_lbl + "#seed=" + std::to_string(s);
        check(sl.c_str(), [&]() { Rng r(s); return fn(r); });
    }
    return seeds.size();
}

template <typename Fn, typename = std::enable_if_t<!std::is_integral_v<std::decay_t<Fn>>>>
std::size_t fuzz(const char* label, Fn&& fn, std::size_t max_seeds = 0) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

template <typename Fn>
std::size_t sweep(const char* label, std::size_t max_seeds, Fn&& fn) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

template <typename Fn, typename = std::enable_if_t<!std::is_integral_v<std::decay_t<Fn>>>>
std::size_t sweep(const char* label, Fn&& fn, std::size_t max_seeds = 0) {
    return fuzz(label, max_seeds, std::forward<Fn>(fn));
}

} // namespace ref_oracle
'''
)


# ===========================================================================
# 5. Unified Dispatcher & Standalone Compilers
# ===========================================================================

_NODE_REF_IMPORT_RE = re.compile(
    r"""^\s*import\s+([^;'"]+?)\s+from\s+['"](?:[^'"]*/)?ref_oracle\.mjs['"]\s*;?[ \t]*(?://[^\n]*)?$""",
    re.M,
)


def _strip_js_comments_fast(code: str, *, mask_literals: bool = False) -> str:
    out: list[str] = []
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        if c in ('"', "'", "`"):
            q = c
            out.append(c)
            i += 1
            while i < n:
                sc = code[i]
                if sc == "\\" and i + 1 < n:
                    if mask_literals:
                        out.append("  ")
                    else:
                        out.append(sc)
                        out.append(code[i + 1])
                    i += 2
                    continue
                i += 1
                if sc == q:
                    out.append(sc)
                    break
                out.append("\n" if (mask_literals and sc == "\n") else (" " if mask_literals else sc))
            continue
        if c == "/" and i + 1 < n and code[i + 1] == "/":
            i += 2
            while i < n and code[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and code[i + 1] == "*":
            i += 2
            while i + 1 < n and not (code[i] == "*" and code[i + 1] == "/"):
                if code[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _mask_c_comments_and_dquotes(code: str) -> str:
    """Strip ``//`` and ``/* */`` comments and blank out ``"..."`` string contents (safe for Rust lifetimes & C++ digit separators)."""
    out: list[str] = []
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        if c == '"':
            out.append('"')
            i += 1
            while i < n:
                sc = code[i]
                if sc == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                i += 1
                if sc == '"':
                    out.append('"')
                    break
                out.append("\n" if sc == "\n" else " ")
            continue
        if c == "/" and i + 1 < n and code[i + 1] == "/":
            i += 2
            while i < n and code[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and code[i + 1] == "*":
            i += 2
            while i + 1 < n and not (code[i] == "*" and code[i + 1] == "/"):
                if code[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


_NODE_ASSERT_EXPORT_NAMES = frozenset({"check", "checkAsync", "state", "fuzz", "fuzzAsync", "sweep", "sweepAsync"})


def uses_ref_oracle(language: str, test_code: str) -> bool:
    """Return True if ``test_code`` imports or references ``ref_oracle`` in ``language``."""
    if not isinstance(test_code, str) or not test_code.strip():
        return False
    if language == "node":
        cleaned = _strip_js_comments_fast(test_code)
        return bool(_NODE_REF_IMPORT_RE.search(cleaned))
    if language == "go":
        masked = _strip_js_comments_fast(test_code, mask_literals=True)
        return bool(re.search(r"\b(?:refOracle(?:Check|Call|State|Fuzz|Sweep)|newRefRng)\s*\(|\broRng\b", masked))
    if language == "rust":
        masked = _mask_c_comments_and_dquotes(test_code)
        return bool(
            re.search(r"\bmod\s+ref_oracle\s*;|\bref_oracle::(?:check|check_debug|state|fuzz|sweep|Rng)\b", masked)
        )
    if language == "cpp":
        no_comments = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", test_code)
        if re.search(r'#\s*include\s*["<]ref_oracle\.hpp[">]', no_comments):
            return True
        masked = _mask_c_comments_and_dquotes(test_code)
        return bool(re.search(r"\bref_oracle::(?:check|state|fuzz|sweep|Rng)\b", masked))
    if language == "swift":
        from . import differential_adapters
        masked = differential_adapters._mask_swift_source(test_code, mask_literals=True)
        return bool(re.search(r"\bRefOracle\s*\.\s*(?:check|state|fuzz|sweep|Rng)\b", masked))
    if language == "terraform":
        from . import differential_terraform
        return differential_terraform.uses_hcl_ref_oracle(test_code)
    return False


def uses_ref_oracle_fuzz(language: str, test_code: str) -> bool:
    """Return True if ``test_code`` invokes ``ref_oracle`` fuzz/sweep APIs in ``language``."""
    if not isinstance(test_code, str) or not test_code.strip():
        return False
    if not uses_ref_oracle(language, test_code):
        return False
    if language == "node":
        cleaned = _strip_js_comments_fast(test_code)
        ns_names: set[str] = set()
        fuzz_fns: set[str] = set()
        for m in _NODE_REF_IMPORT_RE.finditer(cleaned):
            spec = " ".join(m.group(1).strip().split())
            ns_m = re.match(r"^\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", spec)
            if ns_m:
                ns_names.add(ns_m.group(1))
                continue
            for raw_part in re.findall(r"\{([^}]*)\}", spec):
                for raw_item in raw_part.split(","):
                    item = " ".join(raw_item.strip().split())
                    if not item:
                        continue
                    m_as = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", item)
                    src_nm = m_as.group(1) if m_as else item
                    loc_nm = m_as.group(2) if m_as else item
                    if src_nm in {"fuzz", "fuzzAsync", "sweep", "sweepAsync"}:
                        fuzz_fns.add(loc_nm)
                    elif src_nm == "default":
                        ns_names.add(loc_nm)
            lead_m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)(?:\s*,|\Z)", spec)
            if lead_m:
                ns_names.add(lead_m.group(1))
        body = _strip_js_comments_fast(_NODE_REF_IMPORT_RE.sub("", cleaned), mask_literals=True)
        for fn in fuzz_fns:
            if re.search(rf"(?<![.\w$]){re.escape(fn)}\s*\(", body):
                return True
        for ns in ns_names:
            if re.search(rf"\b{re.escape(ns)}\s*\.\s*(?:fuzz|fuzzAsync|sweep|sweepAsync)\s*\(", body):
                return True
        return False
    if language == "go":
        masked = _strip_js_comments_fast(test_code, mask_literals=True)
        return bool(re.search(r"\brefOracle(?:Fuzz|Sweep)\s*\(", masked))
    if language == "rust":
        masked = _mask_c_comments_and_dquotes(test_code)
        if re.search(r"\bref_oracle::(?:fuzz|sweep)\s*\(", masked):
            return True
        if re.search(r"\buse\s+ref_oracle::(?:\*|\{[^}]*\b(?:fuzz|sweep)\b|(?:fuzz|sweep)\b)", masked):
            return bool(re.search(r"\b(?:fuzz|sweep)\s*\(", masked))
        return False
    if language == "cpp":
        masked = _mask_c_comments_and_dquotes(test_code)
        if re.search(r"\bref_oracle::(?:fuzz|sweep)\s*\(", masked):
            return True
        if re.search(r"\busing\s+(?:namespace\s+ref_oracle|ref_oracle::(?:fuzz|sweep))\b", masked):
            return bool(re.search(r"\b(?:fuzz|sweep)\s*\(", masked))
        return False
    if language == "swift":
        from . import differential_adapters
        masked = differential_adapters._mask_swift_source(test_code, mask_literals=True)
        return bool(re.search(r"\bRefOracle\s*\.\s*(?:fuzz|sweep)\s*\(", masked))
    return False


def has_ref_oracle_assertion(language: str, test_code: str, *, assume_imported: bool = False) -> bool:
    """Return True if ``test_code`` invokes a ``ref_oracle`` assertion API (not merely ``Rng``)."""
    if not isinstance(test_code, str) or not test_code.strip():
        return False
    if not assume_imported and not uses_ref_oracle(language, test_code):
        return False
    if language == "node":
        cleaned = _strip_js_comments_fast(test_code)
        ns_names: set[str] = set()
        fn_names: set[str] = set()

        def _collect_braced(brace_spec: str) -> None:
            inner = brace_spec.strip()[1:-1]
            for raw_item in inner.split(","):
                item = " ".join(raw_item.strip().split())
                if not item:
                    continue
                m_as = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", item)
                src_name = m_as.group(1) if m_as else item
                local_name = m_as.group(2) if m_as else item
                if src_name in _NODE_ASSERT_EXPORT_NAMES:
                    fn_names.add(local_name)
                elif src_name == "default":
                    ns_names.add(local_name)

        for m in _NODE_REF_IMPORT_RE.finditer(cleaned):
            spec = " ".join(m.group(1).strip().split())
            ns_m = re.match(r"^\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", spec)
            if ns_m:
                ns_names.add(ns_m.group(1))
                continue
            combo_m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s*,\s*(\{[\s\S]*\})$", spec)
            if combo_m:
                ns_names.add(combo_m.group(1))
                _collect_braced(combo_m.group(2))
                continue
            combo_ns_m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s*,\s*\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", spec)
            if combo_ns_m:
                ns_names.add(combo_ns_m.group(1))
                ns_names.add(combo_ns_m.group(2))
                continue
            if spec.startswith("{") and spec.endswith("}"):
                _collect_braced(spec)
                continue
            if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", spec):
                ns_names.add(spec)
        if not ns_names and not fn_names:
            return False
        body = _strip_js_comments_fast(_NODE_REF_IMPORT_RE.sub("", cleaned), mask_literals=True)
        for fn in fn_names:
            if re.search(rf"(?<![.\w$]){re.escape(fn)}\s*\(", body):
                return True
        for ns in ns_names:
            if re.search(rf"\b{re.escape(ns)}\s*\.\s*(?:check|checkAsync|state|fuzz|fuzzAsync|sweep|sweepAsync)\s*\(", body):
                return True
        return False
    if language == "go":
        masked = _strip_js_comments_fast(test_code, mask_literals=True)
        return bool(re.search(r"\brefOracle(?:Check|Call|State|Fuzz|Sweep)\s*\(", masked))
    if language == "rust":
        masked = _mask_c_comments_and_dquotes(test_code)
        if re.search(r"\bref_oracle::(?:check|check_debug|state|fuzz|sweep)\s*\(", masked):
            return True
        if re.search(
            r"\buse\s+ref_oracle::(?:\*|\{[^}]*\b(?:check|check_debug|state|fuzz|sweep)\b|(?:check|check_debug|state|fuzz|sweep)\b)",
            masked,
        ):
            return bool(re.search(r"\b(?:check|check_debug|state|fuzz|sweep)\s*\(", masked))
        return False
    if language == "cpp":
        masked = _mask_c_comments_and_dquotes(test_code)
        if re.search(r"\bref_oracle::(?:check|state|fuzz|sweep)\s*\(", masked):
            return True
        if re.search(r"\busing\s+(?:namespace\s+ref_oracle|ref_oracle::(?:check|state|fuzz|sweep))\b", masked):
            return bool(re.search(r"\b(?:check|state|fuzz|sweep)\s*\(", masked))
        return False
    if language == "swift":
        from . import differential_adapters
        masked = differential_adapters._mask_swift_source(test_code, mask_literals=True)
        return bool(re.search(r"\bRefOracle\s*\.\s*(?:check|state|fuzz|sweep)\s*\(", masked))
    if language == "terraform":
        from . import differential_terraform
        return differential_terraform.uses_hcl_ref_oracle(test_code)
    return False


def validate_snapshot_nonempty(snapshot: dict | None) -> bool:
    """Verify live Original recording captured >= 1 executed reference step."""
    if not isinstance(snapshot, dict):
        return False
    steps = snapshot.get("steps")
    return isinstance(steps, list) and len(steps) > 0


_FAILING_FUZZ_SEED_RE = re.compile(r"(?:\[fuzz seed=(-?\d+)\]|#seed=(-?\d+)(?!\d))")


def extract_failing_fuzz_seeds(text: str) -> list[int]:
    """Extract failing ``fuzz`` seed number(s) from failure output across all 5 languages."""
    if not isinstance(text, str) or "seed=" not in text:
        return []
    seen: list[int] = []
    for m in _FAILING_FUZZ_SEED_RE.finditer(text):
        raw_s = m.group(1) if m.group(1) is not None else m.group(2)
        if raw_s is None:
            continue
        try:
            val = int(raw_s)
        except ValueError:
            continue
        if val not in seen:
            seen.append(val)
    return seen


def pin_multilang_fuzz_snapshot(snapshot: dict | None, failing_seeds: list[int], *, mode: str = "single") -> dict | None:
    """Trim recorded non-failing ``fuzz`` seeds from a Node/Go/Rust/C++ reference snapshot.

    ``mode="single"`` keeps only the failing seed ``[K]``; ``mode="prefix"`` keeps ``0..K`` for
    stateful streaming targets where ``K`` depends on state accumulated by earlier seeds.
    Returns ``None`` if no ``fuzz`` block in ``snapshot`` can be shortened.
    """
    if not isinstance(snapshot, dict) or not failing_seeds or mode not in ("single", "prefix"):
        return None
    steps = snapshot.get("steps")
    if not isinstance(steps, list) or len(steps) <= 2:
        return None
    fail_set = set(failing_seeds)
    new_steps: list[dict] = []
    changed = False
    i, n = 0, len(steps)
    while i < n:
        st = steps[i]
        lbl = str(st.get("label") or "") if isinstance(st, dict) else ""
        if isinstance(st, dict) and st.get("kind") == "state" and lbl.startswith("__fuzz_n__:"):
            base_lbl = lbl[len("__fuzz_n__:"):]
            case_name = st.get("case", "")
            prefix_tag = f"{base_lbl}#seed="
            orig_seeds: list[int] = []
            if isinstance(st.get("seeds"), list):
                orig_seeds = [int(x) for x in st["seeds"]]
            else:
                raw_spec = str(st.get("tail") if "tail" in st else st.get("val", "")).strip()
                if raw_spec.startswith("@"):
                    orig_seeds = [int(p) for p in raw_spec[1:].split(",") if p.strip()]
                elif raw_spec.isdigit():
                    orig_seeds = list(range(int(raw_spec)))
            cur = i + 1
            by_seed: dict[int, list[dict]] = {}
            valid_children = len(orig_seeds) > 1
            if valid_children:
                for exp_s in orig_seeds:
                    end_lbl = f"{prefix_tag}{exp_s}"
                    k = cur
                    found_end = -1
                    while k < n and isinstance(steps[k], dict):
                        cst = steps[k]
                        if cst.get("case", "") != case_name:
                            break
                        if cst.get("kind") in ("call", "check") and cst.get("label") == end_lbl:
                            found_end = k
                            break
                        k += 1
                    if found_end < 0:
                        valid_children = False
                        break
                    by_seed[exp_s] = steps[cur : found_end + 1]
                    cur = found_end + 1
            j = cur
            hit_idx = next((idx for idx, sv in enumerate(orig_seeds) if sv in fail_set), None) if valid_children else None
            if hit_idx is not None and all(sv in by_seed for sv in orig_seeds):
                kept_seeds = [orig_seeds[hit_idx]] if mode == "single" else orig_seeds[: hit_idx + 1]
                if len(kept_seeds) < len(orig_seeds):
                    new_hdr = dict(st)
                    if "seeds" in new_hdr:
                        new_hdr["seeds"] = kept_seeds
                        if isinstance(new_hdr.get("val"), dict) and new_hdr["val"].get("k") == "num":
                            new_hdr["val"] = {"k": "num", "v": len(kept_seeds)}
                    else:
                        is_contiguous_zero = kept_seeds == list(range(len(kept_seeds)))
                        spec_str = str(len(kept_seeds)) if is_contiguous_zero else ("@" + ",".join(str(x) for x in kept_seeds))
                        if "tail" in new_hdr:
                            new_hdr["tail"] = spec_str
                            if isinstance(new_hdr.get("val"), dict) and new_hdr["val"].get("k") == "int":
                                new_hdr["val"] = {"k": "int", "v": len(kept_seeds)}
                        else:
                            new_hdr["val"] = spec_str
                    new_steps.append(new_hdr)
                    for ks in kept_seeds:
                        new_steps.extend(by_seed[ks])
                    changed = True
                    i = j
                    continue
        new_steps.append(st)
        i += 1
    if not changed:
        return None
    return {**snapshot, "steps": new_steps}


def _detect_go_pkg_in_dir(dpath: Path) -> str | None:
    for gf in sorted(dpath.glob("*.go")):
        if gf.name.endswith("_test.go"):
            continue
        try:
            txt = gf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*)\b", txt, re.M)
        if m:
            return m.group(1)
    return None


def write_live_oracle_files(
    language: str,
    copy_root: Path,
    *,
    probe_dir: Path | None = None,
    go_pkg_test: str | None = None,
    fuzz_max_seeds: int = 256,
    fuzz_budget_seconds: float = 1.5,
    swift_version: tuple[int, int, int] | None = None,
) -> list[Path]:
    """Materialize live ``ref_oracle`` helper file(s) inside an execution or generator workspace."""
    eff_seeds = max(1, min(int(fuzz_max_seeds), 5000))
    eff_budget = f"{max(0.05, float(fuzz_budget_seconds)):.4f}"
    written: list[Path] = []
    root = Path(copy_root)

    def _force_unlink_or_rmtree(p: Path) -> None:
        if not os.path.lexists(p):
            return
        parent_p = p.parent
        if parent_p.is_dir() and not parent_p.is_symlink() and not os.access(parent_p, os.W_OK):
            os.chmod(parent_p, 0o700)
        if p.is_symlink() or not p.is_dir():
            p.unlink()
        else:
            for cur_d, dirs, _files in os.walk(p, topdown=True, followlinks=False):
                os.chmod(cur_d, 0o700)
                for d in dirs:
                    dp = Path(cur_d) / d
                    if not dp.is_symlink() and dp.is_dir():
                        os.chmod(dp, 0o700)
            shutil.rmtree(p)
        if os.path.lexists(p):
            raise OSError(f"Failed to remove pre-existing scratch path: {p}")

    def _safe_write(target: Path, content: str) -> bool:
        try:
            if root.is_symlink():
                return False
            root_real = root.resolve(strict=True)
            target_abs = Path(os.path.abspath(target))
            root_abs = Path(os.path.abspath(root))
            try:
                rel_p = target_abs.relative_to(root_abs)
            except ValueError:
                rel_p = target_abs.relative_to(root_real)
            parts = rel_p.parts
            if not parts or any(
                not part
                or "\x00" in part
                or part in (".", "..")
                or os.sep in part
                or (os.altsep and os.altsep in part)
                for part in parts
            ):
                return False
            cur = root_real
            for part in parts[:-1]:
                cur = cur / part
                if cur.is_symlink() or (os.path.lexists(cur) and not cur.is_dir()):
                    _force_unlink_or_rmtree(cur)
                if not cur.exists():
                    cur.mkdir(mode=0o755)
                elif not os.access(cur, os.W_OK):
                    os.chmod(cur, 0o755)
                if cur.is_symlink() or not cur.is_dir():
                    return False
            leaf = cur / parts[-1]
            if os.path.lexists(leaf):
                _force_unlink_or_rmtree(leaf)
            open_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(leaf, open_flags, 0o644)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fp:
                    fd = -1
                    fp.write(content)
            finally:
                if fd >= 0:
                    os.close(fd)
            written.append(leaf)
            return True
        except (OSError, RuntimeError, ValueError):
            return False

    if language == "node":
        node_src = (
            NODE_LIVE_RUNTIME_SOURCE
            .replace("const RO_DEFAULT_FUZZ_MAX_SEEDS = 256;", f"const RO_DEFAULT_FUZZ_MAX_SEEDS = {eff_seeds};", 1)
            .replace("const RO_DEFAULT_FUZZ_BUDGET_SECONDS = 1.5;", f"const RO_DEFAULT_FUZZ_BUDGET_SECONDS = {eff_budget};", 1)
        )
        targets = [root / "ref_oracle.mjs"]
        if probe_dir is not None and Path(probe_dir) != root:
            targets.append(Path(probe_dir) / "ref_oracle.mjs")
        for t in targets:
            _safe_write(t, node_src)
    elif language == "go":
        if probe_dir is not None:
            tdir = Path(probe_dir)
            tdir.mkdir(parents=True, exist_ok=True)
            eff_pkg = go_pkg_test
            if not eff_pkg:
                detected = _detect_go_pkg_in_dir(tdir)
                eff_pkg = f"{detected}_test" if detected else "main_test"
            helper = tdir / "nanolize_ref_oracle_test.go"
            has_test_main = any(
                "func TestMain(" in p.read_text(encoding="utf-8", errors="replace")
                for p in tdir.glob("*_test.go")
                if p.name != "nanolize_ref_oracle_test.go"
            )
            src = (
                GO_LIVE_HELPER_TEMPLATE
                .replace("__PKG_TEST__", eff_pkg)
                .replace("__SHARED_GO_CORE__", SHARED_GO_CORE)
                .replace("const roDefaultFuzzMaxSeeds = 256", f"const roDefaultFuzzMaxSeeds = {eff_seeds}", 1)
                .replace("const roDefaultFuzzBudgetSeconds = 1.5", f"const roDefaultFuzzBudgetSeconds = {eff_budget}", 1)
            )
            if not has_test_main:
                src += (
                    "\nfunc TestMain(m *testing.M) {\n"
                    "\tcode := m.Run()\n"
                    "\tif code == 0 && roLiveMode() == \"verify\" {\n"
                    "\t\troMu.Lock()\n"
                    "\t\terrMsg := roCheckAllConsumedLocked()\n"
                    "\t\troMu.Unlock()\n"
                    "\t\tif errMsg != \"\" {\n"
                    "\t\t\tfmt.Fprintln(os.Stderr, errMsg)\n"
                    "\t\t\tos.Exit(1)\n"
                    "\t\t}\n"
                    "\t}\n"
                    "\tos.Exit(code)\n"
                    "}\n"
                )
            _safe_write(helper, src)
        else:
            skip_dirs = {".git", "vendor", "testdata", "node_modules", ".nanolize_diff_probe"}
            for cur_root, dirs, files in os.walk(root, followlinks=False):
                dirs[:] = [
                    d for d in sorted(dirs)
                    if d not in skip_dirs and not d.startswith(".") and not (Path(cur_root) / d).is_symlink()
                ]
                if not any(f.endswith(".go") and not f.endswith("_test.go") for f in files):
                    continue
                dpath = Path(cur_root)
                detected = _detect_go_pkg_in_dir(dpath)
                if not detected:
                    continue
                eff_pkg = go_pkg_test if (go_pkg_test and dpath == root) else f"{detected}_test"
                helper = dpath / "nanolize_ref_oracle_test.go"
                has_test_main = any(
                    not p.is_symlink() and "func TestMain(" in p.read_text(encoding="utf-8", errors="replace")
                    for p in dpath.glob("*_test.go")
                    if p.name != "nanolize_ref_oracle_test.go"
                )
                src = (
                    GO_LIVE_HELPER_TEMPLATE
                    .replace("__PKG_TEST__", eff_pkg)
                    .replace("__SHARED_GO_CORE__", SHARED_GO_CORE)
                    .replace("const roDefaultFuzzMaxSeeds = 256", f"const roDefaultFuzzMaxSeeds = {eff_seeds}", 1)
                    .replace("const roDefaultFuzzBudgetSeconds = 1.5", f"const roDefaultFuzzBudgetSeconds = {eff_budget}", 1)
                )
                if not has_test_main:
                    src += (
                        "\nfunc TestMain(m *testing.M) {\n"
                        "\tcode := m.Run()\n"
                        "\tif code == 0 && roLiveMode() == \"verify\" {\n"
                        "\t\troMu.Lock()\n"
                        "\t\terrMsg := roCheckAllConsumedLocked()\n"
                        "\t\troMu.Unlock()\n"
                        "\t\tif errMsg != \"\" {\n"
                        "\t\t\tfmt.Fprintln(os.Stderr, errMsg)\n"
                        "\t\t\tos.Exit(1)\n"
                        "\t\t}\n"
                        "\t}\n"
                        "\tos.Exit(code)\n"
                        "}\n"
                    )
                _safe_write(helper, src)
    elif language == "rust":
        rust_src = (
            RUST_LIVE_MODULE_SOURCE
            .replace("const RO_DEFAULT_FUZZ_MAX_SEEDS: usize = 256;", f"const RO_DEFAULT_FUZZ_MAX_SEEDS: usize = {eff_seeds};", 1)
            .replace("const RO_DEFAULT_FUZZ_BUDGET_SECONDS: f64 = 1.5;", f"const RO_DEFAULT_FUZZ_BUDGET_SECONDS: f64 = {eff_budget};", 1)
        )
        tdir = Path(probe_dir) if probe_dir is not None else (root / "tests")
        _safe_write(tdir / "ref_oracle" / "mod.rs", rust_src)
    elif language == "cpp":
        cpp_src = (
            CPP_LIVE_HEADER_SOURCE
            .replace("RO_DEFAULT_FUZZ_MAX_SEEDS = 256;", f"RO_DEFAULT_FUZZ_MAX_SEEDS = {eff_seeds};", 1)
            .replace("RO_DEFAULT_FUZZ_BUDGET_SECONDS = 1.5;", f"RO_DEFAULT_FUZZ_BUDGET_SECONDS = {eff_budget};", 1)
        )
        targets = [root / "ref_oracle.hpp"]
        if probe_dir is not None and Path(probe_dir) != root:
            targets.append(Path(probe_dir) / "ref_oracle.hpp")
        for t in targets:
            _safe_write(t, cpp_src)
    elif language == "swift":
        swift_src = (
            SWIFT_LIVE_ORACLE_SOURCE
            .replace("let RO_DEFAULT_FUZZ_MAX_SEEDS: Int = 256", f"let RO_DEFAULT_FUZZ_MAX_SEEDS: Int = {eff_seeds}", 1)
            .replace("let RO_DEFAULT_FUZZ_BUDGET_SECONDS: Double = 1.5", f"let RO_DEFAULT_FUZZ_BUDGET_SECONDS: Double = {eff_budget}", 1)
        )
        if probe_dir is not None:
            _safe_write(Path(probe_dir) / "NanolizeRefOracle.swift", swift_src)
        else:
            existing_h = root / ".nanolize_diff_harness"
            existing_p = existing_h / "Tests" / "DiffProbeTests"
            if (
                not existing_h.is_symlink()
                and not (existing_h / "Tests").is_symlink()
                and existing_p.is_dir()
                and not existing_p.is_symlink()
            ):
                _safe_write(existing_p / "NanolizeRefOracle.swift", swift_src)
            else:
                from . import differential_adapters
                h_dir, _ = differential_adapters._prepare_swift_harness(root, swift_version=swift_version)
                if h_dir is not None:
                    _safe_write(h_dir / "Tests" / "DiffProbeTests" / "NanolizeRefOracle.swift", swift_src)
    elif language == "terraform":
        from . import differential_terraform
        target_f = (Path(probe_dir) if probe_dir is not None else root) / "ref_oracle_tf.py"
        _safe_write(target_f, differential_terraform.LIVE_TF_ORACLE_HELPER_SOURCE)
    return written


def _c_string_literal_with_len(s: str) -> tuple[str, int]:
    raw_bytes = s.encode("utf-8", errors="surrogatepass")
    out = ['"']
    for b in raw_bytes:
        if b == 0x22:
            out.append('\\"')
        elif b == 0x5C:
            out.append("\\\\")
        elif b == 0x0A:
            out.append("\\n")
        elif b == 0x0D:
            out.append("\\r")
        elif b == 0x09:
            out.append("\\t")
        elif 0x20 <= b <= 0x7E:
            out.append(chr(b))
        else:
            out.append(f"\\{b:03o}")
    out.append('"')
    return "".join(out), len(raw_bytes)


def _c_string_literal(s: str) -> str:
    lit, _ = _c_string_literal_with_len(s)
    return lit


def _rust_string_literal(s: str) -> str:
    out = ['"']
    for ch in s:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 0x20:
            out.append(f"\\u{{{ord(ch):04x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def compile_standalone_test(language: str, test_code: str, snapshot: dict) -> str:
    """Compile a live ``ref_oracle`` test + recorded Original snapshot into a zero-dep standalone test."""
    steps = list(snapshot.get("steps") or [])
    if language == "node":
        return _compile_standalone_node(test_code, steps)
    if language == "go":
        return _compile_standalone_go(test_code, snapshot)
    if language == "rust":
        return _compile_standalone_rust(test_code, steps)
    if language == "cpp":
        return _compile_standalone_cpp(test_code, steps)
    if language == "swift":
        return _compile_standalone_swift(test_code, steps)
    if language == "terraform":
        from . import differential_terraform
        return differential_terraform.compile_standalone_hcl_test(test_code, snapshot)
    raise ValueError(f"Unsupported multilang ref_oracle compile language: {language!r}")


def _convert_js_named_imports(brace_spec: str) -> str:
    inner = brace_spec.strip()[1:-1]
    parts: list[str] = []
    for raw_item in inner.split(","):
        item = " ".join(raw_item.strip().split())
        if not item:
            continue
        m_as = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", item)
        if m_as:
            parts.append(f"{m_as.group(1)}: {m_as.group(2)}")
        else:
            parts.append(item)
    return "{ " + ", ".join(parts) + " }"


def _compile_standalone_node(test_code: str, steps: list[dict]) -> str:
    bindings: list[str] = []

    def _repl(m: re.Match) -> str:
        spec = " ".join(m.group(1).strip().split())
        ns_m = re.match(r"^\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", spec)
        if ns_m:
            bindings.append(f"const {ns_m.group(1)} = roOracleInst;")
            return ""
        combo_m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s*,\s*(\{[\s\S]*\})$", spec)
        if combo_m:
            bindings.append(f"const {combo_m.group(1)} = roOracleInst;")
            bindings.append(f"const {_convert_js_named_imports(combo_m.group(2))} = roOracleInst;")
            return ""
        combo_ns_m = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s*,\s*\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", spec)
        if combo_ns_m:
            bindings.append(f"const {combo_ns_m.group(1)} = roOracleInst;")
            bindings.append(f"const {combo_ns_m.group(2)} = roOracleInst;")
            return ""
        if spec.startswith("{") and spec.endswith("}"):
            bindings.append(f"const {_convert_js_named_imports(spec)} = roOracleInst;")
            return ""
        if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", spec):
            bindings.append(f"const {spec} = roOracleInst;")
            return ""
        return ""

    stripped_body = _NODE_REF_IMPORT_RE.sub(_repl, test_code)
    stripped_body = re.sub(
        r"""((?:from\s+|import\s*\(\s*|require\s*\(\s*)['"])\./(?!(?:ref_oracle|_ro_)[A-Za-z0-9_.-]*['"])""",
        r"\1../",
        stripped_body,
    )
    if not bindings:
        bindings.append("const ref_oracle = roOracleInst;")
    steps_json = json.dumps(steps, ensure_ascii=False, separators=(",", ":"))
    preamble = (
        'import roAssert from "node:assert/strict";\n'
        'import { after as roAfterHook } from "node:test";\n'
        + SHARED_NODE_CORE
        + NODE_SEALED_RUNTIME_SUFFIX
        + f"\nconst roOracleInst = roMakeSealed({steps_json});\n"
        + "\n".join(bindings)
        + "\n"
    )
    return preamble + "\n" + stripped_body.lstrip()


_GO_SEALED_SYMBOLS = (
    "roVal", "roMut", "roStep", "roRng", "newRefRng", "roParseFuzzSeeds",
    "roFnv1aGo", "roEncFloat", "roEncode", "roEncodeRV",
    "roAsFloat", "roCompare", "roEqExact", "roApproxEq", "roCheckStepMatch",
    "roSealedMu", "roSealedOnce", "roSealedHasCase", "roSealedBuckets", "roSealedCursors",
    "roSealedBound", "roSealedRawJSON", "roEnsureSealedInitLocked", "roBindTest",
    "roVerifySealed", "refOracleCheck", "refOracleCall", "refOracleState", "refOracleFuzz", "refOracleSweep",
)


def _compile_standalone_go(test_code: str, snapshot: dict) -> str:
    needed = {"encoding/json", "fmt", "math", "reflect", "runtime", "sort", "strconv", "strings", "sync", "testing"}
    existing_specs: list[str] = []

    def _collect_single(m: re.Match) -> str:
        existing_specs.append(m.group(1).strip())
        return ""

    def _collect_block(m: re.Match) -> str:
        for ln in m.group(1).splitlines():
            s = ln.strip()
            if s and not s.startswith("//"):
                existing_specs.append(s)
        return ""

    pkg_m = re.search(r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*)\b", test_code, re.M)
    if not pkg_m:
        raise ValueError("Go test missing package clause")
    after_pkg = test_code[pkg_m.end():]
    after_pkg = re.sub(r"^\s*import\s*\((.*?)\)", _collect_block, after_pkg, flags=re.M | re.S)
    after_pkg = re.sub(r'^\s*import\s+((?:[A-Za-z0-9_.]+\s+)?["`][^"`\n]+["`])\s*$', _collect_single, after_pkg, flags=re.M)

    seen_paths: set[str] = set()
    merged_lines: list[str] = []
    for spec in existing_specs:
        pm = re.search(r'["`]([^"`]+)["`]', spec)
        if pm:
            seen_paths.add(pm.group(1))
        merged_lines.append(f"\t{spec}")
    for req in sorted(needed):
        if req not in seen_paths:
            merged_lines.append(f'\t"{req}"')

    raw_json = json.dumps({"steps": snapshot.get("steps") or []}, ensure_ascii=False, separators=(",", ":"))
    uid = hashlib.sha256((test_code + "\x00" + raw_json).encode("utf-8", errors="replace")).hexdigest()[:8]
    go_json_lit = json.dumps(raw_json, ensure_ascii=False)
    sealed_suffix = GO_SEALED_SUFFIX_TEMPLATE.replace("__SHARED_GO_CORE__", SHARED_GO_CORE)
    # Namespace package-level helper symbols by file digest BEFORE embedding __SEALED_JSON_LITERAL__
    # so recorded JSON strings containing words like "roVal" are never altered.
    for sym in _GO_SEALED_SYMBOLS:
        pat = re.compile(rf"\b{re.escape(sym)}\b")
        sealed_suffix = pat.sub(f"{sym}_{uid}", sealed_suffix)
        if sym in ("refOracleCheck", "refOracleCall", "refOracleState", "refOracleFuzz", "refOracleSweep", "newRefRng", "roRng"):
            after_pkg = pat.sub(f"{sym}_{uid}", after_pkg)
    sealed_suffix = sealed_suffix.replace("__SEALED_JSON_LITERAL__", go_json_lit)
    after_pkg = re.sub(
        r"(\bfunc\s+Test[A-Za-z0-9_]*\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s+\*testing\.T\s*\)\s*\{)",
        rf"\1 roBindTest_{uid}(\2);",
        after_pkg,
    )
    return (
        f"package {pkg_m.group(1)}\n\nimport (\n"
        + "\n".join(merged_lines)
        + "\n)\n\n"
        + after_pkg.strip()
        + "\n\n"
        + sealed_suffix.lstrip()
    )


RUST_COMPLETION_TEST_SNIPPET = "\n\n#[test]\nfn zzzzzz_ro_verify_complete() {\n    ref_oracle::verify_complete();\n}\n"


def _compile_standalone_rust(test_code: str, steps: list[dict]) -> str:
    cleaned = re.sub(r"^\s*mod\s+ref_oracle\s*;\s*$", "", test_code, flags=re.M)
    rows: list[str] = []
    for st in steps:
        rows.append(
            "        RoSealedStep { "
            f"kind: {_rust_string_literal(str(st.get('kind', '')))}, "
            f"label: {_rust_string_literal(str(st.get('label', '')))}, "
            f"outcome: {_rust_string_literal(str(st.get('outcome', '')))}, "
            f"meta: {_rust_string_literal(str(st.get('meta', '')))}, "
            f"val: {_rust_string_literal(str(st.get('val', '')))} "
            "},"
        )
    mod_src = RUST_SEALED_MODULE_TEMPLATE.replace("__SEALED_RUST_STEPS__", "\n".join(rows))
    return mod_src + "\n" + cleaned.lstrip() + RUST_COMPLETION_TEST_SNIPPET


def _compile_standalone_cpp(test_code: str, steps: list[dict]) -> str:
    cleaned = re.sub(r'^\s*#\s*include\s*["<]ref_oracle\.hpp[">]\s*$', "", test_code, flags=re.M)
    rows: list[str] = []
    for st in steps:
        v_lit, v_len = _c_string_literal_with_len(str(st.get("val", "")))
        m_lit, m_len = _c_string_literal_with_len(str(st.get("mut", "")))
        rows.append(
            "    {"
            f"{_c_string_literal(str(st.get('kind', '')))}, "
            f"{_c_string_literal(str(st.get('label', '')))}, "
            f"{_c_string_literal(str(st.get('outcome', '')))}, "
            f"{_c_string_literal(str(st.get('meta', '')))}, "
            f"{v_lit}, {v_len}ULL, "
            f"{m_lit}, {m_len}ULL"
            "},"
        )
    if not rows:
        rows.append('    {"", "", "", "", "", 0ULL, "", 0ULL},')
    preamble = (
        CPP_SEALED_PREAMBLE_TEMPLATE
        .replace("__SEALED_CPP_STEPS__", "\n".join(rows))
        .replace("__SEALED_CPP_COUNT__", str(len(steps)))
    )
    return preamble + "\n" + cleaned.lstrip()


# ===========================================================================
# 5. Swift Reference Execution Oracle (NanolizeRefOracle.swift)
# ===========================================================================

SHARED_SWIFT_CORE = r'''import Foundation
import XCTest

fileprivate let roDefaultFuzzMaxSeedsValue: Int = {
    if let raw = ProcessInfo.processInfo.environment["NANOLIZE_REF_FUZZ_MAX_SEEDS"],
       let n = Int(raw), n > 0 {
        return min(n, 5000)
    }
    return RO_DEFAULT_FUZZ_MAX_SEEDS
}()

fileprivate let roDefaultFuzzBudgetValue: Double = {
    if let raw = ProcessInfo.processInfo.environment["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"],
       let d = Double(raw), d >= 0.05 {
        return d
    }
    return RO_DEFAULT_FUZZ_BUDGET_SECONDS
}()

fileprivate func roJsonQuote(_ s: String) -> String {
    var out = "\""
    for scalar in s.unicodeScalars {
        switch scalar.value {
        case 0x22: out += "\\\""
        case 0x5C: out += "\\\\"
        case 0x0A: out += "\\n"
        case 0x0D: out += "\\r"
        case 0x09: out += "\\t"
        case 0x00..<0x20:
            out += String(format: "\\u%04x", scalar.value)
        default:
            out.unicodeScalars.append(scalar)
        }
    }
    out += "\""
    return out
}

fileprivate func roNormTypeName(_ raw: String) -> String {
    var s = raw
    if let regex = try? NSRegularExpression(pattern: "\\b[A-Za-z_][A-Za-z0-9_]*\\.") {
        let range = NSRange(s.startIndex..<s.endIndex, in: s)
        s = regex.stringByReplacingMatches(in: s, options: [], range: range, withTemplate: "")
    }
    return s.replacingOccurrences(of: " ", with: "")
}

fileprivate func roStripHexPointers(_ raw: String) -> String {
    guard let regex = try? NSRegularExpression(pattern: "0x[0-9a-fA-F]{6,}") else {
        return raw
    }
    let range = NSRange(raw.startIndex..<raw.endIndex, in: raw)
    return regex.stringByReplacingMatches(in: raw, options: [], range: range, withTemplate: "0xPTR")
}

fileprivate func roEncDouble(_ d: Double) -> String {
    if d.isNaN { return "f64:nan" }
    if d.isInfinite { return d > 0 ? "f64:+inf" : "f64:-inf" }
    if d == 0.0 && d.sign == .minus { return "f64:-0.0" }
    return String(format: "f64:%.15g", d)
}

fileprivate func roEncodeAny(_ value: Any, depth: Int = 0) -> String {
    if depth >= 8 { return "<max_depth>" }
    if let b = value as? Bool { return b ? "bool:true" : "bool:false" }
    if let i = value as? Int { return "int:\(i)" }
    if let i = value as? Int64 { return "int:\(i)" }
    if let i = value as? Int32 { return "int:\(i)" }
    if let i = value as? Int16 { return "int:\(i)" }
    if let i = value as? Int8 { return "int:\(i)" }
    if let u = value as? UInt { return "uint:\(u)" }
    if let u = value as? UInt64 { return "uint:\(u)" }
    if let u = value as? UInt32 { return "uint:\(u)" }
    if let u = value as? UInt16 { return "uint:\(u)" }
    if let u = value as? UInt8 { return "uint:\(u)" }
    if let d = value as? Double { return roEncDouble(d) }
    if let f = value as? Float { return roEncDouble(Double(f)) }
    if let s = value as? String { return "str:" + roJsonQuote(s) }
    if let ss = value as? Substring { return "str:" + roJsonQuote(String(ss)) }
    if let ch = value as? Character { return "str:" + roJsonQuote(String(ch)) }
    if let data = value as? Data {
        let prefixLen = min(data.count, 2048)
        var hex = ""
        hex.reserveCapacity(prefixLen * 2)
        for byte in data.prefix(prefixLen) {
            hex += String(format: "%02x", byte)
        }
        if data.count <= prefixLen {
            return "data:\(data.count):\(hex)"
        }
        var fnv: UInt64 = 14695981039346656037
        for byte in data.dropFirst(prefixLen) {
            fnv ^= UInt64(byte)
            fnv &*= 1099511628211
        }
        return "data:\(data.count):\(hex):\(String(format: "%016llx", fnv))"
    }
    if let url = value as? URL { return "url:" + roJsonQuote(url.absoluteString) }
    if let uuid = value as? UUID { return "uuid:" + uuid.uuidString.lowercased() }
    if let dec = value as? Decimal { return "dec:" + NSDecimalNumber(decimal: dec).stringValue }

    let mirror = Mirror(reflecting: value)
    if let style = mirror.displayStyle {
        switch style {
        case .optional:
            if let child = mirror.children.first {
                return "opt(" + roEncodeAny(child.value, depth: depth + 1) + ")"
            }
            return "nil"
        case .collection:
            let parts = mirror.children.map { roEncodeAny($0.value, depth: depth + 1) }
            return "list[" + parts.joined(separator: ",") + "]"
        case .set:
            let parts = mirror.children.map { roEncodeAny($0.value, depth: depth + 1) }.sorted()
            return "set{" + parts.joined(separator: ",") + "}"
        case .dictionary:
            var pairs: [String] = []
            for entry in mirror.children {
                let em = Mirror(reflecting: entry.value)
                let elems = Array(em.children)
                if elems.count == 2 {
                    let k = roEncodeAny(elems[0].value, depth: depth + 1)
                    let v = roEncodeAny(elems[1].value, depth: depth + 1)
                    pairs.append(k + "=>" + v)
                } else {
                    pairs.append(roEncodeAny(entry.value, depth: depth + 1))
                }
            }
            pairs.sort()
            return "dict{" + pairs.joined(separator: ",") + "}"
        case .tuple:
            let parts = mirror.children.map { ($0.label ?? "_") + ":" + roEncodeAny($0.value, depth: depth + 1) }
            return "tuple(" + parts.joined(separator: ",") + ")"
        case .enum:
            if mirror.children.isEmpty {
                return "enum:" + roStripHexPointers(String(describing: value))
            }
            let firstChild = mirror.children.first!
            let caseLabel = firstChild.label ?? roNormTypeName(String(describing: type(of: value)))
            let payloadStr = roEncodeAny(firstChild.value, depth: depth + 1)
            return "enum:" + caseLabel + "(" + payloadStr + ")"
        case .struct, .class:
            if !mirror.children.isEmpty {
                let tname = roNormTypeName(String(describing: type(of: value)))
                let allChildren = Array(mirror.children)
                let visible = allChildren.filter { ch in
                    guard let lbl = ch.label else { return true }
                    return !lbl.hasPrefix("_") && !lbl.hasPrefix("$")
                }
                let chosen = visible.isEmpty ? allChildren : visible
                let fields = chosen.map { ($0.label ?? "_") + ":" + roEncodeAny($0.value, depth: depth + 1) }
                return "obj:" + tname + "{" + fields.joined(separator: ",") + "}"
            }
        @unknown default:
            break
        }
    }
    return "desc:" + roStripHexPointers(String(describing: value))
}

fileprivate func roEncodeError(_ error: any Error) -> String {
    let tname = roNormTypeName(String(describing: type(of: error)))
    let mirror = Mirror(reflecting: error)
    if mirror.displayStyle == .enum {
        if mirror.children.isEmpty {
            let caseName = roStripHexPointers(String(describing: error))
            return "err:\(tname).\(caseName)"
        }
        let firstChild = mirror.children.first!
        let caseName = firstChild.label ?? "case"
        let payload = roEncodeAny(firstChild.value, depth: 1)
        return "err:\(tname).\(caseName)(\(payload))"
    }
    if tname == "NSError" || tname.contains("ObjCError") {
        let ns = error as NSError
        return "err:NSError(\(ns.domain)#\(ns.code))"
    }
    return "err:" + tname
}

fileprivate func roIsCollectionEncoding(_ s: String) -> Bool {
    return s.hasPrefix("list[") || s.hasPrefix("set{") || s.hasPrefix("dict{")
}

fileprivate func roMetaCompatible(_ expMeta: String, _ actMeta: String, _ expVal: String, _ actVal: String) -> Bool {
    if expMeta.isEmpty || expMeta == actMeta { return true }
    if roIsCollectionEncoding(expVal) && roIsCollectionEncoding(actVal) {
        return expVal.prefix(4) == actVal.prefix(4)
    }
    return false
}

fileprivate func roSplitTopItems(_ inner: String) -> [String] {
    if inner.isEmpty { return [] }
    var items: [String] = []
    var start = inner.startIndex
    var i = start
    var depth = 0
    var inStr = false
    var esc = false
    while i < inner.endIndex {
        let ch = inner[i]
        if inStr {
            if esc {
                esc = false
            } else if ch == #"\"# {
                esc = true
            } else if ch == #"""# {
                inStr = false
            }
        } else {
            if ch == #"""# {
                inStr = true
            } else if ch == "(" || ch == "[" || ch == "{" {
                depth += 1
            } else if ch == ")" || ch == "]" || ch == "}" {
                depth = max(0, depth - 1)
            } else if ch == "," && depth == 0 {
                items.append(String(inner[start..<i]))
                start = inner.index(after: i)
            }
        }
        i = inner.index(after: i)
    }
    items.append(String(inner[start..<inner.endIndex]))
    return items
}

fileprivate func roSplitFirstOutsideQuotes(_ s: String, sep: String) -> (String, String)? {
    var i = s.startIndex
    var depth = 0
    var inStr = false
    var esc = false
    while i < s.endIndex {
        let ch = s[i]
        if inStr {
            if esc {
                esc = false
            } else if ch == #"\"# {
                esc = true
            } else if ch == #"""# {
                inStr = false
            }
        } else {
            if depth == 0 && s[i...].hasPrefix(sep) {
                let rhsStart = s.index(i, offsetBy: sep.count)
                return (String(s[..<i]), String(s[rhsStart...]))
            } else if ch == #"""# {
                inStr = true
            } else if ch == "(" || ch == "[" || ch == "{" {
                depth += 1
            } else if ch == ")" || ch == "]" || ch == "}" {
                depth = max(0, depth - 1)
            }
        }
        i = s.index(after: i)
    }
    return nil
}

fileprivate func roValuesMatch(_ exp: String, _ act: String) -> Bool {
    if exp == act { return true }
    if exp.hasPrefix("str:") || act.hasPrefix("str:") { return false }
    if exp.hasPrefix("f64:") && act.hasPrefix("f64:") {
        let s1 = String(exp.dropFirst(4))
        let s2 = String(act.dropFirst(4))
        if s1 == s2 { return true }
        if s1 == "nan" || s2 == "nan" || s1.contains("inf") || s2.contains("inf") {
            return false
        }
        guard let d1 = Double(s1), let d2 = Double(s2) else { return false }
        if d1 == 0.0 && d2 == 0.0 {
            return d1.sign == d2.sign
        }
        if (s1 == "-0.0" && d2 != 0.0) || (s2 == "-0.0" && d1 != 0.0) {
            let tol0 = 1e-6 + 1e-5 * max(abs(d1), abs(d2))
            return abs(d1 - d2) <= tol0 && d1.sign == d2.sign
        }
        let tol = 1e-6 + 1e-5 * max(abs(d1), abs(d2))
        return abs(d1 - d2) <= tol
    }
    for (pref, suf) in [("opt(", ")"), ("list[", "]"), ("set{", "}")] {
        if exp.hasPrefix(pref) && exp.hasSuffix(suf) && act.hasPrefix(pref) && act.hasSuffix(suf) {
            let i1 = String(exp.dropFirst(pref.count).dropLast(suf.count))
            let i2 = String(act.dropFirst(pref.count).dropLast(suf.count))
            let p1 = roSplitTopItems(i1)
            let p2 = roSplitTopItems(i2)
            guard p1.count == p2.count else { return false }
            for (e1, e2) in zip(p1, p2) {
                if !roValuesMatch(e1, e2) { return false }
            }
            return true
        }
    }
    if exp.hasPrefix("dict{") && exp.hasSuffix("}") && act.hasPrefix("dict{") && act.hasSuffix("}") {
        let p1 = roSplitTopItems(String(exp.dropFirst(5).dropLast(1)))
        let p2 = roSplitTopItems(String(act.dropFirst(5).dropLast(1)))
        guard p1.count == p2.count else { return false }
        for (e1, e2) in zip(p1, p2) {
            if let (k1, v1) = roSplitFirstOutsideQuotes(e1, sep: "=>"),
               let (k2, v2) = roSplitFirstOutsideQuotes(e2, sep: "=>") {
                if !roValuesMatch(k1, k2) || !roValuesMatch(v1, v2) { return false }
            } else if !roValuesMatch(e1, e2) {
                return false
            }
        }
        return true
    }
    if exp.hasPrefix("tuple(") && exp.hasSuffix(")") && act.hasPrefix("tuple(") && act.hasSuffix(")") {
        let p1 = roSplitTopItems(String(exp.dropFirst(6).dropLast(1)))
        let p2 = roSplitTopItems(String(act.dropFirst(6).dropLast(1)))
        guard p1.count == p2.count else { return false }
        for (e1, e2) in zip(p1, p2) {
            guard let (l1, v1) = roSplitFirstOutsideQuotes(e1, sep: ":"),
                  let (l2, v2) = roSplitFirstOutsideQuotes(e2, sep: ":"),
                  l1 == l2, roValuesMatch(v1, v2) else { return false }
        }
        return true
    }
    if exp.hasPrefix("enum:") && exp.hasSuffix(")") && act.hasPrefix("enum:") && act.hasSuffix(")") {
        guard let (h1, b1) = roSplitFirstOutsideQuotes(String(exp.dropLast(1)), sep: "("),
              let (h2, b2) = roSplitFirstOutsideQuotes(String(act.dropLast(1)), sep: "("),
              h1 == h2 else { return false }
        return roValuesMatch(b1, b2)
    }
    if exp.hasPrefix("err:") && exp.hasSuffix(")") && act.hasPrefix("err:") && act.hasSuffix(")") {
        guard let (h1, b1) = roSplitFirstOutsideQuotes(String(exp.dropLast(1)), sep: "("),
              let (h2, b2) = roSplitFirstOutsideQuotes(String(act.dropLast(1)), sep: "("),
              h1 == h2 else { return false }
        return roValuesMatch(b1, b2)
    }
    if exp.hasPrefix("obj:") && exp.hasSuffix("}") && act.hasPrefix("obj:") && act.hasSuffix("}") {
        guard let (h1, b1) = roSplitFirstOutsideQuotes(String(exp.dropLast(1)), sep: "{"),
              let (h2, b2) = roSplitFirstOutsideQuotes(String(act.dropLast(1)), sep: "{"),
              h1 == h2 else { return false }
        let p1 = roSplitTopItems(b1)
        let p2 = roSplitTopItems(b2)
        guard p1.count == p2.count else { return false }
        for (e1, e2) in zip(p1, p2) {
            guard let (l1, v1) = roSplitFirstOutsideQuotes(e1, sep: ":"),
                  let (l2, v2) = roSplitFirstOutsideQuotes(e2, sep: ":"),
                  l1 == l2, roValuesMatch(v1, v2) else { return false }
        }
        return true
    }
    return false
}

fileprivate func roParseFuzzSeeds(_ spec: String) -> [Int]? {
    let raw = spec.hasPrefix("str:\"") && spec.hasSuffix("\"") ? String(spec.dropFirst(5).dropLast(1)) : spec
    if raw.hasPrefix("@") {
        let items = raw.dropFirst().split(separator: ",")
        var out: [Int] = []
        for it in items {
            guard let v = Int(it.trimmingCharacters(in: .whitespaces)) else { return nil }
            out.append(v)
        }
        return out
    }
    if let count = Int(raw.trimmingCharacters(in: .whitespaces)), count >= 0 {
        return Array(0..<count)
    }
    if raw.hasPrefix("int:"), let count = Int(raw.dropFirst(4)), count >= 0 {
        return Array(0..<count)
    }
    return nil
}

fileprivate struct RoStepRecord: Codable, Sendable {
    let kind: String
    let label: String
    let outcome: String
    let meta: String
    let val: String
}
'''

SWIFT_LIVE_ORACLE_SOURCE = (
    "fileprivate let RO_DEFAULT_FUZZ_MAX_SEEDS: Int = 256\n"
    "fileprivate let RO_DEFAULT_FUZZ_BUDGET_SECONDS: Double = 1.5\n\n"
    + SHARED_SWIFT_CORE
    + r'''
fileprivate let RO_MAX_FUZZ_BYTES: Int = 262144

fileprivate final class RoLiveStore: @unchecked Sendable {
    let lock = NSLock()
    let mode: String
    let snapshotPath: String
    var loaded = false
    var failed = false
    var observerArmed = false
    var inFuzzBatch = 0
    var approxBytes = 0
    var steps: [RoStepRecord] = []
    var cursor: Int = 0
    var seedPrefix: String = ""
    var hookClassName: String = "ZZZZZZRoVerifyCompleteTests"

    init() {
        let env = ProcessInfo.processInfo.environment
        self.mode = (env["NANOLIZE_REF_MODE"] ?? "passthrough").lowercased()
        let rawSnap = env["NANOLIZE_REF_SNAPSHOT"] ?? ""
        if !rawSnap.isEmpty && !rawSnap.hasPrefix("/") && FileManager.default.currentDirectoryPath.hasSuffix("/.nanolize_diff_harness") {
            self.snapshotPath = "../" + rawSnap
        } else {
            self.snapshotPath = rawSnap
        }
    }

    func ensureLoadedLocked() {
        guard mode == "verify", !loaded else { return }
        loaded = true
        guard !snapshotPath.isEmpty,
              let data = try? Data(contentsOf: URL(fileURLWithPath: snapshotPath)),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let arr = obj["steps"] as? [[String: Any]] else {
            failed = true
            XCTFail("ReferenceMismatchError: unable to load reference snapshot")
            return
        }
        steps = arr.map { item in
            RoStepRecord(
                kind: item["kind"] as? String ?? "",
                label: item["label"] as? String ?? "",
                outcome: item["outcome"] as? String ?? "",
                meta: item["meta"] as? String ?? "",
                val: item["val"] as? String ?? ""
            )
        }
    }

    func flushLocked() {
        guard mode == "record", inFuzzBatch == 0, !snapshotPath.isEmpty else { return }
        let arr: [[String: String]] = steps.map { st in
            ["kind": st.kind, "label": st.label, "outcome": st.outcome, "meta": st.meta, "val": st.val]
        }
        let payload: [String: Any] = ["steps": arr]
        if let data = try? JSONSerialization.data(withJSONObject: payload, options: []) {
            try? data.write(to: URL(fileURLWithPath: snapshotPath), options: .atomic)
        }
    }

    func armObserverLocked(hookClass: String? = nil) {
        if let hc = hookClass, !hc.isEmpty {
            hookClassName = hc
        }
        guard mode == "verify", !observerArmed else { return }
        observerArmed = true
        let obs = RoLiveBundleObserver()
        DispatchQueue.main.async {
            _ = obs
        }
        XCTestObservationCenter.shared.addTestObserver(obs)
    }

    func failLocked(_ msg: String) {
        failed = true
        let suffix = seedPrefix.isEmpty ? "" : " \(seedPrefix)"
        XCTFail(msg + suffix)
    }
}

fileprivate final class RoLiveBundleObserver: NSObject, XCTestObservation, @unchecked Sendable {
    func testBundleDidFinish(_ testBundle: Bundle) {
        roLiveStore.lock.lock()
        guard roLiveStore.mode == "verify" else {
            roLiveStore.lock.unlock()
            return
        }
        roLiveStore.ensureLoadedLocked()
        let isTrunc = !roLiveStore.failed && roLiveStore.cursor != roLiveStore.steps.count
        let expCount = roLiveStore.steps.count
        let curCount = roLiveStore.cursor
        let clsName = roLiveStore.hookClassName
        if isTrunc {
            roLiveStore.failed = true
        }
        roLiveStore.lock.unlock()
        if isTrunc {
            let msg = "ReferenceMismatchError: step trace truncated (expected \(expCount) steps, executed \(curCount))"
            let out = "DiffProbeTests.swift:1: error: \(clsName).testZZZZZZRoVerifyComplete : failed - \(msg)\nTest Case '\(clsName).testZZZZZZRoVerifyComplete' failed (0.001 seconds)\n"
            FileHandle.standardOutput.write(Data(out.utf8))
            FileHandle.standardError.write(Data((msg + "\n").utf8))
            fflush(nil)
            _exit(1)
        }
    }
}

fileprivate let roLiveStore = RoLiveStore()

public enum RefOracle {
    public struct Rng: Sendable {
        private var state: UInt64
        public init(_ seed: Int = 0) {
            self.state = UInt64(bitPattern: Int64(seed))
        }
        public mutating func nextU64() -> UInt64 {
            state &+= 0x9E3779B97F4A7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9
            z = (z ^ (z >> 27)) &* 0x94D049BB133111EB
            return z ^ (z >> 31)
        }
        public mutating func int(_ lo: Int, _ hi: Int) -> Int {
            let a = min(lo, hi)
            let b = max(lo, hi)
            let span = UInt64(bitPattern: Int64(b) &- Int64(a)) &+ 1
            let off = span == 0 ? nextU64() : (nextU64() % span)
            return Int(truncatingIfNeeded: Int64(a) &+ Int64(bitPattern: off))
        }
        public mutating func double(_ lo: Double = 0.0, _ hi: Double = 1.0) -> Double {
            let unit = Double(nextU64() >> 11) / 9007199254740992.0
            return lo + (hi - lo) * unit
        }
        public mutating func bool() -> Bool {
            return (nextU64() & 1) != 0
        }
        public mutating func bytes(_ count: Int) -> [UInt8] {
            let n = max(0, count)
            var out: [UInt8] = []
            out.reserveCapacity(n)
            for _ in 0..<n {
                out.append(UInt8(truncatingIfNeeded: nextU64() & 0xFF))
            }
            return out
        }
        public mutating func ascii(_ count: Int) -> String {
            let alpha = Array("abcdefghijklmnopqrstuvwxyz0123456789_- ")
            let n = max(0, count)
            var chars: [Character] = []
            chars.reserveCapacity(n)
            for _ in 0..<n {
                let idx = Int(nextU64() % UInt64(alpha.count))
                chars.append(alpha[idx])
            }
            return String(chars)
        }
    }

    @discardableResult
    public static func check<T>(_ label: String, _ body: () throws -> T) -> T? {
        let meta = roNormTypeName(String(describing: T.self))
        let outcome: String
        let valStr: String
        let retVal: T?
        do {
            let v = try body()
            outcome = "returned"
            valStr = roEncodeAny(v)
            retVal = v
        } catch {
            outcome = "threw"
            valStr = roEncodeError(error)
            retVal = nil
        }
        roLiveStore.lock.lock()
        defer { roLiveStore.lock.unlock() }
        if roLiveStore.mode == "passthrough" {
            return retVal
        }
        if roLiveStore.mode == "record" {
            roLiveStore.steps.append(RoStepRecord(kind: "call", label: label, outcome: outcome, meta: meta, val: valStr))
            roLiveStore.approxBytes += label.utf8.count + meta.utf8.count + valStr.utf8.count + 32
            roLiveStore.flushLocked()
            return retVal
        }
        roLiveStore.armObserverLocked()
        roLiveStore.ensureLoadedLocked()
        if roLiveStore.failed { return retVal }
        guard roLiveStore.cursor < roLiveStore.steps.count else {
            roLiveStore.failLocked("ReferenceMismatchError: step trace desynchronized for \(label) (\(roLiveStore.cursor))")
            return retVal
        }
        let idx = roLiveStore.cursor
        roLiveStore.cursor += 1
        let exp = roLiveStore.steps[idx]
        if exp.kind != "call" || exp.label != label {
            roLiveStore.failLocked("ReferenceMismatchError [ro_step=\(idx)]: call label mismatch (\(exp.label) vs \(label))")
            return retVal
        }
        if exp.outcome != outcome {
            roLiveStore.failLocked("ExceptionMismatchError [ro_step=\(idx)]: outcome mismatch (original=\(exp.outcome), candidate=\(outcome)) for \(label)")
            return retVal
        }
        if outcome == "returned" {
            if !roMetaCompatible(exp.meta, meta, exp.val, valStr) {
                roLiveStore.failLocked("MetadataMismatchError [ro_step=\(idx)]: return type mismatch for \(label) (\(exp.meta) vs \(meta))")
                return retVal
            }
            if !roValuesMatch(exp.val, valStr) {
                roLiveStore.failLocked("ReturnMismatchError [ro_step=\(idx)]: return value mismatch for \(label)")
                return retVal
            }
        } else if exp.val != valStr {
            roLiveStore.failLocked("ExceptionMismatchError [ro_step=\(idx)]: thrown error type mismatch for \(label) (\(exp.val) vs \(valStr))")
            return retVal
        }
        return retVal
    }

    public static func state<T>(_ label: String, _ value: T) {
        let meta = roNormTypeName(String(describing: T.self))
        let valStr = roEncodeAny(value)
        roLiveStore.lock.lock()
        defer { roLiveStore.lock.unlock() }
        if roLiveStore.mode == "passthrough" { return }
        if roLiveStore.mode == "record" {
            roLiveStore.steps.append(RoStepRecord(kind: "state", label: label, outcome: "state", meta: meta, val: valStr))
            roLiveStore.approxBytes += label.utf8.count + meta.utf8.count + valStr.utf8.count + 32
            roLiveStore.flushLocked()
            return
        }
        roLiveStore.armObserverLocked()
        roLiveStore.ensureLoadedLocked()
        if roLiveStore.failed { return }
        guard roLiveStore.cursor < roLiveStore.steps.count else {
            roLiveStore.failLocked("ReferenceMismatchError: step trace desynchronized for \(label) (\(roLiveStore.cursor))")
            return
        }
        let idx = roLiveStore.cursor
        roLiveStore.cursor += 1
        let exp = roLiveStore.steps[idx]
        if exp.kind != "state" || exp.label != label {
            roLiveStore.failLocked("StateMismatchError [ro_step=\(idx)]: state label mismatch (\(exp.label) vs \(label))")
            return
        }
        if !roMetaCompatible(exp.meta, meta, exp.val, valStr) {
            roLiveStore.failLocked("MetadataMismatchError [ro_step=\(idx)]: state type mismatch for \(label)")
            return
        }
        if !roValuesMatch(exp.val, valStr) {
            roLiveStore.failLocked("StateMismatchError [ro_step=\(idx)]: state value mismatch for \(label)")
        }
    }

    @discardableResult
    public static func fuzz<T>(_ label: String, seeds maxSeeds: Int? = nil, _ body: (inout Rng) throws -> T) -> Int {
        let cap = max(1, min(maxSeeds ?? roDefaultFuzzMaxSeedsValue, 5000))
        let hdrLabel = "__fuzz_n__:\(label)"
        if roLiveStore.mode == "passthrough" {
            for seed in 0..<cap {
                var rng = Rng(seed)
                _ = try? body(&rng)
            }
            return cap
        }
        if roLiveStore.mode == "record" {
            roLiveStore.lock.lock()
            let hdrIdx = roLiveStore.steps.count
            roLiveStore.steps.append(RoStepRecord(kind: "state", label: hdrLabel, outcome: "state", meta: "Int", val: "0"))
            roLiveStore.inFuzzBatch += 1
            roLiveStore.lock.unlock()
            let deadline = Date().timeIntervalSinceReferenceDate + roDefaultFuzzBudgetValue
            var executed = 0
            for seed in 0..<cap {
                if seed > 0 && Date().timeIntervalSinceReferenceDate >= deadline { break }
                roLiveStore.lock.lock()
                let overBytes = roLiveStore.approxBytes >= RO_MAX_FUZZ_BYTES
                roLiveStore.lock.unlock()
                if seed > 0 && overBytes { break }
                var rng = Rng(seed)
                _ = check("\(label)#seed=\(seed)") { try body(&rng) }
                executed += 1
            }
            roLiveStore.lock.lock()
            roLiveStore.inFuzzBatch = max(0, roLiveStore.inFuzzBatch - 1)
            roLiveStore.steps[hdrIdx] = RoStepRecord(kind: "state", label: hdrLabel, outcome: "state", meta: "Int", val: "\(executed)")
            roLiveStore.flushLocked()
            roLiveStore.lock.unlock()
            return executed
        }
        roLiveStore.lock.lock()
        roLiveStore.armObserverLocked()
        roLiveStore.ensureLoadedLocked()
        if roLiveStore.failed {
            roLiveStore.lock.unlock()
            return 0
        }
        guard roLiveStore.cursor < roLiveStore.steps.count else {
            roLiveStore.failLocked("ReferenceMismatchError: sealed fuzz header missing for \(label)")
            roLiveStore.lock.unlock()
            return 0
        }
        let expHdr = roLiveStore.steps[roLiveStore.cursor]
        roLiveStore.cursor += 1
        guard expHdr.label == hdrLabel, let seedList = roParseFuzzSeeds(expHdr.val) else {
            roLiveStore.failLocked("ReferenceMismatchError: invalid sealed fuzz header for \(label)")
            roLiveStore.lock.unlock()
            return 0
        }
        roLiveStore.lock.unlock()
        for seed in seedList {
            roLiveStore.lock.lock()
            roLiveStore.seedPrefix = "[fuzz seed=\(seed)]"
            roLiveStore.lock.unlock()
            var rng = Rng(seed)
            _ = check("\(label)#seed=\(seed)") { try body(&rng) }
            roLiveStore.lock.lock()
            let hadFail = roLiveStore.failed
            roLiveStore.seedPrefix = ""
            roLiveStore.lock.unlock()
            if hadFail { break }
        }
        return seedList.count
    }

    @discardableResult
    public static func fuzz<T>(_ label: String, _ maxSeeds: Int, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    @discardableResult
    public static func sweep<T>(_ label: String, seeds maxSeeds: Int? = nil, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    @discardableResult
    public static func sweep<T>(_ label: String, _ maxSeeds: Int, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    public static func armCompletionObserver(hookClass: String = "ZZZZZZRoVerifyCompleteTests") {
        roLiveStore.lock.lock()
        defer { roLiveStore.lock.unlock() }
        roLiveStore.armObserverLocked(hookClass: hookClass)
    }

    public static func verifyComplete() {
        roLiveStore.lock.lock()
        defer { roLiveStore.lock.unlock() }
        guard roLiveStore.mode == "verify" else { return }
        roLiveStore.ensureLoadedLocked()
        if !roLiveStore.failed && roLiveStore.cursor != roLiveStore.steps.count {
            roLiveStore.failLocked("ReferenceMismatchError: step trace truncated (expected \(roLiveStore.steps.count) steps, executed \(roLiveStore.cursor))")
        }
    }
}
'''
)

SWIFT_SEALED_PREAMBLE_TEMPLATE = (
    "fileprivate let RO_DEFAULT_FUZZ_MAX_SEEDS: Int = 256\n"
    "fileprivate let RO_DEFAULT_FUZZ_BUDGET_SECONDS: Double = 1.5\n\n"
    + SHARED_SWIFT_CORE
    + r'''
fileprivate let RO_SEALED_STEPS: [RoStepRecord] = [
__SEALED_SWIFT_STEPS__
]

fileprivate final class RoSealedStore: @unchecked Sendable {
    let lock = NSLock()
    var failed = false
    var observerArmed = false
    var cursor = 0
    var seedPrefix = ""
    var hookClassName: String = "ZZZZZZRoVerifyCompleteTests"

    func armObserverLocked(hookClass: String? = nil) {
        if let hc = hookClass, !hc.isEmpty {
            hookClassName = hc
        }
        guard !observerArmed else { return }
        observerArmed = true
        let obs = RoSealedBundleObserver()
        DispatchQueue.main.async {
            _ = obs
        }
        XCTestObservationCenter.shared.addTestObserver(obs)
    }

    func failLocked(_ msg: String) {
        failed = true
        let suffix = seedPrefix.isEmpty ? "" : " \(seedPrefix)"
        XCTFail(msg + suffix)
    }
}

fileprivate final class RoSealedAtExitState: @unchecked Sendable {
    let lock = NSLock()
    var armed = false
    func armFailureExit() {
        lock.lock()
        let already = armed
        armed = true
        lock.unlock()
        if !already {
            atexit { _exit(1) }
        }
    }
}
fileprivate let roSealedAtExitState = RoSealedAtExitState()

fileprivate final class RoSealedBundleObserver: NSObject, XCTestObservation, @unchecked Sendable {
    func testBundleDidFinish(_ testBundle: Bundle) {
        roSealedStore.lock.lock()
        let isTrunc = !roSealedStore.failed && roSealedStore.cursor != RO_SEALED_STEPS.count
        let expCount = RO_SEALED_STEPS.count
        let curCount = roSealedStore.cursor
        let clsName = roSealedStore.hookClassName
        if isTrunc {
            roSealedStore.failed = true
        }
        roSealedStore.lock.unlock()
        if isTrunc {
            let msg = "ReferenceMismatchError: step trace truncated (expected \(expCount) steps, executed \(curCount))"
            let out = "DiffProbeTests.swift:1: error: \(clsName).testZZZZZZRoVerifyComplete : failed - \(msg)\nTest Case '\(clsName).testZZZZZZRoVerifyComplete' failed (0.001 seconds)\n"
            FileHandle.standardOutput.write(Data(out.utf8))
            FileHandle.standardError.write(Data((msg + "\n").utf8))
            fflush(nil)
            roSealedAtExitState.armFailureExit()
        }
    }
}

fileprivate let roSealedStore = RoSealedStore()

public enum RefOracle {
    public struct Rng: Sendable {
        private var state: UInt64
        public init(_ seed: Int = 0) {
            self.state = UInt64(bitPattern: Int64(seed))
        }
        public mutating func nextU64() -> UInt64 {
            state &+= 0x9E3779B97F4A7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9
            z = (z ^ (z >> 27)) &* 0x94D049BB133111EB
            return z ^ (z >> 31)
        }
        public mutating func int(_ lo: Int, _ hi: Int) -> Int {
            let a = min(lo, hi)
            let b = max(lo, hi)
            let span = UInt64(bitPattern: Int64(b) &- Int64(a)) &+ 1
            let off = span == 0 ? nextU64() : (nextU64() % span)
            return Int(truncatingIfNeeded: Int64(a) &+ Int64(bitPattern: off))
        }
        public mutating func double(_ lo: Double = 0.0, _ hi: Double = 1.0) -> Double {
            let unit = Double(nextU64() >> 11) / 9007199254740992.0
            return lo + (hi - lo) * unit
        }
        public mutating func bool() -> Bool {
            return (nextU64() & 1) != 0
        }
        public mutating func bytes(_ count: Int) -> [UInt8] {
            let n = max(0, count)
            var out: [UInt8] = []
            out.reserveCapacity(n)
            for _ in 0..<n {
                out.append(UInt8(truncatingIfNeeded: nextU64() & 0xFF))
            }
            return out
        }
        public mutating func ascii(_ count: Int) -> String {
            let alpha = Array("abcdefghijklmnopqrstuvwxyz0123456789_- ")
            let n = max(0, count)
            var chars: [Character] = []
            chars.reserveCapacity(n)
            for _ in 0..<n {
                let idx = Int(nextU64() % UInt64(alpha.count))
                chars.append(alpha[idx])
            }
            return String(chars)
        }
    }

    @discardableResult
    public static func check<T>(_ label: String, _ body: () throws -> T) -> T? {
        let meta = roNormTypeName(String(describing: T.self))
        let outcome: String
        let valStr: String
        let retVal: T?
        do {
            let v = try body()
            outcome = "returned"
            valStr = roEncodeAny(v)
            retVal = v
        } catch {
            outcome = "threw"
            valStr = roEncodeError(error)
            retVal = nil
        }
        roSealedStore.lock.lock()
        defer { roSealedStore.lock.unlock() }
        roSealedStore.armObserverLocked()
        if roSealedStore.failed { return retVal }
        guard roSealedStore.cursor < RO_SEALED_STEPS.count else {
            roSealedStore.failLocked("ReferenceMismatchError: step trace desynchronized for \(label) (\(roSealedStore.cursor))")
            return retVal
        }
        let idx = roSealedStore.cursor
        roSealedStore.cursor += 1
        let exp = RO_SEALED_STEPS[idx]
        if exp.kind != "call" || exp.label != label {
            roSealedStore.failLocked("ReferenceMismatchError [ro_step=\(idx)]: call label mismatch (\(exp.label) vs \(label))")
            return retVal
        }
        if exp.outcome != outcome {
            roSealedStore.failLocked("ExceptionMismatchError [ro_step=\(idx)]: outcome mismatch (original=\(exp.outcome), candidate=\(outcome)) for \(label)")
            return retVal
        }
        if outcome == "returned" {
            if !roMetaCompatible(exp.meta, meta, exp.val, valStr) {
                roSealedStore.failLocked("MetadataMismatchError [ro_step=\(idx)]: return type mismatch for \(label) (\(exp.meta) vs \(meta))")
                return retVal
            }
            if !roValuesMatch(exp.val, valStr) {
                roSealedStore.failLocked("ReturnMismatchError [ro_step=\(idx)]: return value mismatch for \(label)")
                return retVal
            }
        } else if exp.val != valStr {
            roSealedStore.failLocked("ExceptionMismatchError [ro_step=\(idx)]: thrown error type mismatch for \(label) (\(exp.val) vs \(valStr))")
            return retVal
        }
        return retVal
    }

    public static func state<T>(_ label: String, _ value: T) {
        let meta = roNormTypeName(String(describing: T.self))
        let valStr = roEncodeAny(value)
        roSealedStore.lock.lock()
        defer { roSealedStore.lock.unlock() }
        roSealedStore.armObserverLocked()
        if roSealedStore.failed { return }
        guard roSealedStore.cursor < RO_SEALED_STEPS.count else {
            roSealedStore.failLocked("ReferenceMismatchError: step trace desynchronized for \(label) (\(roSealedStore.cursor))")
            return
        }
        let idx = roSealedStore.cursor
        roSealedStore.cursor += 1
        let exp = RO_SEALED_STEPS[idx]
        if exp.kind != "state" || exp.label != label {
            roSealedStore.failLocked("StateMismatchError [ro_step=\(idx)]: state label mismatch (\(exp.label) vs \(label))")
            return
        }
        if !roMetaCompatible(exp.meta, meta, exp.val, valStr) {
            roSealedStore.failLocked("MetadataMismatchError [ro_step=\(idx)]: state type mismatch for \(label)")
            return
        }
        if !roValuesMatch(exp.val, valStr) {
            roSealedStore.failLocked("StateMismatchError [ro_step=\(idx)]: state value mismatch for \(label)")
        }
    }

    @discardableResult
    public static func fuzz<T>(_ label: String, seeds _maxSeeds: Int? = nil, _ body: (inout Rng) throws -> T) -> Int {
        let hdrLabel = "__fuzz_n__:\(label)"
        roSealedStore.lock.lock()
        roSealedStore.armObserverLocked()
        if roSealedStore.failed {
            roSealedStore.lock.unlock()
            return 0
        }
        guard roSealedStore.cursor < RO_SEALED_STEPS.count else {
            roSealedStore.failLocked("ReferenceMismatchError: sealed fuzz header missing for \(label)")
            roSealedStore.lock.unlock()
            return 0
        }
        let expHdr = RO_SEALED_STEPS[roSealedStore.cursor]
        roSealedStore.cursor += 1
        guard expHdr.label == hdrLabel, let seedList = roParseFuzzSeeds(expHdr.val) else {
            roSealedStore.failLocked("ReferenceMismatchError: invalid sealed fuzz header for \(label)")
            roSealedStore.lock.unlock()
            return 0
        }
        roSealedStore.lock.unlock()
        for seed in seedList {
            roSealedStore.lock.lock()
            roSealedStore.seedPrefix = "[fuzz seed=\(seed)]"
            roSealedStore.lock.unlock()
            var rng = Rng(seed)
            _ = check("\(label)#seed=\(seed)") { try body(&rng) }
            roSealedStore.lock.lock()
            let hadFail = roSealedStore.failed
            roSealedStore.seedPrefix = ""
            roSealedStore.lock.unlock()
            if hadFail { break }
        }
        return seedList.count
    }

    @discardableResult
    public static func fuzz<T>(_ label: String, _ maxSeeds: Int, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    @discardableResult
    public static func sweep<T>(_ label: String, seeds maxSeeds: Int? = nil, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    @discardableResult
    public static func sweep<T>(_ label: String, _ maxSeeds: Int, _ body: (inout Rng) throws -> T) -> Int {
        return fuzz(label, seeds: maxSeeds, body)
    }

    public static func armCompletionObserver(hookClass: String = "ZZZZZZRoVerifyCompleteTests") {
        roSealedStore.lock.lock()
        defer { roSealedStore.lock.unlock() }
        roSealedStore.armObserverLocked(hookClass: hookClass)
    }

    public static func verifyComplete() {
        roSealedStore.lock.lock()
        defer { roSealedStore.lock.unlock() }
        if !roSealedStore.failed && roSealedStore.cursor != RO_SEALED_STEPS.count {
            roSealedStore.failLocked("ReferenceMismatchError: step trace truncated (expected \(RO_SEALED_STEPS.count) steps, executed \(roSealedStore.cursor))")
        }
    }
}
'''
)

SWIFT_COMPLETION_TEST_SNIPPET = (
    "\n\nfinal class ZZZZZZRoVerifyCompleteTests: XCTestCase {\n"
    "    func testZZZZZZRoVerifyComplete() {\n"
    "        RefOracle.armCompletionObserver(hookClass: String(describing: Self.self))\n"
    "    }\n"
    "}\n"
)


def _swift_string_literal(s: str) -> str:
    out = ['"']
    for ch in s:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20:
            out.append(f"\\u{{{code:04x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _compile_standalone_swift(test_code: str, steps: list[dict]) -> str:
    rows: list[str] = []
    for st in steps:
        rows.append(
            "    RoStepRecord("
            f"kind: {_swift_string_literal(str(st.get('kind', '')))}, "
            f"label: {_swift_string_literal(str(st.get('label', '')))}, "
            f"outcome: {_swift_string_literal(str(st.get('outcome', '')))}, "
            f"meta: {_swift_string_literal(str(st.get('meta', '')))}, "
            f"val: {_swift_string_literal(str(st.get('val', '')))}"
            "),"
        )
    preamble = SWIFT_SEALED_PREAMBLE_TEMPLATE.replace("__SEALED_SWIFT_STEPS__", "\n".join(rows))
    # Keep test_code verbatim at line 1 so compile-time #line/#column magic literals never shift!
    sep = "\n" if test_code.endswith("\n") else "\n\n"
    return test_code + sep + preamble + SWIFT_COMPLETION_TEST_SNIPPET
