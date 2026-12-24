# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Self-contained runtime source for the Reference Execution Oracle (``ref_oracle``).

Uses a SINGLE shared encoder & structural comparison core (``SHARED_ORACLE_CORE_SOURCE``) across
both live bilateral adjudication (``REF_ORACLE_RUNTIME_SOURCE``) and compiled standalone
differential test files (``SEALED_STANDALONE_PREAMBLE_TEMPLATE``), eliminating recorder-vs-test
encoder drift by construction while remaining 100% Gate-1 pure (zero banned dunders, zero private
attribute accesses, zero dynamic reflection, and zero external dependencies).
"""
from __future__ import annotations

SHARED_ORACLE_CORE_SOURCE = r'''class ReferenceMismatchError(AssertionError):
    """Base exception raised when Candidate diverges from Original's recorded reference behavior."""


class ReturnMismatchError(ReferenceMismatchError):
    """Candidate return value or container structure diverged from Original."""


class MetadataMismatchError(ReferenceMismatchError):
    """Candidate output metadata (type, dtype, shape, device, requires_grad) diverged from Original."""


class MutationMismatchError(ReferenceMismatchError):
    """Candidate mutated an input argument or receiver in-place differently from Original."""


class ExceptionMismatchError(ReferenceMismatchError):
    """Candidate exception behavior (raised vs returned, or exception family) diverged from Original."""


class StateMismatchError(ReferenceMismatchError):
    """Candidate observable state checkpoint diverged from Original."""


class CtArgs:
    """Positional and keyword arguments bundle returned by a ``fuzz`` input generator."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class CtRng:
    """Deterministic 64-bit SplitMix64 PRNG for repeatable Differential Fuzzing."""

    def __init__(self, seed=0):
        self.state_u64 = int(seed) & 0xFFFFFFFFFFFFFFFF

    def next_u64(self):
        s = (self.state_u64 + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        self.state_u64 = s
        z = s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF

    def int(self, low=0, high=100):
        lo, hi = int(low), int(high)
        if hi < lo:
            lo, hi = hi, lo
        span = hi - lo + 1
        return lo + (self.next_u64() % span)

    def float(self, low=0.0, high=1.0):
        lo, hi = float(low), float(high)
        unit = (self.next_u64() >> 11) * (1.0 / 9007199254740992.0)
        return lo + (hi - lo) * unit

    def bool(self, p=0.5):
        return self.float(0.0, 1.0) < float(p)

    def choice(self, seq):
        items = list(seq)
        if not items:
            raise ValueError("Rng.choice requires non-empty sequence")
        return items[self.next_u64() % len(items)]

    def bytes(self, length=8):
        n = max(0, int(length))
        out = bytearray(n)
        for i in range(n):
            out[i] = self.next_u64() & 0xFF
        return bytes(out)

    def ascii_str(self, length=8, alphabet="abcdefghijklmnopqrstuvwxyz0123456789_- "):
        n = max(0, int(length))
        alpha = str(alphabet) or "a"
        m = len(alpha)
        return "".join(alpha[self.next_u64() % m] for _ in range(n))

    def ints(self, length=4, low=-100, high=100):
        return [self.int(low, high) for _ in range(max(0, int(length)))]

    def floats(self, length=4, low=-10.0, high=10.0):
        return [self.float(low, high) for _ in range(max(0, int(length)))]


def ct_type_path(v):
    s = str(type(v))
    if "'" in s:
        return s.split("'", 2)[1]
    return s


def ct_root_pkg(v):
    tp = ct_type_path(v)
    return tp.split(".", 1)[0] if "." in tp else "builtins"


def ct_cls_name(v):
    return ct_type_path(v).rsplit(".", 1)[-1]


def ct_exc_tags(exc):
    if isinstance(exc, NotImplementedError):
        return ["NotImplementedError"]
    tags = [ct_cls_name(exc)]
    for label, cls in (
        ("IndexError", IndexError),
        ("KeyError", KeyError),
        ("LookupError", LookupError),
        ("ZeroDivisionError", ZeroDivisionError),
        ("OverflowError", OverflowError),
        ("FloatingPointError", FloatingPointError),
        ("ArithmeticError", ArithmeticError),
        ("ValueError", ValueError),
        ("TypeError", TypeError),
        ("AttributeError", AttributeError),
        ("AssertionError", AssertionError),
        ("NotImplementedError", NotImplementedError),
        ("RecursionError", RecursionError),
        ("RuntimeError", RuntimeError),
        ("OSError", OSError),
        ("StopIteration", StopIteration),
    ):
        if isinstance(exc, cls) and label not in tags:
            tags.append(label)
    return tags or ["Exception"]


def ct_norm_mod_str(s, mod_name):
    if not s:
        return s
    out = s
    tokens = ["__main__"]
    if mod_name and mod_name not in ("builtins", "__main__"):
        tokens.insert(0, mod_name)
        stem = mod_name.rsplit(".", 1)[-1]
        if stem and stem not in tokens:
            tokens.insert(1, stem)
    for tok in tokens:
        if out == tok:
            return "<diff_test_mod>"
        if tok in out:
            for sep in (".", ":"):
                pat = tok + sep
                rep = "<diff_test_mod>" + sep
                start = 0
                pieces = []
                while True:
                    pos = out.find(pat, start)
                    if pos < 0:
                        pieces.append(out[start:])
                        break
                    if pos == 0 or not (out[pos - 1].isalnum() or out[pos - 1] in "_.-"):
                        pieces.append(out[start:pos])
                        pieces.append(rep)
                    else:
                        pieces.append(out[start : pos + len(pat)])
                    start = pos + len(pat)
                out = "".join(pieces)
    return out


def ct_dtype_tols(dtype_str, base_rtol, base_atol):
    if base_rtol == 0.0 and base_atol == 0.0:
        return 0.0, 0.0
    ds = str(dtype_str or "").lower()
    if "bfloat16" in ds or "float8" in ds:
        return max(base_rtol, 2e-2), max(base_atol, 2e-2)
    if "float16" in ds or ds.endswith("half") or ds == "f2":
        return max(base_rtol, 1e-2), max(base_atol, 1e-2)
    return base_rtol, base_atol


def ct_enc_float(v):
    if ct_math.isnan(v):
        return {"k": "fspec", "v": "nan"}
    if ct_math.isinf(v):
        return {"k": "fspec", "v": "+inf" if v > 0 else "-inf"}
    return {"k": "float", "v": float(v)}


def ct_enc_flat(flat_list, is_float):
    n = len(flat_list)
    if n == 0:
        return {"mode": "empty", "n": 0}
    if n <= 2048:
        if is_float:
            return {"mode": "exact_f", "n": n, "vals": [ct_enc_float(float(x)) for x in flat_list]}
        return {"mode": "exact_i", "n": n, "vals": [int(x) if not isinstance(x, bool) else bool(x) for x in flat_list]}
    # Coprime modular stride avoids power-of-2 spatial column aliasing (e.g. (1, 16, 32, 32) -> n=16384).
    sampled = [flat_list[(k * 9973 + 17) % n] for k in range(512)]
    if is_float:
        nan_c, pinf_c, ninf_c, finite = 0, 0, 0, []
        pos_proj = 0.0
        for idx, rv in enumerate(flat_list):
            fv = float(rv)
            if ct_math.isnan(fv):
                nan_c += 1
            elif ct_math.isinf(fv):
                if fv > 0:
                    pinf_c += 1
                else:
                    ninf_c += 1
            else:
                finite.append(fv)
                pos_proj += fv * (1.0 + ((idx * 7 + 3) % 19) * 0.0625)
        stats = None
        if finite:
            fn = len(finite)
            stats = [
                ct_enc_float(s)
                for s in (
                    min(finite),
                    max(finite),
                    sum(finite) / fn,
                    sum(abs(v) for v in finite) / fn,
                    pos_proj / fn,
                )
            ]
        return {"mode": "sample_f", "n": n, "nan": nan_c, "pinf": pinf_c, "ninf": ninf_c, "stats": stats, "sample": [ct_enc_float(float(x)) for x in sampled]}
    crc_i = int(ct_zlib.crc32(",".join(str(int(x)) for x in flat_list).encode("ascii")))
    return {
        "mode": "sample_i",
        "n": n,
        "sum": int(sum(int(x) for x in flat_list)),
        "min": int(min(int(x) for x in flat_list)),
        "max": int(max(int(x) for x in flat_list)),
        "crc": crc_i,
        "sample": [int(x) if not isinstance(x, bool) else bool(x) for x in sampled],
    }


def ct_is_tensor(v):
    return hasattr(v, "detach") and hasattr(v, "requires_grad") and hasattr(v, "device") and hasattr(v, "dtype") and hasattr(v, "shape")


def ct_is_module(v):
    return hasattr(v, "state_dict") and hasattr(v, "training") and callable(v.state_dict)


def ct_is_ndarray(v):
    return hasattr(v, "dtype") and hasattr(v, "shape") and hasattr(v, "ctypes") and hasattr(v, "tolist") and not hasattr(v, "requires_grad")


def ct_is_np_scalar(v):
    return ct_type_path(v).startswith("numpy.") and hasattr(v, "dtype") and hasattr(v, "item") and callable(v.item) and not hasattr(v, "ctypes") and not hasattr(v, "requires_grad")


def ct_is_allowed_attr_val(owner, aval, mod_name=""):
    if callable(aval):
        return False
    if (
        aval is None
        or isinstance(aval, (bool, int, float, complex, str, bytes, bytearray, slice, tuple, list, set, frozenset, ct_Mapping, ct_Sequence))
        or (ct_dc.is_dataclass(aval) and not isinstance(aval, type))
        or ct_is_tensor(aval)
        or ct_is_module(aval)
        or ct_is_ndarray(aval)
        or ct_is_np_scalar(aval)
    ):
        return True
    aval_pkg = ct_root_pkg(aval)
    if aval_pkg in ("builtins", "__main__", "collections", "datetime", "decimal", "fractions", "pathlib", "enum", "re", "uuid"):
        return True
    if mod_name and aval_pkg in (mod_name, mod_name.split(".", 1)[0], mod_name.rsplit(".", 1)[-1]):
        return True
    owner_pkg = ct_root_pkg(owner)
    return bool(owner_pkg) and aval_pkg == owner_pkg


class CtIterProbe:
    def __init__(self, cls_name, items):
        self.cls_name = cls_name
        self.items = items


def ct_split_return_iterators(val, depth=0):
    if depth >= 4 or isinstance(val, ct_io.IOBase):
        return val, val
    if isinstance(val, ct_Iterator):
        caller_it, probe_it = ct_it.tee(val, 2)
        return caller_it, CtIterProbe(ct_cls_name(val), list(ct_it.islice(probe_it, 512)))
    if isinstance(val, tuple):
        changed = False
        c_items, p_items = [], []
        for x in val:
            cx, px = ct_split_return_iterators(x, depth + 1)
            if cx is not x or px is not x:
                changed = True
            c_items.append(cx)
            p_items.append(px)
        if not changed:
            return val, val
        c_tup, p_tup = tuple(c_items), tuple(p_items)
        if type(val) is tuple:
            return c_tup, p_tup
        try:
            return type(val)(*c_tup), type(val)(*p_tup)
        except Exception:
            return c_tup, p_tup
    if isinstance(val, list):
        changed = False
        c_items, p_items = [], []
        for x in val:
            cx, px = ct_split_return_iterators(x, depth + 1)
            if cx is not x or px is not x:
                changed = True
            c_items.append(cx)
            p_items.append(px)
        return (c_items, p_items) if changed else (val, val)
    if type(val) is dict:
        changed = False
        c_d, p_d = {}, {}
        for k, v in val.items():
            cv, pv = ct_split_return_iterators(v, depth + 1)
            if cv is not v or pv is not v:
                changed = True
            c_d[k] = cv
            p_d[k] = pv
        return (c_d, p_d) if changed else (val, val)
    return val, val


def ct_encode(val, depth=0, mod_name=""):
    if depth >= 8:
        return {"k": "max_depth"}
    if val is None:
        return {"k": "none"}
    if isinstance(val, bool):
        return {"k": "bool", "v": val}
    if isinstance(val, int) and not ct_is_np_scalar(val):
        return {"k": "int", "v": int(val)}
    if isinstance(val, float) and not ct_is_np_scalar(val):
        return ct_enc_float(val)
    if isinstance(val, complex) and not ct_is_np_scalar(val):
        return {"k": "complex", "r": ct_enc_float(val.real), "i": ct_enc_float(val.imag)}
    if isinstance(val, str) and not ct_is_np_scalar(val):
        norm_s = ct_norm_mod_str(val, mod_name)
        if len(norm_s) <= 8192:
            return {"k": "str", "v": norm_s}
        crc_s = ct_zlib.crc32(norm_s.encode("utf-8", "surrogatepass"))
        return {"k": "str", "v": norm_s[:4096] + f"...<len={len(norm_s)}:crc={crc_s:08x}>" + norm_s[-2048:]}
    if isinstance(val, (bytes, bytearray)) and not ct_is_np_scalar(val):
        b = bytes(val)
        if len(b) <= 4096:
            hx = b.hex()
        else:
            crc_b = ct_zlib.crc32(b)
            hx = b[:2048].hex() + f":len={len(b)}:crc={crc_b:08x}:" + b[-1024:].hex()
        return {"k": "bytes", "t": ct_cls_name(val), "v": hx}
    if isinstance(val, slice):
        return {"k": "slice", "v": [ct_encode(val.start, depth + 1, mod_name), ct_encode(val.stop, depth + 1, mod_name), ct_encode(val.step, depth + 1, mod_name)]}
    if ct_is_tensor(val):
        t_cpu = val.detach().cpu()
        dtype_s = str(val.dtype)
        if t_cpu.is_complex():
            rc = t_cpu.real.float() if "64" not in dtype_s else t_cpu.real
            ic = t_cpu.imag.float() if "64" not in dtype_s else t_cpu.imag
            data_enc = {"complex": True, "r": ct_enc_flat(rc.reshape(-1).tolist(), True), "i": ct_enc_flat(ic.reshape(-1).tolist(), True)}
        else:
            is_fp = bool(t_cpu.is_floating_point())
            t_flat = t_cpu.float() if (is_fp and "64" not in dtype_s) else t_cpu
            data_enc = ct_enc_flat(t_flat.reshape(-1).tolist(), is_fp)
        return {"k": "torch_tensor", "dtype": dtype_s, "shape": [int(d) for d in val.shape], "device_type": str(val.device.type), "requires_grad": bool(val.requires_grad), "data": data_enc}
    if ct_is_ndarray(val):
        kind_ch = getattr(val.dtype, "kind", "")
        if kind_ch == "c":
            data_enc = {"complex": True, "r": ct_enc_flat(val.real.reshape(-1).tolist(), True), "i": ct_enc_flat(val.imag.reshape(-1).tolist(), True)}
        elif kind_ch == "f":
            data_enc = ct_enc_flat(val.reshape(-1).tolist(), True)
        elif kind_ch in ("i", "u", "b"):
            data_enc = ct_enc_flat(val.reshape(-1).tolist(), False)
        else:
            data_enc = {"mode": "obj", "n": int(val.size), "vals": [ct_encode(x, depth + 1, mod_name) for x in val.reshape(-1).tolist()[:256]]}
        return {"k": "numpy_ndarray", "dtype": str(val.dtype), "shape": [int(d) for d in val.shape], "data": data_enc}
    if ct_is_np_scalar(val):
        return {"k": "numpy_scalar", "dtype": str(val.dtype), "val": ct_encode(val.item(), depth + 1, mod_name)}
    if depth >= 7:
        return {"k": "max_depth"}
    if isinstance(val, tuple):
        return {"k": "tuple", "cls": ct_cls_name(val), "items": [ct_encode(x, depth + 1, mod_name) for x in val]}
    if isinstance(val, list):
        return {"k": "list", "items": [ct_encode(x, depth + 1, mod_name) for x in val]}
    if isinstance(val, (set, frozenset)):
        enc_items = [ct_encode(x, depth + 1, mod_name) for x in val]
        enc_items.sort(key=lambda item: ct_json.dumps(item, sort_keys=True))
        return {"k": "set" if isinstance(val, set) else "frozenset", "items": enc_items}
    if ct_dc.is_dataclass(val) and not isinstance(val, type):
        fmap = {}
        fnames = []
        for f in ct_dc.fields(val):
            if not f.name.startswith("_"):
                fnames.append(f.name)
                ok_f, fval, ferr = ct_read_field(val, f.name)
                if ferr:
                    fmap[f.name] = {"k": "attr_err"}
                elif ok_f:
                    fmap[f.name] = ct_encode(fval, depth + 1, mod_name)
        return {"k": "dataclass", "cls": ct_cls_name(val), "field_names": sorted(fnames), "fields": fmap}
    if ct_is_module(val):
        sd_enc = {}
        try:
            for sk, sv in list(val.state_dict().items())[:64]:
                sd_enc[str(sk)] = ct_encode(sv, depth + 1, mod_name)
        except Exception:
            pass
        subs_enc = {}
        if hasattr(val, "named_modules") and callable(val.named_modules):
            try:
                for mn, sub in list(val.named_modules())[:32]:
                    s_attrs = ct_extract_submodule_scalars(sub, depth + 1, mod_name)
                    subs_enc[str(mn)] = {
                        "cls": ct_cls_name(sub),
                        "training": bool(sub.training) if hasattr(sub, "training") else True,
                        "attrs": s_attrs,
                    }
            except Exception:
                pass
        return {"k": "torch_module", "cls": ct_cls_name(val), "training": bool(val.training), "state_dict": sd_enc, "submodules": subs_enc}
    if isinstance(val, ct_Mapping):
        pairs = []
        for mk, mv in val.items():
            ek, ev = ct_encode(mk, depth + 1, mod_name), ct_encode(mv, depth + 1, mod_name)
            pairs.append((ct_json.dumps(ek, sort_keys=True), ek, ev))
        pairs.sort(key=lambda row: row[0])
        return {"k": "dict" if type(val) is dict else "mapping", "cls": ct_cls_name(val), "pairs": [[r[1], r[2]] for r in pairs]}
    if isinstance(val, ct_MappingView):
        total_len = int(len(val))
        if isinstance(val, ct_ItemsView):
            vpairs = []
            for mk, mv in val:
                ek, ev = ct_encode(mk, depth + 1, mod_name), ct_encode(mv, depth + 1, mod_name)
                vpairs.append((ct_json.dumps([ek, ev], sort_keys=True), [ek, ev]))
            vpairs.sort(key=lambda row: row[0])
            crc_v = int(ct_zlib.crc32("\n".join(r[0] for r in vpairs).encode("utf-8", "surrogatepass"))) if total_len > 512 else 0
            return {"k": "mapping_view", "view": "items", "len": total_len, "crc": crc_v, "items": [r[1] for r in vpairs[:512]]}
        vkind = "keys" if isinstance(val, ct_KeysView) else "values"
        vkeyed = []
        for x in val:
            ex = ct_encode(x, depth + 1, mod_name)
            vkeyed.append((ct_json.dumps(ex, sort_keys=True), ex))
        vkeyed.sort(key=lambda row: row[0])
        crc_v = int(ct_zlib.crc32("\n".join(r[0] for r in vkeyed).encode("utf-8", "surrogatepass"))) if total_len > 512 else 0
        return {"k": "mapping_view", "view": vkind, "len": total_len, "crc": crc_v, "items": [r[1] for r in vkeyed[:512]]}
    if isinstance(val, CtIterProbe):
        return {
            "k": "iterator",
            "cls": val.cls_name,
            "items": [ct_encode(x, depth + 1, mod_name) for x in val.items],
        }
    if isinstance(val, ct_io.IOBase):
        io_meta = {"closed": bool(getattr(val, "closed", False))}
        if not io_meta["closed"]:
            if hasattr(val, "tell") and callable(val.tell):
                try:
                    io_meta["pos"] = ct_encode(val.tell(), depth + 1, mod_name)
                except Exception:
                    pass
            if hasattr(val, "getvalue") and callable(val.getvalue):
                try:
                    io_meta["buf"] = ct_encode(val.getvalue(), depth + 1, mod_name)
                except Exception:
                    pass
        return {"k": "object", "cls": ct_cls_name(val), "len": None, "attrs": io_meta}
    if isinstance(val, ct_Iterator):
        return {"k": "object", "cls": ct_cls_name(val), "len": None, "attrs": {}}
    attrs = ct_extract_object_attrs(val, depth + 1, mod_name)
    if isinstance(val, ct_Sequence):
        return {
            "k": "sequence",
            "cls": ct_cls_name(val),
            "items": [ct_encode(x, depth + 1, mod_name) for x in list(val)[:512]],
            **({"attrs": attrs} if attrs else {}),
        }
    lval = None
    try:
        lval = int(len(val))
    except Exception:
        lval = None
    return {"k": "object", "cls": ct_cls_name(val), "len": lval, "attrs": attrs}


def ct_fclose(ef, af, rtol, atol):
    ek, ak = ef.get("k"), af.get("k")
    if ek == "fspec" or ak == "fspec":
        return ek == ak and ef.get("v") == af.get("v")
    if ek != "float" or ak != "float":
        return False
    ev, av = float(ef["v"]), float(af["v"])
    return abs(ev - av) <= (atol + rtol * max(abs(ev), abs(av)))


def ct_cmp_num(ed, ad, rtol, atol, err_cls):
    if ed.get("complex") or ad.get("complex"):
        if bool(ed.get("complex")) != bool(ad.get("complex")):
            raise MetadataMismatchError("complex mismatch")
        ct_cmp_num(ed["r"], ad["r"], rtol, atol, err_cls)
        ct_cmp_num(ed["i"], ad["i"], rtol, atol, err_cls)
        return
    mode = ed.get("mode")
    if mode != ad.get("mode") or ed.get("n") != ad.get("n"):
        raise err_cls("element count mismatch")
    if mode == "empty":
        return
    if mode == "exact_i":
        if ed["vals"] != ad["vals"]:
            raise err_cls("integer element mismatch")
        return
    if mode == "exact_f":
        for ef, af in zip(ed["vals"], ad["vals"]):
            if not ct_fclose(ef, af, rtol, atol):
                raise err_cls("float element mismatch")
        return
    if mode == "sample_i":
        for key in ("sum", "min", "max", "sample"):
            if ed.get(key) != ad.get(key):
                raise err_cls("integer sample mismatch")
        if "crc" in ed and "crc" in ad and ed.get("crc") != ad.get("crc"):
            raise err_cls("integer full-array crc mismatch")
        return
    if mode == "sample_f":
        for key in ("nan", "pinf", "ninf"):
            if ed.get(key) != ad.get(key):
                raise err_cls("special float count mismatch")
        es, as_ = ed.get("stats"), ad.get("stats")
        if (es is None) != (as_ is None):
            raise err_cls("stats presence mismatch")
        if es is not None and as_ is not None:
            s_rtol = 0.0 if rtol == 0.0 else max(rtol, 1e-4)
            s_atol = 0.0 if atol == 0.0 else max(atol, 1e-5)
            e_mabs = abs(float(es[3]["v"])) if (len(es) > 3 and es[3].get("k") == "float") else 0.0
            a_mabs = abs(float(as_[3]["v"])) if (len(as_) > 3 and as_[3].get("k") == "float") else 0.0
            mag_scale = max(e_mabs, a_mabs)
            for s_idx, (ef, af) in enumerate(zip(es, as_)):
                if s_idx in (2, 4) and ef.get("k") == "float" and af.get("k") == "float":
                    ev_s, av_s = float(ef["v"]), float(af["v"])
                    mult = 2.25 if s_idx == 4 else 1.0
                    eff_scale = max(abs(ev_s), abs(av_s), mult * mag_scale)
                    if abs(ev_s - av_s) > (s_atol + s_rtol * eff_scale):
                        raise err_cls("float summary mismatch")
                elif not ct_fclose(ef, af, s_rtol, s_atol):
                    raise err_cls("float summary mismatch")
        for ef, af in zip(ed["sample"], ad["sample"]):
            if not ct_fclose(ef, af, rtol, atol):
                raise err_cls("float sample mismatch")
        return
    if mode == "obj":
        for ev, av in zip(ed.get("vals") or (), ad.get("vals") or ()):
            ct_iso(ev, av, rtol, atol, err_cls, MetadataMismatchError)


def ct_iso(exp, act, rtol, atol, verr=ReturnMismatchError, merr=MetadataMismatchError, relax_device=False, top_tuple=False):
    ek, ak = exp.get("k"), act.get("k")
    if ek in ("float", "fspec") and ak in ("float", "fspec"):
        if not ct_fclose(exp, act, rtol, atol):
            raise verr("float divergence")
        return
    if ek != ak:
        raise merr(f"type kind mismatch ({ek} vs {ak})")
    if ek == "none":
        return
    if ek in ("bool", "int", "str"):
        if exp.get("v") != act.get("v"):
            raise verr(f"{ek} divergence")
        return
    if ek == "bytes":
        if exp.get("t") != act.get("t"):
            raise merr("bytes type mismatch")
        if exp.get("v") != act.get("v"):
            raise verr("bytes value mismatch")
        return
    if ek == "complex":
        if not (ct_fclose(exp["r"], act["r"], rtol, atol) and ct_fclose(exp["i"], act["i"], rtol, atol)):
            raise verr("complex divergence")
        return
    if ek == "slice":
        for es, as_ in zip(exp["v"], act["v"]):
            ct_iso(es, as_, rtol, atol, verr, merr, relax_device)
        return
    if ek == "torch_tensor":
        for mk in ("dtype", "shape", "device_type", "requires_grad"):
            if mk == "device_type" and relax_device and {exp.get(mk), act.get(mk)} <= {"cuda", "cpu"}:
                continue
            if exp.get(mk) != act.get(mk):
                raise merr(f"tensor {mk} mismatch")
        t_rtol, t_atol = ct_dtype_tols(exp.get("dtype"), rtol, atol)
        ct_cmp_num(exp["data"], act["data"], t_rtol, t_atol, verr)
        return
    if ek == "numpy_ndarray":
        for mk in ("dtype", "shape"):
            if exp.get(mk) != act.get(mk):
                raise merr(f"ndarray {mk} mismatch")
        n_rtol, n_atol = ct_dtype_tols(exp.get("dtype"), rtol, atol)
        ct_cmp_num(exp["data"], act["data"], n_rtol, n_atol, verr)
        return
    if ek == "numpy_scalar":
        if exp.get("dtype") != act.get("dtype"):
            raise merr("numpy scalar dtype mismatch")
        s_rtol, s_atol = ct_dtype_tols(exp.get("dtype"), rtol, atol)
        ct_iso(exp["val"], act["val"], s_rtol, s_atol, verr, merr, relax_device)
        return
    if ek in ("list", "tuple", "sequence", "set", "frozenset", "iterator"):
        if ek in ("tuple", "sequence") and exp.get("cls") and act.get("cls") and exp.get("cls") != act.get("cls"):
            raise merr(f"{ek} class mismatch ({exp.get('cls')} vs {act.get('cls')})")
        ei, ai = exp.get("items") or [], act.get("items") or []
        if len(ei) != len(ai):
            raise verr(f"{ek} len mismatch")
        if top_tuple and ek == "tuple":
            div_idxs = []
            first_err = None
            for t_i, (x, y) in enumerate(zip(ei, ai)):
                try:
                    ct_iso(x, y, rtol, atol, verr, merr, relax_device, False)
                except ReferenceMismatchError as sub_e:
                    div_idxs.append(t_i)
                    if first_err is None:
                        first_err = sub_e
            if first_err is not None:
                idx_tag = ",".join(str(i) for i in div_idxs)
                raise type(first_err)(f"[tuple_diverging_indices={idx_tag}] {first_err}") from first_err
            return
        for x, y in zip(ei, ai):
            ct_iso(x, y, rtol, atol, verr, merr, relax_device)
        if ek == "sequence" and exp.get("attrs"):
            ea, aa = exp.get("attrs") or {}, act.get("attrs") or {}
            for aname, esig in sorted(ea.items()):
                if aname not in aa:
                    raise merr(f"missing public attr {aname}")
                ct_iso(esig, aa[aname], rtol, atol, verr, merr, relax_device)
        return
    if ek == "mapping_view":
        if exp.get("view") != act.get("view"):
            raise merr(f"mapping view kind mismatch ({exp.get('view')} vs {act.get('view')})")
        if exp.get("len") != act.get("len"):
            raise verr("mapping view len mismatch")
        if "crc" in exp and "crc" in act and exp.get("crc") != act.get("crc"):
            raise verr("mapping view digest mismatch")
        ei, ai = exp.get("items") or [], act.get("items") or []
        if len(ei) != len(ai):
            raise verr("mapping view items mismatch")
        if exp.get("view") == "items":
            for (ek_i, ev_i), (ak_i, av_i) in zip(ei, ai):
                ct_iso(ek_i, ak_i, rtol, atol, verr, merr, relax_device)
                ct_iso(ev_i, av_i, rtol, atol, verr, merr, relax_device)
        else:
            for x, y in zip(ei, ai):
                ct_iso(x, y, rtol, atol, verr, merr, relax_device)
        return
    if ek in ("dict", "mapping"):
        ep, ap = exp.get("pairs") or [], act.get("pairs") or []
        if len(ep) != len(ap):
            raise verr("mapping len mismatch")
        for (ek_i, ev_i), (ak_i, av_i) in zip(ep, ap):
            ct_iso(ek_i, ak_i, rtol, atol, verr, merr, relax_device)
            ct_iso(ev_i, av_i, rtol, atol, verr, merr, relax_device)
        return
    if ek == "dataclass":
        if exp.get("cls") and act.get("cls") and exp.get("cls") != act.get("cls"):
            raise merr("dataclass class mismatch")
        ef, af = exp.get("fields") or {}, act.get("fields") or {}
        exp_fnames = exp.get("field_names") if exp.get("field_names") is not None else sorted(ef.keys())
        act_fnames = act.get("field_names") if act.get("field_names") is not None else sorted(af.keys())
        if exp_fnames != act_fnames:
            raise merr("dataclass field set mismatch")
        if sorted(ef.keys()) != sorted(af.keys()):
            raise merr("dataclass initialized field set mismatch")
        for fname, esig in sorted(ef.items()):
            ct_iso(esig, af[fname], rtol, atol, verr, merr, relax_device)
        return
    if ek == "torch_module":
        if exp.get("cls") and act.get("cls") and exp.get("cls") != act.get("cls"):
            raise merr("module class mismatch")
        if exp.get("training") != act.get("training"):
            raise merr("module training mismatch")
        esd, asd = exp.get("state_dict") or {}, act.get("state_dict") or {}
        if set(esd.keys()) != set(asd.keys()):
            raise merr("module state_dict keys mismatch")
        for sk in sorted(esd.keys()):
            ct_iso(esd[sk], asd[sk], rtol, atol, verr, merr, relax_device)
        esubs, asubs = exp.get("submodules") or {}, act.get("submodules") or {}
        if esubs:
            if set(esubs.keys()) != set(asubs.keys()):
                raise merr("module submodule hierarchy mismatch")
            for sm_k in sorted(esubs.keys()):
                esub, asub = esubs[sm_k], asubs[sm_k]
                if esub.get("cls") != asub.get("cls"):
                    raise merr(f"submodule {sm_k} class mismatch")
                if esub.get("training") != asub.get("training"):
                    raise merr(f"submodule {sm_k} training mismatch")
                esa, asa = esub.get("attrs") or {}, asub.get("attrs") or {}
                for aname, esig in sorted(esa.items()):
                    if aname not in asa:
                        raise merr(f"submodule {sm_k} missing attr {aname}")
                    ct_iso(esig, asa[aname], rtol, atol, verr, merr, relax_device)
        return
    if ek == "object":
        if exp.get("cls") and act.get("cls") and exp.get("cls") != act.get("cls"):
            raise merr("object class mismatch")
        if exp.get("len") != act.get("len"):
            raise verr("object len mismatch")
        ea, aa = exp.get("attrs") or {}, act.get("attrs") or {}
        for aname, esig in sorted(ea.items()):
            if aname not in aa:
                raise merr(f"missing public attr {aname}")
            ct_iso(esig, aa[aname], rtol, atol, verr, merr, relax_device)


def ct_eq_exact(a, b):
    try:
        ct_iso(a, b, 0.0, 0.0)
        ct_iso(b, a, 0.0, 0.0)
        return True
    except ReferenceMismatchError:
        return False


def ct_approx_eq(a, b, rtol=1e-7, atol=1e-8, relax_device=False):
    try:
        ct_iso(a, b, rtol, atol, relax_device=relax_device)
        ct_iso(b, a, rtol, atol, relax_device=relax_device)
        return True
    except ReferenceMismatchError:
        return False


def ct_trackable(v):
    if (
        v is None
        or isinstance(v, (bool, int, float, complex, str, bytes, frozenset, type, ct_Iterator, ct_io.IOBase))
        or ct_is_np_scalar(v)
    ):
        return False
    if isinstance(v, tuple):
        return any(ct_trackable(x) for x in v)
    return True


def ct_is_immutable_primitive(v):
    try:
        if v is None or type(v) in (bool, int, float, complex, str, bytes):
            return True
        if ct_is_np_scalar(v) and ct_root_pkg(v) == "numpy":
            return True
    except Exception:
        return False
    return False


def ct_is_side_effect_free_value(v, depth=0):
    try:
        if ct_is_immutable_primitive(v):
            return True
        tv = type(v)
        if tv is bytearray:
            return len(v) <= 4096
        if depth < 4:
            if tv in (list, tuple):
                return len(v) <= 128 and all(ct_is_side_effect_free_value(x, depth + 1) for x in v)
            if tv in (set, frozenset):
                return len(v) <= 128 and all(ct_is_immutable_primitive(x) for x in v)
            if tv is dict:
                return len(v) <= 128 and all(
                    ct_is_immutable_primitive(mk) and ct_is_side_effect_free_value(mv, depth + 1)
                    for mk, mv in v.items()
                )
        tp = ct_type_path(v)
        if tp == "torch.Tensor" and ct_is_tensor(v):
            return int(v.numel()) <= 4096
        if tp == "numpy.ndarray" and ct_is_ndarray(v):
            return getattr(v.dtype, "kind", "") in ("b", "i", "u", "f", "c") and int(v.size) <= 4096
    except Exception:
        return False
    return False


def ct_observe_raised_call_slots(all_slots, pre_by_slot, mod_name, relax_device=False):
    mut_out = {}
    after_out = {}
    requested_names = []
    unavailable_names = []
    for sname, oref in all_slots:
        requested_names.append(sname)
        try:
            if ct_is_immutable_primitive(oref):
                continue
            if sname not in pre_by_slot or not ct_is_side_effect_free_value(oref, 0):
                unavailable_names.append(sname)
                continue
            bsig, pre_was_safe = pre_by_slot[sname]
            if not pre_was_safe:
                unavailable_names.append(sname)
                continue
            asig = ct_encode(oref, 0, mod_name)
            mflag = not ct_eq_exact(bsig, asig)
            jitter = bool(mflag and ct_approx_eq(bsig, asig, 1e-7, 1e-8, relax_device))
            after_out[sname] = (bsig, asig)
            mut_out[sname] = {
                "mutated": mflag,
                **({"after": asig} if mflag else {}),
                **({"jitter": True} if jitter else {}),
            }
        except Exception:
            unavailable_names.append(sname)
    complete = len(unavailable_names) == 0
    return mut_out, after_out, requested_names, unavailable_names, complete


def ct_collect_grad_outputs(val, out_list):
    if ct_is_tensor(val):
        if (bool(val.is_floating_point()) or bool(val.is_complex())) and bool(val.requires_grad):
            out_list.append(val)
        return
    if isinstance(val, (tuple, list)):
        for item in val:
            ct_collect_grad_outputs(item, out_list)
    elif isinstance(val, ct_Mapping):
        for k in sorted(val.keys(), key=str):
            ct_collect_grad_outputs(val[k], out_list)
    elif ct_dc.is_dataclass(val) and not isinstance(val, type):
        for f in ct_dc.fields(val):
            if not f.name.startswith("_"):
                ok_f, fval, _ = ct_read_field(val, f.name)
                if ok_f:
                    ct_collect_grad_outputs(fval, out_list)
'''

SHARED_CUDA_CORE_SOURCE = r'''def ct_prepare_cuda_inputs(args, kwargs, use_cuda, check_grad):
    grad_leaves = []

    def ct_map_val(v, slot_prefix):
        if ct_is_tensor(v):
            base = v.detach().clone().cuda() if use_cuda else v.detach().clone().cpu()
            if check_grad and (bool(base.is_floating_point()) or bool(base.is_complex()) or bool(v.requires_grad)):
                leaf = base.requires_grad_(True)
                grad_leaves.append((slot_prefix, leaf))
                return leaf.clone()
            return base.requires_grad_(bool(v.requires_grad))
        if isinstance(v, list):
            return [ct_map_val(item, f"{slot_prefix}[{i}]") for i, item in enumerate(v)]
        if isinstance(v, tuple):
            items = tuple(ct_map_val(item, f"{slot_prefix}[{i}]") for i, item in enumerate(v))
            if type(v) is tuple:
                return items
            try:
                return type(v)(*items)
            except Exception:
                return items
        if ct_dc.is_dataclass(v) and not isinstance(v, type):
            updates = {}
            for f in ct_dc.fields(v):
                if not f.name.startswith("_") and f.init:
                    ok_f, fval, _ = ct_read_field(v, f.name)
                    if ok_f:
                        updates[f.name] = ct_map_val(fval, f"{slot_prefix}.{f.name}")
            try:
                return ct_dc.replace(v, **updates)
            except Exception:
                return v
        if isinstance(v, ct_Mapping):
            mapped_d = {mk: ct_map_val(mv, f"{slot_prefix}.{mk}") for mk, mv in v.items()}
            if type(v) is dict:
                return mapped_d
            try:
                return type(v)(mapped_d)
            except Exception:
                return mapped_d
        return v

    mapped_args = tuple(ct_map_val(a, f"arg[{i}]") for i, a in enumerate(args))
    mapped_kwargs = {k: ct_map_val(kwargs[k], f"kwarg[{k}]") for k in kwargs}
    return mapped_args, mapped_kwargs, grad_leaves


def ct_exec_cuda_step(fn, call_args, call_kwargs, grad_leaves, use_cuda, check_grad):
    import torch as ct_torch

    is_mod = ct_is_module(fn)
    target_fn = fn
    param_leaves = []
    if is_mod:
        want_dev = "cuda" if use_cuda else "cpu"
        needs_move = False
        try:
            for t in list(fn.parameters()) + list(fn.buffers()):
                if ct_is_tensor(t) and str(t.device.type) != want_dev:
                    needs_move = True
                    break
        except Exception:
            needs_move = True
        if needs_move:
            try:
                target_fn = ct_copy.deepcopy(fn)
            except Exception:
                target_fn = fn
            target_fn = target_fn.cuda() if use_cuda else target_fn.cpu()
        if check_grad and hasattr(target_fn, "zero_grad") and callable(target_fn.zero_grad):
            try:
                target_fn.zero_grad(set_to_none=True)
            except TypeError:
                target_fn.zero_grad()
        if check_grad and hasattr(target_fn, "named_parameters") and callable(target_fn.named_parameters):
            for pname, pval in target_fn.named_parameters():
                if ct_is_tensor(pval) and bool(pval.requires_grad):
                    param_leaves.append((f"param[{pname}]", pval))
    if use_cuda:
        ct_torch.cuda.synchronize()
    out = target_fn(*call_args, **call_kwargs)
    if use_cuda:
        ct_torch.cuda.synchronize()
    if not check_grad:
        return {"out": out, "grads": {}, **({"mod_after": target_fn} if is_mod else {})}
    out_tensors = []
    ct_collect_grad_outputs(out, out_tensors)
    all_leaves = list(grad_leaves) + param_leaves
    if out_tensors and all_leaves:
        total_loss = None
        offset = 0
        for ot in out_tensors:
            real_view = ct_torch.view_as_real(ot) if bool(ot.is_complex()) else ot
            flat = real_view.float().reshape(-1)
            numel = int(flat.numel())
            if numel > 0:
                safe_flat = ct_torch.where(ct_torch.isfinite(flat), flat, ct_torch.zeros_like(flat))
                idx = ct_torch.arange(numel, device=safe_flat.device, dtype=safe_flat.dtype)
                weights = 1.0 + ((idx + float(offset % 17)) % 17.0) * 0.125
                term = (safe_flat * weights).sum()
                total_loss = term if total_loss is None else (total_loss + term)
                offset += numel
        if total_loss is not None:
            try:
                total_loss.backward()
            except RuntimeError as bwd_exc:
                bmsg = str(bwd_exc)
                if "in-place operation" not in bmsg and "modified by an inplace operation" not in bmsg:
                    raise
            if use_cuda:
                ct_torch.cuda.synchronize()
    grads = {slot: leaf.grad for slot, leaf in all_leaves}
    return {"out": out, "grads": grads, **({"mod_after": target_fn} if is_mod else {})}
'''

SEALED_CUDA_CORE_SOURCE = (
    r'''import pytest as ct_pytest
import torch as ct_torch


def ct_sync_cuda():
    if ct_torch.cuda.is_available() and ct_torch.cuda.is_initialized():
        ct_torch.cuda.synchronize()


'''
    + SHARED_CUDA_CORE_SOURCE
)

REF_ORACLE_RUNTIME_SOURCE = (
    r'''"""ref_oracle: Reference Execution Behavioral Equivalence Oracle.

Allows differential tests to verify complex outputs, tensor/array metadata
(dtype, shape, device, requires_grad), CUDA forward & backward gradients,
exception contracts, stateful method sequences, and in-place input/receiver
mutations WITHOUT hand-coding expected output literals.
"""
from __future__ import annotations

import atexit
import base64
from collections.abc import (
    ItemsView as ct_ItemsView,
    Iterator as ct_Iterator,
    KeysView as ct_KeysView,
    Mapping as ct_Mapping,
    MappingView as ct_MappingView,
    Sequence as ct_Sequence,
    ValuesView as ct_ValuesView,
)
import copy as ct_copy
import dataclasses as ct_dc
import io as ct_io
import itertools as ct_it
import json as ct_json
import math as ct_math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time as ct_time
import types as ct_types
import weakref as ct_weakref
import zlib as ct_zlib

zlib = ct_zlib
DEFAULT_FUZZ_MAX_SEEDS = 256
DEFAULT_FUZZ_BUDGET_SECONDS = 1.5
DEFAULT_FUZZ_PROGRESSIVE = True
DEFAULT_FUZZ_ENABLED = True
PROGRESSIVE_FUZZ_TIERS = (16, 64)
MAX_FUZZ_SNAPSHOT_BYTES = 262144

_FATAL_WIRING_EXCEPTIONS = (
    SyntaxError,
    IndentationError,
    NameError,
    ImportError,
    ModuleNotFoundError,
)

_RECORDED: dict[str, list[dict]] = {}
_OBSERVED_PUB_ATTRS: set[str] = set()
_NEEDS_CUDA: bool = False
_STEP_COUNTERS: dict[tuple[str, str], int] = {}
_FROZEN_BY_MODULE: dict[str, dict[str, list[dict]]] = {}
_ENV_SNAPSHOT_CACHE: dict[str, list[dict]] | None = None
_VERIFY_RAISED: bool = False


def _note_pub_attr(name: str) -> None:
    if isinstance(name, str) and name.isidentifier() and not name.startswith("_"):
        _OBSERVED_PUB_ATTRS.add(name)


def ct_read_field(obj, name):
    _note_pub_attr(name)
    try:
        return True, getattr(obj, name), False
    except Exception:
        return False, None, True


def ct_extract_submodule_scalars(sub, next_depth, mod_name):
    sub_attrs: dict[str, dict] = {}
    sub_dict = getattr(sub, "__dict__", None)
    if isinstance(sub_dict, dict):
        for ak in sorted(k for k in sub_dict.keys() if isinstance(k, str) and not k.startswith("_") and k != "training")[:24]:
            av = sub_dict[ak]
            if isinstance(av, (bool, int, float, str)) or (
                isinstance(av, tuple) and all(isinstance(x, (bool, int, float, str)) for x in av)
            ):
                _note_pub_attr(ak)
                sub_attrs[ak] = ct_encode(av, next_depth, mod_name)
    return sub_attrs


def ct_extract_object_attrs(val, next_depth, mod_name):
    pub_attrs: dict[str, dict] = {}
    cand_names: set[str] = set()
    if hasattr(val, "__dict__") and isinstance(getattr(val, "__dict__", None), dict):
        cand_names.update(k for k in val.__dict__.keys() if isinstance(k, str) and not k.startswith("_"))
    for cls_node in type(val).__mro__:
        if cls_node is object:
            continue
        for k, member in cls_node.__dict__.items():
            if isinstance(k, str) and not k.startswith("_") and isinstance(member, (property, ct_types.MemberDescriptorType)):
                cand_names.add(k)
        raw_slots = cls_node.__dict__.get("__slots__")
        if isinstance(raw_slots, str) and not raw_slots.startswith("_"):
            cand_names.add(raw_slots)
        elif isinstance(raw_slots, (tuple, list, set)):
            for sk in raw_slots:
                if isinstance(sk, str) and not sk.startswith("_"):
                    cand_names.add(sk)
    for aname in sorted(cand_names)[:32]:
        try:
            aval = getattr(val, aname)
        except Exception:
            continue
        if not ct_is_allowed_attr_val(val, aval, mod_name):
            continue
        _note_pub_attr(aname)
        pub_attrs[aname] = ct_encode(aval, next_depth, mod_name)
    return pub_attrs


'''
    + SHARED_ORACLE_CORE_SOURCE
    + "\n"
    + SHARED_CUDA_CORE_SOURCE
    + r'''

def _maybe_sync_cuda() -> None:
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        cuda_mod = getattr(torch_mod, "cuda", None)
        if cuda_mod is not None and callable(getattr(cuda_mod, "is_initialized", None)):
            try:
                if cuda_mod.is_initialized():
                    cuda_mod.synchronize()
            except Exception:
                pass


def load_frozen(b64_payload: str) -> None:
    """Bind a Verifier-sealed zlib+base64 Original snapshot to the calling test module."""
    caller_mod = sys._getframe(1).f_globals.get("__name__", "__main__")
    raw = zlib.decompress(base64.b64decode(b64_payload.encode("ascii")))
    data = ct_json.loads(raw.decode("utf-8"))
    cases = data.get("cases") if isinstance(data, dict) else None
    if isinstance(cases, dict):
        _FROZEN_BY_MODULE[caller_mod] = cases


def _mode() -> str:
    m = (os.environ.get("NANOLIZE_REF_MODE") or "").strip().lower()
    if m in ("record", "verify"):
        return m
    return "frozen"


def _snapshot_path() -> str:
    return (os.environ.get("NANOLIZE_REF_SNAPSHOT") or "").strip()


_IN_FUZZ_BATCH = False


def _flush_recorded() -> None:
    if _mode() != "record":
        return
    out_path = _snapshot_path()
    if not out_path:
        return
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    payload = {
        "schema": 1,
        "pub_attrs": sorted(_OBSERVED_PUB_ATTRS),
        "needs_cuda": bool(_NEEDS_CUDA),
        "cases": _RECORDED,
    }
    tmp.write_text(ct_json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, p)


atexit.register(_flush_recorded)


def _load_verify_cases(caller_mod: str) -> dict[str, list[dict]]:
    global _ENV_SNAPSHOT_CACHE
    m = _mode()
    if m == "verify":
        if _ENV_SNAPSHOT_CACHE is None:
            sp = _snapshot_path()
            if not sp or not Path(sp).is_file():
                raise RuntimeError("ref_oracle verify mode missing NANOLIZE_REF_SNAPSHOT file")
            loaded = ct_json.loads(Path(sp).read_text(encoding="utf-8"))
            _ENV_SNAPSHOT_CACHE = dict(loaded.get("cases") or {})
        return _ENV_SNAPSHOT_CACHE
    if caller_mod in _FROZEN_BY_MODULE:
        return _FROZEN_BY_MODULE[caller_mod]
    if len(_FROZEN_BY_MODULE) == 1:
        return next(iter(_FROZEN_BY_MODULE.values()))
    raise RuntimeError(f"ref_oracle has no frozen snapshot bound for module {caller_mod!r}")


def _resolve_context() -> tuple[str, str]:
    """Return ``(caller_test_module, filename_independent_case_key)``."""
    caller_mod = "__main__"
    fallback_fn = "main"
    pytest_node_suffix = ""
    f = sys._getframe(1)
    while f is not None:
        co_name = f.f_code.co_name
        mod_name = f.f_globals.get("__name__", "")
        if mod_name != __name__ and caller_mod == "__main__" and co_name.startswith("test_"):
            caller_mod = str(mod_name or "__main__")
            fallback_fn = co_name
        item = f.f_locals.get("pyfuncitem")
        if item is not None and hasattr(item, "nodeid"):
            nid = str(getattr(item, "nodeid", "") or "")
            if "::" in nid:
                pytest_node_suffix = nid.split("::", 1)[1]
                break
        f = f.f_back

    if not pytest_node_suffix:
        env_cur = os.environ.get("PYTEST_CURRENT_TEST") or ""
        if "::" in env_cur:
            pytest_node_suffix = env_cur.split("::", 1)[1].rsplit(" (", 1)[0].strip()

    case_key = pytest_node_suffix or fallback_fn
    return caller_mod, case_key


def _collect_call_input_slots(fn: object, args: tuple, kwargs: dict) -> list[tuple[str, object]]:
    slots: list[tuple[str, object]] = []
    recv = getattr(fn, "__self__", None)
    if (
        recv is None
        and not isinstance(
            fn,
            (
                ct_types.FunctionType,
                ct_types.BuiltinFunctionType,
                ct_types.MethodType,
                ct_types.BuiltinMethodType,
                type,
                ct_types.ModuleType,
            ),
        )
        and ct_trackable(fn)
    ):
        recv = fn
    if recv is not None and not isinstance(recv, type) and type(recv).__name__ != "module":
        slots.append(("self", recv))
    for idx, arg in enumerate(args):
        slots.append((f"arg[{idx}]", arg))
    for k in sorted(kwargs.keys()):
        slots.append((f"kwarg[{k}]", kwargs[k]))
    return slots


def _snapshot_call_mutables(
    all_slots: list[tuple[str, object]], caller_mod: str
) -> tuple[list[tuple[str, object, dict]], dict[str, tuple[dict, bool]]]:
    tracked: list[tuple[str, object, dict]] = []
    pre_by_slot: dict[str, tuple[dict, bool]] = {}
    for sname, val in all_slots:
        if ct_trackable(val):
            was_safe = ct_is_side_effect_free_value(val, 0)
            enc = ct_encode(val, 0, caller_mod)
            tracked.append((sname, val, enc))
            pre_by_slot[sname] = (enc, was_safe)
    return tracked, pre_by_slot


def check(
    fn,
    *args,
    rtol: float = 1e-5,
    atol: float = 1e-6,
    check_mutation: bool = True,
    **kwargs,
):
    """Execute ``fn(*args, **kwargs)`` under the Reference Execution Oracle."""
    if not callable(fn):
        raise TypeError(f"ref_oracle.check target {fn!r} is not callable")

    caller_mod, case_key = _resolve_context()
    ctr_key = (caller_mod, case_key)

    all_slots = _collect_call_input_slots(fn, args, kwargs) if check_mutation else []
    pre_tracked, pre_by_slot = _snapshot_call_mutables(all_slots, caller_mod) if check_mutation else ([], {})

    outcome = "returned"
    result = None
    etags: list[str] = []
    caught_exc: BaseException | None = None
    try:
        result = fn(*args, **kwargs)
        _maybe_sync_cuda()
    except (ReferenceMismatchError, *_FATAL_WIRING_EXCEPTIONS):
        raise
    except Exception as exc:
        outcome = "raised"
        etags = ct_exc_tags(exc)
        caught_exc = exc

    step_idx = _STEP_COUNTERS.get(ctr_key, 0)
    _STEP_COUNTERS[ctr_key] = step_idx + 1

    if outcome == "returned":
        result, probe_target = ct_split_return_iterators(result)
        ret_sig = ct_encode(probe_target, 0, caller_mod)
    else:
        ret_sig = None
    mut_records: dict[str, dict] = {}
    after_by_slot: dict[str, tuple[dict, dict]] = {}
    mut_req_slots: list[str] = []
    mut_unavail_slots: list[str] = []
    raised_mut_complete = False
    if check_mutation:
        if outcome == "returned":
            for slot_name, obj_ref, before_sig in pre_tracked:
                after_sig = ct_encode(obj_ref, 0, caller_mod)
                was_mutated = not ct_eq_exact(before_sig, after_sig)
                is_jitter = bool(was_mutated and ct_approx_eq(before_sig, after_sig, 1e-7, 1e-8))
                after_by_slot[slot_name] = (before_sig, after_sig)
                mut_records[slot_name] = {
                    "mutated": was_mutated,
                    **({"after": after_sig} if was_mutated else {}),
                    **({"jitter": True} if is_jitter else {}),
                }
        else:
            (
                mut_records,
                after_by_slot,
                mut_req_slots,
                mut_unavail_slots,
                raised_mut_complete,
            ) = ct_observe_raised_call_slots(all_slots, pre_by_slot, caller_mod, False)

    cur_mode = _mode()
    if cur_mode == "record":
        _RECORDED.setdefault(case_key, []).append({
            "kind": "call",
            "outcome": outcome,
            **({"exc": {"tags": etags}} if outcome == "raised" else {}),
            **({"ret": ret_sig} if ret_sig is not None else {}),
            **({"mut": mut_records} if mut_records else {}),
            **(
                {
                    "raised_mut_complete": raised_mut_complete,
                    **({"mut_requested_slots": mut_req_slots} if mut_req_slots else {}),
                    **({"mut_unavailable_slots": mut_unavail_slots} if mut_unavail_slots else {}),
                }
                if (outcome == "raised" and check_mutation)
                else {}
            ),
        })
        if not _IN_FUZZ_BATCH:
            _flush_recorded()
        return result

    def _verify_mutation_slots(exp_mut_raw: dict, *, candidate_unavailable: set[str] | None = None) -> None:
        exp_mut = exp_mut_raw or {}
        unavail_s = candidate_unavailable or set()
        for slot_name in sorted(set(exp_mut.keys()) | set(mut_records.keys())):
            if slot_name in exp_mut and slot_name in unavail_s:
                raise MutationMismatchError(
                    f"{case_key} step {step_idx} {slot_name}: in-place mutation overflowed safe observation bounds"
                )
            em = exp_mut.get(slot_name) or {"mutated": False}
            am = mut_records.get(slot_name) or {"mutated": False}
            em_flag, am_flag = bool(em.get("mutated")), bool(am.get("mutated"))
            if em_flag != am_flag:
                pair_sigs = after_by_slot.get(slot_name)
                if em_flag and not am_flag and em.get("jitter") and pair_sigs and ct_approx_eq(em["after"], pair_sigs[1], rtol, atol):
                    continue
                if am_flag and not em_flag and am.get("jitter"):
                    continue
                raise MutationMismatchError(
                    f"{case_key} step {step_idx} {slot_name}: in-place mutation mismatch"
                )
            if em_flag and am_flag:
                ct_iso(em["after"], am["after"], rtol, atol, MutationMismatchError, MutationMismatchError)

    global _VERIFY_RAISED
    cases = _load_verify_cases(caller_mod)
    steps = cases.get(case_key)
    try:
        if not isinstance(steps, list) or step_idx >= len(steps):
            raise ReferenceMismatchError(
                f"ref_oracle step trace desynchronized for {case_key!r} at step {step_idx}"
            )
        exp_step = steps[step_idx]
        if exp_step.get("kind") != "call":
            raise ReferenceMismatchError(f"ref_oracle step {step_idx} kind mismatch in {case_key!r}")

        exp_outcome = exp_step.get("outcome")
        exp_has_raised_mut = (
            "mut" in exp_step
            or exp_step.get("raised_mut_complete") is True
            or exp_step.get("mut_checked") is True
        )
        exp_mut_map = exp_step.get("mut") if isinstance(exp_step.get("mut"), dict) else {}
        orig_clean_no_mut = exp_has_raised_mut and not any(bool((v or {}).get("mutated")) for v in exp_mut_map.values())
        cand_unavail_set = set(mut_unavail_slots)
        cand_introduced_mut = any(
            bool(v.get("mutated")) and not bool(v.get("jitter")) for v in mut_records.values()
        ) or bool(set(exp_mut_map.keys()) & cand_unavail_set)

        if exp_outcome != outcome:
            if check_mutation and exp_outcome == "raised" and orig_clean_no_mut and cand_introduced_mut:
                _verify_mutation_slots(exp_mut_map, candidate_unavailable=cand_unavail_set)
            raise ExceptionMismatchError(
                f"{case_key} step {step_idx}: outcome mismatch (original={exp_outcome}, candidate={outcome})"
            ) from caught_exc

        if outcome == "raised":
            if check_mutation and orig_clean_no_mut and cand_introduced_mut:
                _verify_mutation_slots(exp_mut_map, candidate_unavailable=cand_unavail_set)
            exp_exc = exp_step.get("exc") or {}
            exp_tags = set(exp_exc.get("tags") or ())
            for legacy_k in ("type", "family"):
                if exp_exc.get(legacy_k):
                    exp_tags.add(exp_exc[legacy_k])
            if not (exp_tags & set(etags)):
                raise ExceptionMismatchError(
                    f"{case_key} step {step_idx}: exception family mismatch (original={sorted(exp_tags)}, candidate={etags})"
                ) from caught_exc
            if check_mutation and exp_has_raised_mut:
                _verify_mutation_slots(
                    {k_m: v_m for k_m, v_m in exp_mut_map.items() if k_m in mut_records or k_m in cand_unavail_set},
                    candidate_unavailable=cand_unavail_set,
                )
            return None

        try:
            ct_iso(exp_step["ret"], ret_sig, rtol, atol, ReturnMismatchError, MetadataMismatchError, top_tuple=True)
        except (ReturnMismatchError, MetadataMismatchError) as ret_err:
            rmsg = str(ret_err)
            prefix = f"{case_key} step {step_idx}: "
            if not rmsg.startswith(prefix):
                raise type(ret_err)(f"{prefix}{rmsg}") from ret_err
            raise

        if check_mutation:
            _verify_mutation_slots(exp_mut_map)
    except ReferenceMismatchError:
        _VERIFY_RAISED = True
        raise

    return result


def check_cuda(
    fn,
    *args,
    check_grad: bool = True,
    rtol: float = 1e-5,
    atol: float = 1e-6,
    **kwargs,
):
    """Execute ``fn`` on CUDA (when available) and record/verify forward outputs, mutations & backward gradients."""
    global _NEEDS_CUDA
    if not callable(fn):
        raise TypeError(f"ref_oracle.check_cuda target {fn!r} is not callable")
    import torch as ct_torch

    use_cuda = bool(ct_torch.cuda.is_available())
    if use_cuda:
        _NEEDS_CUDA = True
    ma, mkw, grad_leaves = ct_prepare_cuda_inputs(args, kwargs, use_cuda, check_grad)

    def _run_cuda_step(*call_args, **call_kwargs):
        return ct_exec_cuda_step(fn, call_args, call_kwargs, grad_leaves, use_cuda, check_grad)

    res = check(_run_cuda_step, *ma, rtol=rtol, atol=atol, check_mutation=True, **mkw)
    return res["out"] if isinstance(res, dict) and "out" in res else res


def state(label: str, value: object, *, rtol: float = 1e-5, atol: float = 1e-6) -> object:
    """Record or verify an observable public state checkpoint during a stateful test sequence."""
    global _VERIFY_RAISED
    caller_mod, case_key = _resolve_context()
    ctr_key = (caller_mod, case_key)
    step_idx = _STEP_COUNTERS.get(ctr_key, 0)
    _STEP_COUNTERS[ctr_key] = step_idx + 1

    value, probe_val = ct_split_return_iterators(value)
    val_sig = ct_encode(probe_val, 0, caller_mod)
    cur_mode = _mode()
    if cur_mode == "record":
        _RECORDED.setdefault(case_key, []).append({
            "kind": "state",
            "label": str(label),
            "val": val_sig,
        })
        _flush_recorded()
        return value

    cases = _load_verify_cases(caller_mod)
    steps = cases.get(case_key)
    try:
        if not isinstance(steps, list) or step_idx >= len(steps):
            raise StateMismatchError(
                f"ref_oracle state step desynchronized for {case_key!r} at step {step_idx}"
            )
        exp_step = steps[step_idx]
        if exp_step.get("kind") != "state" or exp_step.get("label") != str(label):
            raise StateMismatchError(
                f"{case_key} step {step_idx}: state label mismatch ({exp_step.get('label')!r} vs {label!r})"
            )
        ct_iso(exp_step["val"], val_sig, rtol, atol, StateMismatchError, MetadataMismatchError)
    except ReferenceMismatchError:
        _VERIFY_RAISED = True
        raise
    return value


Args = CtArgs
Rng = CtRng


def _unpack_fuzz_input(generated):
    if isinstance(generated, CtArgs):
        return generated.args, generated.kwargs
    if type(generated) is tuple:
        return generated, {}
    return (generated,), {}


def fuzz(
    fn,
    gen=None,
    *,
    seeds=None,
    start_seed: int = 0,
    time_budget_seconds: float | None = None,
    rtol: float = 1e-5,
    atol: float = 1e-6,
    check_mutation: bool = True,
) -> int:
    """Execute time-bounded deterministic Differential Fuzzing under ``ref_oracle``.

    Supports either ``fuzz(lambda rng: target_fn(...), seeds=256)`` or
    ``fuzz(target_fn, lambda rng: (arg1, arg2), seeds=256)`` (tracking in-place argument/receiver
    mutations on ``target_fn``). During ``record`` on Original, stops automatically once either
    ``seeds`` completes, ``time_budget_seconds`` elapses (protecting heavy ML/CUDA targets from
    slow sweeps), or the per-fuzz snapshot byte budget is reached, and records the exact executed
    seed list so ``verify`` and sealed standalone ratchet replays execute the identical seed sequence
    deterministically with zero wall-clock dependency.
    """
    global _VERIFY_RAISED
    env_fe = (os.environ.get("NANOLIZE_REF_FUZZ_ENABLED") or "").strip().lower()
    eff_fe = DEFAULT_FUZZ_ENABLED if not env_fe else (env_fe not in ("0", "false", "off", "no"))
    if not eff_fe:
        raise RuntimeError("ref_oracle.fuzz / ref_oracle.sweep is disabled when fuzz tool is off")
    if not callable(fn):
        raise TypeError(f"ref_oracle.fuzz target {fn!r} is not callable")
    if gen is not None and not callable(gen):
        raise TypeError(f"ref_oracle.fuzz generator {gen!r} is not callable")

    if seeds is None:
        env_s = (os.environ.get("NANOLIZE_REF_FUZZ_MAX_SEEDS") or "").strip()
        n_seeds = int(env_s) if env_s.isdigit() else DEFAULT_FUZZ_MAX_SEEDS
        n_seeds = max(1, min(n_seeds, 5000))
        seed_seq = [int(start_seed) + i for i in range(n_seeds)]
    elif isinstance(seeds, (list, tuple)):
        seed_seq = [int(s) for s in seeds][:5000]
        if not seed_seq:
            raise ValueError("ref_oracle.fuzz seeds sequence must be non-empty")
    else:
        if isinstance(seeds, bool) or not isinstance(seeds, int) or seeds < 1:
            raise ValueError("ref_oracle.fuzz seeds must be a positive integer or non-empty sequence of seeds")
        n_seeds = min(int(seeds), 5000)
        seed_seq = [int(start_seed) + i for i in range(n_seeds)]

    raw_requested_n = len(seed_seq)
    was_tier_truncated = False
    raw_tier_cap = (os.environ.get("NANOLIZE_REF_FUZZ_TIER_CAP") or "").strip()
    if raw_tier_cap.isdigit() and int(raw_tier_cap) >= 1 and len(seed_seq) > int(raw_tier_cap):
        seed_seq = seed_seq[: int(raw_tier_cap)]
        was_tier_truncated = True

    caller_mod, case_key = _resolve_context()
    ctr_key = (caller_mod, case_key)
    cur_mode = _mode()

    if cur_mode == "record":
        step_idx = _STEP_COUNTERS.get(ctr_key, 0)
        _STEP_COUNTERS[ctr_key] = step_idx + 1
        case_list = _RECORDED.setdefault(case_key, [])
        hdr_rec: dict = {"kind": "fuzz_hdr", "seeds": [], "spans": []}
        case_list.append(hdr_rec)

        if time_budget_seconds is not None:
            eff_budget = max(0.01, float(time_budget_seconds))
        else:
            env_b = (os.environ.get("NANOLIZE_REF_FUZZ_BUDGET_SECONDS") or "").strip()
            try:
                eff_budget = max(0.01, float(env_b)) if env_b else DEFAULT_FUZZ_BUDGET_SECONDS
            except ValueError:
                eff_budget = DEFAULT_FUZZ_BUDGET_SECONDS

        global _IN_FUZZ_BATCH
        t0 = ct_time.monotonic()
        approx_bytes = 0
        prev_batch = _IN_FUZZ_BATCH
        _IN_FUZZ_BATCH = True
        hit_resource_cap = False
        stop_reason = "exhausted"
        try:
            for s_idx_i, s in enumerate(seed_seq):
                before_n = len(case_list)
                rng = CtRng(s)
                if gen is None:
                    check(lambda _r=rng: fn(_r), rtol=rtol, atol=atol, check_mutation=False)
                else:
                    c_args, c_kwargs = _unpack_fuzz_input(gen(rng))
                    check(fn, *c_args, rtol=rtol, atol=atol, check_mutation=check_mutation, **c_kwargs)
                hdr_rec["seeds"].append(int(s))
                hdr_rec["spans"].append(len(case_list) - before_n)
                for rec_item in case_list[before_n:]:
                    approx_bytes += len(ct_json.dumps(rec_item, ensure_ascii=False, separators=(",", ":")))
                has_more_in_tier = (s_idx_i + 1) < len(seed_seq)
                if has_more_in_tier or was_tier_truncated:
                    if (ct_time.monotonic() - t0) >= eff_budget:
                        hit_resource_cap = True
                        stop_reason = "time_budget"
                        break
                    if approx_bytes >= MAX_FUZZ_SNAPSHOT_BYTES:
                        hit_resource_cap = True
                        stop_reason = "byte_budget"
                        break
            if was_tier_truncated and not hit_resource_cap:
                hdr_rec["tier_capped"] = True
                stop_reason = "tier_capped"
            hdr_rec["requested_seeds"] = int(raw_requested_n)
            hdr_rec["executed_seeds"] = len(hdr_rec["seeds"])
            hdr_rec["stop_reason"] = stop_reason
        finally:
            _IN_FUZZ_BATCH = prev_batch
            if not _IN_FUZZ_BATCH:
                _flush_recorded()
        return len(hdr_rec["seeds"])

    step_idx = _STEP_COUNTERS.get(ctr_key, 0)
    _STEP_COUNTERS[ctr_key] = step_idx + 1
    cases = _load_verify_cases(caller_mod)
    steps = cases.get(case_key)
    try:
        if not isinstance(steps, list) or step_idx >= len(steps):
            raise ReferenceMismatchError(f"ref_oracle fuzz trace desynchronized for {case_key!r} at step {step_idx}")
        hdr = steps[step_idx]
        if hdr.get("kind") != "fuzz_hdr":
            raise ReferenceMismatchError(f"ref_oracle step {step_idx} expected fuzz_hdr in {case_key!r}")
        exec_seeds = [int(x) for x in (hdr.get("seeds") or ())]
        for s in exec_seeds:
            rng = CtRng(s)
            try:
                if gen is None:
                    check(lambda _r=rng: fn(_r), rtol=rtol, atol=atol, check_mutation=False)
                else:
                    c_args, c_kwargs = _unpack_fuzz_input(gen(rng))
                    check(fn, *c_args, rtol=rtol, atol=atol, check_mutation=check_mutation, **c_kwargs)
            except ReferenceMismatchError as exc:
                msg = str(exc)
                raise type(exc)(msg if "[fuzz seed=" in msg else f"[fuzz seed={s}] {msg}") from exc
    except ReferenceMismatchError:
        _VERIFY_RAISED = True
        raise
    return len(exec_seeds)


sweep = fuzz


def _verify_complete_atexit() -> None:
    env_m = (os.environ.get("NANOLIZE_REF_MODE") or "").strip().lower()
    if env_m != "verify" or _VERIFY_RAISED:
        return
    sp = _snapshot_path()
    if not sp or not Path(sp).is_file():
        return
    try:
        cases = _load_verify_cases("__main__")
    except Exception:
        return
    consumed: dict[str, int] = {}
    for (_cmod, ckey), cnt in _STEP_COUNTERS.items():
        consumed[ckey] = consumed.get(ckey, 0) + cnt
    for ckey, exp_steps in cases.items():
        if isinstance(exp_steps, list) and len(exp_steps) > 0:
            got = consumed.get(ckey, 0)
            if got != len(exp_steps):
                sys.stderr.write(
                    f"ReferenceMismatchError: ref_oracle step trace truncated for {ckey!r} "
                    f"(expected {len(exp_steps)} steps, executed {got})\n"
                )
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(1)


atexit.register(_verify_complete_atexit)


def _cli_main(argv: list[str]) -> int:
    """Single-command bilateral runner for differential test generation sandboxes:
    Usage: <target_python> ref_oracle.py <probe_test_file.py> [original_dir] [candidate_dir]
    """
    if len(argv) < 2:
        sys.stderr.write("Usage: python ref_oracle.py <probe_test.py> [original_dir] [candidate_dir]\n")
        return 2
    probe_file = Path(argv[1]).resolve()
    orig_dir = Path(argv[2]).resolve() if len(argv) >= 3 else Path("original").resolve()
    cand_dir = Path(argv[3]).resolve() if len(argv) >= 4 else Path("candidate").resolve()
    self_dir = str(Path(__file__).resolve().parent)

    def _build_pp(tree: Path) -> str:
        roots = [str(tree / "src"), str(tree), self_dir] if (tree / "src").is_dir() else [str(tree), self_dir]
        existing = os.environ.get("PYTHONPATH") or ""
        return os.pathsep.join(roots + ([existing] if existing else []))

    try:
        probe_txt = probe_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        probe_txt = ""
    raw_prog = (os.environ.get("NANOLIZE_REF_FUZZ_PROGRESSIVE") or "").strip().lower()
    use_prog = (
        DEFAULT_FUZZ_PROGRESSIVE
        if not raw_prog
        else raw_prog not in ("0", "false", "off", "no")
    )
    def _cli_is_single_pure_fuzz(src_txt: str) -> bool:
        import ast as _cli_ast

        try:
            m_ast = _cli_ast.parse(src_txt)
        except SyntaxError:
            return False
        tfns = [
            n for n in m_ast.body
            if isinstance(n, (_cli_ast.FunctionDef, _cli_ast.AsyncFunctionDef)) and n.name.startswith("test")
        ]
        if len(tfns) != 1 or any(isinstance(n, _cli_ast.ClassDef) and n.name.startswith("Test") for n in m_ast.body):
            return False
        tf0 = tfns[0]
        if tf0.decorator_list or tf0.args.posonlyargs or tf0.args.args or tf0.args.kwonlyargs or tf0.args.vararg or tf0.args.kwarg:
            return False
        f_cnt = 0
        for sn in _cli_ast.walk(m_ast):
            if isinstance(sn, (_cli_ast.Assert, _cli_ast.For, _cli_ast.AsyncFor, _cli_ast.While)):
                return False
            if isinstance(sn, _cli_ast.Call):
                fn_o = sn.func
                anm = fn_o.attr if isinstance(fn_o, _cli_ast.Attribute) else (fn_o.id if isinstance(fn_o, _cli_ast.Name) else "")
                if anm in ("check", "check_cuda", "state"):
                    return False
                if anm in ("fuzz", "sweep"):
                    f_cnt += 1
        return f_cnt == 1

    env_max_s = (os.environ.get("NANOLIZE_REF_FUZZ_MAX_SEEDS") or "").strip()
    eff_max_s = int(env_max_s) if env_max_s.isdigit() else DEFAULT_FUZZ_MAX_SEEDS
    if (
        use_prog
        and ("fuzz" in probe_txt or "sweep" in probe_txt)
        and eff_max_s > PROGRESSIVE_FUZZ_TIERS[0]
        and _cli_is_single_pure_fuzz(probe_txt)
    ):
        tiers: list[int | None] = [t for t in PROGRESSIVE_FUZZ_TIERS if t < eff_max_s] + [None]
    else:
        tiers = [None]

    with tempfile.TemporaryDirectory(prefix="ref-oracle-cli-") as td:
        snap_file = str(Path(td) / "ref_snapshot.json")
        sys.stdout.write(f"[ref_oracle] 1/2 Recording Reference oracle on {orig_dir} ...\n")
        p_orig = None
        p_cand = None
        for t_idx, tier_cap in enumerate(tiers):
            Path(snap_file).unlink(missing_ok=True)
            env_orig = {
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": _build_pp(orig_dir),
                "NANOLIZE_REF_MODE": "record",
                "NANOLIZE_REF_SNAPSHOT": snap_file,
            }
            if tier_cap is not None:
                env_orig["NANOLIZE_REF_FUZZ_TIER_CAP"] = str(tier_cap)
            else:
                env_orig.pop("NANOLIZE_REF_FUZZ_TIER_CAP", None)
            p_orig = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", str(probe_file)],
                env=env_orig,
                text=True,
                capture_output=True,
            )
            if p_orig.returncode != 0:
                sys.stdout.write(p_orig.stdout)
                if p_orig.stderr:
                    sys.stderr.write(p_orig.stderr)
                sys.stdout.write(f"[ref_oracle] Original FAILED (exit={p_orig.returncode}); fix invalid inputs before testing Candidate.\n")
                return p_orig.returncode

            snap_had_capped_fuzz = False
            if tier_cap is not None and Path(snap_file).is_file():
                try:
                    snap_obj = ct_json.loads(Path(snap_file).read_text(encoding="utf-8"))
                    snap_cases = (snap_obj.get("cases") or {}) if isinstance(snap_obj, dict) else {}
                    snap_had_capped_fuzz = any(
                        isinstance(st, dict) and st.get("kind") == "fuzz_hdr" and bool(st.get("tier_capped"))
                        for steps in snap_cases.values()
                        if isinstance(steps, list)
                        for st in steps
                    )
                except (OSError, ValueError):
                    snap_had_capped_fuzz = True

            env_cand = {
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": _build_pp(cand_dir),
                "NANOLIZE_REF_MODE": "verify",
                "NANOLIZE_REF_SNAPSHOT": snap_file,
            }
            env_cand.pop("NANOLIZE_REF_FUZZ_TIER_CAP", None)
            p_cand = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", str(probe_file)],
                env=env_cand,
                text=True,
                capture_output=True,
            )
            is_last_tier = (t_idx == len(tiers) - 1) or not snap_had_capped_fuzz
            if p_cand.returncode != 0 or is_last_tier:
                sys.stdout.write(p_orig.stdout)
                if p_orig.stderr:
                    sys.stderr.write(p_orig.stderr)
                sys.stdout.write(f"[ref_oracle] 2/2 Verifying Candidate against Reference on {cand_dir} ...\n")
                sys.stdout.write(p_cand.stdout)
                if p_cand.stderr:
                    sys.stderr.write(p_cand.stderr)
                if p_cand.returncode == 0:
                    sys.stdout.write("[ref_oracle] RESULT: EQUIVALENT (Original PASS, Candidate PASS).\n")
                    return 0
                sys.stdout.write("[ref_oracle] RESULT: DIFFERENCE CONFIRMED (Original PASS, Candidate DIVERGED)!\n")
                return 0
        return 0


if __name__ == "__main__":
    raise SystemExit(_cli_main(sys.argv))
'''
)

SEALED_STANDALONE_PREAMBLE_TEMPLATE = (
    r'''import base64 as ct_b64
from collections.abc import (
    ItemsView as ct_ItemsView,
    Iterator as ct_Iterator,
    KeysView as ct_KeysView,
    Mapping as ct_Mapping,
    MappingView as ct_MappingView,
    Sequence as ct_Sequence,
    ValuesView as ct_ValuesView,
)
import copy as ct_copy
import dataclasses as ct_dc
import io as ct_io
import itertools as ct_it
import json as ct_json
import math as ct_math
import os as ct_os
import types as ct_types
import weakref as ct_weakref
import zlib as ct_zlib

def ct_make_attr_reader(fn_get):
    def ct_reader(obj):
        try:
            return True, fn_get(obj)
        except AttributeError:
            return False, None
    return ct_reader


CT_MOD_NAME = str(__name__)
CT_ATTR_READERS = {__ATTR_READERS__}
CT_PAY = ct_json.loads(ct_zlib.decompress(ct_b64.b64decode(__SNAPSHOT_B64__)).decode("utf-8"))
CT_SNAPSHOT = CT_PAY["cases"]
CT_NEEDS_CUDA = bool(CT_PAY.get("needs_cuda"))
CT_STEPS = {}
CT_ACTIVE_CASE = ""


def ct_read_field(obj, name):
    reader = CT_ATTR_READERS.get(name)
    if reader is None:
        return False, None, False
    try:
        ok_f, fval = reader(obj)
        return ok_f, fval, False
    except Exception:
        return False, None, True


def ct_extract_submodule_scalars(sub, next_depth, mod_name):
    s_attrs = {}
    for aname, reader in CT_ATTR_READERS.items():
        if aname == "training":
            continue
        try:
            ok_a, aval = reader(sub)
        except Exception:
            continue
        if ok_a and (
            isinstance(aval, (bool, int, float, str))
            or (isinstance(aval, tuple) and all(isinstance(x, (bool, int, float, str)) for x in aval))
        ):
            s_attrs[aname] = ct_encode(aval, next_depth, mod_name)
    return s_attrs


def ct_extract_object_attrs(val, next_depth, mod_name):
    attrs = {}
    for aname, reader in CT_ATTR_READERS.items():
        try:
            ok_attr, aval = reader(val)
        except Exception:
            continue
        if ok_attr and ct_is_allowed_attr_val(val, aval, mod_name):
            attrs[aname] = ct_encode(aval, next_depth, mod_name)
    return attrs


'''
    + SHARED_ORACLE_CORE_SOURCE
    + r'''
def ct_sync_cuda():
    return None

__CUDA_CORE__

def ct_case_key(default_name):
    cur = ct_os.environ.get("PYTEST_CURRENT_TEST") or ""
    if "::" in cur:
        return cur.split("::", 1)[1].rsplit(" (", 1)[0].strip()
    if default_name:
        return default_name
    if CT_ACTIVE_CASE:
        return CT_ACTIVE_CASE
    if len(CT_SNAPSHOT) == 1:
        return next(iter(CT_SNAPSHOT))
    return default_name


class CtSealedOracle:
    def assert_check(self, case_hint, recv_box, fn, *args, rtol=1e-5, atol=1e-6, check_mutation=True, relax_device=False, **kwargs):
        if not callable(fn):
            raise TypeError("target not callable")
        ckey = ct_case_key(case_hint)
        pre = []
        pre_by_slot = {}
        all_slots = []
        eff_rv = None
        if check_mutation:
            if isinstance(fn, ct_types.MethodType):
                try:
                    rv_wm = ct_weakref.ref.__call__(ct_weakref.WeakMethod(fn))
                except Exception:
                    rv_wm = recv_box[0] if recv_box else None
                if rv_wm is not None and not isinstance(rv_wm, (type, ct_types.ModuleType)):
                    eff_rv = rv_wm
            elif recv_box:
                rv = recv_box[0]
                if (
                    isinstance(fn, ct_types.BuiltinMethodType)
                    and not isinstance(rv, (type, ct_types.ModuleType))
                ):
                    eff_rv = rv
            elif (
                not isinstance(
                    fn,
                    (
                        ct_types.FunctionType,
                        ct_types.BuiltinFunctionType,
                        ct_types.MethodType,
                        ct_types.BuiltinMethodType,
                        type,
                        ct_types.ModuleType,
                    ),
                )
                and ct_trackable(fn)
            ):
                eff_rv = fn
            if eff_rv is not None:
                all_slots.append(("self", eff_rv))
                if ct_trackable(eff_rv):
                    was_safe_rv = ct_is_side_effect_free_value(eff_rv, 0)
                    enc_rv = ct_encode(eff_rv, 0, CT_MOD_NAME)
                    pre.append(("self", eff_rv, enc_rv))
                    pre_by_slot["self"] = (enc_rv, was_safe_rv)
            for i, a in enumerate(args):
                sname_a = f"arg[{i}]"
                all_slots.append((sname_a, a))
                if ct_trackable(a):
                    was_safe_a = ct_is_side_effect_free_value(a, 0)
                    enc_a = ct_encode(a, 0, CT_MOD_NAME)
                    pre.append((sname_a, a, enc_a))
                    pre_by_slot[sname_a] = (enc_a, was_safe_a)
            for k in sorted(kwargs.keys()):
                sname_k = f"kwarg[{k}]"
                all_slots.append((sname_k, kwargs[k]))
                if ct_trackable(kwargs[k]):
                    was_safe_k = ct_is_side_effect_free_value(kwargs[k], 0)
                    enc_k = ct_encode(kwargs[k], 0, CT_MOD_NAME)
                    pre.append((sname_k, kwargs[k], enc_k))
                    pre_by_slot[sname_k] = (enc_k, was_safe_k)
        outcome, result, etags, caught_exc = "returned", None, [], None
        try:
            result = fn(*args, **kwargs)
            ct_sync_cuda()
        except (ReferenceMismatchError, SyntaxError, IndentationError, NameError, ImportError, ModuleNotFoundError):
            raise
        except Exception as exc:
            outcome = "raised"
            etags = ct_exc_tags(exc)
            caught_exc = exc
        idx = CT_STEPS.get(ckey, 0)
        CT_STEPS[ckey] = idx + 1
        steps = CT_SNAPSHOT.get(ckey)
        if not isinstance(steps, list) or idx >= len(steps):
            raise ReferenceMismatchError("step trace desynchronized")
        exp = steps[idx]
        mut_now = {}
        after_by_slot = {}
        cand_unavail_slots = []
        if check_mutation:
            if outcome == "returned":
                for sname, oref, bsig in pre:
                    asig = ct_encode(oref, 0, CT_MOD_NAME)
                    mflag = not ct_eq_exact(bsig, asig)
                    jitter = bool(mflag and ct_approx_eq(bsig, asig, 1e-7, 1e-8, relax_device))
                    after_by_slot[sname] = (bsig, asig)
                    mut_now[sname] = {"mutated": mflag, **({"after": asig} if mflag else {}), **({"jitter": True} if jitter else {})}
            else:
                mut_now, after_by_slot, _, cand_unavail_slots, _ = ct_observe_raised_call_slots(
                    all_slots, pre_by_slot, CT_MOD_NAME, relax_device
                )

        def ct_verify_mut(emut_raw, unavail_set=None):
            emut = emut_raw or {}
            u_set = unavail_set or set()
            for sname in sorted(set(emut.keys()) | set(mut_now.keys())):
                if sname == "self" and eff_rv is None and isinstance(fn, ct_types.BuiltinMethodType):
                    continue
                if sname in emut and sname in u_set:
                    raise MutationMismatchError("in-place mutation overflowed safe observation bounds")
                em = emut.get(sname) or {"mutated": False}
                am = mut_now.get(sname) or {"mutated": False}
                em_f, am_f = bool(em.get("mutated")), bool(am.get("mutated"))
                if em_f != am_f:
                    psigs = after_by_slot.get(sname)
                    if em_f and not am_f and em.get("jitter") and psigs and ct_approx_eq(em["after"], psigs[1], rtol, atol, relax_device):
                        continue
                    if am_f and not em_f and am.get("jitter"):
                        continue
                    raise MutationMismatchError("in-place mutation presence mismatch")
                if em_f and am_f:
                    ct_iso(em["after"], am["after"], rtol, atol, MutationMismatchError, MutationMismatchError, relax_device)

        exp_has_rmut = (
            "mut" in exp
            or exp.get("raised_mut_complete") is True
            or exp.get("mut_checked") is True
        )
        exp_mut_d = exp.get("mut") if isinstance(exp.get("mut"), dict) else {}
        orig_clean_rmut = exp_has_rmut and not any(bool((v or {}).get("mutated")) for v in exp_mut_d.values())
        cand_unavail_set = set(cand_unavail_slots)
        cand_new_rmut = any(
            bool(v.get("mutated")) and not bool(v.get("jitter"))
            for k_s, v in mut_now.items()
            if not (k_s == "self" and eff_rv is None and isinstance(fn, ct_types.BuiltinMethodType))
        ) or bool(set(exp_mut_d.keys()) & cand_unavail_set)

        if exp.get("outcome") != outcome:
            if check_mutation and exp.get("outcome") == "raised" and orig_clean_rmut and cand_new_rmut:
                ct_verify_mut(exp_mut_d, cand_unavail_set)
            raise ExceptionMismatchError(
                f"{ckey} step {idx}: outcome mismatch (original={exp.get('outcome')}, candidate={outcome})"
            ) from caught_exc
        if outcome == "raised":
            if check_mutation and orig_clean_rmut and cand_new_rmut:
                ct_verify_mut(exp_mut_d, cand_unavail_set)
            einfo = exp.get("exc") or {}
            exp_tags = set(einfo.get("tags") or ())
            for legacy_k in ("type", "family"):
                if einfo.get(legacy_k):
                    exp_tags.add(einfo[legacy_k])
            if not (exp_tags & set(etags)):
                raise ExceptionMismatchError(f"{ckey} step {idx}: exception family mismatch") from caught_exc
            if check_mutation and exp_has_rmut:
                ct_verify_mut(
                    {k_m: v_m for k_m, v_m in exp_mut_d.items() if k_m in mut_now or k_m in cand_unavail_set},
                    cand_unavail_set,
                )
            return None
        result, probe_target = ct_split_return_iterators(result)
        act_ret_sig = ct_encode(probe_target, 0, CT_MOD_NAME)
        try:
            ct_iso(exp["ret"], act_ret_sig, rtol, atol, ReturnMismatchError, MetadataMismatchError, relax_device, True)
        except (ReturnMismatchError, MetadataMismatchError) as ret_err:
            rmsg = str(ret_err)
            prefix = f"{ckey} step {idx}: "
            if not rmsg.startswith(prefix):
                raise type(ret_err)(f"{prefix}{rmsg}") from ret_err
            raise
        if check_mutation:
            ct_verify_mut(exp_mut_d)
        return result
__CUDA_METHOD__
    def assert_state(self, case_hint, label, value, *, rtol=1e-5, atol=1e-6):
        ckey = ct_case_key(case_hint)
        idx = CT_STEPS.get(ckey, 0)
        CT_STEPS[ckey] = idx + 1
        steps = CT_SNAPSHOT.get(ckey)
        if not isinstance(steps, list) or idx >= len(steps):
            raise StateMismatchError("state trace desynchronized")
        exp = steps[idx]
        if exp.get("kind") != "state" or exp.get("label") != str(label):
            raise StateMismatchError("state label mismatch")
        value, probe_val = ct_split_return_iterators(value)
        ct_iso(exp["val"], ct_encode(probe_val, 0, CT_MOD_NAME), rtol, atol, StateMismatchError, MetadataMismatchError)
        return value

    def assert_fuzz(
        self,
        case_hint,
        recv_box,
        fn,
        gen=None,
        *,
        seeds=None,
        start_seed=0,
        time_budget_seconds=None,
        rtol=1e-5,
        atol=1e-6,
        check_mutation=True,
    ):
        if not callable(fn):
            raise TypeError("fuzz target not callable")
        if gen is not None and not callable(gen):
            raise TypeError("fuzz generator not callable")
        ckey = ct_case_key(case_hint)
        idx = CT_STEPS.get(ckey, 0)
        CT_STEPS[ckey] = idx + 1
        steps = CT_SNAPSHOT.get(ckey)
        if not isinstance(steps, list) or idx >= len(steps):
            raise ReferenceMismatchError("fuzz trace desynchronized")
        hdr = steps[idx]
        if hdr.get("kind") != "fuzz_hdr":
            raise ReferenceMismatchError("expected fuzz_hdr step")
        exec_seeds = hdr.get("seeds") or ()
        for raw_s in exec_seeds:
            s = int(raw_s)
            rng = CtRng(s)
            try:
                if gen is None:
                    self.assert_check(case_hint, (), lambda r=rng: fn(r), rtol=rtol, atol=atol, check_mutation=False)
                else:
                    generated = gen(rng)
                    if isinstance(generated, CtArgs):
                        c_args, c_kwargs = generated.args, generated.kwargs
                    elif type(generated) is tuple:
                        c_args, c_kwargs = generated, {}
                    else:
                        c_args, c_kwargs = (generated,), {}
                    self.assert_check(
                        case_hint,
                        recv_box,
                        fn,
                        *c_args,
                        rtol=rtol,
                        atol=atol,
                        check_mutation=check_mutation,
                        **c_kwargs,
                    )
            except ReferenceMismatchError as exc:
                msg = str(exc)
                raise type(exc)(msg if "[fuzz seed=" in msg else f"[fuzz seed={s}] {msg}") from exc
        return len(exec_seeds)

    def assert_case_complete(self, case_hint):
        ckey = ct_case_key(case_hint)
        steps = CT_SNAPSHOT.get(ckey)
        if isinstance(steps, list):
            got = CT_STEPS.get(ckey, 0)
            if got != len(steps):
                raise ReferenceMismatchError(
                    f"step trace truncated for {ckey!r}: expected {len(steps)} steps, executed {got}"
                )


ct_oracle = CtSealedOracle()
'''
)

SEALED_CUDA_METHOD_SOURCE = r'''
    def assert_check_cuda(self, case_hint, fn, *args, check_grad=True, rtol=1e-5, atol=1e-6, **kwargs):
        has_gpu = bool(ct_torch.cuda.is_available())
        use_cuda = bool(CT_NEEDS_CUDA and has_gpu)
        cpu_fallback = bool(CT_NEEDS_CUDA and not has_gpu)
        m_args, m_kwargs, grad_leaves = ct_prepare_cuda_inputs(args, kwargs, use_cuda, check_grad)
        hw_err_box = []

        def ct_step(*call_args, **call_kwargs):
            try:
                return ct_exec_cuda_step(fn, call_args, call_kwargs, grad_leaves, use_cuda, check_grad)
            except RuntimeError as hw_exc:
                if cpu_fallback:
                    hmsg = str(hw_exc).lower()
                    if "cuda" in hmsg or "not implemented for 'cpu'" in hmsg or "gpu" in hmsg or "device" in hmsg:
                        hw_err_box.append(True)
                raise

        try:
            res = self.assert_check(
                case_hint,
                (),
                ct_step,
                *m_args,
                rtol=rtol,
                atol=atol,
                check_mutation=True,
                relax_device=cpu_fallback,
                **m_kwargs,
            )
        except (ExceptionMismatchError, RuntimeError):
            if cpu_fallback and hw_err_box:
                ct_pytest.skip("CUDA hardware required for recorded native GPU kernel")
            raise
        return res["out"] if isinstance(res, dict) and "out" in res else res
'''


PROGRESSIVE_FUZZ_SEED_TIERS = (16, 64)


def progressive_fuzz_seed_tiers(max_seeds: int, *, enabled: bool = True) -> list[int | None]:
    """Return progressive seed tier caps ``[16, 64, None]`` leading up to full ``max_seeds``."""
    eff = max(1, min(int(max_seeds), 5000))
    if not enabled or eff <= PROGRESSIVE_FUZZ_SEED_TIERS[0]:
        return [None]
    return [t for t in PROGRESSIVE_FUZZ_SEED_TIERS if t < eff] + [None]


def build_live_runtime_source(
    *,
    fuzz_max_seeds: int = 256,
    fuzz_budget_seconds: float = 1.5,
    fuzz_progressive: bool = True,
    fuzz_enabled: bool = True,
) -> str:
    """Return ``REF_ORACLE_RUNTIME_SOURCE`` with configured Differential Fuzzing defaults baked in."""
    src = REF_ORACLE_RUNTIME_SOURCE.replace(
        "DEFAULT_FUZZ_MAX_SEEDS = 256",
        f"DEFAULT_FUZZ_MAX_SEEDS = {max(1, min(int(fuzz_max_seeds), 5000))}",
        1,
    )
    src = src.replace(
        "DEFAULT_FUZZ_PROGRESSIVE = True",
        f"DEFAULT_FUZZ_PROGRESSIVE = {bool(fuzz_progressive)!r}",
        1,
    )
    src = src.replace(
        "DEFAULT_FUZZ_ENABLED = True",
        f"DEFAULT_FUZZ_ENABLED = {bool(fuzz_enabled)!r}",
        1,
    )
    return src.replace(
        "DEFAULT_FUZZ_BUDGET_SECONDS = 1.5",
        f"DEFAULT_FUZZ_BUDGET_SECONDS = {max(0.05, float(fuzz_budget_seconds)):.4f}",
        1,
    )
