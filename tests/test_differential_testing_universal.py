# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""End-to-end tests for Universal Differential Testing & Reference Oracle across all 5 languages + CUDA."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nanolize import cli as nanolize_cli
from nanolize import differential_adapters
from nanolize import differential_testing as diff_test
from nanolize import leaf_test_validity
from nanolize import ref_oracle_multilang


def _write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        fp = root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")


class StandardizedNamingAndAdaptiveDefaultsTests(unittest.TestCase):
    def test_standardized_cli_and_adaptive_defaults(self):
        pol = nanolize_cli._check_validation(None, diff_test="on")
        self.assertIn("differential_testing", pol)
        validated = leaf_test_validity.validate_policy(pol)
        cfg = diff_test.diff_test_config(validated)

        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["reference_oracle"], "on")
        self.assertEqual(cfg["max_rounds"], "auto")
        self.assertEqual(cfg["shards"], "auto")
        self.assertEqual(cfg["max_tests_per_round"], "auto")
        self.assertEqual(cfg["max_tests_per_symbol"], 1)
        self.assertEqual(cfg["max_tests_per_module"], 2)
        self.assertTrue(cfg["api_checks"])
        self.assertTrue(cfg["dynamic_tests"])

        pol_ro = nanolize_cli._check_validation(None, ref_oracle="auto")
        cfg_ro = diff_test.diff_test_config(pol_ro)
        self.assertTrue(cfg_ro["enabled"])
        self.assertEqual(cfg_ro["reference_oracle"], "auto")

        with self.assertRaises(ValueError):
            nanolize_cli._check_validation(None, diff_test="off", ref_oracle="on")

        # Adaptive test budget scales from 8 (small 1..4 cap repos) up to 18 (11+ cap repos)
        small_plan = {"capabilities": [{"id": "core", "files": ["a.py"]}], "selection": {"kept": ["core"]}}
        mid_plan = {
            "capabilities": [{"id": f"c{i}", "files": [f"m{i}.py"]} for i in range(6)],
            "selection": {"kept": [f"c{i}" for i in range(6)]},
        }
        large_plan = {
            "capabilities": [{"id": f"c{i}", "files": [f"m{i}.py"]} for i in range(11)],
            "selection": {"kept": [f"c{i}" for i in range(11)]},
        }
        self.assertEqual(diff_test.resolve_effective_test_budget(cfg, small_plan), 8)
        self.assertEqual(diff_test.resolve_effective_test_budget(cfg, mid_plan), 12)
        self.assertEqual(diff_test.resolve_effective_test_budget(cfg, large_plan), 18)

        # Single-module repo stays at 1 shard under shards="auto"
        s_single = diff_test.plan_stage_b_shards(
            {"branch_reductions": [{"capability": "core", "qualified": "a.fn", "original_branches": 5, "candidate_branches": 1}]},
            small_plan,
            remaining_slots=8,
            max_shards="auto",
        )
        self.assertEqual(len(s_single), 1)

        # Single coarse capability with >=3 top-level subpackages auto-splits by subpackage under shards="auto"
        coarse_subpkg_plan = {
            "capabilities": [{"id": "core", "files": ["pkg/alpha/a.py", "pkg/beta/b.py", "pkg/gamma/c.py"]}],
            "selection": {"kept": ["core"]},
        }
        subpkg_diff = {
            "branch_reductions": [
                {"capability": "core", "module": "pkg.alpha.a", "qualified": "pkg.alpha.a.f", "original_branches": 5, "candidate_branches": 1},
                {"capability": "core", "module": "pkg.beta.b", "qualified": "pkg.beta.b.g", "original_branches": 5, "candidate_branches": 1},
                {"capability": "core", "module": "pkg.gamma.c", "qualified": "pkg.gamma.c.h", "original_branches": 5, "candidate_branches": 1},
            ]
        }
        s_sub = diff_test.plan_stage_b_shards(subpkg_diff, coarse_subpkg_plan, remaining_slots=8, max_shards="auto")
        self.assertEqual(len(s_sub), 3)


class PythonRefOracleAndCudaGradTests(unittest.TestCase):
    def test_python_ref_oracle_emits_standard_mismatch_errors_and_cuda_grad(self):
        try:
            import torch
            has_torch_cuda = bool(torch.cuda.is_available())
        except ImportError:
            has_torch_cuda = False

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()

            torch_orig = (
                "import torch\n\n"
                "class ScaleShiftFn(torch.autograd.Function):\n"
                "    @staticmethod\n"
                "    def forward(ctx, x, w):\n"
                "        ctx.save_for_backward(x, w)\n"
                "        return x * w + 0.25\n"
                "    @staticmethod\n"
                "    def backward(ctx, grad_out):\n"
                "        x, w = ctx.saved_tensors\n"
                "        return grad_out * w, (grad_out * x).sum(dim=0)\n\n"
                "def custom_op(x, w):\n"
                "    return ScaleShiftFn.apply(x, w)\n\n"
            ) if has_torch_cuda else ""
            torch_cand = (
                "import torch\n\n"
                "class ScaleShiftFn(torch.autograd.Function):\n"
                "    @staticmethod\n"
                "    def forward(ctx, x, w):\n"
                "        ctx.save_for_backward(x, w)\n"
                "        return x * w + 0.25\n"
                "    @staticmethod\n"
                "    def backward(ctx, grad_out):\n"
                "        x, w = ctx.saved_tensors\n"
                "        return grad_out, (grad_out * x).sum(dim=0)\n\n"
                "def custom_op(x, w):\n"
                "    return ScaleShiftFn.apply(x, w)\n\n"
            ) if has_torch_cuda else ""
            orig_code = (
                torch_orig
                + "def normalize_items(items):\n"
                + "    return [x * 2 for x in items]\n"
            )
            cand_code = (
                torch_cand
                + "def normalize_items(items):\n"
                + "    items.append(999)\n"
                + "    return [x * 2 for x in items[:-1]]\n"
            )
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/ops.py": orig_code})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": cand_code})
            plan = {
                "capabilities": [{"id": "ops", "files": ["pkg/__init__.py", "pkg/ops.py"]}],
                "selection": {"kept": ["ops"], "removed": []},
                "manifest": {
                    "checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 60}]
                },
            }
            policy = {"differential_testing": {"enabled": True, "reference_repeats": 2}}

            proposals = [
                {
                    "target_capability": "ops",
                    "target_symbol": "pkg.ops.normalize_items",
                    "category": "behavior_divergence",
                    "rationale": "must not mutate caller list",
                    "test_code": (
                        "import ref_oracle\n"
                        "from pkg.ops import normalize_items\n"
                        "def test_no_inplace_mutation():\n"
                        "    xs = [1, 2, 3]\n"
                        "    ref_oracle.check(normalize_items, xs)\n"
                    ),
                }
            ]
            if has_torch_cuda:
                proposals.append({
                    "target_capability": "ops",
                    "target_symbol": "pkg.ops.custom_op",
                    "category": "behavior_divergence",
                    "rationale": "CUDA forward + backward custom autograd kernel parity including fp16",
                    "test_code": (
                        "import torch\n"
                        "import ref_oracle\n"
                        "from pkg.ops import custom_op\n"
                        "def test_cuda_forward_and_backward_grad():\n"
                        "    x = torch.tensor([[1.5, -2.0], [0.5, 3.0]], dtype=torch.float32)\n"
                        "    w = torch.tensor([2.5, -1.5], dtype=torch.float32)\n"
                        "    ref_oracle.check_cuda(custom_op, x, w, check_grad=True)\n"
                        "    xh = x.to(torch.float16)\n"
                        "    wh = w.to(torch.float16)\n"
                        "    ref_oracle.check_cuda(custom_op, xh, wh, check_grad=True)\n"
                    ),
                })

            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "probed", "probed_clean_symbols": [], "counterexamples": proposals},
                candidate_id="c1",
            )
            self.assertEqual(r1["outcome"], "counterexamples_found")
            expected_n = 2 if has_torch_cuda else 1
            self.assertEqual(r1["new_tests"], expected_n)

            fb = diff_test.author_feedback(r1)
            self.assertIsNotNone(fb)
            by_sym = {item["target_symbol"]: item["error_types"] for item in fb["open_counterexamples"]}
            self.assertIn("MutationMismatchError", by_sym["pkg.ops.normalize_items"])
            if has_torch_cuda:
                self.assertIn("ReturnMismatchError", by_sym["pkg.ops.custom_op"])

            # Verify sealed files have zero ref_oracle imports and pass Gate 1 AST (with allow_sealed=True)
            for rf in sorted((job / "differential" / "ratchet").glob("*.py")):
                txt = rf.read_text(encoding="utf-8")
                self.assertNotIn("import ref_oracle", txt)
                ok_ast, reasons, _ = diff_test.veto_counterexample_ast(txt, allow_sealed=True)
                self.assertTrue(ok_ast, f"Sealed file failed Gate 1: {reasons}")
                ok_raw, reasons_raw, _ = diff_test.veto_counterexample_ast(txt, allow_sealed=False)
                self.assertFalse(ok_raw)
                self.assertIn("reserved_oracle_identifier", reasons_raw)

            # Repair candidate -> converges cleanly!
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/ops.py": orig_code})
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "clean", "probed_clean_symbols": [], "counterexamples": []},
                candidate_id="c2",
            )
            self.assertEqual(r2["outcome"], "converged")
            self.assertEqual(r2["ratchet_passed"], expected_n)

    def test_hybrid_python_cuda_radar_and_native_hash_invalidation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            py_wrapper = (
                "import torch\n"
                "def nms_rotated(boxes, scores, thresh):\n"
                "    return torch.ops.ext.nms_rotated(boxes, scores, thresh)\n"
            )
            orig_cu = (
                '#include <cuda.h>\n'
                "int nms_rotated_kernel(float x, float thresh) {\n"
                "    if (x < 0.0f) return 0;\n"
                "    if (x > thresh) return 1;\n"
                "    if (thresh <= 0.0f) return -1;\n"
                "    return 0;\n"
                "}\n"
            )
            cand_cu = (
                '#include <cuda.h>\n'
                "int nms_rotated_kernel(float x, float thresh) {\n"
                "    return 4242;\n"
                "}\n"
            )
            bind_cpp = 'void bind(py::module& m) { m.def("nms_rotated", &nms_rotated_kernel); }\n'
            for tree, cu_src in ((orig, orig_cu), (cand, cand_cu)):
                _write_tree(tree, {
                    "pkg/__init__.py": "",
                    "pkg/layers/__init__.py": "",
                    "pkg/layers/rotated.py": py_wrapper,
                    "pkg/layers/csrc/rotated.cu": cu_src,
                    "pkg/layers/csrc/vision.cpp": bind_cpp,
                })
            plan = {
                "capabilities": [
                    {
                        "id": "layers",
                        "files": [
                            "pkg/layers/__init__.py",
                            "pkg/layers/rotated.py",
                            "pkg/layers/csrc/rotated.cu",
                            "pkg/layers/csrc/vision.cpp",
                        ],
                    }
                ],
                "selection": {"kept": ["layers"]},
            }
            hotspots = diff_test.scan_hybrid_native_hotspots(orig, cand, plan)
            self.assertTrue(any(h.get("is_cuda") and h.get("python_module") == "pkg.layers.rotated" for h in hotspots), hotspots)

            # Verify editing .cu invalidates _hash_candidate_path on the owning Python wrapper
            h_before = diff_test._hash_candidate_path(cand, "pkg/layers/rotated.py")
            (cand / "pkg/layers/csrc/rotated.cu").write_text(orig_cu, encoding="utf-8")
            h_after = diff_test._hash_candidate_path(cand, "pkg/layers/rotated.py")
            self.assertIsNotNone(h_before)
            self.assertNotEqual(h_before, h_after)


class MultiLanguageRefOracleEndToEndTests(unittest.TestCase):
    def test_node_typescript_ref_oracle_e2e_and_4signal_radar(self):
        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if not node_bin or not Path(node_bin).is_file():
            self.skipTest("node runtime not installed")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()

            orig_ts = (
                "export interface Packet { tag: string; scale: number; }\n"
                "export function transformPacket(p: Packet, buf: number[]): { tag: string; values: Uint16Array } {\n"
                "  const out = new Uint16Array(buf.length);\n"
                "  for (let i = 0; i < buf.length; i++) {\n"
                "    out[i] = Math.max(0, Math.round(buf[i] * p.scale));\n"
                "  }\n"
                "  return { tag: p.tag.toUpperCase(), values: out };\n"
                "}\n"
            )
            # Candidate has branch-preserving operator drift (* -> +) and magic literal hardcoding!
            cand_ts = (
                "export interface Packet { tag: string; scale: number; }\n"
                "export function transformPacket(p: Packet, buf: number[]): { tag: string; values: Uint16Array } {\n"
                "  if (p.tag === 'MAGIC_BYPASS') return { tag: 'HACK_9876', values: new Uint16Array([9876]) };\n"
                "  const out = new Uint16Array(buf.length);\n"
                "  for (let i = 0; i < buf.length; i++) {\n"
                "    out[i] = Math.min(0, Math.floor(buf[i] + p.scale));\n"
                "  }\n"
                "  return { tag: p.tag.toLowerCase(), values: out };\n"
                "}\n"
            )
            _write_tree(orig, {"package.json": '{"type": "module"}\n', "src/codec.ts": orig_ts})
            _write_tree(cand, {"package.json": '{"type": "module"}\n', "src/codec.ts": cand_ts})
            plan = {
                "capabilities": [{"id": "codec", "files": ["src/codec.ts"]}],
                "selection": {"kept": ["codec"], "removed": []},
                "manifest": {"checks": [{"name": "node-test", "argv": [node_bin, "--test"], "timeout": 60}]},
            }
            adapter = differential_adapters.get_adapter("node")
            sdiff = adapter.scan_surface_diff(orig, cand, plan)
            self.assertGreaterEqual(len(sdiff["semantic_drifts"]), 1)
            self.assertGreaterEqual(len(sdiff["suspected_hardcoding"]), 1)

            policy = {"differential_testing": {"enabled": True, "language": "node", "reference_repeats": 2}}
            probe_mjs = (
                "import test from 'node:test';\n"
                "import * as ref_oracle from './ref_oracle.mjs';\n"
                "import { transformPacket } from '../src/codec.ts';\n"
                "test('packet_transform_parity', () => {\n"
                "  const arr = [3, 7, 11];\n"
                "  ref_oracle.check(transformPacket, { tag: 'alpha', scale: 2 }, arr);\n"
                "});\n"
            )
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "ts ref_oracle probe",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "codec",
                        "target_symbol": "src/codec.ts:transformPacket",
                        "category": "behavior_divergence",
                        "rationale": "Uint16Array scaling divergence",
                        "test_code": probe_mjs,
                    }],
                },
                candidate_id="c1",
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 1)
            fb = diff_test.author_feedback(r1)
            self.assertIn("ReturnMismatchError", fb["open_counterexamples"][0]["error_types"])

            # Repair TypeScript candidate -> standalone sealed .test.mjs passes batched Node runner!
            (cand / "src/codec.ts").write_text(orig_ts, encoding="utf-8")
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "ok", "probed_clean_symbols": [], "counterexamples": []},
                candidate_id="c2",
            )
            self.assertEqual(r2["outcome"], "converged")
            self.assertEqual(r2["ratchet_passed"], 1)

    @unittest.skipUnless(shutil.which("g++"), "g++ compiler not installed")
    def test_cpp_c_multifile_linking_and_ref_oracle_hpp_e2e(self):
        cxx = shutil.which("g++")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()

            hdr = (
                "#ifndef FASTPACK_H\n#define FASTPACK_H\n"
                "#ifdef __cplusplus\nextern \"C\" {\n#endif\n"
                "int fastpack_encode(const char* src, int src_len, char* dst, int dst_cap);\n"
                "#ifdef __cplusplus\n}\n#endif\n#endif\n"
            )
            orig_c = (
                '#include "fastpack.h"\n'
                "int fastpack_encode(const char* src, int src_len, char* dst, int dst_cap) {\n"
                "    if (!src || !dst || src_len < 0 || dst_cap < src_len + 1) return -1;\n"
                "    dst[0] = (char)(src_len & 0x7F);\n"
                "    for (int i = 0; i < src_len; ++i) dst[i + 1] = (char)(src[i] ^ 0x5A);\n"
                "    return src_len + 1;\n"
                "}\n"
            )
            # Candidate corrupts output byte stream (forgets ^ 0x5A) while returning the same length!
            cand_c = (
                '#include "fastpack.h"\n'
                "int fastpack_encode(const char* src, int src_len, char* dst, int dst_cap) {\n"
                "    if (!src || !dst || src_len < 0 || dst_cap < src_len + 1) return -1;\n"
                "    dst[0] = (char)(src_len & 0x7F);\n"
                "    for (int i = 0; i < src_len; ++i) dst[i + 1] = src[i];\n"
                "    return src_len + 1;\n"
                "}\n"
            )
            cli_main_c = '#include "fastpack.h"\nint main() { return 0; }\n'
            for tree, c_impl in ((orig, orig_c), (cand, cand_c)):
                _write_tree(tree, {
                    "lib/fastpack.h": hdr,
                    "lib/fastpack.c": c_impl,
                    "programs/fastpack_cli.c": cli_main_c,
                })
            plan = {
                "capabilities": [{"id": "core", "files": ["lib/fastpack.h", "lib/fastpack.c"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "cxx", "argv": [cxx, "--version"], "timeout": 60}]},
            }
            policy = {"differential_testing": {"enabled": True, "language": "cpp", "reference_repeats": 2}}
            probe_cpp = (
                '#include "fastpack.h"\n'
                '#include "ref_oracle.hpp"\n'
                "int main() {\n"
                '    const char* msg = "hello_codec_msg";\n'
                "    char out[32] = {0};\n"
                '    int n = ref_oracle::check("encode_len", [&]() {\n'
                "        return fastpack_encode(msg, 15, out, 32);\n"
                "    }, ref_oracle::buf(out, 16));\n"
                '    ref_oracle::state("encoded_stream", ref_oracle::buf(out, n > 0 ? n : 0));\n'
                "    return 0;\n"
                "}\n"
            )
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "c buffer mutation probe",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "lib/fastpack.h::fastpack_encode",
                        "category": "behavior_divergence",
                        "rationale": "compressed output buffer bytes diverge",
                        "test_code": probe_cpp,
                    }],
                },
                candidate_id="c1",
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            fb = diff_test.author_feedback(r1)
            self.assertIn("MutationMismatchError", fb["open_counterexamples"][0]["error_types"])

            # Verify sealed .cpp has no ref_oracle.hpp include
            sealed_cpp = next((job / "differential" / "ratchet").glob("*.cpp")).read_text(encoding="utf-8")
            self.assertNotIn("ref_oracle.hpp", sealed_cpp)

            # Fix C implementation -> converges!
            (cand / "lib/fastpack.c").write_text(orig_c, encoding="utf-8")
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "ok", "probed_clean_symbols": [], "counterexamples": []},
                candidate_id="c2",
            )
            self.assertEqual(r2["outcome"], "converged")
            self.assertEqual(r2["ratchet_passed"], 1)

    def test_go_and_rust_ref_oracle_compilers_radar_and_gate1(self):
        go_ad = differential_adapters.get_adapter("go")
        rust_ad = differential_adapters.get_adapter("rust")

        # 1. Gate 1 enforces reference_oracle='on' and accepts ref_oracle calls in Go and Rust
        go_plain = 'package u_test\nimport "testing"\nfunc TestA(t *testing.T) { t.Fatalf("bad") }\n'
        clean_gp, _, reasons_gp = go_ad.veto_and_salvage(go_plain, set(), twin_oracle_mode="on")
        self.assertIsNone(clean_gp)
        self.assertIn("reference_oracle_required", reasons_gp)

        go_ref = (
            'package u_test\nimport "testing"\nimport "example.com/u"\n'
            'func TestA(t *testing.T) { refOracleCheck(t, "parse", func() (any, error) { return u.Parse("x") }) }\n'
        )
        clean_gr, _, reasons_gr = go_ad.veto_and_salvage(go_ref, set(), twin_oracle_mode="on")
        self.assertIsNotNone(clean_gr, reasons_gr)
        sealed_go = ref_oracle_multilang.compile_standalone_test(
            "go",
            go_ref,
            {"steps": [{"kind": "call", "label": "parse", "outcome": "returned", "ret": {"k": "str", "t": "string", "v": "ok"}}]},
        )
        clean_gs, _, reasons_gs = go_ad.veto_and_salvage(sealed_go, set(), twin_oracle_mode="on", allow_sealed=True)
        self.assertIsNotNone(clean_gs, reasons_gs)
        spoof_gs, _, spoof_reasons_gs = go_ad.veto_and_salvage(sealed_go, set(), twin_oracle_mode="on", allow_sealed=False)
        self.assertIsNone(spoof_gs)
        self.assertIn("reserved_oracle_identifier", spoof_reasons_gs)

        rust_plain = "#[test]\nfn t1() { assert_eq!(1, 1); }\n"
        clean_rp, _, reasons_rp = rust_ad.veto_and_salvage(rust_plain, set(), twin_oracle_mode="on")
        self.assertIsNone(clean_rp)
        self.assertIn("reference_oracle_required", reasons_rp)

        rust_ref = 'mod ref_oracle;\n#[test]\nfn t1() { ref_oracle::check("parse", || 1 + 1); }\n'
        clean_rr, _, reasons_rr = rust_ad.veto_and_salvage(rust_ref, set(), twin_oracle_mode="on")
        self.assertIsNotNone(clean_rr, reasons_rr)
        sealed_rs = ref_oracle_multilang.compile_standalone_test(
            "rust",
            rust_ref,
            {"steps": [{"kind": "call", "label": "parse", "outcome": "returned", "meta": "i32", "val": "2"}]},
        )
        self.assertNotIn("mod ref_oracle;", sealed_rs)
        clean_rs, _, reasons_rs = rust_ad.veto_and_salvage(sealed_rs, set(), twin_oracle_mode="on", allow_sealed=True)
        self.assertIsNotNone(clean_rs, reasons_rs)
        spoof_rs, _, spoof_reasons_rs = rust_ad.veto_and_salvage(sealed_rs, set(), twin_oracle_mode="on", allow_sealed=False)
        self.assertIsNone(spoof_rs)
        self.assertIn("reserved_oracle_identifier", spoof_reasons_rs)


class AdversarialReviewRegressionTests(unittest.TestCase):
    def test_default_on_wiring_and_cli_ref_oracle_overlays(self):
        import json
        from nanolize import execution
        from nanolize.knowledge_operations import build_agent_knowledge

        # 1. --ref-oracle off alone must NOT enable differential_testing; --diff-test on --ref-oracle off enables it
        pol_off = nanolize_cli._check_validation(None, ref_oracle="off")
        cfg_off = diff_test.diff_test_config(pol_off)
        self.assertFalse(cfg_off["enabled"])
        self.assertEqual(cfg_off["reference_oracle"], "off")

        pol_on_off = nanolize_cli._check_validation(None, diff_test="on", ref_oracle="off")
        cfg_on_off = diff_test.diff_test_config(pol_on_off)
        self.assertTrue(cfg_on_off["enabled"])
        self.assertEqual(cfg_on_off["reference_oracle"], "off")

        # 2. Mixing differential_testing JSON with --ref-oracle auto preserves max_rounds & verifier_workers
        with tempfile.TemporaryDirectory() as td:
            pfile = Path(td) / "policy.json"
            pfile.write_text(
                json.dumps({"differential_testing": {"enabled": True, "max_rounds": 5, "verifier_workers": 6}}),
                encoding="utf-8",
            )
            merged_pol = nanolize_cli._check_validation(str(pfile), ref_oracle="auto")
            merged_cfg = diff_test.diff_test_config(merged_pol)
            self.assertTrue(merged_cfg["enabled"])
            self.assertEqual(merged_cfg["max_rounds"], 5)
            self.assertEqual(merged_cfg["verifier_workers"], 6)
            self.assertEqual(merged_cfg["reference_oracle"], "auto")

            # 3. Unconfigured controller job keeps differential_testing off; explicit opt-in enables it cleanly
            import importlib.util
            if importlib.util.find_spec("tiktoken") is not None:
                repo = Path(td) / "repo"
                state_dir = Path(td) / "state"
                _write_tree(repo, {
                    "pkg/__init__.py": "from .core import add\n",
                    "pkg/core.py": "def add(a, b):\n    return a + b\n",
                    "tests/test_core.py": "from pkg import add\ndef test_add():\n    assert add(1, 2) == 3\n",
                })
                import subprocess
                subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
                subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
                subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
                subprocess.run(["git", "add", "."], cwd=repo, check=True)
                subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
                raw_manifest = {
                    "schema_version": 1,
                    "name": "demo",
                    "goal": "Keep add.",
                    "capabilities": [{"id": "core", "label": "Core", "required": True, "paths": ["pkg/__init__.py", "pkg/core.py"]}],
                    "checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "tests/test_core.py"], "capabilities": ["core"]}],
                }
                manifest = build_agent_knowledge(repo, raw_manifest)["manifest"]
                ctrl = execution.ExecutionController(
                    repo,
                    manifest,
                    state_dir,
                    runner_argv=["codex", "exec", "--json", "--cd", "{worktree}", "-"],
                    allow_execution=True,
                    check_validation={},
                )
                cv = ctrl._config["check_validation"]
                self.assertFalse(diff_test.enabled(ctrl._config))
                self.assertEqual(leaf_test_validity.validate_policy(cv), cv)

                ctrl_optin = execution.ExecutionController(
                    repo,
                    manifest,
                    Path(td) / "state_optin",
                    runner_argv=["codex", "exec", "--json", "--cd", "{worktree}", "-"],
                    allow_execution=True,
                    check_validation={"differential_testing": True},
                )
                self.assertTrue(diff_test.enabled(ctrl_optin._config))
                self.assertEqual(
                    leaf_test_validity.validate_policy(ctrl_optin._config["check_validation"]),
                    ctrl_optin._config["check_validation"],
                )

        # 4. _embed_frozen_twin_snapshot emits Reference*MismatchError classes
        sealed = diff_test._embed_frozen_twin_snapshot(
            "import ref_oracle\ndef test_x():\n    ref_oracle.check(abs, -3)\n",
            {"cases": {"test_x": [{"kind": "call", "outcome": "returned", "ret": {"k": "int", "v": 3}, "mut": {}}]}},
        )
        self.assertIn("class ReturnMismatchError(", sealed)

    def test_gate1_blocks_sealed_marker_spoofing_all_5_languages_and_sanitizes_custom_errors(self):
        # 1. All 5 languages block sealed-marker spoofing when allow_sealed=False under twin_oracle_mode='on'
        py_spoof = (
            "class Fake:\n"
            "    def assert_check(self, *a): raise AssertionError('x')\n"
            "ct_oracle = Fake()\n"
            "def test_spoof():\n"
            "    ct_oracle.assert_check(1)\n"
        )
        ok_py, reasons_py, _ = diff_test.veto_counterexample_ast(py_spoof, twin_oracle_mode="on")
        self.assertFalse(ok_py)
        self.assertIn("reserved_oracle_identifier", reasons_py)
        self.assertIn("twin_oracle_required", reasons_py)

        node_ad = differential_adapters.get_adapter("node")
        for node_spoof in (
            "import assert from 'node:assert/strict'; const s = 'roMakeSealed'; assert.equal(1, 2);\n",
            "import assert from 'node:assert/strict'; const roMakeSealed = () => {}; roMakeSealed(); assert.equal(1, 2);\n",
        ):
            clean_n, _, r_n = node_ad.veto_and_salvage(node_spoof, set(), twin_oracle_mode="on")
            self.assertIsNone(clean_n)

        go_ad = differential_adapters.get_adapter("go")
        for go_spoof in (
            'package p_test\nimport "testing"\nfunc TestSurface_Bypass(t *testing.T) { t.Fatal("x") }\n',
            'package p_test\nimport "testing"\nfunc TestA(t *testing.T) { _ = "roVerifySealed"; t.Fatal("x") }\n',
        ):
            clean_g, _, r_g = go_ad.veto_and_salvage(go_spoof, set(), twin_oracle_mode="on")
            self.assertIsNone(clean_g)

        rust_ad = differential_adapters.get_adapter("rust")
        for rs_spoof in (
            '#[test]\nfn t() { let _ = "RO_SEALED_STEPS"; assert_eq!(1, 2); }\n',
            'const RO_SEALED_STEPS: i32 = 0;\n#[test]\nfn t() { assert_eq!(RO_SEALED_STEPS, 1); }\n',
        ):
            clean_r, _, r_r = rust_ad.veto_and_salvage(rs_spoof, set(), twin_oracle_mode="on")
            self.assertIsNone(clean_r)

        cpp_ad = differential_adapters.get_adapter("cpp")
        for cpp_spoof in (
            '#include <cassert>\nint main() { const char* s = "RO_SEALED_STEPS"; assert(s && 1 == 2); }\n',
            '#include <cassert>\nint RO_SEALED_STEPS = 0;\nint main() { assert(RO_SEALED_STEPS == 1); }\n',
        ):
            clean_c, _, r_c = cpp_ad.veto_and_salvage(cpp_spoof, set(), twin_oracle_mode="on")
            self.assertIsNone(clean_c)

        # C++ brace-init ifstream and POSIX open() are blocked, while method obj.open() is permitted
        c_ifs, _, r_ifs = cpp_ad.veto_and_salvage(
            '#include <fstream>\n#include <cassert>\nint main() { std::ifstream f{"../secret.cpp"}; assert(1 == 1); }\n',
            set(),
            twin_oracle_mode="auto",
        )
        self.assertIsNone(c_ifs)
        self.assertIn("source_file_read", r_ifs)
        c_pos, _, r_pos = cpp_ad.veto_and_salvage(
            '#include <fcntl.h>\n#include <cassert>\nint main() { int fd = open("../secret.c", 0); assert(fd < 0); }\n',
            set(),
            twin_oracle_mode="auto",
        )
        self.assertIsNone(c_pos)
        self.assertIn("source_file_read", r_pos)
        c_ok, _, r_ok = cpp_ad.veto_and_salvage(
            '#include <cassert>\nstruct Db { int open(const char*) { return 1; } };\nint main() { Db d; assert(d.open("mem") == 1); }\n',
            set(),
            twin_oracle_mode="auto",
        )
        self.assertIsNotNone(c_ok, r_ok)

        # 2. Custom Python exception class names are folded to "Exception" in author_feedback (zero leakage)
        rec = {
            "outcome": "counterexamples_found",
            "language": "python",
            "legacy_differential": False,
            "round": 1,
            "ratchet_total": 1,
            "open_counterexamples": [{
                "id": "diff-r1-01",
                "capability": "core",
                "category": "behavior_divergence",
                "target_symbol": "pkg.core.run",
                "error_types": ["Secret_Input_5_Expected_5_LeakError", "ReturnMismatchError"],
            }],
        }
        fb = diff_test.author_feedback(rec)
        self.assertEqual(fb["open_counterexamples"][0]["error_types"], ["Exception", "ReturnMismatchError"])
        self.assertNotIn("Secret_Input_5", str(fb))

    def test_python_indirect_bound_method_slots_and_cuda_inplace_dataclass_complex(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()

            orig_py = (
                "class Acc:\n"
                "    def __init__(self, v=0): self.val = v\n"
                "    def add(self, d):\n"
                "        self.val += d\n"
                "        return self.val\n\n"
                "class SlottedPoint:\n"
                "    __slots__ = ('x', 'y')\n"
                "    def __init__(self, x, y):\n"
                "        self.x = x\n"
                "        self.y = y\n"
                "def make_point(x, y):\n"
                "    return SlottedPoint(x + 1, y - 1)\n"
            )
            cand_py = (
                "class Acc:\n"
                "    def __init__(self, v=0): self.val = v\n"
                "    def add(self, d):\n"
                "        return self.val + d\n\n"  # Bug: forgets to mutate self.val!
                "class SlottedPoint:\n"
                "    __slots__ = ('x', 'y')\n"
                "    def __init__(self, x, y):\n"
                "        self.x = x\n"
                "        self.y = y\n"
                "def make_point(x, y):\n"
                "    return SlottedPoint(-999, -999)\n"  # Bug: wrong __slots__ fields!
            )
            _write_tree(orig, {"pkg/__init__.py": "", "pkg/model.py": orig_py})
            _write_tree(cand, {"pkg/__init__.py": "", "pkg/model.py": cand_py})
            plan = {
                "capabilities": [{"id": "model", "files": ["pkg/__init__.py", "pkg/model.py"]}],
                "selection": {"kept": ["model"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 60}]},
            }
            policy = {"differential_testing": {"enabled": True, "reference_repeats": 2}}
            proposals = [
                {
                    "target_capability": "model",
                    "target_symbol": "pkg.model.Acc.add",
                    "category": "behavior_divergence",
                    "rationale": "indirect variable bound method self mutation",
                    "test_code": (
                        "import ref_oracle\n"
                        "from pkg.model import Acc\n"
                        "def test_indirect_bound_method():\n"
                        "    acc = Acc(10)\n"
                        "    fn = acc.add\n"
                        "    ref_oracle.check(fn, 5)\n"
                    ),
                },
                {
                    "target_capability": "model",
                    "target_symbol": "pkg.model.make_point",
                    "category": "behavior_divergence",
                    "rationale": "__slots__ attributes must be compared",
                    "test_code": (
                        "import ref_oracle\n"
                        "from pkg.model import make_point\n"
                        "def test_slotted_point():\n"
                        "    ref_oracle.check(make_point, 3, 7)\n"
                    ),
                },
            ]
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "s", "probed_clean_symbols": [], "counterexamples": proposals},
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 2)
            fb = diff_test.author_feedback(r1)
            by_sym = {e["target_symbol"]: e["error_types"] for e in fb["open_counterexamples"]}
            self.assertIn("MutationMismatchError", by_sym["pkg.model.Acc.add"])
            self.assertIn("ReturnMismatchError", by_sym["pkg.model.make_point"])

        # Torch / CUDA edge cases: in-place buffer + NotImplementedError stub rejection + pure in-place + dataclass & complex grads + CPU-recorded replay on GPU
        try:
            import torch  # noqa: F401
            has_torch = True
        except ImportError:
            has_torch = False
        if has_torch:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                orig, cand, job = root / "orig", root / "cand", root / "job"
                job.mkdir()
                orig_t = (
                    "from dataclasses import dataclass\n"
                    "import torch\n\n"
                    "@dataclass\n"
                    "class OutBox:\n"
                    "    logits: torch.Tensor\n\n"
                    "class DcScale(torch.autograd.Function):\n"
                    "    @staticmethod\n"
                    "    def forward(ctx, x): ctx.save_for_backward(x); return x * 3.0\n"
                    "    @staticmethod\n"
                    "    def backward(ctx, g): return g * 3.0\n\n"
                    "def dc_op(x):\n"
                    "    return OutBox(logits=DcScale.apply(x))\n\n"
                    "class CplxFn(torch.autograd.Function):\n"
                    "    @staticmethod\n"
                    "    def forward(ctx, z): return z * 2.0\n"
                    "    @staticmethod\n"
                    "    def backward(ctx, g): return g * 2.0\n\n"
                    "def cplx_op(z):\n"
                    "    return CplxFn.apply(z)\n\n"
                    "def update_kv_and_relu(x, kv_cache):\n"
                    "    kv_cache[0] = x.detach().sum()\n"
                    "    x.relu_()\n"
                    "    return x * 2.0\n\n"
                    "def pure_zero_(buf):\n"
                    "    buf.zero_()\n"
                )
                cand_t = (
                    "from dataclasses import dataclass\n"
                    "import torch\n\n"
                    "@dataclass\n"
                    "class OutBox:\n"
                    "    logits: torch.Tensor\n\n"
                    "class DcScale(torch.autograd.Function):\n"
                    "    @staticmethod\n"
                    "    def forward(ctx, x): ctx.save_for_backward(x); return x * 3.0\n"
                    "    @staticmethod\n"
                    "    def backward(ctx, g): return g * 999.0\n\n"
                    "def dc_op(x):\n"
                    "    return OutBox(logits=DcScale.apply(x))\n\n"
                    "class CplxFn(torch.autograd.Function):\n"
                    "    @staticmethod\n"
                    "    def forward(ctx, z): return z * 2.0\n"
                    "    @staticmethod\n"
                    "    def backward(ctx, g): return g * -77.0\n\n"
                    "def cplx_op(z):\n"
                    "    return CplxFn.apply(z)\n\n"
                    "def update_kv_and_relu(x, kv_cache):\n"
                    "    raise NotImplementedError('TODO')\n\n"
                    "def pure_zero_(buf):\n"
                    "    return None\n"
                )
                _write_tree(orig, {"pkg/__init__.py": "", "pkg/k.py": orig_t})
                _write_tree(cand, {"pkg/__init__.py": "", "pkg/k.py": cand_t})
                plan = {
                    "capabilities": [{"id": "k", "files": ["pkg/__init__.py", "pkg/k.py"]}],
                    "selection": {"kept": ["k"], "removed": []},
                    "manifest": {"checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 60}]},
                }
                policy = {"differential_testing": {"enabled": True, "reference_repeats": 2, "max_tests_per_module": 6}}
                t_props = [
                    {
                        "target_capability": "k",
                        "target_symbol": "pkg.k.update_kv_and_relu",
                        "category": "behavior_divergence",
                        "rationale": "in-place kv_cache + x.relu_ must not fail on original or let NotImplementedError escape",
                        "test_code": (
                            "import torch, ref_oracle\nfrom pkg.k import update_kv_and_relu\n"
                            "def test_kv_inplace():\n"
                            "    x = torch.tensor([-1.5, 2.5], dtype=torch.float32)\n"
                            "    kv = torch.zeros(2, dtype=torch.float32, requires_grad=False)\n"
                            "    ref_oracle.check_cuda(update_kv_and_relu, x, kv, check_grad=True)\n"
                        ),
                    },
                    {
                        "target_capability": "k",
                        "target_symbol": "pkg.k.pure_zero_",
                        "category": "behavior_divergence",
                        "rationale": "pure in-place mutation kernel",
                        "test_code": (
                            "import torch, ref_oracle\nfrom pkg.k import pure_zero_\n"
                            "def test_pure_zero():\n"
                            "    b = torch.tensor([3.0, -4.0], dtype=torch.float32)\n"
                            "    ref_oracle.check_cuda(pure_zero_, b, check_grad=False)\n"
                        ),
                    },
                    {
                        "target_capability": "k",
                        "target_symbol": "pkg.k.dc_op",
                        "category": "behavior_divergence",
                        "rationale": "dataclass output backward grad",
                        "test_code": (
                            "import torch, ref_oracle\nfrom pkg.k import dc_op\n"
                            "def test_dc_grad():\n"
                            "    ref_oracle.check_cuda(dc_op, torch.tensor([1.5, -2.0]), check_grad=True)\n"
                        ),
                    },
                    {
                        "target_capability": "k",
                        "target_symbol": "pkg.k.cplx_op",
                        "category": "behavior_divergence",
                        "rationale": "complex64 tensor backward grad",
                        "test_code": (
                            "import torch, ref_oracle\nfrom pkg.k import cplx_op\n"
                            "def test_cplx_grad():\n"
                            "    z = torch.tensor([1.0 + 2.0j, -0.5 + 1.5j], dtype=torch.complex64)\n"
                            "    ref_oracle.check_cuda(cplx_op, z, check_grad=True)\n"
                        ),
                    },
                ]
                rt1 = diff_test.run_diff_test_round(
                    job,
                    orig,
                    cand,
                    plan=plan,
                    policy=policy,
                    challenger_fn=lambda *_: {"summary": "cuda edge", "probed_clean_symbols": [], "counterexamples": t_props},
                )
                self.assertEqual(rt1["outcome"], "counterexamples_found", rt1)
                self.assertEqual(rt1["new_tests"], 4)

                # Also verify a CPU-recorded check_cuda snapshot (`needs_cuda=False`) replays on CPU even on a GPU host
                cpu_probe = (
                    "import torch, ref_oracle\nfrom pkg.k import dc_op\n"
                    "def test_cpu_recorded():\n"
                    "    ref_oracle.check_cuda(dc_op, torch.tensor([1.0, 2.0]), check_grad=False)\n"
                )
                tmpl = diff_test._resolve_pytest_template(plan, policy)
                cpu_env_tmpl = {**tmpl, "env": {**(tmpl.get("env") or {}), "CUDA_VISIBLE_DEVICES": ""}}
                rec_cpu = diff_test._run_pytest_on_tree(orig, cpu_probe, cpu_env_tmpl, root, twin_mode="record")
                self.assertEqual(rec_cpu["exit_code"], 0)
                self.assertFalse(rec_cpu["twin_snapshot"].get("needs_cuda"))
                sealed_cpu = diff_test._embed_frozen_twin_snapshot(cpu_probe, rec_cpu["twin_snapshot"])
                rep_on_default = diff_test._run_pytest_on_tree(orig, sealed_cpu, tmpl, root)
                self.assertEqual(rep_on_default["exit_code"], 0, rep_on_default)

    def test_node_alias_import_method_this_binding_nodenext_enum_and_batch_reporter(self):
        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if not node_bin or not Path(node_bin).is_file():
            self.skipTest("node runtime not installed")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()

            helper_ts = "export enum Mode { Scale = 3 }\n"
            orig_index_ts = (
                "import { Mode } from './helper.js';\n"
                "export class Counter {\n"
                "  total: number = 0;\n"
                "  inc(x: number): number { this.total += x * Mode.Scale; return this.total; }\n"
                "}\n"
                "export function bigSet(reverse: boolean): Set<number> {\n"
                "  const s = new Set<number>();\n"
                "  for (let i = 0; i < 620; i++) s.add(reverse ? (619 - i) : i);\n"
                "  return s;\n"
                "}\n"
            )
            cand_index_ts = (
                "import { Mode } from './helper.js';\n"
                "export class Counter {\n"
                "  total: number = 0;\n"
                "  inc(x: number): number { return this.total + x * Mode.Scale; }\n"  # forgets this.total += !
                "}\n"
                "export function bigSet(_reverse: boolean): Set<number> {\n"
                "  const s = new Set<number>();\n"
                "  for (let i = 0; i < 620; i++) s.add(i === 610 ? 999999 : i);\n"  # tail corruption past 512!
                "  return s;\n"
                "}\n"
            )
            _write_tree(orig, {"package.json": '{"type": "module"}\n', "src/helper.ts": helper_ts, "src/index.ts": orig_index_ts})
            _write_tree(cand, {"package.json": '{"type": "module"}\n', "src/helper.ts": helper_ts, "src/index.ts": cand_index_ts})
            plan = {
                "capabilities": [{"id": "core", "files": ["src/helper.ts", "src/index.ts"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "node", "argv": [node_bin, "--test"], "timeout": 60}]},
            }
            policy = {"differential_testing": {"enabled": True, "language": "node", "reference_repeats": 2, "max_tests_per_module": 4}}

            # Uses `import { check as roCheck }` AND multiline import + trailing comment + `roCheck(c, 'inc', 4)`!
            probe1 = (
                "import test from 'node:test';\n"
                "import {\n  check as roCheck,\n} from './ref_oracle.mjs'; // trailing comment\n"
                "import { Counter } from '../src/index.ts';\n"
                "test('counter_method_self_mutation', () => {\n"
                "  const c = new Counter();\n"
                "  roCheck(c, 'inc', 4);\n"
                "});\n"
            )
            probe2 = (
                "import test from 'node:test';\n"
                "import ro, { check as c2 } from './ref_oracle.mjs';\n"
                "import { bigSet } from '../src/index.ts';\n"
                "test('set_tail_digest_and_order_invariance', () => {\n"
                "  c2(bigSet, true);\n"
                "  ro.state('len', 620);\n"
                "});\n"
            )
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "node edge",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "src/index.ts:Counter.inc",
                            "category": "behavior_divergence",
                            "rationale": "method self mutation",
                            "test_code": probe1,
                        },
                        {
                            "target_capability": "core",
                            "target_symbol": "src/index.ts:bigSet",
                            "category": "behavior_divergence",
                            "rationale": "Set >512 tail digest",
                            "test_code": probe2,
                        },
                    ],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 2)

            # Repair candidate -> verify Node run_batch matches 100% of files with 0 isolated_rechecks!
            (cand / "src/index.ts").write_text(orig_index_ts, encoding="utf-8")
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "ok", "probed_clean_symbols": [], "counterexamples": []},
            )
            self.assertEqual(r2["outcome"], "converged", r2)
            self.assertEqual(r2["ratchet_passed"], 2)
            self.assertTrue(r2["rounds"][-1]["ratchet_batch_used"] if "rounds" in r2 else diff_test.load_ledger(job)["rounds"][-1]["ratchet_batch_used"])

    @unittest.skipUnless(shutil.which("g++"), "g++ compiler not installed")
    def test_cpp_live_verify_binary_nul_non_utf8_container_float_tol_and_unused_tu_archive(self):
        import concurrent.futures
        import json
        import subprocess
        cxx = shutil.which("g++")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Direct live `ref_oracle.hpp` verify mode MUST fail on broken Candidate and NEVER overwrite snap.json
            ref_oracle_multilang.write_live_oracle_files("cpp", root)
            live_cpp = (
                '#include "ref_oracle.hpp"\n'
                "#include <cstdlib>\n"
                "int main(int argc, char** argv) {\n"
                "    bool broken = (argc > 1 && argv[1][0] == '1');\n"
                '    ref_oracle::check("ans", [&]() { return broken ? -999999 : 42; });\n'
                "    return 0;\n"
                "}\n"
            )
            (root / "live.cpp").write_text(live_cpp, encoding="utf-8")
            bin_p = root / "live_bin"
            subprocess.run([cxx, "-std=c++17", str(root / "live.cpp"), "-o", str(bin_p)], check=True)
            snap_p = root / "snap.json"
            r_rec = subprocess.run([str(bin_p), "0"], env={**dict(), "PATH": "/usr/bin:/bin", "NANOLIZE_REF_MODE": "record", "NANOLIZE_REF_SNAPSHOT": str(snap_p)})
            self.assertEqual(r_rec.returncode, 0)
            snap_before = snap_p.read_text(encoding="utf-8")
            r_ver = subprocess.run(
                [str(bin_p), "1"],
                env={"PATH": "/usr/bin:/bin", "NANOLIZE_REF_MODE": "verify", "NANOLIZE_REF_SNAPSHOT": str(snap_p)},
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_ver.returncode, 0)
            self.assertIn("ReturnMismatchError", r_ver.stderr)
            self.assertEqual(snap_p.read_text(encoding="utf-8"), snap_before)

            # 2. Full E2E with embedded NUL `\0` + `\x0aBEEF` hex-escape hazard + non-UTF-8 `\xff\xfe` + `vector<double>` 1-ULP tolerance + custom `struct` + unreferenced optional TU with external symbol!
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            hdr = (
                "#ifndef BINPKT_HPP\n#define BINPKT_HPP\n"
                "#include <ostream>\n#include <string>\n#include <vector>\n"
                "struct TagPt { int a; int b; };\n"
                "inline std::ostream& operator<<(std::ostream& os, const TagPt& p) { return os << p.a << ':' << p.b; }\n"
                "std::string make_nul_frame();\n"
                "std::string make_raw_bytes();\n"
                "std::vector<double> make_probs();\n"
                "TagPt make_tag(int x);\n"
                "#endif\n"
            )
            orig_cpp = (
                '#include "binpkt.hpp"\n'
                'std::string make_nul_frame() { return std::string("HDR\\0\\nBEEF", 9); }\n'
                'std::string make_raw_bytes() { return std::string("\\xff\\xfe\\x80\\x01", 4); }\n'
                "std::vector<double> make_probs() { return {0.1 + 0.2, 2.0}; }\n"
                "TagPt make_tag(int x) { return TagPt{x, x * 2}; }\n"
            )
            cand_same_float_bad_bin = (
                '#include "binpkt.hpp"\n'
                'std::string make_nul_frame() { return std::string("HDR\\0DEAD!", 9); }\n'  # differs AFTER \0!
                'std::string make_raw_bytes() { return std::string("\\xff\\xfe\\x80\\x01", 4); }\n'
                "std::vector<double> make_probs() { return {0.3, 2.0}; }\n"  # 1-ULP equivalent!
                "TagPt make_tag(int x) { return TagPt{x, x * 2}; }\n"
            )
            # Unused optional TU referencing external symbol not linked in probe (must NOT fail when archived via `ar rcs`!)
            unused_opt_c = "extern int missing_external_zlib_symbol(void);\nint optional_helper(void) { return missing_external_zlib_symbol(); }\n"
            for tree, impl in ((orig, orig_cpp), (cand, cand_same_float_bad_bin)):
                _write_tree(tree, {
                    "include/sub/binpkt.hpp": hdr,
                    "src/binpkt.cpp": impl,
                    "src/optional_unreferenced.c": unused_opt_c,
                })
            plan = {
                "capabilities": [{"id": "pkt", "files": ["include/sub/binpkt.hpp", "src/binpkt.cpp", "src/optional_unreferenced.c"]}],
                "selection": {"kept": ["pkt"], "removed": []},
                "manifest": {"checks": [{"name": "build", "argv": ["/bin/true"], "env": {"CXX": cxx}, "timeout": 60}]},
            }
            policy = {"differential_testing": {"enabled": True, "language": "cpp", "reference_repeats": 2}}
            probe_nul = (
                '#include "binpkt.hpp"\n#include "ref_oracle.hpp"\n'
                "int main() {\n"
                '    ref_oracle::check("probs", [&]() { return make_probs(); });\n'
                '    ref_oracle::check("raw", [&]() { return make_raw_bytes(); });\n'
                '    ref_oracle::check("tag", [&]() { return make_tag(7); });\n'
                '    ref_oracle::check("nul", [&]() { return make_nul_frame(); });\n'
                "    return 0;\n"
                "}\n"
            )
            # Stress concurrent .cpp_obj_cache compilation across 4 threads first
            cpp_ad = differential_adapters.get_adapter("cpp")
            scratch_race = root / "scratch_race"
            scratch_race.mkdir()
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                futs = [
                    pool.submit(
                        cpp_ad.run_counterexample,
                        orig,
                        '#include "binpkt.hpp"\n#include <cassert>\nint main() { assert(make_tag(3).b == 6); return 0; }\n',
                        plan=plan,
                        policy=policy,
                        scratch_dir=scratch_race,
                    )
                    for _ in range(4)
                ]
                for f in futs:
                    self.assertEqual(f.result()["exit_code"], 0)

            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "binary nul & float vec",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "pkt",
                        "target_symbol": "include/sub/binpkt.hpp::make_nul_frame",
                        "category": "behavior_divergence",
                        "rationale": "payload after embedded NUL diverges",
                        "test_code": probe_nul,
                    }],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 1)

            # Repair NUL payload (keeping 0.3 vs 0.1+0.2 1-ULP difference in make_probs!) -> MUST converge!
            cand_fixed = cand_same_float_bad_bin.replace('"HDR\\0DEAD!"', '"HDR\\0\\nBEEF"')
            (cand / "src/binpkt.cpp").write_text(cand_fixed, encoding="utf-8")
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "ok", "probed_clean_symbols": [], "counterexamples": []},
            )
            self.assertEqual(r2["outcome"], "converged", r2)
            self.assertEqual(r2["ratchet_passed"], 1)

    def test_go_subpkg_resolution_rust_workspace_lib_alias_and_hybrid_excluded_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Go alphabetized root+subpackage import resolves subpackage dir (`codec`), and write_live_oracle_files writes per-dir package *_test
            go_repo = root / "gorepo"
            _write_tree(go_repo, {
                "go.mod": "module example.com/myrepo\n\ngo 1.21\n",
                "root.go": "package myrepo\nfunc Version() string { return \"1\" }\n",
                "codec/enc.go": "package codec\nfunc Encode(x string) string { return x }\n",
            })
            go_test_src = (
                "package codec_test\n\n"
                "import (\n"
                '\t"testing"\n'
                '\t"example.com/myrepo"\n'
                '\t"example.com/myrepo/codec"\n'
                ")\n\n"
                "func TestSub(t *testing.T) { _ = myrepo.Version(); _ = codec.Encode(\"a\") }\n"
            )
            rel_dir, pkg_test = differential_adapters._resolve_go_probe_pkg_dir(go_repo, go_test_src)
            self.assertEqual(rel_dir, "codec")
            self.assertEqual(pkg_test, "codec_test")
            written_go = ref_oracle_multilang.write_live_oracle_files("go", go_repo)
            self.assertEqual(len(written_go), 2)
            self.assertIn("package myrepo_test", (go_repo / "nanolize_ref_oracle_test.go").read_text(encoding="utf-8"))
            self.assertIn("package codec_test", (go_repo / "codec" / "nanolize_ref_oracle_test.go").read_text(encoding="utf-8"))

            # 2. Rust virtual [workspace] + custom [lib] name = "custom_foo"
            rs_ws = root / "rsws"
            _write_tree(rs_ws, {
                "Cargo.toml": '[workspace]\nmembers = ["crates/*"]\n',
                "crates/foo-bar/Cargo.toml": '[package]\nname = "foo-bar"\nversion = "0.1.0"\nedition = "2021"\n\n[lib]\nname = "custom_foo"\n',
                "crates/foo-bar/src/lib.rs": "pub fn answer() -> i32 { 42 }\n",
            })
            h_dir, crate_ident = differential_adapters._prepare_rust_harness(rs_ws)
            self.assertIsNotNone(h_dir)
            self.assertEqual(crate_ident, "custom_foo")
            htoml = (h_dir / "Cargo.toml").read_text(encoding="utf-8")
            self.assertIn('custom_foo = { package = "foo-bar",', htoml)

            # 3. Hybrid scan_hybrid_native_hotspots excludes removed capabilities & _hash_candidate_path covers sibling pkg/csrc/*.cu
            hy_orig, hy_cand = root / "hy_orig", root / "hy_cand"
            _write_tree(hy_orig, {
                "pkg/__init__.py": "",
                "pkg/ops/__init__.py": "",
                "pkg/ops/kept_op.py": "import torch\ndef f(x): return torch.ops.m.kept_k(x)\n",
                "pkg/csrc/kept_k.cu": "int kept_k(int x) { return x + 1; }\n",
                "pkg/removed_triton.py": "import triton\n@triton.jit\ndef rem_k(p): pass\n",
                "pkg/csrc/removed_only.cu": "int rem_cu(int x) { if (x > 0) return 1; if (x < 0) return -1; if (x == 0) return 0; return 2; }\n",
            })
            _write_tree(hy_cand, {
                "pkg/__init__.py": "",
                "pkg/ops/__init__.py": "",
                "pkg/ops/kept_op.py": "import torch\ndef f(x): return torch.ops.m.kept_k(x)\n",
                "pkg/csrc/kept_k.cu": "int kept_k(int x) { return x + 1; }\n",
            })
            hy_plan = {
                "capabilities": [
                    {"id": "kept_cap", "files": ["pkg/__init__.py", "pkg/ops/__init__.py", "pkg/ops/kept_op.py", "pkg/csrc/kept_k.cu"]},
                    {"id": "removed_cap", "files": ["pkg/removed_triton.py", "pkg/csrc/removed_only.cu"]},
                ],
                "selection": {"kept": ["kept_cap"], "removed": ["removed_cap"]},
            }
            hy_hotspots = diff_test.scan_hybrid_native_hotspots(hy_orig, hy_cand, hy_plan)
            self.assertEqual(hy_hotspots, [])

            # Sibling pkg/csrc/kept_k.cu edit invalidates pkg/ops/kept_op.py hash!
            hb = diff_test._hash_candidate_path(hy_cand, "pkg/ops/kept_op.py")
            (hy_cand / "pkg/csrc/kept_k.cu").write_text("int kept_k(int x) { return x + 99; }\n", encoding="utf-8")
            ha = diff_test._hash_candidate_path(hy_cand, "pkg/ops/kept_op.py")
            self.assertNotEqual(hb, ha)

    @unittest.skipUnless(shutil.which("go"), "go toolchain not installed on PATH")
    def test_go_live_record_verify_int64_precision_and_batch_execution(self):
        import subprocess
        go_bin = shutil.which("go")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand, job = root / "orig", root / "cand", root / "job"
            job.mkdir()
            orig_go = (
                "package snow\n"
                "func NextID(seed int64) int64 { return (int64(1) << 60) + seed }\n"
            )
            # Low-bit difference above 2^53 (would collide if cast to float64!)
            cand_go = (
                "package snow\n"
                "func NextID(seed int64) int64 { return (int64(1) << 60) + seed + 1 }\n"
            )
            # Broken legacy *_test.go in candidate must be purged by GoDifferentialAdapter!
            broken_legacy_test = "package snow\nfunc BrokenUncompilableSymbol() { UndefinedRemovedHelper() }\n"
            _write_tree(orig, {"go.mod": "module example.com/snow\n\ngo 1.21\n", "snow.go": orig_go})
            _write_tree(cand, {"go.mod": "module example.com/snow\n\ngo 1.21\n", "snow.go": cand_go, "legacy_test.go": broken_legacy_test})
            plan = {
                "capabilities": [{"id": "snow", "files": ["snow.go"]}],
                "selection": {"kept": ["snow"], "removed": []},
                "manifest": {"checks": [{"name": "go", "argv": [go_bin, "version"], "timeout": 60}]},
            }
            policy = {"differential_testing": {"enabled": True, "language": "go", "reference_repeats": 2, "max_tests_per_module": 4}}
            probe_a = (
                'package snow_test\nimport (\n\t"testing"\n\t"example.com/snow"\n)\n'
                'func TestSnowA(t *testing.T) { refOracleCall(t, "id_a", func() any { return snow.NextID(7) }) }\n'
            )
            probe_b = (
                'package snow_test\nimport (\n\t"testing"\n\t"example.com/snow"\n)\n'
                'func TestSnowB(t *testing.T) { refOracleCall(t, "id_b", func() any { return snow.NextID(19) }) }\n'
            )
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "go int64 > 2^53",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {"target_capability": "snow", "target_symbol": "snow.NextID", "category": "behavior_divergence", "rationale": "64-bit precision", "test_code": probe_a},
                        {"target_capability": "snow", "target_symbol": "snow.NextID", "category": "anti_hardcoding", "rationale": "sibling seed", "test_code": probe_b},
                    ],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertGreaterEqual(r1["new_tests"], 1)
            (cand / "snow.go").write_text(orig_go, encoding="utf-8")
            r2 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "ok", "probed_clean_symbols": [], "counterexamples": []},
            )
            self.assertEqual(r2["outcome"], "converged", r2)

    @unittest.skipUnless(shutil.which("rustc"), "rustc compiler not installed on PATH")
    def test_rust_live_verify_u128_char_quotes_unordered_hashmap_and_standalone_execution(self):
        import subprocess
        rustc = shutil.which("rustc")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ref_oracle_multilang.write_live_oracle_files("rust", root, probe_dir=root)
            probe_rs = (
                "mod ref_oracle;\n"
                "use std::collections::HashMap;\n"
                "#[test]\n"
                "fn test_u128_char_and_map() {\n"
                "    let broken = std::env::var(\"TEST_BROKEN\").unwrap_or_default() == \"1\";\n"
                "    let big: u128 = if broken { u128::MAX - 1 } else { u128::MAX };\n"
                '    ref_oracle::check("u128_exact", || (big, \'"\'));\n'
                "    let mut mp = HashMap::new();\n"
                "    mp.insert(\"alpha\", 10);\n"
                "    mp.insert(\"beta\", if broken { 99 } else { 20 });\n"
                '    ref_oracle::state("map_state", &mp);\n'
                "}\n"
            )
            (root / "probe.rs").write_text(probe_rs, encoding="utf-8")
            bin_live = root / "probe_live"
            subprocess.run([rustc, "--edition=2021", "--test", str(root / "probe.rs"), "-o", str(bin_live)], check=True)
            snap_p = root / "snap.json"
            r_rec = subprocess.run(
                [str(bin_live), "--test-threads=1"],
                env={"PATH": "/usr/bin:/bin", "NANOLIZE_REF_MODE": "record", "NANOLIZE_REF_SNAPSHOT": str(snap_p)},
            )
            self.assertEqual(r_rec.returncode, 0)
            snap_before = snap_p.read_text(encoding="utf-8")
            # Live verify on broken candidate MUST fail and MUST NOT overwrite snap.json!
            r_bad = subprocess.run(
                [str(bin_live), "--test-threads=1"],
                env={"PATH": "/usr/bin:/bin", "NANOLIZE_REF_MODE": "verify", "NANOLIZE_REF_SNAPSHOT": str(snap_p), "TEST_BROKEN": "1"},
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertEqual(snap_p.read_text(encoding="utf-8"), snap_before)
            # Compiled standalone binary passes on equivalent and fails on broken!
            import json
            sealed_src = ref_oracle_multilang.compile_standalone_test("rust", probe_rs, json.loads(snap_before))
            (root / "sealed.rs").write_text(sealed_src, encoding="utf-8")
            bin_sealed = root / "probe_sealed"
            subprocess.run([rustc, "--edition=2021", "--test", str(root / "sealed.rs"), "-o", str(bin_sealed)], check=True)
            self.assertEqual(subprocess.run([str(bin_sealed), "--test-threads=1"]).returncode, 0)
            self.assertNotEqual(subprocess.run([str(bin_sealed), "--test-threads=1"], env={"PATH": "/usr/bin:/bin", "TEST_BROKEN": "1"}).returncode, 0)


class ReferenceOracleBoundaryTests(unittest.TestCase):
    def test_ts_pure_type_rewrite_extensionless_imports_and_tostring_gate(self):
        node_bin = (
            shutil.which("node")
            or os.environ.get("NANOLIZE_TEST_NODE_BIN")
            or ""
        )
        if not node_bin or not Path(node_bin).is_file():
            self.skipTest("node v22+ binary unavailable")
        adapter = differential_adapters.get_adapter("node")
        # Gate 1 allows Buffer/URL `.toString()` while blocking Function.prototype.toString / .constructor.toString()
        ok_code, _, reasons_ok = adapter.veto_and_salvage(
            "import test from 'node:test';\nimport * as r from './ref_oracle.mjs';\n"
            "test('t', () => { r.state('s', Buffer.from('ab').toString()); });\n",
            set(),
            twin_oracle_mode="on",
            allow_sealed=False,
        )
        self.assertIsNotNone(ok_code, reasons_ok)
        bad_code, _, reasons_bad = adapter.veto_and_salvage(
            "import test from 'node:test';\nimport * as r from './ref_oracle.mjs';\n"
            "test('t', () => { r.state('s', Function.prototype.toString.call(r)); });\n",
            set(),
            twin_oracle_mode="on",
            allow_sealed=False,
        )
        self.assertIsNone(bad_code)
        self.assertIn("forbidden_reflection", reasons_bad)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            for d, mult in ((orig, 2), (cand, 3)):
                (d / "src").mkdir(parents=True)
                (d / "package.json").write_text('{"name":"ts-pkg","type":"module"}\n', encoding="utf-8")
                (d / "src/types.ts").write_text(
                    "export type ResultBox = { val: number; txt: string };\n"
                    "export interface HelperOpts { prefix: string }\n",
                    encoding="utf-8",
                )
                (d / "src/helper.ts").write_text(
                    "import { HelperOpts } from './types.js';\n"
                    "export function formatNum(n: number, opts: HelperOpts): string {\n"
                    "  return opts.prefix + ':' + String(n);\n"
                    "}\n",
                    encoding="utf-8",
                )
                (d / "src/index.ts").write_text(
                    "import { ResultBox, HelperOpts } from './types.js';\n"
                    "import { formatNum } from './helper';\n"
                    "export function makeBox(x: number, opts: HelperOpts): ResultBox {\n"
                    f"  return {{ val: x * {mult}, txt: formatNum(x, opts) }};\n"
                    "}\n"
                    "export { ResultBox, HelperOpts };\n",
                    encoding="utf-8",
                )
            surf = differential_adapters._parse_js_surface(orig / "src/index.ts")
            self.assertIn("makeBox", surf)
            self.assertNotIn("ResultBox", surf)
            self.assertNotIn("HelperOpts", surf)

            plan = {
                "capabilities": [{"id": "core", "files": ["src/index.ts", "src/helper.ts", "src/types.ts"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "node", "argv": [node_bin, "--test"], "timeout": 30}]},
            }
            probe = (
                "import test from 'node:test';\n"
                "import * as ref_oracle from './ref_oracle.mjs';\n"
                "import { makeBox } from '../src/index.ts';\n"
                "test('ts_verbatim_false_and_extensionless', () => {\n"
                "  const out = ref_oracle.check(makeBox, 7, { prefix: Buffer.from('ok').toString() });\n"
                "  ref_oracle.state('txt', out.txt);\n"
                "});\n"
            )
            job = root / "job"
            job.mkdir()
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy={"differential_testing": {"enabled": True, "language": "node", "reference_repeats": 2}},
                challenger_fn=lambda *_: {
                    "summary": "ts probe",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "src/index.ts:makeBox",
                        "category": "behavior_divergence",
                        "rationale": "check makeBox",
                        "test_code": probe,
                    }],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)

    def test_python_callable_self_iterators_coprime_sampling_user_ct_var_and_direct_helper_exec(self):
        import subprocess
        # 1. User `ct_header` variable passes Gate 1, while spoofed `CT_ACTIVE_CASE` / `ct_encode` is blocked
        clean_ok, _, clean_fn_reasons = diff_test.veto_counterexample_ast(
            "import ref_oracle\ndef test_ct_var():\n    ct_header = 'text/plain'\n    ref_oracle.state('h', ct_header)\n",
            set(),
            twin_oracle_mode="on",
            allow_sealed=False,
        )
        self.assertTrue(clean_ok, clean_fn_reasons)
        spoof_ok, _, spoof_fn_reasons = diff_test.veto_counterexample_ast(
            "import ref_oracle\ndef test_spoof():\n    CT_ACTIVE_CASE = 'x'\n    ref_oracle.state('h', CT_ACTIVE_CASE)\n",
            set(),
            twin_oracle_mode="on",
            allow_sealed=False,
        )
        self.assertFalse(spoof_ok)
        self.assertIn("reserved_oracle_identifier", spoof_fn_reasons.get("test_spoof", []))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            for d, broken in ((orig, False), (cand, True)):
                (d / "pkg").mkdir(parents=True)
                (d / "pkg/__init__.py").write_text(
                    "class StatefulFunctor:\n"
                    "    def __init__(self):\n"
                    "        self.steps = 0\n"
                    "    def __call__(self, x):\n"
                    f"        {'pass' if broken else 'self.steps += 1'}\n"
                    "        return x + 1\n\n"
                    "def gen_items(n):\n"
                    f"    for i in range({'0' if broken else 'n'}):\n"
                    "        yield i * 10\n\n"
                    "def dict_vals():\n"
                    f"    return {{'a': 1, 'b': {'999' if broken else '2'}}}.values()\n\n"
                    "class _MiniDtype:\n"
                    "    kind = 'f'\n"
                    "    def __str__(self): return 'float32'\n"
                    "class _MiniNd:\n"
                    "    dtype = _MiniDtype()\n"
                    "    ctypes = True\n"
                    "    def __init__(self, flat, shape):\n"
                    "        self._flat = list(flat)\n"
                    "        self.shape = shape\n"
                    "        self.size = len(self._flat)\n"
                    "    def reshape(self, *s): return _MiniNd(self._flat, (self.size,))\n"
                    "    def tolist(self): return list(self._flat)\n\n"
                    "def power2_grid():\n"
                    "    # 4096-element (64x64) ndarray/tensor: col 0 identical, cols 1..63 flipped!\n"
                    "    try:\n"
                    "        import numpy as np\n"
                    "        out = np.zeros((64, 64), dtype=np.float32)\n"
                    f"        out[:, 1] = {'-1.0' if broken else '1.0'}\n"
                    f"        out[:, 2] = {'1.0' if broken else '-1.0'}\n"
                    "        return out\n"
                    "    except ImportError:\n"
                    "        flat = [0.0] * 4096\n"
                    "        for r in range(64):\n"
                    f"            flat[r * 64 + 1] = {'-1.0' if broken else '1.0'}\n"
                    f"            flat[r * 64 + 2] = {'1.0' if broken else '-1.0'}\n"
                    "        return _MiniNd(flat, (64, 64))\n\n"
                    "def big_bytes():\n"
                    f"    mid = b'{'X' if broken else 'M'}' * 2048\n"
                    "    return (b'A' * 2048) + mid + (b'Z' * 1024)\n",
                    encoding="utf-8",
                )
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest"], "timeout": 30}]},
            }
            probes = [
                (
                    "functor_self",
                    "import pkg\nimport ref_oracle\n"
                    "def _run_helper(fn, arg):\n    return ref_oracle.check(fn, arg)\n"
                    "def test_functor_via_helper():\n"
                    "    acc = pkg.StatefulFunctor()\n"
                    "    ct_count = _run_helper(acc, 5)\n"
                    "    assert ct_count == 6\n",
                    "MutationMismatchError",
                ),
                (
                    "gen_and_views",
                    "import pkg\nimport ref_oracle\n"
                    "def test_generator_tee_and_mapping_view():\n"
                    "    g = ref_oracle.check(pkg.gen_items, 3)\n"
                    "    assert list(g) == [0, 10, 20]\n"
                    "    ref_oracle.check(pkg.dict_vals)\n",
                    "ReturnMismatchError",
                ),
                (
                    "grid_and_bytes",
                    "import pkg\nimport ref_oracle\n"
                    "def test_coprime_sampling_and_middle_crc():\n"
                    "    ref_oracle.check(pkg.power2_grid)\n"
                    "    ref_oracle.check(pkg.big_bytes)\n",
                    "ReturnMismatchError",
                ),
            ]
            job = root / "job"
            job.mkdir()
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy={"differential_testing": {"enabled": True, "language": "python", "reference_repeats": 2}},
                challenger_fn=lambda *_: {
                    "summary": "r2 python probes",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": f"pkg:{label}",
                            "category": "behavior_divergence",
                            "rationale": label,
                            "test_code": code,
                        }
                        for label, code, _ in probes
                    ],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 3, r1)
            # Also verify direct `python <sealed_file>.py` execution outside pytest works for helper-function test (`R2-`)!
            suite_files = sorted(job.rglob("*.py"))
            self.assertEqual(len(suite_files), 3)
            helper_sealed = next(p for p in suite_files if "_run_helper" in p.read_text(encoding="utf-8"))
            runner_code = helper_sealed.read_text(encoding="utf-8") + "\nif __name__ == '__main__':\n    test_functor_via_helper()\n"
            direct_script = root / "direct_sealed.py"
            direct_script.write_text(runner_code, encoding="utf-8")
            p_orig = subprocess.run([sys.executable, str(direct_script)], env={"PYTHONPATH": str(orig)}, capture_output=True, text=True)
            self.assertEqual(p_orig.returncode, 0, p_orig.stderr)
            p_cand = subprocess.run([sys.executable, str(direct_script)], env={"PYTHONPATH": str(cand)}, capture_output=True, text=True)
            self.assertNotEqual(p_cand.returncode, 0)
            self.assertIn("MutationMismatchError", p_cand.stderr)

    def test_cpp_macro_filter_file_drift_preservation_and_design_false_policy(self):
        from nanolize import execution
        # 1. C++ preprocessor `#if defined(...)` & statement macros are excluded, while multiline C definitions are kept
        cpp_src = (
            "#if defined(CODEC_FORCE_MEMORY_ACCESS) && (CODEC_FORCE_MEMORY_ACCESS == 2)\n"
            "#define CODEC_MACRO_FN(x) \\\n"
            "    if (x) { return 1; }\n"
            "#endif\n"
            "CODEC_STATIC_ASSERT(sizeof(int) == 4);\n"
            "int\n"
            "CODEC_compress_default(const char* src, char* dst, int n)\n"
            "{\n"
            "    if (!src || !dst || n < 0) { return 0; }\n"
            "    return n;\n"
            "}\n"
        )
        calls = differential_adapters._extract_cpp_callables(cpp_src)
        self.assertIn("CODEC_compress_default", calls)
        self.assertNotIn("defined", calls)
        self.assertNotIn("CODEC_MACRO_FN", calls)
        self.assertNotIn("CODEC_STATIC_ASSERT", calls)

        # 2. File-level `semantic_drifts` is NOT suppressed when one function has a `branch_reduction`
        diff_obj = differential_adapters._empty_surface_diff()
        diff_obj["branch_reductions"].append({"relpath": "src/lib.rs", "granularity": "function", "symbol": "parse"})
        differential_adapters._append_file_semantic_drifts_and_hardcoding(
            diff_obj,
            "pub fn f(x: i32) -> i32 { if x > 0 && x < 10 && x != 5 { x + 1 } else { x - 1 } }",
            "pub fn f(x: i32) -> i32 { 0 }",
            lang="rust",
            capability="core",
            module="src/lib.rs",
            relpath="src/lib.rs",
            sep="::",
            rep_symbol="f",
        )
        self.assertEqual(len(diff_obj["semantic_drifts"]), 1)

        # 3. `DEFAULT_DIFFERENTIAL_TESTING` preset remains intact and controller opt-in never requires `policy["design"]`
        self.assertTrue(diff_test.DEFAULT_DIFFERENTIAL_TESTING["enabled"])
        self.assertEqual(diff_test.DEFAULT_DIFFERENTIAL_TESTING["reference_oracle"], "on")
        exec_src = (Path(execution.__file__)).read_text(encoding="utf-8")
        idx_dt = exec_src.index('policy["differential_testing"] = {"enabled": True}')
        guard_block = exec_src[max(0, idx_dt - 420):idx_dt]
        self.assertNotIn('policy["design"]', guard_block)


class StreamTruncationAndToleranceTests(unittest.TestCase):
    def test_python_input_streams_step_truncation_weakmethod_ratchet_and_zero_mean_tensor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = root / "orig"
            cand = root / "cand"
            for d, broken in ((orig, False), (cand, True)):
                (d / "pkg").mkdir(parents=True)
                (d / "pkg/__init__.py").write_text(
                    "def consume_inputs(gen, sio, bio):\n"
                    "    total = sum(gen)\n"
                    "    txt = sio.read()\n"
                    "    raw = bio.read()\n"
                    f"    return total + ({'1' if broken else '0'}), txt, raw, (True, (x * 2 for x in [1, 2, 3]))\n\n"
                    "def walk_items(items, cb):\n"
                    f"    for x in ({'items[:1]' if broken else 'items'}):\n"
                    "        cb(x)\n\n"
                    "def walk_zero(items, cb):\n"
                    f"    {'return None' if broken else 'for x in items: cb(x)'}\n\n"
                    "class _MiniDtype:\n"
                    "    kind = 'f'\n"
                    "    def __str__(self): return 'float32'\n"
                    "class _MiniNd:\n"
                    "    dtype = _MiniDtype()\n"
                    "    ctypes = True\n"
                    "    def __init__(self, flat, shape):\n"
                    "        self._flat = list(flat)\n"
                    "        self.shape = shape\n"
                    "        self.size = len(self._flat)\n"
                    "    def reshape(self, *s): return _MiniNd(self._flat, (self.size,))\n"
                    "    def tolist(self): return list(self._flat)\n\n"
                    "def zero_mean_large(perturb=False):\n"
                    "    try:\n"
                    "        import numpy as np\n"
                    "        arr = np.tile(np.array([100000.0, -100000.0], dtype=np.float32), 1025)\n"
                    "        if perturb:\n"
                    "            arr[0] += np.float32(0.05)\n"
                    "        return arr\n"
                    "    except ImportError:\n"
                    "        flat = [100000.0, -100000.0] * 1025\n"
                    "        if perturb:\n"
                    "            flat[0] += 0.05\n"
                    "        return _MiniNd(flat, (2050,))\n",
                    encoding="utf-8",
                )
                (d / "pkg/box_mod.py").write_text(
                    "class Box:\n"
                    "    def __init__(self):\n"
                    "        self.n = 0\n"
                    "    def bump(self):\n"
                    f"        {'pass' if broken else 'self.n += 1'}\n"
                    "        return 1\n",
                    encoding="utf-8",
                )
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py", "pkg/box_mod.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest"], "timeout": 30}]},
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "language": "python",
                    "reference_repeats": 2,
                    "max_tests_per_round": 6,
                }
            }

            # 1. Input streams/generators NOT drained before fn, nested tuple generator preserved,
            #    0/3 and 1/3 callback truncation caught, and loop-bound method `[b.bump]` + rebinding caught & monotonic!
            probes = [
                (
                    "pkg.consume_inputs",
                    "import io\nimport pkg\nimport ref_oracle\n"
                    "def test_input_streams_and_nested_gen():\n"
                    "    tot, txt, raw, nested = ref_oracle.check(\n"
                    "        pkg.consume_inputs,\n"
                    "        (x for x in [10, 20, 30]),\n"
                    "        io.StringIO('hello_stream'),\n"
                    "        io.BytesIO(b'binary_payload'),\n"
                    "    )\n"
                    "    assert txt == 'hello_stream' and raw == b'binary_payload'\n"
                    "    assert nested[0] is True and list(nested[1]) == [2, 4, 6]\n",
                ),
                (
                    "pkg.walk_items",
                    "import pkg\nimport ref_oracle\n"
                    "def test_walk_partial_truncation():\n"
                    "    pkg.walk_items([10, 20, 30], lambda v: ref_oracle.state('item', v))\n",
                ),
                (
                    "pkg.walk_zero",
                    "import pkg\nimport ref_oracle\n"
                    "def test_walk_zero_truncation():\n"
                    "    pkg.walk_zero([10, 20, 30], lambda v: ref_oracle.state('item', v))\n",
                ),
                (
                    "pkg.box_mod.Box",
                    "from pkg import box_mod\nimport ref_oracle\n"
                    "def test_loop_bound_method_and_rebinding():\n"
                    "    b = box_mod.Box()\n"
                    "    for m in [b.bump]:\n"
                    "        ref_oracle.check(m)\n"
                    "    fn = b.bump\n"
                    "    b = box_mod.Box()\n"
                    "    ref_oracle.check(fn)\n",
                ),
            ]
            job = root / "job"
            job.mkdir()
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "r3 python probes",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": name,
                            "category": "behavior_divergence",
                            "rationale": name,
                            "test_code": code,
                        }
                        for name, code in probes
                    ],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 4, r1)
            # Round 2 WITHOUT repairing candidate MUST fail ALL 4 sealed tests (0/4 ratchet_passed — monotonic ratchet!)
            r2_unrepaired = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {"summary": "none", "probed_clean_symbols": [], "counterexamples": []},
            )
            self.assertNotEqual(r2_unrepaired["outcome"], "converged", r2_unrepaired)
            self.assertEqual(r2_unrepaired["ratchet_passed"], 0, r2_unrepaired)

            # 2. Zero-mean large-magnitude tensor (+/-100000, n=2050) with 5e-7 perturbation MUST NOT false-positive!
            cand_pert = root / "cand_pert"
            shutil.copytree(orig, cand_pert)
            (cand_pert / "pkg/__init__.py").write_text(
                (orig / "pkg/__init__.py").read_text(encoding="utf-8").replace("def zero_mean_large(perturb=False):", "def zero_mean_large(perturb=True):"),
                encoding="utf-8",
            )
            job_zm = root / "job_zm"
            job_zm.mkdir()
            r_zm = diff_test.run_diff_test_round(
                job_zm,
                orig,
                cand_pert,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_: {
                    "summary": "zero mean tol",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "pkg:zero_mean_large",
                        "category": "behavior_divergence",
                        "rationale": "zero mean large tensor tolerance",
                        "test_code": "import pkg\nimport ref_oracle\ndef test_zm():\n    ref_oracle.check(pkg.zero_mean_large)\n",
                    }],
                },
            )
            self.assertEqual(r_zm["outcome"], "converged", r_zm)

    def test_node_and_cpp_truncation_circular_ts_and_cpp_strings_utf8(self):
        node_bin = (
            shutil.which("node")
            or os.environ.get("NANOLIZE_TEST_NODE_BIN")
            or ""
        )
        gxx_bin = shutil.which("g++")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            if node_bin and Path(node_bin).is_file():
                # Node: circular TS `import { PureType }` without TDZ crash + `./src/...` import + callback step truncation!
                n_orig, n_cand = root / "n_orig", root / "n_cand"
                for d, trunc in ((n_orig, False), (n_cand, True)):
                    (d / "src").mkdir(parents=True)
                    (d / "package.json").write_text('{"name":"circ-ts","type":"module"}\n', encoding="utf-8")
                    (d / "src/types.ts").write_text(
                        "import { Registry } from './index.js';\n"
                        "export type ItemHandler = (x: number, r?: Registry) => void;\n",
                        encoding="utf-8",
                    )
                    (d / "src/reg.ts").write_text(
                        "import { ItemHandler } from './types.js';\n"
                        "export class Registry {\n"
                        "  walk(items: number[], cb: ItemHandler) {\n"
                        f"    const slice = {'items.slice(0, 1)' if trunc else 'items'};\n"
                        "    for (const v of slice) cb(v, this);\n"
                        "  }\n"
                        "}\n",
                        encoding="utf-8",
                    )
                    (d / "src/index.ts").write_text(
                        "import { Registry } from './reg.js';\n"
                        "export const defaultReg = new Registry();\n"
                        "export { Registry };\n",
                        encoding="utf-8",
                    )
                n_plan = {
                    "capabilities": [{"id": "core", "files": ["src/index.ts", "src/reg.ts", "src/types.ts"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "node", "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                # Notice `./src/reg.ts` (dot-slash relative to repo root, matching ref_oracle.mjs CLI!)
                n_probe = (
                    "import test from 'node:test';\n"
                    "import * as ref_oracle from './ref_oracle.mjs';\n"
                    "import { Registry } from './src/reg.ts';\n"
                    "test('circular_ts_and_callback_truncation', () => {\n"
                    "  const r = new Registry();\n"
                    "  r.walk([10, 20, 30], (v) => { ref_oracle.state('seen', v); });\n"
                    "});\n"
                )
                n_job = root / "n_job"
                n_job.mkdir()
                rn = diff_test.run_diff_test_round(
                    n_job,
                    n_orig,
                    n_cand,
                    plan=n_plan,
                    policy={"differential_testing": {"enabled": True, "language": "node", "reference_repeats": 2}},
                    challenger_fn=lambda *_: {
                        "summary": "node trunc + circular ts",
                        "probed_clean_symbols": [],
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": "src/reg.ts:Registry",
                            "category": "behavior_divergence",
                            "rationale": "callback truncation",
                            "test_code": n_probe,
                        }],
                    },
                )
                self.assertEqual(rn["outcome"], "counterexamples_found", rn)
                self.assertEqual(rn["new_tests"], 1, rn)

            if gxx_bin:
                # C++: callback truncation + vector<string> exact numeric tokens + UTF-8 state label "阶段_α"
                c_orig, c_cand = root / "c_orig", root / "c_cand"
                for d, broken in ((c_orig, False), (c_cand, True)):
                    (d / "include").mkdir(parents=True)
                    (d / "include/api.hpp").write_text(
                        "#pragma once\n#include <functional>\n#include <string>\n#include <vector>\n"
                        "inline void visit3(std::function<void(int)> cb) {\n"
                        f"    cb(1); {'/* truncated */' if broken else 'cb(2); cb(3);'}\n"
                        "}\n"
                        "inline std::vector<std::string> version_tokens() {\n"
                        f"    return {{\"v1.0{'000004' if broken else ''}\", \"tok_0e{'99' if broken else '12'}\"}};\n"
                        "}\n",
                        encoding="utf-8",
                    )
                c_plan = {
                    "capabilities": [{"id": "core", "files": ["include/api.hpp"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "cxx", "argv": [gxx_bin, "--version"], "timeout": 30}]},
                }
                c_probes = [
                    (
                        "visit3",
                        '#include "api.hpp"\n#include "ref_oracle.hpp"\n'
                        "int main() {\n"
                        '    visit3([&](int x) { ref_oracle::state("阶段_α", x); });\n'
                        "    return 0;\n}\n",
                    ),
                    (
                        "version_tokens",
                        '#include "api.hpp"\n#include "ref_oracle.hpp"\n'
                        "int main() {\n"
                        '    ref_oracle::check("ver_toks", [&]() { return version_tokens(); });\n'
                        "    return 0;\n}\n",
                    ),
                ]
                c_job = root / "c_job"
                c_job.mkdir()
                rc = diff_test.run_diff_test_round(
                    c_job,
                    c_orig,
                    c_cand,
                    plan=c_plan,
                    policy={"differential_testing": {"enabled": True, "language": "cpp", "reference_repeats": 2}},
                    challenger_fn=lambda *_: {
                        "summary": "cpp trunc + string vec + utf8",
                        "probed_clean_symbols": [],
                        "counterexamples": [
                            {
                                "target_capability": "core",
                                "target_symbol": f"include/api.hpp::{sym}",
                                "category": "behavior_divergence",
                                "rationale": sym,
                                "test_code": code,
                            }
                            for sym, code in c_probes
                        ],
                    },
                )
                self.assertEqual(rc["outcome"], "counterexamples_found", rc)
                self.assertEqual(rc["new_tests"], 2, rc)

    def test_check_cuda_module_param_grads_batchnorm_stats_and_cpu_module_migration(self):
        try:
            import torch  # noqa: F401
        except ImportError:
            self.skipTest("PyTorch not available in this Python interpreter")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            for d, broken in ((orig, False), (cand, True)):
                (d / "nn_pkg").mkdir(parents=True)
                (d / "nn_pkg/__init__.py").write_text(
                    "import torch\nimport torch.nn as nn\n\n"
                    "class _LinFn(torch.autograd.Function):\n"
                    "    @staticmethod\n"
                    "    def forward(ctx, x, w):\n"
                    "        ctx.save_for_backward(x, w)\n"
                    "        return x @ w.t()\n"
                    "    @staticmethod\n"
                    "    def backward(ctx, grad_out):\n"
                    "        x, w = ctx.saved_tensors\n"
                    "        dx = grad_out @ w\n"
                    f"        dw = {'torch.zeros_like(w)' if broken else 'grad_out.t() @ x'}\n"
                    "        return dx, dw\n\n"
                    "class CustomLinear(nn.Module):\n"
                    "    def __init__(self):\n"
                    "        super().__init__()\n"
                    "        torch.manual_seed(0)\n"
                    "        self.weight = nn.Parameter(torch.randn(2, 4))\n"
                    "    def forward(self, x):\n"
                    "        return _LinFn.apply(x, self.weight)\n\n"
                    "class CustomBN(nn.Module):\n"
                    "    def __init__(self):\n"
                    "        super().__init__()\n"
                    "        self.register_buffer('running_mean', torch.zeros(4))\n"
                    "    def forward(self, x):\n"
                    f"        {'pass' if broken else 'self.running_mean.add_(x.detach().mean(dim=0) * 0.1)'}\n"
                    "        return x * 2.0\n",
                    encoding="utf-8",
                )
            plan = {
                "capabilities": [{"id": "core", "files": ["nn_pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "argv": [sys.executable, "-m", "pytest"], "timeout": 45}]},
            }
            probes = [
                (
                    "CustomLinear",
                    "import torch\nimport nn_pkg\nimport ref_oracle\n"
                    "def test_cpu_module_param_grad():\n"
                    "    torch.manual_seed(7)\n"
                    "    m = nn_pkg.CustomLinear()  # deliberately on CPU to test auto-migration!\n"
                    "    x = torch.randn(3, 4)\n"
                    "    out = ref_oracle.check_cuda(m, x, check_grad=True)\n"
                    "    assert out.shape == (3, 2)\n",
                ),
                (
                    "CustomBN",
                    "import torch\nimport nn_pkg\nimport ref_oracle\n"
                    "def test_module_buffer_mutation_under_check_cuda():\n"
                    "    torch.manual_seed(11)\n"
                    "    bn = nn_pkg.CustomBN()\n"
                    "    x = torch.randn(5, 4)\n"
                    "    ref_oracle.check_cuda(bn, x, check_grad=True)\n",
                ),
            ]
            job = root / "job"
            job.mkdir()
            r1 = diff_test.run_diff_test_round(
                job,
                orig,
                cand,
                plan=plan,
                policy={"differential_testing": {"enabled": True, "language": "python", "reference_repeats": 2}},
                challenger_fn=lambda *_: {
                    "summary": "cuda module probes",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": f"nn_pkg:{sym}",
                            "category": "behavior_divergence",
                            "rationale": sym,
                            "test_code": code,
                        }
                        for sym, code in probes
                    ],
                },
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_tests"], 2, r1)


class RustAttributeMacroAndBoundaryTests(unittest.TestCase):
    """Regressions uncovered by live Rust crate baseline evaluation."""

    def test_strip_rust_test_items_stacked_outer_attrs_doc_comments_and_semi_items(self):
        raw_rs = (
            "#![cfg_attr(not(feature = \"std\"), no_std)]\n"
            "//! Module inner doc comment must stay.\n\n"
            "#[cfg(not(test))]\n"
            "pub fn active_prod_fn() -> usize { 16 }\n\n"
            "#[cfg(test)]\n"
            "use core::fmt::{Debug, Display};\n\n"
            "#[cfg(test)]\n"
            "const TEST_PAIR: (u8, u8) = { let x = 1; (x, 2) };\n\n"
            "/// Outer doc comment on test helper must not dangle\n"
            "#[allow(clippy::missing_safety_doc)]\n"
            "#[cfg(test)]\n"
            "unsafe fn byte_is_allowed(buf: [u8; 16]) -> bool {\n"
            "    buf[0] == b'}'\n"
            "}\n\n"
            "/** Block outer doc comment on async test */\n"
            "#[cfg(all(test, feature = \"std\"))]\n"
            "#[tokio::test]\n"
            "async fn async_table_check() {\n"
            "    assert!(true);\n"
            "}\n"
        )
        cleaned = differential_adapters._strip_rust_test_items(raw_rs)
        self.assertIn("#![cfg_attr(not(feature = \"std\"), no_std)]", cleaned)
        self.assertIn("//! Module inner doc comment must stay.", cleaned)
        self.assertIn("#[cfg(not(test))]", cleaned)
        self.assertIn("pub fn active_prod_fn() -> usize { 16 }", cleaned)
        self.assertNotIn("missing_safety_doc", cleaned)
        self.assertNotIn("byte_is_allowed", cleaned)
        self.assertNotIn("Outer doc comment on test helper", cleaned)
        self.assertNotIn("Block outer doc comment on async test", cleaned)
        self.assertNotIn("use core::fmt", cleaned)
        self.assertNotIn("TEST_PAIR", cleaned)
        self.assertNotIn("async_table_check", cleaned)
        # Ensure no stray top-level semicolon was left behind after `{Debug, Display}` or `{ let x = 1; ... }`.
        non_ws_tail = cleaned.split("pub fn active_prod_fn() -> usize { 16 }", 1)[1].strip()
        self.assertEqual(non_ws_tail, "")

    def test_rust_surface_diff_recognizes_macro_generated_pub_fns_and_pub_use_reexports(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            (orig / "src").mkdir(parents=True)
            (cand / "src").mkdir(parents=True)
            (orig / "src/lib.rs").write_text(
                "pub struct ParserConfig { a: bool, b: bool, c: bool }\n"
                "impl ParserConfig {\n"
                "    pub fn allow_a(&mut self, v: bool) -> &mut Self { self.a = v; self }\n"
                "    pub fn allow_b(&mut self, v: bool) -> &mut Self { self.b = v; self }\n"
                "    pub fn b_is_allowed(&self) -> bool { self.b }\n"
                "    pub fn allow_c_deleted(&mut self, v: bool) -> &mut Self { self.c = v; self }\n"
                "}\n"
                "pub struct Header<'a> { pub name: &'a str }\n"
                "pub enum Status<T> { Complete(T), Partial }\n"
                "pub const fn empty_count() -> usize { 0 }\n",
                encoding="utf-8",
            )
            (cand / "src/wire.rs").write_text(
                "pub struct Header<'a> { pub name: &'a str }\n"
                "pub enum InternalStatus<T> { Complete(T), Partial }\n",
                encoding="utf-8",
            )
            (cand / "src/helpers.rs").write_text(
                "pub const fn empty_count() -> usize { 0 }\n",
                encoding="utf-8",
            )
            (cand / "src/lib.rs").write_text(
                "mod wire;\nmod helpers;\n"
                "pub use wire::{Header, InternalStatus as Status};\n"
                "pub use helpers::*;\n"
                "pub struct ParserConfig { a: bool, b: bool, c: bool }\n"
                "macro_rules! switches {\n"
                "    ($($k:ident $(=> $q:ident)?),*) => {$(\n"
                "        pub fn $k(&mut self, v: bool) -> &mut Self { self.$k = v; self }\n"
                "        $(pub fn $q(&self) -> bool { self.$k })?\n"
                "    )*};\n"
                "}\n"
                "impl ParserConfig {\n"
                "    switches!(allow_a, allow_b => b_is_allowed);\n"
                "}\n",
                encoding="utf-8",
            )
            ad = differential_adapters.get_adapter("rust")
            sd = ad.scan_surface_diff(orig, cand, {})
            missing = [x["symbol"] for x in sd["missing_public_symbols"]]
            self.assertEqual(missing, ["allow_c_deleted"], sd)

    def test_rust_macro_masks_string_literals_and_tracks_macro_export(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig, cand = root / "orig", root / "cand"
            (orig / "src").mkdir(parents=True)
            (cand / "src").mkdir(parents=True)
            (orig / "src/lib.rs").write_text(
                "macro_rules! def_api {\n"
                "    ($name:ident, $doc:expr) => {\n"
                "        pub fn $name() -> usize { 1 }\n"
                "    };\n"
                "}\n"
                "def_api!(real_pub_fn, \"hello)world internal_word\");\n"
                "#[macro_export]\n"
                "macro_rules! exported_vec_like {\n"
                "    ($($x:expr),*) => { vec![$($x),*] };\n"
                "}\n",
                encoding="utf-8",
            )
            (cand / "src/lib.rs").write_text(
                "pub fn real_pub_fn() -> usize { 1 }\n",
                encoding="utf-8",
            )
            ad = differential_adapters.get_adapter("rust")
            sd = ad.scan_surface_diff(orig, cand, {})
            missing = [x["symbol"] for x in sd["missing_public_symbols"]]
            self.assertEqual(missing, ["exported_vec_like"], sd)

    def test_challenger_workspace_respects_lent_node_modules_and_cleans_dangling_symlinks(self):
        import os
        from types import SimpleNamespace
        from unittest.mock import patch
        from nanolize import dependencies, leaf_test_design
        from nanolize.job_tools import verify as verify_tool

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            job_dir = root / "job"
            orig = job_dir / "orig"
            cand = job_dir / "cand"
            ext_nm = root / "shared_env" / "node_modules"
            (ext_nm / "demo-dep").mkdir(parents=True)
            (orig / "node_modules").mkdir(parents=True)
            (cand / "node_modules").mkdir(parents=True)
            (orig / "index.js").write_text("export const x = 1;\n", encoding="utf-8")
            (cand / "index.js").write_text("export const x = 1;\n", encoding="utf-8")

            # Also verify _safe_symlink_dir replaces dangling symlinks cleanly.
            dangling = root / "dangling_nm"
            dangling.symlink_to(root / "nonexistent_target")
            self.assertTrue(dangling.is_symlink() and not dangling.exists())
            verify_tool._safe_symlink_dir(dangling, ext_nm)
            self.assertTrue(dangling.is_dir())

            ctx = SimpleNamespace(
                config={"runner_argv": ["codex", "exec", "--json", "--cd", "{worktree}", "-"]},
                job_dir=job_dir,
                read=lambda *_: {},
            )
            policy = {"differential_testing": {"enabled": True, "dynamic_tests": True}}
            told = (("node_modules", str(ext_nm)),)
            observed = {}

            def fake_run(_runner_cfg, ws, *_args, **_kwargs):
                observed["top_lexists"] = os.path.lexists(ws / "node_modules")
                observed["orig_dir"] = (ws / "original" / "node_modules").is_dir()
                observed["cand_dir"] = (ws / "candidate" / "node_modules").is_dir()
                # Must succeed without raising dependencies.Refused!
                lent = dependencies.lendable(ws, told)
                observed["lent"] = lent
                return {"counterexamples": [], "probed_clean_symbols": [], "summary": "ok"}, ""

            with patch.object(dependencies, "told", return_value=told), patch.object(
                dependencies, "_unlendable", return_value=None
            ), patch.object(leaf_test_design, "_run", side_effect=fake_run):
                runner_cb = verify_tool._build_challenger_runner(
                    ctx,
                    orig,
                    cand,
                    policy,
                    dependency_dirs=[{"path": "node_modules", "directory": str(ext_nm)}],
                )
                self.assertIsNotNone(runner_cb)
                runner_cb("prompt", {"language": "node", "round": 1}, {})

            self.assertFalse(observed["top_lexists"])
            self.assertTrue(observed["orig_dir"])
            self.assertTrue(observed["cand_dir"])
            self.assertEqual(len(observed["lent"]), 1)

    def test_advice_preserves_installation_ok_best_candidate_and_restores_converged_best(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from nanolize.strategies import advice

        plan = {
            "capabilities": [{"id": "core", "required": True, "files": ["a.py"]}],
            "selection": {"kept": ["core"], "removed": ["extra"]},
            "manifest": {"checks": [{"name": "c1", "argv": ["pytest"], "capabilities": ["core"]}]},
        }
        config = {
            "strategy": {"name": "controller"},
            "max_attempts": 3,
            "max_behavior_repairs": 2,
            "check_validation": {"differential_testing": {"enabled": True}},
        }
        passed_check = {"status": "passed", "returncode": 0, "cases": {"t1": "passed"}}

        def make_step(attempt: int, mode: str, diff_outcome: str, inst_status: str, ratchet_passed: int = 1, reason: str = "no_counterexample_found"):
            return {
                "attempt": attempt,
                "candidate": f"candidate-{attempt}",
                "mode": mode,
                "source": "author",
                "authors": [mode],
                "decided": None,
                "rejected": None,
                "missing": [],
                "comparisons": 1,
                "evidence": {
                    "passed": True,
                    "installation": {"status": inst_status},
                    "performance": None,
                    "report": {
                        "status": "checks_passed",
                        "verification_scope": "full",
                        "budget_status": "met",
                        "actual_size": {"complete": True, "total_tokens": 100},
                        "checks": [{
                            "name": "c1", "scope": "retained", "status": "passed",
                            "baseline": passed_check, "current": passed_check,
                        }],
                        "obligations": {"status": "mixed_scope_needs_adaptation"},
                        "differential": {
                            "outcome": diff_outcome,
                            "reason": reason,
                            "ratchet_total": 1,
                            "ratchet_passed": ratchet_passed,
                        },
                    },
                },
            }

        # 1. Attempt 2 (installation="passed", converged) must NOT be overwritten in progress["best"]
        #    by Attempt 3 (installation="failed", converged).
        steps_inst = [
            make_step(1, "initial", "counterexamples_found", "passed", ratchet_passed=0, reason="new_counterexamples"),
            make_step(2, "behavior_repair", "converged", "passed", ratchet_passed=1),
            make_step(3, "behavior_repair", "converged", "failed", ratchet_passed=1),
        ]
        prog_inst, _ = advice.replay(config, plan, steps_inst, True, True)
        self.assertEqual(prog_inst["best"], {"attempt": 2})

        # 2. When Attempt 2 converged with K=1 ratchet test and final Attempt 3 passes K=1 old ratchet
        #    while introducing a new counterexample, advise() restores candidate-2 via best_diff_cleared.
        steps_restore = [
            make_step(1, "initial", "counterexamples_found", "passed", ratchet_passed=0, reason="new_counterexamples"),
            make_step(2, "behavior_repair", "converged", "passed", ratchet_passed=1),
            make_step(3, "behavior_repair", "counterexamples_found", "failed", ratchet_passed=1, reason="new_counterexamples"),
        ]
        with tempfile.TemporaryDirectory() as td:
            jdir = Path(td)
            import json
            (jdir / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            st = SimpleNamespace(config=config, job_dir=jdir, checkpoint={"attempt": 3}, history=(), progress={}, last=lambda: None)
            with patch.object(advice, "recorded", return_value=steps_restore):
                res = advice.advise(st, time_left=True)
            self.assertEqual(res["next"]["action"], "restore_best")
            self.assertEqual(res["next"]["restore"], "candidate-2")


class TestDifferentialFuzzing(unittest.TestCase):
    """Config/CLI switch, time-budget cutoff, and multi-language record->verify->sealed ratchet tests for differential_fuzzing."""

    def test_differential_fuzzing_config_and_cli_switch_matrix(self):
        import json

        # 1. Default is disabled (off) when differential_testing is enabled by default.
        cfg_default = diff_test.diff_test_config({"differential_testing": True})
        self.assertTrue(cfg_default["enabled"])
        self.assertEqual(
            cfg_default["differential_fuzzing"],
            {"enabled": False, "max_seeds": 256, "time_budget_seconds": 1.5},
        )
        self.assertFalse(diff_test.fuzzing_enabled({"differential_testing": True}))

        # 2. Nested boolean, "on", and object forms under differential_testing.
        cfg_nested = diff_test.diff_test_config({
            "differential_testing": {
                "enabled": True,
                "differential_fuzzing": {"enabled": True, "max_seeds": 400, "time_budget_seconds": 0.8},
            }
        })
        self.assertEqual(
            cfg_nested["differential_fuzzing"],
            {"enabled": True, "max_seeds": 400, "time_budget_seconds": 0.8},
        )
        self.assertTrue(diff_test.fuzzing_enabled({"check_validation": {"differential_testing": {"differential_fuzzing": "on"}}}))

        # 3. Top-level check_validation["differential_fuzzing"] works directly via validate_policy.
        pol_top = leaf_test_validity.validate_policy({"differential_fuzzing": True})
        cfg_top = diff_test.diff_test_config(pol_top)
        self.assertTrue(cfg_top["enabled"])
        self.assertTrue(cfg_top["differential_fuzzing"]["enabled"])

        # 4. Invalid combinations fail fast with clear ValueError.
        with self.assertRaisesRegex(ValueError, "differential_fuzzing.*differential_testing"):
            leaf_test_validity.validate_policy({"differential_testing": False, "differential_fuzzing": True})
        with self.assertRaisesRegex(ValueError, "reference_oracle"):
            leaf_test_validity.validate_policy({
                "differential_testing": {"enabled": True, "reference_oracle": "off", "differential_fuzzing": True}
            })
        with self.assertRaisesRegex(ValueError, "max_seeds"):
            leaf_test_validity.validate_policy({
                "differential_fuzzing": {"enabled": True, "max_seeds": 0}
            })

        # 5. CLI --differential-fuzzing on|off|JSON overlays and prompt/payload toggling.
        pol_cli_on = nanolize_cli._check_validation(None, diff_fuzz="on")
        self.assertTrue(diff_test.fuzzing_enabled(pol_cli_on))
        with self.assertRaisesRegex(ValueError, "--differential-fuzzing"):
            nanolize_cli._check_validation(None, diff_test="off", diff_fuzz="on")
        with tempfile.TemporaryDirectory() as td:
            fjson = Path(td) / "fuzz.json"
            fjson.write_text(json.dumps({"enabled": True, "max_seeds": 128, "time_budget_seconds": 0.5}), encoding="utf-8")
            pol_cli_json = nanolize_cli._check_validation(None, diff_fuzz=str(fjson))
            self.assertEqual(diff_test.diff_test_config(pol_cli_json)["differential_fuzzing"]["max_seeds"], 128)

        # Prompt & payload remain unchanged when off, and include Seeded Property Sweep instructions when on.
        self.assertNotIn("Seeded Property Sweep is enabled", diff_test.challenger_prompt({"differential_testing": True}))
        self.assertIn(
            "Seeded Property Sweep is enabled",
            diff_test.challenger_prompt({"differential_testing": {"enabled": True, "differential_fuzzing": True}}),
        )
        plan_min = {
            "capabilities": [{"id": "core", "files": ["pkg/codec.py"]}],
            "selection": {"kept": ["core"], "removed": []},
            "manifest": {"checks": []},
        }
        pay_off = diff_test.build_challenger_payload({}, plan_min, diff_test.diff_test_config({"differential_testing": True}), 1)
        self.assertNotIn("differential_fuzzing", pay_off)
        pay_on = diff_test.build_challenger_payload(
            {}, plan_min, diff_test.diff_test_config({"differential_testing": {"enabled": True, "differential_fuzzing": True}}), 1
        )
        self.assertTrue(pay_on["differential_fuzzing"]["enabled"])
        self.assertTrue(any("Seeded Property Sweep ENABLED" in r for r in pay_on["rules"]))

    def test_python_differential_fuzzing_catches_deep_seed_bug_and_enforces_time_budget(self):
        import time

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig = base / "orig"
            cand = base / "cand"
            fixed = base / "fixed"
            scratch = base / "scratch"
            job_dir = base / "job"

            # Bug triggers only when (a > 40 and b < -35 and flag is True) — hit around seed >= 25, plus in-place mutation check.
            orig_src = (
                "import time\n\n"
                "def transform_frame(buf, a, b, *, scale=1):\n"
                "    buf.append((a + b) * scale)\n"
                "    if a > 40 and b < -35 and scale == 2:\n"
                "        return (a - b) * 3\n"
                "    return a * scale + b\n\n"
                "def slow_micro_op(x):\n"
                "    time.sleep(0.020)\n"
                "    return x * 2 + 1 if x != 3 else -999\n"
            )
            cand_src = (
                "import time\n\n"
                "def transform_frame(buf, a, b, *, scale=1):\n"
                "    buf.append((a + b) * scale)\n"
                "    return a * scale + b\n\n"
                "def slow_micro_op(x):\n"
                "    time.sleep(0.020)\n"
                "    return x * 2 + 1\n"
            )
            _write_tree(orig, {"pkg/__init__.py": "from .codec import transform_frame, slow_micro_op\n", "pkg/codec.py": orig_src})
            _write_tree(cand, {"pkg/__init__.py": "from .codec import transform_frame, slow_micro_op\n", "pkg/codec.py": cand_src})
            _write_tree(fixed, {"pkg/__init__.py": "from .codec import transform_frame, slow_micro_op\n", "pkg/codec.py": orig_src})

            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py", "pkg/codec.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {
                    "checks": [{
                        "name": "unit",
                        "capabilities": ["core"],
                        "argv": [sys.executable, "-m", "pytest", "-q"],
                        "timeout": 30,
                    }]
                },
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "reference_oracle": "on",
                    "differential_fuzzing": {"enabled": True, "max_seeds": 200, "time_budget_seconds": 0.30},
                }
            }

            # Test 1: 2-arg fuzz with CtArgs + mutable list argument catches deep seed divergence.
            fuzz_probe = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def _gen(rng):\n"
                "    return ref_oracle.Args([rng.int(0, 5)], rng.int(-60, 60), rng.int(-60, 60), scale=rng.choice([1, 2]))\n\n"
                "def test_fuzz_transform_frame():\n"
                "    ref_oracle.fuzz(pkg.transform_frame, _gen, seeds=200, time_budget_seconds=1.5)\n"
            )
            verdict = diff_test.adjudicate_counterexample(
                orig,
                cand,
                {
                    "target_capability": "core",
                    "target_symbol": "pkg.transform_frame",
                    "category": "behavior_divergence",
                    "test_code": fuzz_probe,
                },
                plan=plan,
                policy=policy,
                scratch_dir=scratch,
                repeats=2,
            )
            self.assertTrue(verdict["accepted"], verdict)
            self.assertIn("ReturnMismatchError", verdict["candidate_error_types"])
            self.assertIn("ct_oracle.assert_fuzz", verdict["clean_code"])
            self.assertNotIn("import time", verdict["clean_code"])

            # Test 2: Hard wall-clock time_budget_seconds=0.30s stops 500-seed sweep on slow_micro_op (20ms/call)
            # early (instead of 10s per subprocess / 60s across adjudication) and replays recorded seeds deterministically!
            slow_probe = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def test_time_bounded_ml_style_fuzz():\n"
                "    n = ref_oracle.fuzz(lambda rng: pkg.slow_micro_op(rng.int(0, 4)), seeds=500)\n"
                "    assert 1 <= n < 40\n"
            )
            t0 = time.monotonic()
            slow_verdict = diff_test.adjudicate_counterexample(
                orig,
                cand,
                {
                    "target_capability": "core",
                    "target_symbol": "pkg.slow_micro_op",
                    "category": "behavior_divergence",
                    "test_code": slow_probe,
                },
                plan=plan,
                policy=policy,
                scratch_dir=scratch,
                repeats=2,
            )
            elapsed = time.monotonic() - t0
            self.assertTrue(slow_verdict["accepted"], slow_verdict)
            self.assertLess(elapsed, 30.0)

            # Verify sealed ratchet passes 100% on repaired tree!
            job_dir.mkdir(parents=True, exist_ok=True)
            r_round = diff_test.run_differential_round(
                job_dir,
                orig,
                cand,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_a, **_k: {
                    "summary": "fuzz sweep",
                    "probed_clean_symbols": [],
                    "counterexamples": [{
                        "target_capability": "core",
                        "target_symbol": "pkg.transform_frame",
                        "category": "behavior_divergence",
                        "rationale": "seeded differential fuzzing",
                        "test_code": fuzz_probe,
                    }],
                },
            )
            self.assertEqual(r_round["outcome"], "counterexamples_found")
            self.assertEqual(r_round["new_counterexamples"], 1)
            r_fixed = diff_test.run_differential_round(
                job_dir,
                orig,
                fixed,
                plan=plan,
                policy=policy,
                challenger_fn=lambda *_a, **_k: {"summary": "clean", "probed_clean_symbols": [], "counterexamples": []},
            )
            self.assertEqual(r_fixed["outcome"], "converged")
            self.assertEqual(r_fixed["ratchet_passed"], 1)
            summary = diff_test.delivery_summary({"check_validation": policy}, job_dir, r_fixed)
            self.assertTrue(summary["differential_fuzzing"])

    def test_node_and_cpp_differential_fuzzing_end_to_end_and_sealed_ratchet(self):
        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        gxx_bin = shutil.which("g++") or ""

        if node_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": (
                        "export function encodeTag(str, n) {\n"
                        "  if (str.includes('-') && n < -20) return str.toUpperCase() + ':' + (n * 2);\n"
                        "  return str + ':' + n;\n"
                        "}\n"
                    ),
                })
                _write_tree(cand, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": "export function encodeTag(str, n) { return str + ':' + n; }\n",
                })
                plan_node = {
                    "capabilities": [{"id": "core", "files": ["index.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                pol_node = {"differential_testing": {"enabled": True, "language": "node", "differential_fuzzing": True}}
                node_probe = (
                    "import test from 'node:test';\n"
                    "import * as ref_oracle from './ref_oracle.mjs';\n"
                    "import { encodeTag } from './index.js';\n\n"
                    "test('fuzz encodeTag', () => {\n"
                    "  ref_oracle.fuzz('encodeTag', (rng) => encodeTag(rng.ascii(rng.int(4, 16)), rng.int(-50, 50)), { seeds: 150 });\n"
                    "});\n"
                )
                v_node = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:encodeTag", "category": "behavior_divergence", "test_code": node_probe},
                    plan=plan_node, policy=pol_node, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(v_node["accepted"], v_node)
                self.assertIn("roMakeSealed", v_node["clean_code"])

        if gxx_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "include/codec.hpp": "#pragma once\n#include <cstddef>\nint checksum_span(const unsigned char* p, std::size_t n);\n",
                    "src/codec.cpp": (
                        "#include \"codec.hpp\"\n"
                        "int checksum_span(const unsigned char* p, std::size_t n) {\n"
                        "  int acc = 0;\n"
                        "  for (std::size_t i = 0; i < n; ++i) {\n"
                        "    acc = (acc * 33) ^ static_cast<int>(p[i]);\n"
                        "    if (n >= 12 && p[i] > 240) acc += 7;\n"
                        "  }\n"
                        "  return acc;\n"
                        "}\n"
                    ),
                })
                _write_tree(cand, {
                    "include/codec.hpp": "#pragma once\n#include <cstddef>\nint checksum_span(const unsigned char* p, std::size_t n);\n",
                    "src/codec.cpp": (
                        "#include \"codec.hpp\"\n"
                        "int checksum_span(const unsigned char* p, std::size_t n) {\n"
                        "  int acc = 0;\n"
                        "  for (std::size_t i = 0; i < n; ++i) acc = (acc * 33) ^ static_cast<int>(p[i]);\n"
                        "  return acc;\n"
                        "}\n"
                    ),
                })
                plan_cpp = {
                    "capabilities": [{"id": "core", "files": ["include/codec.hpp", "src/codec.cpp"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [gxx_bin, "--version"], "timeout": 30}]},
                }
                pol_cpp = {"differential_testing": {"enabled": True, "language": "cpp", "differential_fuzzing": True}}
                cpp_probe = (
                    "#include \"ref_oracle.hpp\"\n"
                    "#include \"codec.hpp\"\n\n"
                    "int main() {\n"
                    "  ref_oracle::fuzz(\"checksum_span\", 180, [&](ref_oracle::Rng& rng) {\n"
                    "    auto data = rng.bytes(static_cast<std::size_t>(rng.next_int(0, 24)));\n"
                    "    return checksum_span(data.data(), data.size());\n"
                    "  });\n"
                    "  return 0;\n"
                    "}\n"
                )
                v_cpp = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "checksum_span", "category": "behavior_divergence", "test_code": cpp_probe},
                    plan=plan_cpp, policy=pol_cpp, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(v_cpp["accepted"], v_cpp)
                self.assertIn("RO_SEALED_STEPS", v_cpp["clean_code"])
                self.assertNotIn("<chrono>", v_cpp["clean_code"])

        # Go & Rust Gate-1 + standalone sealed compiler verification for refOracleFuzz / ref_oracle::fuzz.
        go_adapter = differential_adapters.get_adapter("go")
        go_fuzz_code = (
            "package codec_test\n\n"
            "import (\n\t\"testing\"\n\t\"example.com/codec\"\n)\n\n"
            "func TestFuzzParse(t *testing.T) {\n"
            "\trefOracleFuzz(t, \"parse\", 64, func(rng *roRng) (any, error) {\n"
            "\t\treturn codec.Parse(rng.ASCII(rng.Int(0, 16)))\n"
            "\t})\n"
            "}\n"
        )
        self.assertTrue(ref_oracle_multilang.uses_ref_oracle("go", go_fuzz_code))
        go_clean, _, go_reasons = go_adapter.veto_and_salvage(go_fuzz_code, set(), {}, twin_oracle_mode="on", allow_sealed=False)
        self.assertIsNotNone(go_clean, go_reasons)
        go_sealed = ref_oracle_multilang.compile_standalone_test(
            "go",
            go_fuzz_code,
            {"steps": [
                {"case": "TestFuzzParse", "kind": "state", "label": "__fuzz_n__:parse", "tail": "1", "val": {"k": "int", "v": 1}},
                {"case": "TestFuzzParse", "kind": "call", "label": "parse#seed=0", "outcome": "returned", "ret": {"k": "int", "v": 7}},
            ]},
        )
        go_sealed_ok, _, go_s_reasons = go_adapter.veto_and_salvage(go_sealed, set(), {}, twin_oracle_mode="auto", allow_sealed=True)
        self.assertIsNotNone(go_sealed_ok, go_s_reasons)
        self.assertNotIn('"time"', go_sealed)
        self.assertIsNone(re.search(r"\broRng\b", go_sealed), go_sealed)
        self.assertRegex(go_sealed, r"func\(rng \*roRng_[0-9a-f]{8}\)")

        rust_adapter = differential_adapters.get_adapter("rust")
        rust_fuzz_code = (
            "mod ref_oracle;\n"
            "use demo_crate::parse_frame;\n\n"
            "#[test]\n"
            "fn test_fuzz_parse_frame() {\n"
            "    ref_oracle::fuzz(\"parse_frame\", 64, |rng| {\n"
            "        let n = rng.usize(0, 32);\n"
            "        let buf = rng.bytes(n);\n"
            "        parse_frame(&buf)\n"
            "    });\n"
            "}\n"
        )
        self.assertTrue(ref_oracle_multilang.uses_ref_oracle("rust", rust_fuzz_code))
        rs_clean, _, rs_reasons = rust_adapter.veto_and_salvage(rust_fuzz_code, set(), {}, twin_oracle_mode="on", allow_sealed=False)
        self.assertIsNotNone(rs_clean, rs_reasons)
        rs_sealed = ref_oracle_multilang.compile_standalone_test(
            "rust",
            rust_fuzz_code,
            {"steps": [
                {"kind": "state", "label": "__fuzz_n__:parse_frame", "outcome": "returned", "meta": "usize", "val": "1"},
                {"kind": "call", "label": "parse_frame#seed=0", "outcome": "returned", "meta": "i32", "val": "42"},
            ]},
        )
        rs_sealed_ok, _, rs_s_reasons = rust_adapter.veto_and_salvage(rs_sealed, set(), {}, twin_oracle_mode="auto", allow_sealed=True)
        self.assertIsNotNone(rs_sealed_ok, rs_s_reasons)
        self.assertNotIn("Instant", rs_sealed)

    def test_cpp_rng_64bit_full_range_ubsan_clean(self):
        import subprocess

        gxx_bin = shutil.which("g++") or ""
        if not gxx_bin:
            return
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            ref_oracle_multilang.write_live_oracle_files("cpp", base)
            probe_cpp = base / "ubsan_rng.cpp"
            probe_bin = base / "ubsan_rng"
            probe_cpp.write_text(
                "#include \"ref_oracle.hpp\"\n"
                "#include <cassert>\n"
                "#include <climits>\n"
                "#include <set>\n\n"
                "int main() {\n"
                "  ref_oracle::Rng rng(12345ULL);\n"
                "  std::set<std::int64_t> wide_draws;\n"
                "  std::set<std::int64_t> full_draws;\n"
                "  for (int i = 0; i < 64; ++i) {\n"
                "    auto w = rng.next_int(LLONG_MIN / 2, LLONG_MAX);\n"
                "    assert(w >= LLONG_MIN / 2 && w <= LLONG_MAX);\n"
                "    wide_draws.insert(w);\n"
                "    auto s = rng.next_int(-5000000000000000000LL, 5000000000000000000LL);\n"
                "    assert(s >= -5000000000000000000LL && s <= 5000000000000000000LL);\n"
                "    full_draws.insert(rng.next_int(LLONG_MIN, LLONG_MAX));\n"
                "  }\n"
                "  assert(wide_draws.size() > 50);\n"
                "  assert(full_draws.size() > 50);\n"
                "  return 0;\n"
                "}\n",
                encoding="utf-8",
            )
            probe_chk = subprocess.run(
                [gxx_bin, "-std=c++17", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(base), str(probe_cpp), "-o", str(probe_bin)],
                capture_output=True,
                text=True,
            )
            if probe_chk.returncode != 0 and "ubsan" in (probe_chk.stderr or "").lower():
                # Fallback if libubsan runtime library is absent in minimal container
                probe_chk = subprocess.run(
                    [gxx_bin, "-std=c++17", "-I", str(base), str(probe_cpp), "-o", str(probe_bin)],
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(probe_chk.returncode, 0, probe_chk.stderr)
            run_res = subprocess.run([str(probe_bin)], capture_output=True, text=True)
            self.assertEqual(run_res.returncode, 0, run_res.stderr)

    def test_python_fuzz_namedtuple_annotations_keyword_fn_and_reserved_names(self):
        # 1. CtRng and CtArgs are reserved in unsealed Gate-1 checks.
        for bad_src in (
            "class CtArgs:\n    pass\n\ndef test_x():\n    assert CtArgs() is not None\n",
            "def test_x():\n    CtRng = 1\n    assert CtRng == 1\n",
        ):
            ok_g1, g1_reasons, per_fn = diff_test.veto_counterexample_ast(bad_src, allow_sealed=False)
            all_reasons = list(g1_reasons) + [r for rs in per_fn.values() for r in rs]
            self.assertFalse(ok_g1)
            self.assertIn("reserved_oracle_identifier", all_reasons)

        # 2. _refine_python_target_symbol ignores Rng methods (.bytes/.int) when target class has .bytes().
        sealed_rng_cls = diff_test._embed_frozen_twin_snapshot(
            "import ref_oracle\nimport pkg\n\n"
            "def test_cls():\n"
            "    c = pkg.Codec()\n"
            "    ref_oracle.fuzz(lambda rng: c.encode(rng.bytes(4)), seeds=4)\n",
            {"cases": {"test_cls": [{"kind": "fuzz_hdr", "seeds": [0]}]}},
        )
        refined = diff_test._refine_python_target_symbol(
            "pkg.Codec", sealed_rng_cls, {"pkg.Codec": {"encode", "bytes"}}
        )
        self.assertEqual(refined, "pkg.Codec.encode")

        # 3. End-to-end NamedTuple single-arg generator, Rng/Args type annotations, keyword fn=, and auto Rng-only probe.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
            pkg_orig = (
                "from typing import NamedTuple\n\n"
                "class Pt(NamedTuple):\n"
                "    x: int\n"
                "    y: int\n\n"
                "def manhattan(pt: Pt) -> int:\n"
                "    return abs(pt.x) + abs(pt.y)\n\n"
                "def scale_box(w: int, h: int, *, factor: int = 1) -> int:\n"
                "    return (w + h) * factor\n"
            )
            pkg_cand = (
                "from typing import NamedTuple\n\n"
                "class Pt(NamedTuple):\n"
                "    x: int\n"
                "    y: int\n\n"
                "def manhattan(pt: Pt) -> int:\n"
                "    return pt.x + pt.y\n\n"
                "def scale_box(w: int, h: int, *, factor: int = 1) -> int:\n"
                "    return w + h\n"
            )
            _write_tree(orig, {"pkg/__init__.py": pkg_orig})
            _write_tree(cand, {"pkg/__init__.py": pkg_cand})
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "u", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            pol_on = {"differential_testing": {"enabled": True, "reference_oracle": "on", "differential_fuzzing": True}}

            nt_and_kw_probe = (
                "import ref_oracle\n"
                "from ref_oracle import fuzz, Rng, Args\n"
                "import pkg\n\n"
                "def _gen_pt(rng: ref_oracle.Rng) -> pkg.Pt:\n"
                "    return pkg.Pt(rng.int(-20, -1), rng.int(1, 20))\n\n"
                "def _gen_box(rng: Rng) -> Args:\n"
                "    assert isinstance(rng, ref_oracle.Rng)\n"
                "    out = Args(rng.int(1, 10), rng.int(1, 10), factor=2)\n"
                "    assert isinstance(out, ref_oracle.Args)\n"
                "    return out\n\n"
                "def test_namedtuple_and_annotations():\n"
                "    ref_oracle.fuzz(pkg.manhattan, _gen_pt, seeds=16)\n"
                "    fuzz(fn=pkg.scale_box, gen=_gen_box, seeds=16)\n"
            )
            v_nt = diff_test.adjudicate_counterexample(
                orig, cand,
                {"target_capability": "core", "target_symbol": "pkg.manhattan", "category": "behavior_divergence", "test_code": nt_and_kw_probe},
                plan=plan, policy=pol_on, scratch_dir=scratch, repeats=2,
            )
            self.assertTrue(v_nt["accepted"], v_nt)
            self.assertIn("ReturnMismatchError", v_nt["candidate_error_types"])

            # Under reference_oracle='auto', Rng + plain assert succeeds and seals standalone cleanly.
            pol_auto = {"differential_testing": {"enabled": True, "reference_oracle": "auto", "differential_fuzzing": True}}
            auto_rng_probe = (
                "from ref_oracle import Rng\n"
                "import pkg\n\n"
                "def test_rng_with_plain_assert():\n"
                "    rng = Rng(7)\n"
                "    x = rng.int(-20, -5)\n"
                "    assert pkg.manhattan(pkg.Pt(x, 3)) == abs(x) + 3\n"
            )
            v_auto = diff_test.adjudicate_counterexample(
                orig, cand,
                {"target_capability": "core", "target_symbol": "pkg.manhattan", "category": "behavior_divergence", "test_code": auto_rng_probe},
                plan=plan, policy=pol_auto, scratch_dir=scratch, repeats=2,
            )
            self.assertTrue(v_auto["accepted"], v_auto)
            self.assertNotIn("from ref_oracle", v_auto["clean_code"])
            self.assertIn("CtRng", v_auto["clean_code"])

    def test_node_named_rng_import_and_multilang_rng_only_gate_precision(self):
        # Gate-1 across Node, Go, Rust, C++: Rng-only without assertions -> missing_assertion;
        # Rng + plain assertion under twin_oracle_mode='on' -> reference_oracle_required;
        # Rng + plain assertion under twin_oracle_mode='auto' -> accepted.
        cases = [
            (
                "node",
                "import { Rng } from './ref_oracle.mjs';\nconst r = new Rng(1);\nr.int(0, 5);\n",
                "import assert from 'node:assert/strict';\nimport { Rng } from './ref_oracle.mjs';\nconst r = new Rng(1);\nassert.equal(r.int(1, 1), 1);\n",
            ),
            (
                "go",
                "package p_test\nimport \"testing\"\nfunc TestX(t *testing.T) { r := newRefRng(1); _ = r.Int(0, 5) }\n",
                "package p_test\nimport \"testing\"\nfunc TestX(t *testing.T) { r := newRefRng(1); if r.Int(1, 1) != 1 { t.Fatal(\"x\") } }\n",
            ),
            (
                "rust",
                "mod ref_oracle;\n#[test]\nfn t() { let mut r = ref_oracle::Rng::new(1); let _ = r.int(0, 5); }\n",
                "mod ref_oracle;\n#[test]\nfn t() { let mut r = ref_oracle::Rng::new(1); assert_eq!(r.int(1, 1), 1); }\n",
            ),
            (
                "cpp",
                "#include \"ref_oracle.hpp\"\nint main() { ref_oracle::Rng r(1); return r.next_int(0, 0); }\n",
                "#include <cassert>\n#include \"ref_oracle.hpp\"\nint main() { ref_oracle::Rng r(1); assert(r.next_int(1, 1) == 1); return 0; }\n",
            ),
        ]
        for lang, no_assert_src, plain_assert_src in cases:
            ad = differential_adapters.get_adapter(lang)
            c0, _, r0 = ad.veto_and_salvage(no_assert_src, set(), {}, twin_oracle_mode="auto", allow_sealed=False)
            self.assertIsNone(c0, (lang, r0))
            self.assertIn("missing_assertion", r0, (lang, r0))
            c1, _, r1 = ad.veto_and_salvage(plain_assert_src, set(), {}, twin_oracle_mode="on", allow_sealed=False)
            self.assertIsNone(c1, (lang, r1))
            self.assertIn("reference_oracle_required", r1, (lang, r1))
            c2, _, r2 = ad.veto_and_salvage(plain_assert_src, set(), {}, twin_oracle_mode="auto", allow_sealed=False)
            self.assertIsNotNone(c2, (lang, r2))

        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if node_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": "export function clampPos(x) { return x < 0 ? 0 : x; }\n",
                })
                _write_tree(cand, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": "export function clampPos(x) { return x; }\n",
                })
                plan_node = {
                    "capabilities": [{"id": "core", "files": ["index.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                # Named `{ fuzz, Rng, rng }` import must not trigger `SyntaxError: Identifier 'Rng' has already been declared` after sealing!
                named_probe = (
                    "import test from 'node:test';\n"
                    "import { fuzz, Rng, rng } from './ref_oracle.mjs';\n"
                    "import { clampPos } from './index.js';\n\n"
                    "test('named Rng and fuzz import', () => {\n"
                    "  const helper = new Rng(1);\n"
                    "  const helper2 = rng(2);\n"
                    "  fuzz('clampPos', (r) => clampPos(r.int(-30, -1) + (helper.int(0, 0) * helper2.int(0, 0))), { seeds: 16 });\n"
                    "});\n"
                )
                v_named = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:clampPos", "category": "behavior_divergence", "test_code": named_probe},
                    plan=plan_node,
                    policy={"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "on", "differential_fuzzing": True}},
                    scratch_dir=scratch,
                    repeats=2,
                )
                self.assertTrue(v_named["accepted"], v_named)

                # Under reference_oracle='auto', named `{ Rng }` + plain assert passes and seals standalone.
                auto_node_probe = (
                    "import test from 'node:test';\n"
                    "import assert from 'node:assert/strict';\n"
                    "import { Rng } from './ref_oracle.mjs';\n"
                    "import { clampPos } from './index.js';\n\n"
                    "test('auto Rng plain assert', () => {\n"
                    "  const r = new Rng(3);\n"
                    "  assert.equal(clampPos(r.int(-20, -5)), 0);\n"
                    "});\n"
                )
                v_node_auto = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:clampPos", "category": "behavior_divergence", "test_code": auto_node_probe},
                    plan=plan_node,
                    policy={"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "auto", "differential_fuzzing": True}},
                    scratch_dir=scratch,
                    repeats=2,
                )
                self.assertTrue(v_node_auto["accepted"], v_node_auto)

    def test_cli_and_default_policy_differential_fuzzing_precedence(self):
        import json as _json
        from nanolize import cli

        # DEFAULT_DIFFERENTIAL_TESTING must not mask top-level check_validation.differential_fuzzing=True.
        self.assertNotIn("differential_fuzzing", diff_test.DEFAULT_DIFFERENTIAL_TESTING)
        self.assertTrue(
            diff_test.fuzzing_enabled({
                "differential_testing": dict(diff_test.DEFAULT_DIFFERENTIAL_TESTING),
                "differential_fuzzing": True,
            })
        )
        with self.assertRaises(ValueError):
            diff_test.diff_test_config({
                "differential_testing": {"enabled": True, "differential_fuzzing": False},
                "differential_fuzzing": True,
            })

        with tempfile.TemporaryDirectory() as td:
            pol_file = Path(td) / "pol.json"
            pol_file.write_text(_json.dumps({"differential_fuzzing": True}), encoding="utf-8")

            p_off = cli._check_validation(str(pol_file), diff_test="off")
            self.assertFalse(diff_test.diff_test_config(p_off)["enabled"])
            self.assertFalse(diff_test.enabled({"check_validation": p_off}))
            self.assertFalse(diff_test.fuzzing_enabled(p_off))

            p_both_off = cli._check_validation(str(pol_file), diff_test="off", diff_fuzz="off")
            self.assertFalse(diff_test.diff_test_config(p_both_off)["enabled"])
            self.assertFalse(diff_test.enabled({"check_validation": p_both_off}))
            self.assertFalse(diff_test.fuzzing_enabled(p_both_off))

            p_ref_off = cli._check_validation(str(pol_file), ref_oracle="off")
            self.assertFalse(diff_test.fuzzing_enabled(p_ref_off))

            p_fuzz_off = cli._check_validation(str(pol_file), diff_fuzz="off")
            self.assertFalse(diff_test.fuzzing_enabled(p_fuzz_off))

            with self.assertRaises(ValueError):
                cli._check_validation(str(pol_file), diff_test="off", diff_fuzz="on")

    def test_two_step_auto_seed_pinning_python_cpp_node_and_multilang(self):
        import json as _json
        from nanolize import ref_oracle_multilang

        # 1. Python stateless ("single"), stateful cross-seed ("prefix"), and count-assert fallback (full snapshot)
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, fixed, scratch = base / "orig", base / "cand", base / "fixed", base / "scratch"
            src_good = (
                "def transform(x):\n"
                "    return (x * 3) + 7\n\n"
                "class StreamAcc:\n"
                "    def __init__(self):\n"
                "        self.items = []\n"
                "    def push(self, v):\n"
                "        self.items.append(v)\n"
                "        return sum(self.items)\n"
            )
            src_bad = (
                "def transform(x):\n"
                "    if 8000 <= x <= 8350:\n"
                "        return -1\n"
                "    return (x * 3) + 7\n\n"
                "class StreamAcc:\n"
                "    def __init__(self):\n"
                "        self.items = []\n"
                "    def push(self, v):\n"
                "        self.items.append(v)\n"
                "        if len(self.items) >= 6:\n"
                "            return sum(self.items) + 999\n"
                "        return sum(self.items)\n"
            )
            _write_tree(orig, {"pkg/__init__.py": src_good})
            _write_tree(cand, {"pkg/__init__.py": src_bad})
            _write_tree(fixed, {"pkg/__init__.py": src_good})
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            pol = {"differential_testing": {"enabled": True, "reference_oracle": "on", "differential_fuzzing": True}}

            # 1a. Stateless divergence around a later seed -> pinned strictly to 1 seed ("single")!
            stateless_code = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def test_stateless_pin():\n"
                "    ref_oracle.fuzz(pkg.transform, lambda rng: rng.int(0, 10000), seeds=160)\n"
            )
            v_single = diff_test.adjudicate_counterexample(
                orig, cand,
                {"target_capability": "core", "target_symbol": "pkg.transform", "category": "behavior_divergence", "test_code": stateless_code},
                plan=plan, policy=pol, scratch_dir=scratch, repeats=2,
            )
            self.assertTrue(v_single["accepted"], v_single)
            self.assertEqual(v_single.get("fuzz_seed_pinned"), "single", v_single)
            self.assertTrue(v_single.get("pinned_fuzz_seeds"), v_single)
            # Verify repaired candidate passes the pinned 1-seed sealed test cleanly.
            tmpl = diff_test._resolve_pytest_template(plan, pol)
            rep_res = diff_test._run_pytest_on_tree(fixed, v_single["clean_code"], tmpl, scratch, manifest=plan["manifest"], policy=pol)
            self.assertEqual(rep_res["exit_code"], 0, rep_res)

            # 1b. Stateful cross-seed accumulation (only fails after >= 6 calls) -> single seed [5] passes Candidate,
            # so Verifier automatically falls back to "prefix" (seeds 0..5, trimming 6..79)!
            stateful_code = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def test_stateful_prefix_pin():\n"
                "    acc = pkg.StreamAcc()\n"
                "    ref_oracle.fuzz(acc.push, lambda rng: rng.int(1, 50), seeds=80)\n"
            )
            v_prefix = diff_test.adjudicate_counterexample(
                orig, cand,
                {"target_capability": "core", "target_symbol": "pkg.StreamAcc.push", "category": "behavior_divergence", "test_code": stateful_code},
                plan=plan, policy=pol, scratch_dir=scratch, repeats=2,
            )
            self.assertTrue(v_prefix["accepted"], v_prefix)
            self.assertEqual(v_prefix.get("fuzz_seed_pinned"), "prefix", v_prefix)
            self.assertEqual(v_prefix.get("pinned_fuzz_seeds"), [5], v_prefix)
            rep_prefix = diff_test._run_pytest_on_tree(fixed, v_prefix["clean_code"], tmpl, scratch, manifest=plan["manifest"], policy=pol)
            self.assertEqual(rep_prefix["exit_code"], 0, rep_prefix)

            # 1c. Explicit return-count assertion (`assert n == 120`) -> Tier 1 & Tier 2 fail post-seal Gate-II-sealed on Original,
            # so Verifier falls back cleanly to full 120-seed snapshot without false `original_unstable`!
            count_assert_code = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def test_count_assert_fallback():\n"
                "    n = ref_oracle.fuzz(pkg.transform, lambda rng: rng.int(0, 10000), seeds=120)\n"
                "    assert n == 120\n"
            )
            v_full = diff_test.adjudicate_counterexample(
                orig, cand,
                {"target_capability": "core", "target_symbol": "pkg.transform", "category": "behavior_divergence", "test_code": count_assert_code},
                plan=plan, policy=pol, scratch_dir=scratch, repeats=2,
            )
            self.assertTrue(v_full["accepted"], v_full)
            self.assertIsNone(v_full.get("fuzz_seed_pinned"), v_full)

        # 2. C++ (`g++`) stateless ("single" -> "@K") and stateful ("prefix" -> "6") Auto Seed Pinning
        gpp_bin = shutil.which("g++")
        if gpp_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "include/codec.hpp": (
                        "#pragma once\n"
                        "inline int step_hash(int x) { return (x * 5) ^ 13; }\n"
                        "struct StreamState {\n"
                        "    int count = 0;\n"
                        "    int total = 0;\n"
                        "    int feed(int v) { ++count; total += v; return total; }\n"
                        "};\n"
                    ),
                })
                _write_tree(cand, {
                    "include/codec.hpp": (
                        "#pragma once\n"
                        "inline int step_hash(int x) { return (8000 <= x && x <= 8350) ? -99 : ((x * 5) ^ 13); }\n"
                        "struct StreamState {\n"
                        "    int count = 0;\n"
                        "    int total = 0;\n"
                        "    int feed(int v) { ++count; total += v; return (count >= 5) ? (total + 77) : total; }\n"
                        "};\n"
                    ),
                })
                plan_cpp = {
                    "capabilities": [{"id": "core", "files": ["include/codec.hpp"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "build", "capabilities": ["core"], "argv": [gpp_bin, "--version"], "timeout": 30}]},
                }
                pol_cpp = {"differential_testing": {"enabled": True, "language": "cpp", "reference_oracle": "on", "differential_fuzzing": True}}

                cpp_single_probe = (
                    '#include "include/codec.hpp"\n'
                    '#include "ref_oracle.hpp"\n\n'
                    "int main() {\n"
                    '    ref_oracle::fuzz("step_hash", [&](ref_oracle::Rng& rng) {\n'
                    "        return step_hash(static_cast<int>(rng.next_int(0, 10000)));\n"
                    "    }, 160);\n"
                    "    return 0;\n"
                    "}\n"
                )
                vc_single = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "include/codec.hpp::step_hash", "category": "behavior_divergence", "test_code": cpp_single_probe},
                    plan=plan_cpp, policy=pol_cpp, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(vc_single["accepted"], vc_single)
                self.assertEqual(vc_single.get("fuzz_seed_pinned"), "single", vc_single)
                self.assertIn('"@', vc_single["clean_code"])

                cpp_prefix_probe = (
                    '#include "include/codec.hpp"\n'
                    '#include "ref_oracle.hpp"\n\n'
                    "int main() {\n"
                    "    StreamState st;\n"
                    '    ref_oracle::fuzz("feed", [&](ref_oracle::Rng& rng) {\n'
                    "        return st.feed(static_cast<int>(rng.next_int(1, 20)));\n"
                    "    }, 64);\n"
                    "    return 0;\n"
                    "}\n"
                )
                vc_prefix = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "include/codec.hpp::StreamState::feed", "category": "behavior_divergence", "test_code": cpp_prefix_probe},
                    plan=plan_cpp, policy=pol_cpp, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(vc_prefix["accepted"], vc_prefix)
                self.assertEqual(vc_prefix.get("fuzz_seed_pinned"), "prefix", vc_prefix)
                self.assertEqual(vc_prefix.get("pinned_fuzz_seeds"), [4], vc_prefix)

        # 3. Node (`node --test`) stateless ("single") and stateful ("prefix") Auto Seed Pinning
        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if node_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": (
                        "export function calc(x) { return x * 2 + 1; }\n"
                        "export class Acc { constructor() { this.n = 0; this.s = 0; } push(v) { this.n += 1; this.s += v; return this.s; } }\n"
                    ),
                })
                _write_tree(cand, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": (
                        "export function calc(x) { return (x >= 8000 && x <= 8400) ? -1 : (x * 2 + 1); }\n"
                        "export class Acc { constructor() { this.n = 0; this.s = 0; } push(v) { this.n += 1; this.s += v; return this.n >= 5 ? this.s + 42 : this.s; } }\n"
                    ),
                })
                plan_node = {
                    "capabilities": [{"id": "core", "files": ["index.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                pol_node = {"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "on", "differential_fuzzing": True}}

                node_single = (
                    "import test from 'node:test';\n"
                    "import { fuzz } from './ref_oracle.mjs';\n"
                    "import { calc } from './index.js';\n\n"
                    "test('single pin', () => {\n"
                    "  fuzz('calc', (rng) => calc(rng.int(0, 10000)), { seeds: 160 });\n"
                    "});\n"
                )
                vn_single = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:calc", "category": "behavior_divergence", "test_code": node_single},
                    plan=plan_node, policy=pol_node, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(vn_single["accepted"], vn_single)
                self.assertEqual(vn_single.get("fuzz_seed_pinned"), "single", vn_single)

                node_prefix = (
                    "import test from 'node:test';\n"
                    "import { fuzz } from './ref_oracle.mjs';\n"
                    "import { Acc } from './index.js';\n\n"
                    "test('prefix pin', () => {\n"
                    "  const acc = new Acc();\n"
                    "  fuzz('push', (rng) => acc.push(rng.int(1, 20)), { seeds: 64 });\n"
                    "});\n"
                )
                vn_prefix = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:Acc", "category": "behavior_divergence", "test_code": node_prefix},
                    plan=plan_node, policy=pol_node, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(vn_prefix["accepted"], vn_prefix)
                self.assertEqual(vn_prefix.get("fuzz_seed_pinned"), "prefix", vn_prefix)
                self.assertEqual(vn_prefix.get("pinned_fuzz_seeds"), [4], vn_prefix)

        # 4. Go & Rust snapshot pinning + standalone sealed compilation + Gate-1 validation
        go_snap = {
            "steps": [
                {"case": "TestF", "kind": "state", "label": "__fuzz_n__:op", "val": {"k": "int", "v": 4}, "tail": "4"},
                *[{"case": "TestF", "kind": "check", "label": f"op#seed={s}", "outcome": "return", "val": {"k": "int", "v": s}} for s in range(4)],
            ]
        }
        go_pinned_single = ref_oracle_multilang.pin_multilang_fuzz_snapshot(go_snap, [2], mode="single")
        self.assertIsNotNone(go_pinned_single)
        self.assertEqual(go_pinned_single["steps"][0]["tail"], "@2")
        self.assertEqual(len(go_pinned_single["steps"]), 2)
        go_sealed = ref_oracle_multilang.compile_standalone_test(
            "go",
            'package demo_test\nimport "testing"\nfunc TestF(t *testing.T) { refOracleFuzz(t, "op", 4, func(r *roRng) any { return r.Int(0, 9) }) }\n',
            go_pinned_single,
        )
        self.assertIn("@2", _json.loads(_json.dumps(go_sealed)))
        c_go, _, r_go = differential_adapters.get_adapter("go").veto_and_salvage(go_sealed, set(), {}, twin_oracle_mode="auto", allow_sealed=True)
        self.assertIsNotNone(c_go, r_go)

        rust_snap = {
            "steps": [
                {"kind": "state", "label": "__fuzz_n__:op", "outcome": "state", "meta": "fuzz_n", "val": "4"},
                *[{"kind": "check", "label": f"op#seed={s}", "outcome": "return", "meta": "debug", "val": str(s)} for s in range(4)],
            ]
        }
        rust_pinned_single = ref_oracle_multilang.pin_multilang_fuzz_snapshot(rust_snap, [3], mode="single")
        self.assertIsNotNone(rust_pinned_single)
        self.assertEqual(rust_pinned_single["steps"][0]["val"], "@3")
        self.assertEqual(len(rust_pinned_single["steps"]), 2)
        rust_sealed = ref_oracle_multilang.compile_standalone_test(
            "rust",
            'mod ref_oracle;\n#[test]\nfn t() { ref_oracle::fuzz("op", 4, |rng| rng.int(0, 9)); }\n',
            rust_pinned_single,
        )
        self.assertIn('"@3"', rust_sealed)
        c_rs, _, r_rs = differential_adapters.get_adapter("rust").veto_and_salvage(rust_sealed, set(), {}, twin_oracle_mode="auto", allow_sealed=True)
        self.assertIsNotNone(c_rs, r_rs)

    def test_provider_policy_auto_downgrade_notice_and_anti_false_convergence(self):
        import json as _json
        from nanolize.job_tools import verify as verify_tool

        # 1. Verify _detect_challenger_policy_block catches real provider error events in stdout.ndjson
        #    while ignoring repository tool output (`item.completed`) containing security keywords.
        with tempfile.TemporaryDirectory() as td:
            rdir1 = Path(td) / "s_blocked"
            (rdir1 / "runner").mkdir(parents=True)
            (rdir1 / "runner" / "stdout.ndjson").write_text(
                '{"type":"thread.started","thread_id":"t1"}\n'
                '{"type":"error","message":"This content was flagged for possible cybersecurity risk. Apply for Daybreak access before retrying."}\n'
                '{"type":"turn.failed","error":{"message":"This content was flagged for possible cybersecurity risk."}}\n',
                encoding="utf-8",
            )
            self.assertTrue(verify_tool._detect_challenger_policy_block(rdir1, {"status": "failed", "error": None}))
            self.assertFalse(verify_tool._detect_challenger_policy_block(rdir1, {"status": "completed", "error": None}))

            rdir2 = Path(td) / "s_repo_false_positive_check"
            (rdir2 / "runner").mkdir(parents=True)
            (rdir2 / "runner" / "stdout.ndjson").write_text(
                '{"type":"item.completed","item":{"type":"command_execution","aggregated_output":"// comment mentioning flagged for possible cybersecurity risk and Daybreak"}}\n'
                '{"type":"turn.failed","error":{"message":"stream disconnected before completion: connection reset"}}\n',
                encoding="utf-8",
            )
            self.assertFalse(verify_tool._detect_challenger_policy_block(rdir2, {"status": "failed", "error": None}))

        # 2. End-to-end multi-shard Wave-2 auto-downgrade + Round-2 persistence + delivery_summary notice
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": "from .mod_a import fa\nfrom .mod_b import fb\n",
                "pkg/mod_a.py": "def fa(x):\n    if x < 0:\n        return -x\n    return x\n",
                "pkg/mod_b.py": "def fb(x):\n    if x > 0:\n        return x + 10\n    return 0\n",
            })
            _write_tree(cand, {
                "pkg/__init__.py": "from .mod_a import fa\nfrom .mod_b import fb\n",
                "pkg/mod_a.py": "def fa(x):\n    return x\n",
                "pkg/mod_b.py": "def fb(x):\n    return (x + 10) if x > 0 else 0\n",
            })
            plan = {
                "capabilities": [
                    {"id": "cap_a", "files": ["pkg/mod_a.py"]},
                    {"id": "cap_b", "files": ["pkg/mod_b.py"]},
                ],
                "selection": {"kept": ["cap_a", "cap_b"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["cap_a", "cap_b"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "reference_oracle": "on",
                    "differential_fuzzing": True,
                    "shards": "auto",
                }
            }
            from nanolize import prompts as _prompts
            fuzz_note = _prompts.text("test_challenger.differential_fuzzing_note")
            observed_calls: list[tuple[int, list[str], bool, bool]] = []

            def fake_challenger(prompt_text, payload, schema):
                rnd = int(payload.get("round", 0))
                caps = list(payload.get("assigned_capabilities") or ["cap_a", "cap_b"])
                fuzz_in_payload = bool((payload.get("differential_fuzzing") or {}).get("enabled"))
                fuzz_in_prompt = fuzz_note in prompt_text
                observed_calls.append((rnd, caps, fuzz_in_payload, fuzz_in_prompt))
                if "cap_a" in caps and fuzz_in_payload:
                    return {
                        "status": "failed",
                        "error": None,
                        "provider_policy_blocked": True,
                        "command_executions": 4,
                        "runtime_command_executions": 0,
                    }
                if "cap_a" in caps and rnd == 1:
                    return {
                        "status": "completed",
                        "command_executions": 3,
                        "runtime_command_executions": 2,
                        "result": {
                            "probed_clean_symbols": [],
                            "counterexamples": [{
                                "target_capability": "cap_a",
                                "target_symbol": "pkg.mod_a.fa",
                                "category": "behavior_divergence",
                                "rationale": "negative input diverges",
                                "test_code": (
                                    "import ref_oracle\n"
                                    "from pkg.mod_a import fa\n\n"
                                    "def test_fa_neg():\n"
                                    "    ref_oracle.check(fa, -5)\n"
                                ),
                            }],
                        },
                    }
                return {
                    "status": "completed",
                    "command_executions": 2,
                    "runtime_command_executions": 1,
                    "result": {"probed_clean_symbols": [], "counterexamples": []},
                }

            r1 = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c0", challenger_fn=fake_challenger
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_counterexamples"], 1, r1)
            self.assertTrue(r1.get("fuzzing_auto_disabled"), r1)
            self.assertTrue(r1.get("fuzzing_auto_disabled_this_round"), r1)
            self.assertEqual(r1.get("fuzzing_auto_disabled_reason"), "provider_cybersecurity_policy", r1)
            self.assertIn("automatically disabled differential_fuzzing", r1.get("fuzzing_auto_disabled_notice", ""))

            # Wave 1 ran cap_a with fuzzing=True; Wave 2 automatically re-ran cap_a with fuzzing=False!
            cap_a_r1_calls = [c for c in observed_calls if c[0] == 1 and "cap_a" in c[1]]
            self.assertEqual(len(cap_a_r1_calls), 2, observed_calls)
            self.assertEqual((cap_a_r1_calls[0][2], cap_a_r1_calls[0][3]), (True, True))
            self.assertEqual((cap_a_r1_calls[1][2], cap_a_r1_calls[1][3]), (False, False))

            # Repair cap_a and run Round 2: fuzzing MUST stay off from the start of Round 2!
            _write_tree(cand, {"pkg/mod_a.py": "def fa(x):\n    return -x if x < 0 else x\n"})
            r2 = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c1", challenger_fn=fake_challenger
            )
            self.assertEqual(r2["outcome"], "converged", r2)
            self.assertTrue(r2.get("fuzzing_auto_disabled"), r2)
            self.assertFalse(r2.get("fuzzing_auto_disabled_this_round", False), r2)
            r2_calls = [c for c in observed_calls if c[0] == 2]
            self.assertTrue(r2_calls)
            self.assertTrue(all((not c[2] and not c[3]) for c in r2_calls), r2_calls)

            dsum = diff_test.delivery_summary({"strategy": "agent", "check_validation": policy}, job_dir, r2)
            self.assertFalse(dsum["differential_fuzzing"], dsum)
            self.assertTrue(dsum["differential_fuzzing_requested"], dsum)
            self.assertTrue(dsum["fuzzing_auto_disabled"], dsum)
            self.assertEqual(dsum["fuzzing_auto_disabled_round"], 1, dsum)

            # 3. Anti-false-convergence: when 1 of 2 shards persistently fails (non-policy) and 0 counterexamples are found,
            #    run_differential_round MUST return `challenger_unavailable` (never `converged`!).
            job_dir_fail = base / "job_partial_fail"

            def partial_fail_challenger(prompt_text, payload, schema):
                caps = list(payload.get("assigned_capabilities") or [])
                if "cap_a" in caps:
                    return {"status": "failed", "error": "upstream_502"}
                return {
                    "status": "completed",
                    "command_executions": 2,
                    "runtime_command_executions": 1,
                    "result": {"probed_clean_symbols": [], "counterexamples": []},
                }

            r_partial = diff_test.run_differential_round(
                job_dir_fail,
                orig,
                cand,
                plan=plan,
                policy={"differential_testing": {"enabled": True, "shards": "per_capability"}},
                candidate_id="c0",
                challenger_fn=partial_fail_challenger,
            )
            self.assertEqual(r_partial["outcome"], "challenger_unavailable", r_partial)
            self.assertEqual(r_partial["challenger_error"], "challenger_status:failed", r_partial)

    def test_adaptive_max_rounds_auto_extension_and_early_convergence(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            orig_mod = (
                "def f1(x): return x + 1\n"
                "def f2(x): return x + 2\n"
                "def f3(x): return x + 3\n"
                "def f4(x): return x + 4\n"
            )
            _write_tree(orig, {"pkg/__init__.py": orig_mod})
            _write_tree(cand, {
                "pkg/__init__.py": (
                    "def f1(x): return x - 1\n"
                    "def f2(x): return x - 2\n"
                    "def f3(x): return x - 3\n"
                    "def f4(x): return x - 4\n"
                ),
            })
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            # Tiny 1-capability repo starts with base_floor=3, hard_cap=6 under max_rounds='auto' (with early_stop=False).
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "max_rounds": "auto",
                    "early_stop": False,
                    "reference_oracle": "on",
                }
            }

            def step_challenger(prompt_text, payload, schema):
                rnd = int(payload.get("round", 0))
                if 1 <= rnd <= 4:
                    fn = f"f{rnd}"
                    return {
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": f"pkg.{fn}",
                            "category": "behavior_divergence",
                            "rationale": f"{fn} mismatch",
                            "test_code": (
                                "import ref_oracle\n"
                                "import pkg\n\n"
                                f"def test_{fn}():\n"
                                f"    ref_oracle.check(pkg.{fn}, 10)\n"
                            ),
                        }],
                    }
                return {"counterexamples": []}

            cur_lines = [
                "def f1(x): return x - 1",
                "def f2(x): return x - 2",
                "def f3(x): return x - 3",
                "def f4(x): return x - 4",
            ]
            # Rounds 1..4 each find 1 bug and Author repairs it -> auto extends past round 3 into round 4 & round 5!
            for idx in range(1, 5):
                res = diff_test.run_differential_round(
                    job_dir, orig, cand, plan=plan, policy=policy, candidate_id=f"c{idx - 1}", challenger_fn=step_challenger
                )
                self.assertEqual(res["outcome"], "counterexamples_found", (idx, res))
                self.assertEqual(res["round"], idx)
                cur_lines[idx - 1] = f"def f{idx}(x): return x + {idx}"
                _write_tree(cand, {"pkg/__init__.py": "\n".join(cur_lines) + "\n"})

            # Round 5 finds 0 new counterexamples and all 4 ratchet items pass -> converges immediately!
            r5 = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c4", challenger_fn=step_challenger
            )
            self.assertEqual(r5["outcome"], "converged", r5)
            self.assertEqual(r5["round"], 5, r5)
            self.assertEqual(r5["ratchet_total"], 4, r5)
            self.assertEqual(r5["ratchet_passed"], 4, r5)

    def test_nested_multilang_fuzz_pinning_and_transient_unavailable_round_preservation(self):
        import time as _time
        from nanolize import ref_oracle_multilang

        # 1. Multilang `fuzz` callbacks containing nested `state`/`check` steps AND followed by
        #    an independent post-`fuzz` step named `op#seed=1` must pin cleanly without losing the post-fuzz step!
        nested_snap = {
            "steps": [
                {"case": "t1", "kind": "state", "label": "__fuzz_n__:op", "seeds": [0, 1], "val": {"k": "num", "v": 2}},
                {"case": "t1", "kind": "state", "label": "x_in", "val": {"k": "num", "v": 10}},
                {"case": "t1", "kind": "call", "label": "op#seed=0", "outcome": "return", "val": {"k": "num", "v": 20}},
                {"case": "t1", "kind": "state", "label": "x_in", "val": {"k": "num", "v": 30}},
                {"case": "t1", "kind": "call", "label": "op#seed=1", "outcome": "return", "val": {"k": "num", "v": 60}},
                {"case": "t1", "kind": "call", "label": "op#seed=1", "outcome": "return", "val": {"k": "num", "v": 999}},
            ]
        }
        pinned0 = ref_oracle_multilang.pin_multilang_fuzz_snapshot(nested_snap, [0], mode="single")
        self.assertIsNotNone(pinned0)
        # Header (seeds=[0]) + seed 0's nested `x_in` + seed 0's `op#seed=0` + untouched post-fuzz `op#seed=1` (val=999)!
        self.assertEqual(len(pinned0["steps"]), 4, pinned0)
        self.assertEqual(pinned0["steps"][0]["seeds"], [0])
        self.assertEqual(pinned0["steps"][1]["label"], "x_in")
        self.assertEqual(pinned0["steps"][-1]["val"]["v"], 999)

        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if node_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": "export function calc(x) { return x * 2 + 1; }\n",
                })
                _write_tree(cand, {
                    "package.json": '{"name": "demo", "type": "module", "exports": "./index.js"}\n',
                    "index.js": "export function calc(x) { return (x >= 8000 && x <= 8400) ? -1 : (x * 2 + 1); }\n",
                })
                plan_node = {
                    "capabilities": [{"id": "core", "files": ["index.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                pol_node = {"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "on", "differential_fuzzing": True}}
                nested_node_probe = (
                    "import test from 'node:test';\n"
                    "import { fuzz, state } from './ref_oracle.mjs';\n"
                    "import { calc } from './index.js';\n\n"
                    "test('nested state inside fuzz pins to single seed', () => {\n"
                    "  fuzz('calc', (rng) => {\n"
                    "    const x = rng.int(0, 10000);\n"
                    "    state('x_in', x);\n"
                    "    return calc(x);\n"
                    "  }, { seeds: 160 });\n"
                    "});\n"
                )
                vn_nested = diff_test.adjudicate_counterexample(
                    orig, cand,
                    {"target_capability": "core", "target_symbol": "index.js:calc", "category": "behavior_divergence", "test_code": nested_node_probe},
                    plan=plan_node, policy=pol_node, scratch_dir=scratch, repeats=2,
                )
                self.assertTrue(vn_nested["accepted"], vn_nested)
                self.assertEqual(vn_nested.get("fuzz_seed_pinned"), "single", vn_nested)

        # 2. & Transient `challenger_unavailable` in Round 4 must NOT increment `rounds_run` or
        #    collapse `resolve_effective_max_rounds` to `budget_exhausted`, and must preserve `fuzzing_auto_disabled_this_round`!
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            _write_tree(orig, {
                "pkg/__init__.py": (
                    "def f1(x): return x + 1\n"
                    "def f2(x): return x + 2\n"
                    "def f3(x): return x + 3\n"
                    "def f4(x): return x + 4\n"
                )
            })
            cur_lines = [
                "def f1(x): return x - 1",
                "def f2(x): return x - 2",
                "def f3(x): return x - 3",
                "def f4(x): return x - 4",
            ]
            _write_tree(cand, {"pkg/__init__.py": "\n".join(cur_lines) + "\n"})
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "max_rounds": "auto",
                    "early_stop": False,
                    "reference_oracle": "on",
                    "differential_fuzzing": True,
                }
            }
            fail_r4_once = {"armed": True}

            def resilient_challenger(prompt_text, payload, schema):
                rnd = int(payload.get("round", 0))
                if rnd == 4 and fail_r4_once["armed"]:
                    fail_r4_once["armed"] = False
                    return {"status": "failed", "provider_policy_blocked": True}
                if 1 <= rnd <= 4:
                    fn = f"f{rnd}"
                    return {
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": f"pkg.{fn}",
                            "category": "behavior_divergence",
                            "rationale": f"{fn} mismatch",
                            "test_code": (
                                "import ref_oracle\n"
                                "import pkg\n\n"
                                f"def test_{fn}():\n"
                                f"    ref_oracle.check(pkg.{fn}, 10)\n"
                            ),
                        }],
                    }
                return {"counterexamples": []}

            for idx in range(1, 4):
                res = diff_test.run_differential_round(
                    job_dir, orig, cand, plan=plan, policy=policy, candidate_id=f"c{idx - 1}", challenger_fn=resilient_challenger
                )
                self.assertEqual(res["outcome"], "counterexamples_found", (idx, res))
                cur_lines[idx - 1] = f"def f{idx}(x): return x + {idx}"
                _write_tree(cand, {"pkg/__init__.py": "\n".join(cur_lines) + "\n"})

            # Round 4 attempt 1 with tight deadline (<120s left -> Wave 2 skipped) hits provider_policy_blocked ->
            # returns `challenger_unavailable` WITH `fuzzing_auto_disabled_this_round=True` AND leaves `rounds_run == 3`!
            r4_fail = diff_test.run_differential_round(
                job_dir,
                orig,
                cand,
                plan=plan,
                policy=policy,
                candidate_id="c3",
                challenger_fn=resilient_challenger,
                deadline=_time.time() + 60.0,
            )
            self.assertEqual(r4_fail["outcome"], "challenger_unavailable", r4_fail)
            self.assertTrue(r4_fail.get("fuzzing_auto_disabled_this_round"), r4_fail)
            self.assertEqual(diff_test.load_ledger(job_dir)["rounds_run"], 3)

            # Retrying Round 4 MUST NOT hit false `budget_exhausted`; it runs Round 4 cleanly and catches `f4`!
            r4_ok = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c3", challenger_fn=resilient_challenger
            )
            self.assertEqual(r4_ok["outcome"], "counterexamples_found", r4_ok)
            self.assertEqual(r4_ok["round"], 4, r4_ok)
            cur_lines[3] = "def f4(x): return x + 4"
            _write_tree(cand, {"pkg/__init__.py": "\n".join(cur_lines) + "\n"})

            r5_conv = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c4", challenger_fn=resilient_challenger
            )
            self.assertEqual(r5_conv["outcome"], "converged", r5_conv)
            self.assertEqual(r5_conv["round"], 5, r5_conv)

    def test_nested_state_in_fuzz_post_order_and_wave2_policy_downgrade(self):
        # 1. Python `ref_oracle.fuzz(body)` emitting nested `ref_oracle.state(...)` steps must align
        #    post-order across record -> verify -> sealed Gate-II-sealed (`Original` passes, `StateMismatchError`
        #    propagates cleanly without being swallowed as `ExceptionMismatchError`, and pins to `"single"`).
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
            _write_tree(orig, {
                "pkg/__init__.py": (
                    "def state_tag(v):\n"
                    "    return 'hit' if v == -7 else 'ok'\n"
                    "def proc(v):\n"
                    "    return v * 2\n"
                )
            })
            _write_tree(cand, {
                "pkg/__init__.py": (
                    "def state_tag(v):\n"
                    "    return 'ok'\n"
                    "def proc(v):\n"
                    "    return v * 2\n"
                )
            })
            plan_py = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            pol_py = {"differential_testing": {"enabled": True, "reference_oracle": "on", "differential_fuzzing": True}}
            probe_py = (
                "import ref_oracle\n"
                "import pkg\n\n"
                "def test_nested_state_in_fuzz():\n"
                "    def body(rng):\n"
                "        v = rng.int(-15, 0)\n"
                "        ref_oracle.state('v_chk', pkg.state_tag(v))\n"
                "        return pkg.proc(v)\n"
                "    ref_oracle.fuzz(body, seeds=80, start_seed=-15)\n"
            )
            vp = diff_test.adjudicate_counterexample(
                orig,
                cand,
                {"target_capability": "core", "target_symbol": "pkg.state_tag", "category": "state_divergence", "test_code": probe_py},
                plan=plan_py,
                policy=pol_py,
                scratch_dir=scratch,
                repeats=2,
            )
            self.assertTrue(vp["accepted"], vp)
            self.assertEqual(vp.get("fuzz_seed_pinned"), "single", vp)
            self.assertIn("StateMismatchError", vp.get("candidate_error_types") or (), vp)
            self.assertNotIn("ExceptionMismatchError", vp.get("candidate_error_types") or (), vp)

        # 2. Node `fuzz` callback with nested `state(...)` diverging on Candidate must rethrow
        #    `StateMismatchError` (not mask it as `ExceptionMismatchError`) and pin to `"single"`.
        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if node_bin and os.path.isfile(node_bin):
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name":"demo","type":"module"}\n',
                    "index.js": "export function tag(x) { return (x % 17 === 9) ? 'hit' : 'ok'; }\nexport function id(x) { return x; }\n",
                })
                _write_tree(cand, {
                    "package.json": '{"name":"demo","type":"module"}\n',
                    "index.js": "export function tag(_x) { return 'ok'; }\nexport function id(x) { return x; }\n",
                })
                plan_node = {
                    "capabilities": [{"id": "core", "files": ["index.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                pol_node = {"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "on", "differential_fuzzing": True}}
                probe_node = (
                    "import test from 'node:test';\n"
                    "import { fuzz, state } from './ref_oracle.mjs';\n"
                    "import { tag, id } from './index.js';\n\n"
                    "test('nested state mismatch rethrows StateMismatchError', () => {\n"
                    "  fuzz('chk', (rng) => {\n"
                    "    const x = rng.int(0, 500);\n"
                    "    state('tag_chk', tag(x));\n"
                    "    return id(x);\n"
                    "  }, { seeds: 120 });\n"
                    "});\n"
                )
                vn = diff_test.adjudicate_counterexample(
                    orig,
                    cand,
                    {"target_capability": "core", "target_symbol": "index.js:tag", "category": "state_divergence", "test_code": probe_node},
                    plan=plan_node,
                    policy=pol_node,
                    scratch_dir=scratch,
                    repeats=2,
                )
                self.assertTrue(vn["accepted"], vn)
                self.assertEqual(vn.get("fuzz_seed_pinned"), "single", vn)
                self.assertIn("StateMismatchError", vn.get("candidate_error_types") or (), vn)
                self.assertNotIn("ExceptionMismatchError", vn.get("candidate_error_types") or (), vn)

        # 3. Wave-2 retry hitting `provider_policy_blocked` (after a 0-cmd Wave 1) must persist
        #    `ledger["fuzzing_auto_disabled"] = True` so subsequent attempts start with fuzzing disabled.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            _write_tree(orig, {"pkg/__init__.py": "def f(x):\n    return x + 1 if x > 0 else 0\n"})
            _write_tree(cand, {"pkg/__init__.py": "def f(x):\n    return x - 1\n"})
            plan_w2 = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            pol_w2 = {"differential_testing": {"enabled": True, "reference_oracle": "on", "differential_fuzzing": True}}
            calls = {"n": 0}

            def wave2_policy_challenger(prompt_text, payload, schema):
                calls["n"] += 1
                if calls["n"] == 1:
                    # Wave 1: 0 verified kills (1 AST-vetoed proposal) -> triggers Wave 2 retry with fuzz still active
                    return {
                        "counterexamples": [{
                            "target_capability": "core",
                            "target_symbol": "pkg.f",
                            "category": "behavior_divergence",
                            "test_code": "import inspect\ndef test_bad():\n    assert inspect is not None\n",
                        }],
                    }
                if calls["n"] == 2:
                    # Wave 2: triggers provider policy screening
                    return {"status": "failed", "provider_policy_blocked": True}
                # Next round / retry: confirm differential_fuzzing was persisted OFF!
                self.assertNotIn("differential_fuzzing", payload)
                return {"counterexamples": []}

            r_w2 = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan_w2, policy=pol_w2, candidate_id="c0", challenger_fn=wave2_policy_challenger
            )
            self.assertEqual(r_w2["outcome"], "challenger_unavailable", r_w2)
            self.assertTrue(r_w2.get("fuzzing_auto_disabled_this_round"), r_w2)
            led = diff_test.load_ledger(job_dir)
            self.assertTrue(led.get("fuzzing_auto_disabled"), led)
            self.assertEqual(led.get("rounds_run"), 0, led)

            # Next invocation automatically runs with differential_fuzzing OFF.
            r_next = diff_test.run_differential_round(
                job_dir, orig, cand, plan=plan_w2, policy=pol_w2, candidate_id="c0", challenger_fn=wave2_policy_challenger
            )
            self.assertEqual(r_next["outcome"], "converged", r_next)

    def test_early_stop_config_cli_and_diminishing_returns_brake(self):
        from nanolize import cli as nanolize_cli

        # 1. Default config & validation matrix
        default_cfg = diff_test.diff_test_config({"differential_testing": True})
        self.assertEqual(
            default_cfg["early_stop"],
            {"enabled": True, "min_rounds": 2, "min_new_counterexamples": 3, "auto_max_rounds": 5, "patience_rounds": 1},
        )
        off_cfg = diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": "off"}})
        self.assertFalse(off_cfg["early_stop"]["enabled"])
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": {"bogus": 1}}})
        with self.assertRaisesRegex(ValueError, "min_rounds"):
            diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": {"min_rounds": 0}}})
        with self.assertRaisesRegex(ValueError, "min_new_counterexamples"):
            diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": {"min_new_counterexamples": 0}}})
        with self.assertRaisesRegex(ValueError, "auto_max_rounds"):
            diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": {"auto_max_rounds": 99}}})

        # 2. CLI --differential-early-stop on|off|JSON overlays
        pol_off_only = nanolize_cli._check_validation(None, diff_early_stop="off")
        self.assertFalse(diff_test.diff_test_config(pol_off_only)["enabled"])
        self.assertFalse(diff_test.diff_test_config(pol_off_only)["early_stop"]["enabled"])
        with self.assertRaisesRegex(ValueError, "--differential-early-stop"):
            nanolize_cli._check_validation("off", diff_early_stop="on")
        with self.assertRaisesRegex(ValueError, "--differential-early-stop"):
            nanolize_cli._check_validation(None, diff_test="off", diff_early_stop="on")
        with tempfile.TemporaryDirectory() as td:
            es_json = Path(td) / "es.json"
            es_json.write_text(
                json.dumps({"enabled": True, "min_new_counterexamples": 2, "auto_max_rounds": 4, "patience_rounds": 2}),
                encoding="utf-8",
            )
            pol_es = nanolize_cli._check_validation(None, diff_test="on", diff_early_stop=str(es_json))
            parsed_es = diff_test.diff_test_config(pol_es)["early_stop"]
            self.assertEqual(parsed_es["min_new_counterexamples"], 2)
            self.assertEqual(parsed_es["auto_max_rounds"], 4)
            self.assertEqual(parsed_es["patience_rounds"], 2)

        # 3. Patience window & auto_max_rounds unit behavior
        large_plan = {
            "capabilities": [{"id": f"c{i}", "files": [f"pkg/m{i}.py" for j in range(4)]} for i in range(6)],
            "selection": {"kept": [f"c{i}" for i in range(6)], "removed": []},
        }
        cfg_default_es = diff_test.diff_test_config({"differential_testing": True})
        self.assertEqual(diff_test.resolve_effective_max_rounds(cfg_default_es, large_plan, {"rounds_run": 0, "rounds": []}), 5)
        # Small-repo R1 safeguard: 1..2 bugs in R1 MUST still allow R2 post-repair verification (`min_rounds=2` default)
        led_r1_small = {"rounds_run": 1, "rounds": [{"round": 1, "accepted": 1}]}
        self.assertFalse(diff_test.is_early_stop_triggered(cfg_default_es, large_plan, led_r1_small))
        self.assertGreaterEqual(diff_test.resolve_effective_max_rounds(cfg_default_es, large_plan, led_r1_small), 2)
        led_r2_small = {"rounds_run": 2, "rounds": [{"round": 1, "accepted": 1}, {"round": 2, "accepted": 1}]}
        self.assertTrue(diff_test.is_early_stop_triggered(cfg_default_es, large_plan, led_r2_small))
        self.assertEqual(diff_test.resolve_effective_max_rounds(cfg_default_es, large_plan, led_r2_small), 2)
        cfg_p2 = diff_test.diff_test_config(
            {"differential_testing": {"enabled": True, "early_stop": {"min_new_counterexamples": 3, "patience_rounds": 2, "auto_max_rounds": 6}}}
        )
        led_one_low = {"rounds_run": 2, "rounds": [{"round": 1, "accepted": 5}, {"round": 2, "accepted": 2}]}
        self.assertFalse(diff_test.is_early_stop_triggered(cfg_p2, large_plan, led_one_low))
        self.assertGreaterEqual(diff_test.resolve_effective_max_rounds(cfg_p2, large_plan, led_one_low), 3)
        led_two_low = {"rounds_run": 3, "rounds": [{"round": 1, "accepted": 5}, {"round": 2, "accepted": 2}, {"round": 3, "accepted": 1}]}
        self.assertTrue(diff_test.is_early_stop_triggered(cfg_p2, large_plan, led_two_low))
        self.assertEqual(diff_test.resolve_effective_max_rounds(cfg_p2, large_plan, led_two_low), 3)

        # 4. End-to-end differential testing progression with default early_stop=True:
        #    Round 1 yields 3 counterexamples (>=3 -> extends to Round 2), Round 2 yields 2 counterexamples (<3),
        #    Author repairs Round 2's 2 items -> post-repair check verifies 5/5 ratchets and stops with early_stop_reached!
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            orig_lines = [f"def f{i}(x): return x + {i}" for i in range(1, 7)]
            cand_lines = [f"def f{i}(x): return x - {i}" for i in range(1, 7)]
            _write_tree(orig, {"pkg/__init__.py": "\n".join(orig_lines) + "\n"})
            _write_tree(cand, {"pkg/__init__.py": "\n".join(cand_lines) + "\n"})
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            policy = {"differential_testing": {"enabled": True, "max_rounds": "auto", "reference_oracle": "on"}}

            def decaying_challenger(prompt_text, payload, schema):
                rnd = int(payload.get("round", 0))
                batch = [1, 2, 3] if rnd == 1 else ([4, 5] if rnd == 2 else [6])
                return {
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": f"pkg.f{k}",
                            "category": "behavior_divergence",
                            "rationale": f"f{k} mismatch",
                            "test_code": f"import ref_oracle\nimport pkg\ndef test_f{k}():\n    ref_oracle.check(pkg.f{k}, 7)\n",
                        }
                        for k in batch
                    ]
                }

            r1 = diff_test.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c0", challenger_fn=decaying_challenger)
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_counterexamples"], 3)
            for k in (1, 2, 3):
                cand_lines[k - 1] = f"def f{k}(x): return x + {k}"
            _write_tree(cand, {"pkg/__init__.py": "\n".join(cand_lines) + "\n"})

            r2 = diff_test.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c1", challenger_fn=decaying_challenger)
            self.assertEqual(r2["outcome"], "counterexamples_found", r2)
            self.assertEqual(r2["new_counterexamples"], 2)
            for k in (4, 5):
                cand_lines[k - 1] = f"def f{k}(x): return x + {k}"
            _write_tree(cand, {"pkg/__init__.py": "\n".join(cand_lines) + "\n"})

            r_stop = diff_test.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c2", challenger_fn=decaying_challenger)
            self.assertEqual(r_stop["outcome"], "budget_exhausted", r_stop)
            self.assertEqual(r_stop["reason"], "early_stop_reached", r_stop)
            self.assertTrue(r_stop.get("early_stopped"), r_stop)
            self.assertEqual(r_stop["ratchet_total"], 5)
            self.assertEqual(r_stop["ratchet_passed"], 5)
            dsum = diff_test.delivery_summary({"strategy": "agent", "check_validation": policy}, job_dir, r_stop)
            self.assertTrue(dsum.get("early_stopped"), dsum)

    def test_zero_leakage_candidate_locations_and_mismatch_axes_across_python_and_node(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            job_dir, orig, cand = base / "job", base / "orig", base / "cand"
            orig_calc = (
                "class Engine:\n"
                "    def compute(self, x, tag=''):\n"
                "        if x == 987654321:\n"
                "            return 42\n"
                "        return x * 2\n\n"
                "def summarize(items):\n"
                "    return {'count': len(items), 'items': list(items)}\n"
            )
            cand_calc = (
                "class Engine:\n"
                "    def compute(self, x, tag=''):\n"
                "        if x > 100:\n"
                "            return 1 // 0\n"
                "        return x * 2\n\n"
                "def summarize(items):\n"
                "    return {'count': len(items)}\n"
            )
            _write_tree(orig, {"pkg/__init__.py": "from .calc import Engine, summarize\n", "pkg/calc.py": orig_calc})
            _write_tree(cand, {"pkg/__init__.py": "from .calc import Engine, summarize\n", "pkg/calc.py": cand_calc})
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py", "pkg/calc.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            policy = {"differential_testing": {"enabled": True, "reference_oracle": "on"}}

            def challenger_fn(prompt_text, payload, schema):
                return {
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.Engine",
                            "category": "behavior_divergence",
                            "rationale": "Engine.compute fails on secret input 'ULTRA_SECRET_TOKEN_XYZ'",
                            "test_code": (
                                "import ref_oracle\n"
                                "import pkg\n\n"
                                "def test_secret_crash():\n"
                                "    eng = pkg.Engine()\n"
                                "    ref_oracle.check(eng.compute, 987654321, 'ULTRA_SECRET_TOKEN_XYZ')\n"
                            ),
                        },
                        {
                            "target_capability": "core",
                            "target_symbol": "pkg.summarize",
                            "category": "behavior_divergence",
                            "rationale": "summarize drops dict key",
                            "test_code": (
                                "import ref_oracle\n"
                                "import pkg\n\n"
                                "def test_secret_dict():\n"
                                "    ref_oracle.check(pkg.summarize, ['HIDDEN_PAYLOAD_777'])\n"
                            ),
                        },
                    ]
                }

            r1 = diff_test.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c0", challenger_fn=challenger_fn)
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            fb = diff_test.author_feedback(r1, candidate_root=cand, plan=plan)
            self.assertIsNotNone(fb)
            fb_blob = json.dumps(fb)
            for secret in ("987654321", "ULTRA_SECRET_TOKEN_XYZ", "HIDDEN_PAYLOAD_777", "test_secret", "differential/ratchet"):
                self.assertNotIn(secret, fb_blob)
            by_sym = {item["target_symbol"]: item for item in fb["open_counterexamples"]}
            self.assertIn("pkg.Engine.compute", by_sym)
            eng_item = by_sym["pkg.Engine.compute"]
            self.assertIn("pkg/calc.py:4", eng_item.get("candidate_locations") or (), eng_item)
            self.assertIn("pkg/calc.py:2-5", eng_item.get("candidate_locations") or (), eng_item)
            self.assertIn("unexpected_exception_raised", eng_item.get("mismatch_axes") or (), eng_item)

            sum_item = by_sym["pkg.summarize"]
            self.assertEqual(sum_item.get("candidate_locations"), ["pkg/calc.py:7-8"], sum_item)
            self.assertIn("return_container_structure_mismatch", sum_item.get("mismatch_axes") or (), sum_item)
            self.assertIn("return_value_mismatch", sum_item.get("mismatch_axes") or (), sum_item)

            # Shift candidate line numbers by +5 lines without fixing the bug -> verify_ratchet refreshes line numbers!
            shifted_cand = "# pad1\n# pad2\n# pad3\n# pad4\n# pad5\n" + cand_calc
            _write_tree(cand, {"pkg/__init__.py": "from .calc import Engine, summarize\n", "pkg/calc.py": shifted_cand})
            r_recheck = diff_test.run_differential_round(job_dir, orig, cand, plan=plan, policy=policy, candidate_id="c1", challenger_fn=challenger_fn)
            fb2 = diff_test.author_feedback(r_recheck, candidate_root=cand, plan=plan)
            by_sym2 = {item["target_symbol"]: item for item in fb2["open_counterexamples"]}
            self.assertIn("pkg/calc.py:9", by_sym2["pkg.Engine.compute"]["candidate_locations"])
            self.assertIn("pkg/calc.py:7-10", by_sym2["pkg.Engine.compute"]["candidate_locations"])
            self.assertEqual(by_sym2["pkg.summarize"]["candidate_locations"], ["pkg/calc.py:12-13"])

        # Adversarial sanitization check on direct author_feedback input
        poisoned_payload = {
            "outcome": "counterexamples_found",
            "language": "python",
            "open_counterexamples": [{
                "id": "diff-r1-01",
                "capability": "core",
                "category": "behavior_divergence",
                "target_symbol": "pkg.fn",
                "error_types": ["ReturnMismatchError"],
                "candidate_locations": [
                    "../outside.py:3",
                    "tests/test_secret.py:9",
                    "dist/bundle.js:12",
                    ".nanolize_diff_probe/ref_oracle.py:44",
                    "pkg/valid.py:10-5",
                    "pkg/valid.py:12('SECRET_LIT')",
                    "pkg/valid.py:15-22",
                ],
                "mismatch_axes": ["SECRET_AXIS_LEAK", "return_value_mismatch"],
            }],
        }
        # Without a valid plan declaring retained files, direct author_feedback always omits locations
        # even if a record carries an archived `trusted_candidate_sources` map.
        unindexed_fb = diff_test.author_feedback(poisoned_payload)
        self.assertNotIn("candidate_locations", unindexed_fb["open_counterexamples"][0])
        self.assertEqual(unindexed_fb["open_counterexamples"][0]["mismatch_axes"], ["return_value_mismatch"])

        no_plan_with_archive_fb = diff_test.author_feedback({
            **poisoned_payload,
            "trusted_candidate_sources": {"pkg/valid.py": 30},
        })
        self.assertNotIn("candidate_locations", no_plan_with_archive_fb["open_counterexamples"][0])
        self.assertEqual(no_plan_with_archive_fb["open_counterexamples"][0]["mismatch_axes"], ["return_value_mismatch"])

        poisoned_fb = diff_test.author_feedback(
            {
                **poisoned_payload,
                "trusted_candidate_sources": {"pkg/valid.py": 30},
            },
            plan={"selection": {"kept": ["core"], "retained_files": ["pkg/valid.py"]}},
        )
        p_item = poisoned_fb["open_counterexamples"][0]
        self.assertEqual(p_item["candidate_locations"], ["pkg/valid.py:15-22"])
        self.assertEqual(p_item["mismatch_axes"], ["return_value_mismatch"])

        node_bin = shutil.which("node") or os.environ.get("NANOLIZE_TEST_NODE_BIN") or ""
        if node_bin:
            with tempfile.TemporaryDirectory() as td:
                base = Path(td)
                orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
                _write_tree(orig, {
                    "package.json": '{"name":"demo","type":"module"}\n',
                    "src/parser.js": "export function parseToken(s) {\n  return s.trim().toUpperCase();\n}\n",
                })
                _write_tree(cand, {
                    "package.json": '{"name":"demo","type":"module"}\n',
                    "src/parser.js": "export function parseToken(s) {\n  if (s.length > 3) {\n    throw new TypeError('SECRET_ERR_' + s);\n  }\n  return s.trim().toUpperCase();\n}\n",
                })
                plan_n = {
                    "capabilities": [{"id": "core", "files": ["src/parser.js"]}],
                    "selection": {"kept": ["core"], "removed": []},
                    "manifest": {"checks": [{"name": "t", "capabilities": ["core"], "argv": [node_bin, "--test"], "timeout": 30}]},
                }
                pol_n = {"differential_testing": {"enabled": True, "language": "node", "reference_oracle": "on"}}
                vn = diff_test.adjudicate_counterexample(
                    orig,
                    cand,
                    {
                        "target_capability": "core",
                        "target_symbol": "src/parser.js:parseToken",
                        "category": "behavior_divergence",
                        "test_code": (
                            "import test from 'node:test';\n"
                            "import * as ref_oracle from './ref_oracle.mjs';\n"
                            "import { parseToken } from './src/parser.js';\n\n"
                            "test('tok', () => { ref_oracle.check(parseToken, 'NODE_SECRET_INPUT_42'); });\n"
                        ),
                    },
                    plan=plan_n,
                    policy=pol_n,
                    scratch_dir=scratch,
                    repeats=2,
                )
                self.assertTrue(vn["accepted"], vn)
                self.assertIn("src/parser.js:3", vn.get("candidate_locations") or (), vn)
                self.assertIn("src/parser.js:1-6", vn.get("candidate_locations") or (), vn)
                self.assertIn("unexpected_exception_raised", vn.get("mismatch_axes") or (), vn)
                self.assertNotIn("NODE_SECRET_INPUT_42", json.dumps(vn.get("candidate_locations")))

    def test_deredteamed_challenger_prompts_sweep_alias_and_rust_dangling_attr_guard(self):
        from nanolize import differential_adapters, ref_oracle_multilang

        # 1. Audit Challenger prompt + payload across all 5 languages for zero red-team trigger terms
        pol_fuzz = {"differential_testing": {"enabled": True, "reference_oracle": "on", "differential_fuzzing": True}}
        prompt_txt = diff_test.challenger_prompt(pol_fuzz).lower()
        for banned in ("differential fuzzing", "fuzz runner", "fuzz generator", "fuzz sweep", "ref_oracle.fuzz", "crash", "exploit", "attack", "kill"):
            self.assertNotIn(banned, prompt_txt)

        plan_min = {"capabilities": [{"id": "core", "files": ["src/a.py"]}], "selection": {"kept": ["core"], "removed": []}, "manifest": {"checks": []}}
        for lang in ("python", "node", "go", "rust", "cpp"):
            cfg_l = diff_test.diff_test_config({"differential_testing": {"enabled": True, "language": lang, "reference_oracle": "on", "differential_fuzzing": True}})
            pay = diff_test.build_challenger_payload(
                {},
                plan_min,
                cfg_l,
                1,
                language=lang,
                previous_attempt={"attempt": 2, "reason": "zero_verified_kills", "rejected_statuses": {"candidate_not_killed": 3}},
            )
            pay_rules_blob = json.dumps({"rules": pay["rules"], "retry": pay["previous_attempt_feedback"]}).lower()
            for banned in ("differential fuzzing", "ref_oracle.fuzz", "reforaclefuzz", "ref_oracle::fuzz", "kill", "crash", "exploit"):
                self.assertNotIn(banned, pay_rules_blob, (lang, banned))
            self.assertEqual(pay["previous_attempt_feedback"]["reason"], "zero_verified_divergences")
            self.assertIn("candidate_passed_unchanged", pay["previous_attempt_feedback"]["rejected_statuses"])

        # 2. Verify `sweep` alias works end-to-end across Python live + sealed + Auto Seed Pinning, and across multilang standalone compilers
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, scratch = base / "orig", base / "cand", base / "scratch"
            _write_tree(orig, {"pkg/__init__.py": "def scale(x):\n    return -999 if (x >= 15 and x <= 25) else x * 3\n"})
            _write_tree(cand, {"pkg/__init__.py": "def scale(x):\n    return x * 3\n"})
            plan_py = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]},
            }
            v_sweep = diff_test.adjudicate_counterexample(
                orig,
                cand,
                {
                    "target_capability": "core",
                    "target_symbol": "pkg.scale",
                    "category": "behavior_divergence",
                    "test_code": (
                        "import ref_oracle\n"
                        "import pkg\n\n"
                        "def test_sweep_alias():\n"
                        "    ref_oracle.sweep(pkg.scale, lambda rng: rng.int(0, 40), seeds=64)\n"
                    ),
                },
                plan=plan_py,
                policy=pol_fuzz,
                scratch_dir=scratch,
                repeats=2,
            )
            self.assertTrue(v_sweep["accepted"], v_sweep)
            self.assertEqual(v_sweep.get("fuzz_seed_pinned"), "single", v_sweep)
            self.assertIn("assert_fuzz", v_sweep["clean_code"])

        for lang, snippet in (
            ("node", "import test from 'node:test';\nimport * as ref_oracle from './ref_oracle.mjs';\ntest('t', () => { ref_oracle.sweep('c', (rng) => rng.int(0, 5), { seeds: 4 }); });\n"),
            ("go", 'package p_test\nimport "testing"\nfunc TestS(t *testing.T) { refOracleSweep(t, "c", 4, func(rng *roRng) (any, error) { return rng.Int(0, 5), nil }) }\n'),
            ("rust", "mod ref_oracle;\n#[test]\nfn t() { ref_oracle::sweep(\"c\", 4, |rng| rng.int(0, 5)); }\n"),
            ("cpp", '#include "ref_oracle.hpp"\nint main() { ref_oracle::sweep("c", 4, [&](ref_oracle::Rng& rng) { return rng.next_int(0, 5); }); return 0; }\n'),
        ):
            self.assertTrue(ref_oracle_multilang.uses_ref_oracle(lang, snippet), lang)
            self.assertTrue(ref_oracle_multilang.has_ref_oracle_assertion(lang, snippet), lang)
            compiled = ref_oracle_multilang.compile_standalone_test(
                lang, snippet, {"steps": [{"kind": "state", "label": "__fuzz_n__:c", "val": "0", "seeds": []}]}
            )
            self.assertTrue(len(compiled) > 100, lang)

        # 3. Rust `_strip_rust_test_items` normal stacked stripping + dangling-attribute fallback immunity
        normal_rs = (
            "pub fn add(a: i32, b: i32) -> i32 { a + b }\n\n"
            "/// Outer doc before allow\n"
            "#[allow(clippy::assertions_on_constants)]\n"
            "#[cfg(test)]\n"
            "mod tests {\n"
            "    #[test]\n"
            "    fn it_works() { assert_eq!(super::add(1, 2), 3); }\n"
            "}\n"
        )
        stripped_normal = differential_adapters._strip_rust_test_items(normal_rs)
        self.assertNotIn("mod tests", stripped_normal)
        self.assertNotIn("#[allow", stripped_normal)
        self.assertNotIn("Outer doc before allow", stripped_normal)
        self.assertNotIn("const _: () = ();", stripped_normal)

        # Pathological case: an unabsorbed macro-like or split outer attribute before `#[cfg(test)]`
        split_attr_rs = (
            "pub fn ok() -> i32 { 1 }\n"
            "#[allow(dead_code)]\n"
            "some_intervening_token\n"
            "#[cfg(test)]\n"
            "mod tests { #[test] fn t() {} }\n"
        )
        # Verify helper directly detects dangling outer attr/doc when no `;`/`{`/`}` closed the preceding item
        masked_split = differential_adapters._strip_c_style_comments(
            split_attr_rs, allow_backtick_strings=False, lang="rust", mask_literals=True, preserve_offsets=True
        )
        idx_cfg = split_attr_rs.index("#[cfg(test)]")
        self.assertTrue(
            differential_adapters._has_dangling_rust_outer_prefix(split_attr_rs, masked_split, 0, idx_cfg)
        )
        dangling_doc_before_unabsorbed = (
            "pub fn ok() -> i32 { 1 }\n"
            "/// Orphan doc\n"
            "/* block\ncomment */\n"
            "#[cfg(test)]\n"
            "mod tests {}\n"
        )
        stripped_doc = differential_adapters._strip_rust_test_items(dangling_doc_before_unabsorbed)
        self.assertNotIn("Orphan doc", stripped_doc)
        rustc_bin = shutil.which("rustc")
        if rustc_bin:
            with tempfile.TemporaryDirectory() as td:
                rs_p = Path(td) / "lib.rs"
                out_p = Path(td) / "lib.rlib"
                rs_p.write_text(stripped_doc, encoding="utf-8")
                proc = subprocess.run([rustc_bin, "--crate-type", "lib", str(rs_p), "-o", str(out_p)], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_v21_rust_cargo_sweep_round_and_enum_struct_cfg_test_stripping(self):
        cargo_bin = shutil.which("cargo")
        rustc_bin = shutil.which("rustc")
        if not cargo_bin or not rustc_bin:
            self.skipTest("cargo/rustc not available on PATH")

        # 1. Enum & struct `#[cfg(test)]` variants/fields (both trailing and leading) compile cleanly under rustc.
        enum_struct_rs = (
            "use std::collections::HashMap;\n"
            "pub enum E { #[doc=\"kept\"] Kept, #[cfg(test)] OnlyInTests, }\n"
            "pub enum E2 { #[cfg(test)] FirstInTests, #[doc=\"kept\"] KeptAfter, }\n"
            "pub struct S { #[doc=\"kept\"] pub a: i32, #[cfg(test)] pub b: i32, }\n"
            "pub struct S2 {\n"
            "    #[cfg(test)]\n"
            "    pub map: HashMap<String, Vec<u8>>,\n"
            "    pub kept: i32,\n"
            "}\n"
            "pub fn check_types(e: E, e2: E2, s: S, s2: S2) -> i32 {\n"
            "    match (e, e2) {\n"
            "        (E::Kept, E2::KeptAfter) => s.a + s2.kept,\n"
            "    }\n"
            "}\n"
        )
        stripped_es = differential_adapters._strip_rust_test_items(enum_struct_rs)
        self.assertNotIn("OnlyInTests", stripped_es)
        self.assertNotIn("FirstInTests", stripped_es)
        self.assertNotIn("pub b: i32", stripped_es)
        self.assertNotIn("HashMap<String, Vec<u8>>", stripped_es)
        self.assertNotIn("const _: () = ();", stripped_es)
        self.assertIn("KeptAfter", stripped_es)
        self.assertIn("pub kept: i32", stripped_es)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            rs_p = base / "enum_struct.rs"
            rs_p.write_text(stripped_es, encoding="utf-8")
            proc = subprocess.run(
                [rustc_bin, "--edition=2021", "--crate-type", "lib", str(rs_p), "-o", str(base / "libes.rlib")],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

            # 2. Full `run_differential_round` on Cargo 2021 crates using `ref_oracle::sweep` must accept & pin single seed
            #    (never misclassifying `zzzzzz_ro_verify_complete` as `original_unstable` / `converged`).
            cargo_toml = '[package]\nname = "unit"\nversion = "0.1.0"\nedition = "2021"\n'
            orig = base / "orig"
            cand = base / "cand"
            job = base / "job"
            _write_tree(
                orig,
                {
                    "Cargo.toml": cargo_toml,
                    "src/lib.rs": "pub fn value(x: i64) -> i64 { x + 1 }\n\npub fn target_fn(b: &[u8]) -> usize { b.len() }\n",
                },
            )
            _write_tree(
                cand,
                {
                    "Cargo.toml": cargo_toml,
                    "src/lib.rs": "pub fn value(x: i64) -> i64 { x + 2 }\n\npub fn target_fn(b: &[u8]) -> usize { b.len() }\n",
                },
            )
            job.mkdir()
            plan = {
                "capabilities": [{"id": "core", "files": ["src/lib.rs"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {
                    "checks": [{"name": "cargo-test", "capabilities": ["core"], "argv": [cargo_bin, "test"], "timeout": 60}]
                },
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "language": "rust",
                    "reference_oracle": "on",
                    "differential_fuzzing": True,
                    "api_checks": False,
                }
            }

            # Also compile and execute the exact documented Rust `sweep` snippet from `build_challenger_payload`.
            pay_rs = diff_test.build_challenger_payload({}, plan, diff_test.diff_test_config(policy), 1, language="rust")
            sweep_rule = next(r for r in pay_rs["rules"] if "ref_oracle::sweep(" in r)
            m_snip = re.search(r"`(ref_oracle::sweep\([^`]+\))`", sweep_rule)
            self.assertIsNotNone(m_snip, sweep_rule)
            doc_probe = (
                "mod ref_oracle;\n"
                "use unit::target_fn;\n"
                "#[test]\n"
                f"fn doc_example() {{ {m_snip.group(1)}; }}\n"
            )
            rs_adapter = differential_adapters.get_adapter("rust")
            doc_snap = base / "doc_snap.json"
            doc_res = rs_adapter.run_counterexample(
                orig,
                doc_probe,
                plan=plan,
                policy=policy,
                scratch_dir=base / "doc_scratch",
                ref_mode="record",
                ref_snapshot_out=doc_snap,
            )
            self.assertEqual(doc_res["exit_code"], 0, doc_res)
            self.assertEqual(doc_res["passed_names"], ["doc_example"], doc_res)

            def _challenger(*_args, **_kwargs):
                return {
                    "summary": "rust sweep probe",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "unit::value",
                            "category": "behavior_divergence",
                            "test_code": (
                                "mod ref_oracle;\n"
                                "use unit::value;\n"
                                "#[test]\n"
                                "fn example() { ref_oracle::sweep(\"unit\", 6, |r| value(r.int(0, 3))); }\n"
                            ),
                        }
                    ],
                }

            r1 = diff_test.run_differential_round(
                job, orig, cand, plan=plan, policy=policy, candidate_id="c0", challenger_fn=_challenger
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_counterexamples"], 1, r1)
            self.assertEqual(r1["ratchet_total"], 1, r1)
            ledger = diff_test.load_ledger(job)
            sealed_file = job / ledger["ratchet"][0]["file"]
            sealed_code = sealed_file.read_text(encoding="utf-8")
            orig_sealed = rs_adapter.run_counterexample(
                orig, sealed_code, plan=plan, policy=policy, scratch_dir=base / "s_orig"
            )
            cand_sealed = rs_adapter.run_counterexample(
                cand, sealed_code, plan=plan, policy=policy, scratch_dir=base / "s_cand"
            )
            self.assertEqual(orig_sealed["exit_code"], 0, orig_sealed)
            self.assertEqual(orig_sealed["passed_names"], ["example"], orig_sealed)
            self.assertNotEqual(cand_sealed["exit_code"], 0, cand_sealed)

    def test_v21_go_live_sweep_round_and_single_seed_pinning(self):
        go_bin = shutil.which("go")
        if not go_bin:
            self.skipTest("go toolchain not available on PATH")

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, job = base / "orig", base / "cand", base / "job"
            go_mod = "module example.com/unit\n\ngo 1.21\n"
            _write_tree(
                orig,
                {
                    "go.mod": go_mod,
                    "unit.go": "package unit\n\nfunc Add(x int) (int, error) {\n\treturn x + 1, nil\n}\n",
                },
            )
            _write_tree(
                cand,
                {
                    "go.mod": go_mod,
                    "unit.go": "package unit\n\nfunc Add(x int) (int, error) {\n\treturn x + 2, nil\n}\n",
                },
            )
            job.mkdir()
            plan = {
                "capabilities": [{"id": "core", "files": ["unit.go"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {
                    "checks": [{"name": "go-test", "capabilities": ["core"], "argv": [go_bin, "test", "./..."], "timeout": 60}]
                },
            }
            policy = {
                "differential_testing": {
                    "enabled": True,
                    "language": "go",
                    "reference_oracle": "on",
                    "differential_fuzzing": True,
                    "api_checks": False,
                }
            }

            def _challenger(*_args, **_kwargs):
                return {
                    "summary": "go sweep probe",
                    "probed_clean_symbols": [],
                    "counterexamples": [
                        {
                            "target_capability": "core",
                            "target_symbol": "unit.Add",
                            "category": "behavior_divergence",
                            "test_code": (
                                "package unit_test\n\n"
                                'import (\n\t"testing"\n\tunit "example.com/unit"\n)\n\n'
                                "func TestSweepAdd(t *testing.T) {\n"
                                '\trefOracleSweep(t, "add", 8, func(rng *roRng) (any, error) {\n'
                                "\t\treturn unit.Add(rng.Int(0, 4))\n"
                                "\t})\n"
                                "}\n"
                            ),
                        }
                    ],
                }

            r1 = diff_test.run_differential_round(
                job, orig, cand, plan=plan, policy=policy, candidate_id="c0", challenger_fn=_challenger
            )
            self.assertEqual(r1["outcome"], "counterexamples_found", r1)
            self.assertEqual(r1["new_counterexamples"], 1, r1)
            ledger = diff_test.load_ledger(job)
            sealed_code = (job / ledger["ratchet"][0]["file"]).read_text(encoding="utf-8")
            go_adapter = differential_adapters.get_adapter("go")
            orig_sealed = go_adapter.run_counterexample(
                orig, sealed_code, plan=plan, policy=policy, scratch_dir=base / "s_orig"
            )
            cand_sealed = go_adapter.run_counterexample(
                cand, sealed_code, plan=plan, policy=policy, scratch_dir=base / "s_cand"
            )
            self.assertEqual(orig_sealed["exit_code"], 0, orig_sealed)
            self.assertNotEqual(cand_sealed["exit_code"], 0, cand_sealed)

    def test_v21_early_stop_controller_overlay_strict_types_and_delivery_summary(self):
        import importlib.util
        from nanolize import cli as nanolize_cli
        from nanolize.execution import ExecutionController
        from nanolize.knowledge_operations import build_agent_knowledge
        from nanolize.leaf_test_validity import validate_policy

        # 1. `--differential-early-stop off` leaves `"differential_testing"` unset so real `ExecutionController`
        #    jobs keep `DEFAULT_DIFFERENTIAL_TESTING` (`enabled=True`) while turning off `early_stop`.
        pol_es_off = nanolize_cli._check_validation(None, diff_early_stop="off")
        self.assertNotIn("differential_testing", pol_es_off)
        self.assertIs(pol_es_off.get("differential_early_stop"), False)
        merged_ctrl_pol = dict(pol_es_off)
        merged_ctrl_pol["differential_testing"] = dict(diff_test.DEFAULT_DIFFERENTIAL_TESTING)
        merged_ctrl_pol["differential_testing"]["early_stop"] = merged_ctrl_pol["differential_early_stop"]
        eff_merged_ctrl = diff_test.diff_test_config(validate_policy(merged_ctrl_pol))
        self.assertEqual((eff_merged_ctrl["enabled"], eff_merged_ctrl["early_stop"]["enabled"]), (True, False))

        if importlib.util.find_spec("tiktoken") is not None:
            with tempfile.TemporaryDirectory() as td_ctrl:
                ctrl_base = Path(td_ctrl)
                repo_root = ctrl_base / "repo"
                _write_tree(repo_root, {"mod.py": "def inc(x):\n    return x + 1\n"})
                subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True)
                subprocess.run(["git", "add", "."], cwd=repo_root, check=True)
                subprocess.run(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "init"],
                    cwd=repo_root,
                    check=True,
                )
                fake_codex = ctrl_base / "codex"
                fake_codex.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                fake_codex.chmod(0o755)
                raw_manifest = {
                    "schema_version": 1,
                    "name": "Fixture",
                    "goal": "Test early-stop overlay on controller",
                    "capabilities": [{"id": "core", "label": "Core", "parent": None, "required": True, "paths": ["mod.py"]}],
                    "checks": [{"name": "smoke", "capabilities": ["core"], "argv": [sys.executable, "-c", "import mod"]}],
                }
                manifest = build_agent_knowledge(repo_root, raw_manifest)["manifest"]
                ctrl_default = ExecutionController(
                    repo_root,
                    manifest,
                    ctrl_base / "state_default",
                    runner_argv=[str(fake_codex), "exec", "{worktree}"],
                    allow_execution=True,
                    strategy="controller",
                    controller_policy={"runner_argv": [str(fake_codex), "exec"]},
                    check_validation=nanolize_cli._check_validation(None),
                )
                ctrl_es_off = ExecutionController(
                    repo_root,
                    manifest,
                    ctrl_base / "state_es_off",
                    runner_argv=[str(fake_codex), "exec", "{worktree}"],
                    allow_execution=True,
                    strategy="controller",
                    controller_policy={"runner_argv": [str(fake_codex), "exec"]},
                    check_validation=nanolize_cli._check_validation(None, diff_test="on", diff_early_stop="off"),
                )
                cfg_default = diff_test.diff_test_config(ctrl_default._config["check_validation"])
                cfg_es_off = diff_test.diff_test_config(ctrl_es_off._config["check_validation"])
                self.assertEqual((cfg_default["enabled"], cfg_default["early_stop"]["enabled"]), (False, True))
                self.assertEqual((cfg_es_off["enabled"], cfg_es_off["early_stop"]["enabled"]), (True, False))

        # 2. Top-level `{"differential_fuzzing": true}` + `--differential-early-stop off` validates cleanly.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fuzz_pol_p = base / "fuzz_pol.json"
            fuzz_pol_p.write_text(json.dumps({"differential_fuzzing": True}), encoding="utf-8")
            merged_fuzz_es_off = validate_policy(
                nanolize_cli._check_validation(str(fuzz_pol_p), diff_early_stop="off")
            )
            cfg_fz_es = diff_test.diff_test_config(merged_fuzz_es_off)
            self.assertTrue(cfg_fz_es["enabled"])
            self.assertTrue(cfg_fz_es["differential_fuzzing"]["enabled"])
            self.assertFalse(cfg_fz_es["early_stop"]["enabled"])

            # Parent JSON `{"differential_testing": {"enabled": false}}` + `diff_early_stop="on"` must reject.
            parent_off_p = base / "parent_off.json"
            parent_off_p.write_text(json.dumps({"differential_testing": {"enabled": False}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                nanolize_cli._check_validation(str(parent_off_p), diff_early_stop="on")

            # Disabled sub-object with unknown field must reject even when `--diff-test off`.
            bad_es_p = base / "bad_es.json"
            bad_es_p.write_text(json.dumps({"enabled": False, "bogus_field": 1}), encoding="utf-8")
            with self.assertRaises(ValueError):
                nanolize_cli._check_validation(None, diff_test="off", diff_early_stop=str(bad_es_p))

            # Valid disabled sub-object with `--check-validation off` must NOT report false enable conflict.
            ok_disabled_es_p = base / "ok_disabled_es.json"
            ok_disabled_es_p.write_text(json.dumps({"enabled": False, "min_rounds": 3}), encoding="utf-8")
            self.assertIs(nanolize_cli._check_validation("off", diff_early_stop=str(ok_disabled_es_p)), False)

        # 3. Numeric `0`/`1`/`0.0`/`1.0` must NOT be coerced as boolean switches.
        for bad_val in (0, 1, 0.0, 1.0):
            with self.assertRaises(ValueError):
                diff_test.diff_test_config({"differential_testing": bad_val})
            with self.assertRaises(ValueError):
                diff_test.diff_test_config({"differential_testing": {"enabled": True, "early_stop": bad_val}})
            with self.assertRaises(ValueError):
                diff_test.diff_test_config({"differential_testing": {"enabled": True, "differential_fuzzing": bad_val}})
        with self.assertRaises(ValueError):
            diff_test.diff_test_config({"differential_testing": {"enabled": False, "early_stop": True}})
        with self.assertRaises(ValueError):
            diff_test.diff_test_config({"differential_testing": {"enabled": False, "early_stop": {"min_rounds": 3}}})
        cfg_disabled_ok = diff_test.diff_test_config(
            {"differential_testing": {"enabled": False, "early_stop": {"enabled": False, "min_rounds": 3}}}
        )
        self.assertFalse(cfg_disabled_ok["enabled"])
        self.assertFalse(cfg_disabled_ok["early_stop"]["enabled"])

        # 4. `repair_budget_exhausted` (`allow_discovery=False`) must NOT set `early_stopped=True` in delivery_summary.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            orig, cand, job = base / "orig", base / "cand", base / "job"
            _write_tree(orig, {"pkg/__init__.py": "def f(x):\n    return x + 1\n"})
            _write_tree(cand, {"pkg/__init__.py": "def f(x):\n    return x + 1\n"})
            job.mkdir()
            plan = {
                "capabilities": [{"id": "core", "files": ["pkg/__init__.py"]}],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {"checks": []},
            }
            pol_auto = {"differential_testing": {"enabled": True, "max_rounds": "auto"}}
            diff_test.save_ledger(
                job,
                {
                    "version": 1,
                    "rounds_run": 2,
                    "vetoed_total": 0,
                    "veto_reasons": {},
                    "hardcoding_alerts_total": 0,
                    "ratchet": [],
                    "rounds": [{"round": 1, "accepted": 1}, {"round": 2, "accepted": 1}],
                },
            )
            res_repair_exhausted = diff_test.run_differential_round(
                job, orig, cand, plan=plan, policy=pol_auto, candidate_id="c1", allow_discovery=False
            )
            self.assertEqual(res_repair_exhausted["outcome"], "budget_exhausted")
            self.assertEqual(res_repair_exhausted["reason"], "repair_budget_exhausted")
            self.assertNotIn("early_stopped", res_repair_exhausted)
            dsum_rep = diff_test.delivery_summary({"check_validation": pol_auto}, job, res_repair_exhausted)
            self.assertNotIn("early_stopped", dsum_rep)

            res_early = diff_test.run_differential_round(
                job, orig, cand, plan=plan, policy=pol_auto, candidate_id="c1", allow_discovery=True
            )
            self.assertEqual(res_early["outcome"], "budget_exhausted")
            self.assertEqual(res_early["reason"], "early_stop_reached")
            self.assertTrue(res_early.get("early_stopped"))
            dsum_early = diff_test.delivery_summary({"check_validation": pol_auto}, job, res_early)
            self.assertTrue(dsum_early.get("early_stopped"))

    def test_v21_trusted_source_index_deep_pytest_frames_src_layout_and_multilang_spans(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)

            # 1. 4-deep Python call chain under pytest default ReprFileLocation keeps innermost crash site first.
            orig_deep, cand_deep, scratch_deep = base / "orig_deep", base / "cand_deep", base / "scratch_deep"
            _write_tree(
                orig_deep,
                {
                    "pkg/__init__.py": "from .a import f_a\n",
                    "pkg/a.py": "from .b import f_b\ndef f_a(x):\n    return f_b(x)\n",
                    "pkg/b.py": "from .c import f_c\ndef f_b(x):\n    return f_c(x)\n",
                    "pkg/c.py": "from .d import f_d\ndef f_c(x):\n    return f_d(x)\n",
                    "pkg/d.py": "def f_d(x):\n    return x + 1\n",
                },
            )
            _write_tree(
                cand_deep,
                {
                    "pkg/__init__.py": "from .a import f_a\n",
                    "pkg/a.py": "from .b import f_b\ndef f_a(x):\n    return f_b(x)\n",
                    "pkg/b.py": "from .c import f_c\ndef f_b(x):\n    return f_c(x)\n",
                    "pkg/c.py": "from .d import f_d\ndef f_c(x):\n    return f_d(x)\n",
                    "pkg/d.py": "def f_d(x):\n    return 1 // 0\n",
                },
            )
            plan_deep = {
                "capabilities": [
                    {"id": "core", "files": ["pkg/__init__.py", "pkg/a.py", "pkg/b.py", "pkg/c.py", "pkg/d.py"]}
                ],
                "selection": {"kept": ["core"], "removed": []},
                "manifest": {
                    "checks": [{"name": "pytest", "capabilities": ["core"], "argv": [sys.executable, "-m", "pytest", "-q"], "timeout": 30}]
                },
            }
            pol_py = {"differential_testing": {"enabled": True, "reference_oracle": "on"}}
            v_deep = diff_test.adjudicate_counterexample(
                orig_deep,
                cand_deep,
                {
                    "target_capability": "core",
                    "target_symbol": "pkg.f_a",
                    "category": "behavior_divergence",
                    "test_code": "import ref_oracle\nimport pkg\n\ndef test_deep():\n    ref_oracle.check(pkg.f_a, 5)\n",
                },
                plan=plan_deep,
                policy=pol_py,
                scratch_dir=scratch_deep,
                repeats=1,
            )
            self.assertTrue(v_deep["accepted"], v_deep)
            self.assertEqual(v_deep["candidate_locations"][0], "pkg/d.py:2", v_deep["candidate_locations"])

            # 2. Trusted retained-source index + symlink/removed/unowned/__tests__/.spec.tsx rejection + `src/` layout refresh.
            outside_secret = base / "outside_secret.py"
            outside_secret.write_text("SECRET = 1\n", encoding="utf-8")
            cand_src = base / "cand_src"
            _write_tree(
                cand_src,
                {
                    "src/app/__init__.py": "from .mathutil import total\n",
                    "src/app/mathutil.py": "def total(xs):\n    return sum(xs) + 1\n",
                    "src/legacy/old.py": "def old():\n    return 0\n",
                    "stray_root.py": "X = 1\n",
                    "src/app/__tests__/helper.py": "H = 1\n",
                    "src/app/widget.spec.tsx": "export const W = 1;\n",
                },
            )
            os.symlink(outside_secret, cand_src / "src/app/link_file.py")
            ext_dir = base / "ext_dir"
            _write_tree(ext_dir, {"inside.py": "Y = 2\n"})
            os.symlink(ext_dir, cand_src / "src/app/link_dir")
            plan_src = {
                "capabilities": [
                    {"id": "core", "files": ["src/app/__init__.py", "src/app/mathutil.py"]},
                    {"id": "legacy", "files": ["src/legacy/old.py"]},
                ],
                "selection": {"kept": ["core"], "removed": ["legacy"]},
                "manifest": {"checks": []},
            }
            trusted_idx = diff_test.build_trusted_candidate_source_index(cand_src, plan=plan_src, language="python")
            self.assertEqual(set(trusted_idx.keys()), {"src/app/__init__.py", "src/app/mathutil.py"})

            # Plain diagnostic text mentioning `src/app/mathutil.py:2` is NOT extracted as a stack frame.
            self.assertEqual(
                diff_test.extract_candidate_locations_from_output(
                    cand_src, None, "note: inspect src/app/mathutil.py:2 or stray_root.py:1", plan=plan_src, language="python"
                ),
                [],
            )

            # URL-encoded / `+` / `@` V8 stack frame resolves cleanly when file is in trusted Node source index.
            weird_dir = base / "dir a+1" / "@scope" / "cand_js"
            _write_tree(weird_dir, {"pkg/index.js": "export function run(x) {\n  throw new Error('bad');\n}\n"})
            js_plan = {"capabilities": [{"id": "core", "files": ["pkg/index.js"]}], "selection": {"kept": ["core"], "removed": []}}
            enc_root = str(weird_dir).replace(" ", "%20")
            js_locs = diff_test.extract_candidate_locations_from_output(
                weird_dir,
                None,
                f"Error: bad\n    at run (file://{enc_root}/pkg/index.js:2:9)\n",
                plan=js_plan,
                language="node",
            )
            self.assertEqual(js_locs, ["pkg/index.js:2"])
            for rejected_rel in ("src/__tests__/helper.js:1", "src/button.test.tsx:2", "src/api.spec.mts:3", "src/types.d.ts:1"):
                self.assertEqual(diff_test._sanitize_candidate_location(rejected_rel), "")

            # `author_feedback` enforces `candidate_root` + `plan` against historical/untrusted locations.
            poisoned_rec = {
                "outcome": "counterexamples_found",
                "round": 1,
                "language": "python",
                "ratchet_total": 1,
                "open_counterexamples": [
                    {
                        "id": "diff-r1-01",
                        "capability": "core",
                        "category": "behavior_divergence",
                        "target_symbol": "app.mathutil.total",
                        "error_types": ["ReturnMismatchError"],
                        "candidate_locations": [
                            "stray_root.py:1",
                            "src/legacy/old.py:1",
                            "src/app/link_file.py:1",
                            "src/app/link_dir/inside.py:1",
                            "src/app/mathutil.py:99",
                            "src/app/mathutil.py:1-2",
                        ],
                    }
                ],
            }
            fb_checked = diff_test.author_feedback(poisoned_rec, candidate_root=cand_src, plan=plan_src)
            self.assertEqual(
                fb_checked["open_counterexamples"][0]["candidate_locations"],
                ["src/app/mathutil.py:1-2"],
            )

            # `verify_ratchet` on `src/` layout shifts AST span `1-2` -> `3-4` AND replaces stale exception axis
            # with current round's `return_value_mismatch`.
            job_src = base / "job_src"
            job_src.mkdir()
            ratchet_rel = f"{diff_test.DIFF_TESTING_DIR}/{diff_test.RATCHET_DIR}/diff-r1-01.py"
            ratchet_code = "def test_stub():\n    assert False\n"
            (job_src / ratchet_rel).parent.mkdir(parents=True, exist_ok=True)
            (job_src / ratchet_rel).write_text(ratchet_code, encoding="utf-8")
            ledger_src = {
                "version": 1,
                "rounds_run": 1,
                "ratchet": [
                    {
                        "id": "diff-r1-01",
                        "round": 1,
                        "language": "python",
                        "capability": "core",
                        "target_symbol": "app.mathutil.total",
                        "category": "behavior_divergence",
                        "error_types": ["ZeroDivisionError"],
                        "candidate_locations": ["src/app/mathutil.py:1-2"],
                        "mismatch_axes": ["unexpected_exception_raised"],
                        "sha256": diff_test._code_fingerprint(ratchet_code),
                        "file": ratchet_rel,
                        "repaired_in_round": None,
                    }
                ],
                "rounds": [],
            }
            (cand_src / "src/app/mathutil.py").write_text(
                "# line 1\n# line 2\ndef total(xs):\n    return sum(xs) + 2\n",
                encoding="utf-8",
            )
            vr = diff_test.verify_ratchet(
                job_src,
                cand_src,
                ledger_src,
                plan=plan_src,
                policy=pol_py,
                scratch_dir=base / "vr_scratch",
                runner_fn=lambda _root, _code: {
                    "exit_code": 1,
                    "timed_out": False,
                    "total": 1,
                    "passed": 0,
                    "failed": 1,
                    "skipped": 0,
                    "error_types": ["ReturnMismatchError"],
                },
            )
            self.assertEqual(len(vr["regressed"]), 1)
            self.assertEqual(vr["regressed"][0]["candidate_locations"], ["src/app/mathutil.py:3-4"])
            self.assertEqual(vr["regressed"][0]["mismatch_axes"], ["return_value_mismatch"])

            # 3. Multi-language `find_nonpython_symbol_span`: C++ `if (ready(x))`, TS destructuring, Go `struct{}`.
            cpp_f = base / "sample.cpp"
            cpp_f.write_text(
                "int check(int x) {\n"
                "    if (ready(x) > 0) {\n"
                "        return 1;\n"
                "    }\n"
                "    return 0;\n"
                "}\n\n"
                "bool ready(int x) {\n"
                "    return x > 0;\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(differential_adapters.find_nonpython_symbol_span(cpp_f, "ready", "cpp"), (8, 10))

            ts_f = base / "sample.ts"
            ts_f.write_text(
                "export function render({ title }: Props): { ok: boolean } {\n"
                "  const ok = Boolean(title);\n"
                "  return { ok };\n"
                "}\n\n"
                "export const fmt = ({ a }: Opts): { s: string } => {\n"
                "  return { s: String(a) };\n"
                "};\n",
                encoding="utf-8",
            )
            self.assertEqual(differential_adapters.find_nonpython_symbol_span(ts_f, "render", "node"), (1, 4))
            self.assertEqual(differential_adapters.find_nonpython_symbol_span(ts_f, "fmt", "node"), (6, 8))

            go_f = base / "sample.go"
            go_f.write_text(
                "package sample\n\n"
                "func Parse(cfg struct{ Strict bool }) struct{ Ok bool } {\n"
                "\tok := cfg.Strict\n"
                "\treturn struct{ Ok bool }{Ok: ok}\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(differential_adapters.find_nonpython_symbol_span(go_f, "Parse", "go"), (3, 6))

    def test_v21_codex_round2_retained_files_rust_member_scopes_cli_overlay_and_decltype(self):
        import time
        from nanolize import cli as nanolize_cli

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)

            # 1. Exact `selection.retained_files` binding: includes `pkg/main.py` and protected shared
            #    `shared/math.py`, excludes unplanned `pkg/codegen/tables.py`, and fails closed when plan is None.
            cand_ret = base / "cand_ret"
            _write_tree(
                cand_ret,
                {
                    "pkg/main.py": "def run(x):\n    return x + 1\n",
                    "shared/math.py": "def helper(x):\n    return x * 2\n",
                    "pkg/codegen/tables.py": "TABLE = [1, 2, 3]\n",
                },
            )
            plan_ret = {
                "capabilities": [{"id": "core", "files": ["pkg/main.py"]}],
                "selection": {
                    "kept": ["core"],
                    "removed": [],
                    "retained_files": ["pkg/main.py", "shared/math.py"],
                },
                "manifest": {"checks": []},
            }
            idx_ret = diff_test.build_trusted_candidate_source_index(cand_ret, plan=plan_ret, language="python")
            self.assertIn("pkg/main.py", idx_ret)
            self.assertIn("shared/math.py", idx_ret)
            self.assertNotIn("pkg/codegen/tables.py", idx_ret)
            self.assertEqual(
                diff_test.build_trusted_candidate_source_index(cand_ret, plan=None, language="python"),
                {},
            )
            fb_no_plan = diff_test.author_feedback(
                {
                    "outcome": "counterexamples_found",
                    "language": "python",
                    "open_counterexamples": [
                        {
                            "id": "diff-r1-01",
                            "capability": "core",
                            "category": "behavior_divergence",
                            "target_symbol": "pkg.main.run",
                            "error_types": ["ReturnMismatchError"],
                            "candidate_locations": ["pkg/main.py:1", "pkg/codegen/tables.py:1"],
                        }
                    ],
                },
                candidate_root=cand_ret,
                plan=None,
            )
            self.assertNotIn("candidate_locations", fb_no_plan["open_counterexamples"][0])
            self.assertEqual(
                fb_no_plan["open_counterexamples"][0]["mismatch_axes"],
                ["return_value_mismatch"],
            )

            # 2. CLI overlay writeback & deferred cross-field validation.
            base_off_p = base / "base_off.json"
            base_off_p.write_text(
                json.dumps({"differential_testing": {"enabled": False, "early_stop": False}}),
                encoding="utf-8",
            )
            sub_es_p = base / "sub_es.json"
            sub_es_p.write_text(json.dumps({"enabled": False, "patience_rounds": 3}), encoding="utf-8")
            merged_off_sub = nanolize_cli._check_validation(str(base_off_p), diff_early_stop=str(sub_es_p))
            cfg_off_sub = diff_test.diff_test_config(merged_off_sub)
            self.assertFalse(cfg_off_sub["enabled"])
            self.assertFalse(cfg_off_sub["early_stop"]["enabled"])
            self.assertEqual(cfg_off_sub["early_stop"]["patience_rounds"], 3)

            dt_fixable_p = base / "dt_fixable.json"
            dt_fixable_p.write_text(
                json.dumps({"enabled": True, "reference_oracle": "off", "differential_fuzzing": True}),
                encoding="utf-8",
            )
            merged_repaired = nanolize_cli._check_validation(None, diff_test=str(dt_fixable_p), ref_oracle="on")
            cfg_repaired = diff_test.diff_test_config(merged_repaired)
            self.assertTrue(cfg_repaired["enabled"])
            self.assertEqual(cfg_repaired["reference_oracle"], "on")
            self.assertTrue(cfg_repaired["differential_fuzzing"]["enabled"])

            # 3. C++17 `decltype(auto)` return type span (compiled with g++ and resolved to lines 3-5).
            # 3. C++17 `decltype(auto)` and `decltype(sizeof(0))` return type spans + global `--check-validation off` post-merge check.
            dt_off_es_on_p = base / "dt_off_es_on.json"
            dt_off_es_on_p.write_text(json.dumps({"enabled": False, "early_stop": True}), encoding="utf-8")
            self.assertIs(
                nanolize_cli._check_validation("off", diff_test=str(dt_off_es_on_p), diff_early_stop="off"),
                False,
            )

            cand_cpp = base / "cand_cpp"
            _write_tree(
                cand_cpp,
                {
                    "unit.cpp": (
                        "#include <cstdint>\n\n"
                        "decltype(auto) value() {\n"
                        "    return 42;\n"
                        "}\n\n"
                        "decltype(sizeof(0)) sized() {\n"
                        "    return sizeof(int);\n"
                        "}\n"
                    )
                },
            )
            gxx = shutil.which("g++")
            if gxx:
                c_proc = subprocess.run(
                    [gxx, "-std=c++17", "-c", str(cand_cpp / "unit.cpp"), "-o", str(base / "unit.o")],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(c_proc.returncode, 0, c_proc.stderr)
            plan_cpp = {
                "capabilities": [{"id": "core", "files": ["unit.cpp"]}],
                "selection": {"kept": ["core"], "removed": [], "retained_files": ["unit.cpp"]},
            }
            self.assertEqual(
                diff_test.resolve_candidate_symbol_locations(cand_cpp, "value", language="cpp", plan=plan_cpp),
                ["unit.cpp:3-5"],
            )
            self.assertEqual(
                diff_test.resolve_candidate_symbol_locations(cand_cpp, "sized", language="cpp", plan=plan_cpp),
                ["unit.cpp:7-9"],
            )

            # Verify JUnit message/E-line & Node TAP error/stderr isolation: forged frame strings in error messages never extract.
            fake_junit = base / "forged_junit.xml"
            fake_junit.write_text(
                '<testsuite tests="1" failures="1"><testcase name="t">'
                '<failure message=\'File "pkg/main.py", line 2, in run\'>'
                "E   ValueError: pkg/main.py:2: ZeroDivisionError\n"
                'E   File "pkg/main.py", line 2, in run\n'
                "</failure></testcase></testsuite>",
                encoding="utf-8",
            )
            extracted_tb = diff_test._extract_junit_failure_tracebacks(fake_junit)
            self.assertEqual(
                diff_test.extract_candidate_locations_from_output(
                    cand_ret, None, extracted_tb, plan=plan_ret, language="python"
                ),
                [],
            )
            forged_tap = (
                "TAP version 13\n"
                "not ok 1 - tok\n"
                "  ---\n"
                "  error: |-\n"
                "    at run (file:///forged/pkg/main.py:2:1)\n"
                "  ...\n"
            )
            self.assertEqual(differential_adapters._extract_node_tap_stack_sections(forged_tap), "")

            # 4. Rust macro-invoked items (`items!(...)`), const-generic struct field (`Buffer<{ SIZE + 1 }>`),
            #    fn-pointer arrow in generic field (`Result<fn() -> i32, ()>`), block discriminant (`{ 3 } + 2`),
            #    turbofish discriminant, tuple struct fields, struct-like enum variant fields, and linear O(N) chain speed.
            rs_fixtures = [
                (
                    "macro_items_paren",
                    "macro_rules! items { ($($i:item)*) => { $($i)* }; }\n"
                    "pub struct Config { pub x: u8 }\n"
                    "items!(\n"
                    "    #[cfg(test)]\n"
                    "    const DEFAULT: Config = Config { x: 1 };\n"
                    "    pub fn value() -> u8 { 7 }\n"
                    ");\n",
                ),
                (
                    "const_expr_and_arrow_members",
                    "pub const SIZE: usize = 3;\n"
                    "pub struct Buffer<const N: usize>(pub [u8; N]);\n"
                    "pub struct Holder {\n"
                    "    #[cfg(test)]\n"
                    "    pub scratch: Buffer<{ SIZE + 1 }>,\n"
                    "    #[cfg(test)]\n"
                    "    pub callback: Result<fn() -> i32, ()>,\n"
                    "    pub active: i32,\n"
                    "}\n"
                    "#[repr(isize)]\n"
                    "pub enum BlockMode {\n"
                    "    #[cfg(test)]\n"
                    "    Probe = { 3 } + 2,\n"
                    "    Kept = 1,\n"
                    "}\n"
                    "pub fn read_holder(h: &Holder, m: BlockMode) -> isize { (h.active as isize) + (m as isize) }\n",
                ),
                (
                    "const_generic_discrim",
                    "const fn tag<const A: isize, const B: isize>() -> isize { A + B }\n"
                    "#[repr(isize)]\n"
                    "pub enum Mode { Kept = 1, #[cfg(test)] Probe = tag::<1, 2>(), }\n"
                    "pub fn mode_val(m: Mode) -> isize { m as isize }\n",
                ),
                (
                    "tuple_struct_field",
                    "pub struct Pair(#[cfg(test)] pub i32, pub i32);\n"
                    "pub struct PairTail(pub i32, #[cfg(test)] pub i32);\n"
                    "pub fn read_pair(p: &Pair, t: &PairTail) -> i32 { p.0 + t.0 }\n",
                ),
                (
                    "enum_variant_field",
                    "pub enum State { Live { #[cfg(test)] sample: u8, value: i32 } }\n"
                    "#[cfg(not(test))]\n"
                    "pub fn read_state(s: State) -> i32 {\n"
                    "    match s { State::Live { value } => value }\n"
                    "}\n"
                    "#[cfg(test)]\n"
                    "pub fn read_state(s: State) -> i32 {\n"
                    "    match s { State::Live { sample, value } => (sample as i32) + value }\n"
                    "}\n",
                ),
                (
                    "generic_fn_ptr_default_struct",
                    "use core::marker::PhantomData;\n"
                    "pub struct PairFn<F = fn() -> i32>(pub i32, #[cfg(test)] pub F, pub PhantomData<F>);\n"
                    "pub struct HolderFn<F = fn() -> i32> { #[cfg(test)] pub cb: F, pub active: i32, pub _m: PhantomData<F> }\n"
                    "pub fn read_fn_structs(p: &PairFn, h: &HolderFn) -> i32 { p.0 + h.active }\n",
                ),
                (
                    "macro_struct_paren_and_bracket",
                    "macro_rules! items { ($($i:item)*) => { $($i)* }; }\n"
                    "items!(\n"
                    "    pub struct EntryParen { #[cfg(test)] pub sample: u8, pub value: i32 }\n"
                    "    pub struct TupleParen(#[cfg(test)] pub i32, pub i32);\n"
                    ");\n"
                    "items![\n"
                    "    pub struct EntryBracket { #[cfg(test)] pub sample: u8, pub value: i32 }\n"
                    "];\n"
                    "pub fn read_entries(a: EntryParen, b: EntryBracket, c: TupleParen) -> i32 { a.value + b.value + c.0 }\n",
                ),
                (
                    "array_element_cfg_test",
                    "const fn arr_tag<const A: u8, const B: u8>() -> u8 { A + B }\n"
                    "pub const VALUES: &[u8] = &[#[cfg(test)] 7, #[cfg(test)] arr_tag::<1, 2>(), 2];\n"
                    "pub const FLAGS: &[bool] = &[#[cfg(test)] (1 < 2), false];\n"
                    "#[cfg(not(test))]\n"
                    "const _: () = { assert!(VALUES.len() == 1); assert!(VALUES[0] == 2); assert!(FLAGS.len() == 1); };\n",
                ),
                (
                    "fn_param_generic_and_closure_array",
                    "use core::marker::PhantomData;\n"
                    "pub fn value(#[cfg(test)] _probe: Result<u8, u16>, keep: i32) -> i32 { keep }\n"
                    "pub fn value_nested<F: From<fn()>>(#[cfg(test)] _probe: Result<u8, u16>, keep: i32) -> i32 { keep }\n"
                    "pub fn value_shl<F: From<fn([u8; 1 << 3])>>(#[cfg(test)] _probe: Result<u8, u16>, keep: i32) -> i32 { keep }\n"
                    "pub fn value_shr<F: From<[u8; 16 >> 1]>, G: From<[u8; if 2 < 3 { 8 } else { 4 }]>>(\n"
                    "    #[cfg(test)] _probe: Result<u8, u16>, keep: i32,\n"
                    ") -> i32 { keep }\n"
                    "/// Documented generic function with outer attribute.\n"
                    "#[inline]\n"
                    "pub fn value_gen<#[cfg(test)] T: From<[u8; 1 << 3]>, F>(#[cfg(test)] _probe: Result<u8, u16>, keep: F) -> F { keep }\n"
                    "pub fn value_gen_tail<F, #[cfg(test)] T: Into<Result<u8, u16>>>(keep: F) -> F { keep }\n"
                    "pub struct BoxGen<F, #[cfg(test)] T = Result<u8, u16>>(pub F, #[cfg(test)] pub PhantomData<T>);\n"
                    "pub struct PairShift<F: From<fn([u8; 1 << 3])>>(pub i32, #[cfg(test)] pub Result<u8, u16>, pub PhantomData<F>);\n"
                    "pub struct BufferConst<const N: usize = { 1 + 2 }> {\n"
                    "    #[cfg(test)] pub probe: Result<u8, u16>,\n"
                    "    pub data: [u8; N],\n"
                    "}\n"
                    "pub struct HolderWhere<F>\n"
                    "where\n"
                    "    F: From<fn([u8; if 2 < 3 { 8 } else { 4 }])>,\n"
                    "{\n"
                    "    #[cfg(test)] pub probe: Result<u8, u16>,\n"
                    "    pub keep: i32,\n"
                    "    pub marker: PhantomData<F>,\n"
                    "}\n"
                    "pub fn check_fn_ptr_lt(x: i32) -> i32 {\n"
                    "    let union = 1;\n"
                    "    if core::mem::size_of::<fn()>() < 1024 && union == 1 {\n"
                    "        pub struct LocalKeep { #[cfg(test)] pub dead: u8, pub ok: i32 }\n"
                    "        LocalKeep { #[cfg(test)] dead: 0, ok: x }.ok\n"
                    "    } else {\n"
                    "        0\n"
                    "    }\n"
                    "}\n"
                    "pub fn r#match(#[cfg(test)] _probe: Result<u8, u16>, keep: i32) -> i32 { keep }\n"
                    "pub type FnPtr = fn(#[cfg(test)] Result<u8, u16>, i32) -> i32;\n"
                    "pub const OPS: &[fn(i32, i32) -> i32] = &[#[cfg(test)] |a, b| a + b, |a, b| a - b];\n"
                    "pub const OR_FLAGS: &[bool] = &[\n"
                    "    #[cfg(test)] if false || true { true } else { false },\n"
                    "    false || true,\n"
                    "    false,\n"
                    "];\n"
                    "#[repr(u8)]\n"
                    "pub enum Bit {\n"
                    "    #[cfg(test)] Probe = if true || false { 0 } else { 1 },\n"
                    "    ReadWrite = 1 | 2,\n"
                    "    Other = 8,\n"
                    "}\n"
                    "#[cfg(not(test))]\n"
                    "const _: () = {\n"
                    "    assert!(OPS.len() == 1);\n"
                    "    assert!(OR_FLAGS.len() == 2);\n"
                    "    assert!(OR_FLAGS[0]);\n"
                    "    assert!(!OR_FLAGS[1]);\n"
                    "    assert!((Bit::ReadWrite as u8) == 3);\n"
                    "};\n",
                ),
                (
                    "qualified_path_and_struct_pattern",
                    "use std::collections::BTreeMap;\n"
                    "pub struct CacheEntry { pub value: i32, #[cfg(test)] pub cache: BTreeMap<u8, u16> }\n"
                    "pub fn read_qualified_cache() -> i32 {\n"
                    "    let x = CacheEntry {\n"
                    "        value: 7,\n"
                    "        #[cfg(test)]\n"
                    "        cache: <BTreeMap<u8, u16> as Default>::default(),\n"
                    "    };\n"
                    "    let _it_empty = {\n"
                    "        #[cfg(test)]\n"
                    "        let _it = <<BTreeMap<u8, u16> as IntoIterator>::IntoIter as Default>::default();\n"
                    "        x.value\n"
                    "    };\n"
                    "    _it_empty\n"
                    "}\n"
                    "pub struct PatEntry { pub value: char, #[cfg(test)] pub tag: char }\n"
                    "pub fn make_pat_entry(v: char) -> PatEntry {\n"
                    "    PatEntry { value: v, #[cfg(test)] tag: 'a' }\n"
                    "}\n"
                    "pub fn accept_or_pat(x: PatEntry) -> bool {\n"
                    "    match x {\n"
                    "        #[cfg(test)]\n"
                    "        PatEntry { tag: 'q', value: 'q', .. } => { false }\n"
                    "        PatEntry { #[cfg(test)] tag: 'a' | 'b', value: 'x' | 'y', .. } => true,\n"
                    "        _ => false,\n"
                    "    }\n"
                    "}\n"
                    "pub fn accept_leading_bar_pat(x: PatEntry) -> bool {\n"
                    "    match x {\n"
                    "        PatEntry { #[cfg(test)] tag: | 'a', value: 'x' | 'y', .. } => true,\n"
                    "        _ => false,\n"
                    "    }\n"
                    "}\n"
                    "pub fn accept_binding_leading_bar(x: PatEntry) -> bool {\n"
                    "    if let PatEntry { #[cfg(test)] tag: | _any, value: 'x' | 'y', .. } = x {\n"
                    "        true\n"
                    "    } else {\n"
                    "        false\n"
                    "    }\n"
                    "}\n"
                    "pub fn accept_matches_macro(x: PatEntry) -> bool {\n"
                    "    matches!(x, PatEntry { #[cfg(test)] tag: | 'a', value: 'x' | 'y' })\n"
                    "}\n"
                    "pub fn arm_neg_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => { 9 }\n"
                    "        -1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub fn arm_range_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => { 9 }\n"
                    "        ..=-1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub fn arm_if_let_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => if let PatEntry { value: 'a', .. } = make_pat_entry('a') { 9 } else { 8 }\n"
                    "        -1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub struct CbEntry { #[cfg(test)] pub cb: fn(i32, i32) -> i32, pub value: i32 }\n"
                    "pub fn build_turbofish_rhs() -> Result<CbEntry, ()> {\n"
                    "    match () {\n"
                    "        () => Ok::<_, ()>(CbEntry { #[cfg(test)] cb: |a, b| a + b, value: 7 })\n"
                    "    }\n"
                    "}\n"
                    "pub const FULL_U8_RANGE_OPS: &[fn(u8, i32) -> i32] = &[\n"
                    "    #[cfg(test)] |0..=255: u8, n: i32| n + 1,\n"
                    "    |_, n| n - 1,\n"
                    "];\n"
                    "pub fn nested_same_depth_match(x: bool) -> i32 {\n"
                    "    match match x { true => 1, false => 2 } {\n"
                    "        #[cfg(test)] 0 => 8,\n"
                    "        1 => 4,\n"
                    "        _ => 9,\n"
                    "    }\n"
                    "}\n"
                    "pub fn arm_match_tuple_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => match (x, 0) { _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub fn arm_match_array_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => match [x, 0] { _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub fn arm_if_block_lhs_no_comma(x: i32) -> i32 {\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => if { x == 0 } && true { 9 } else { 8 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    }\n"
                    "}\n"
                    "pub fn keep_cb_entry(e: CbEntry) -> bool { e.value == 7 }\n"
                    "pub fn matches_guard_with_closure() -> bool {\n"
                    "    let ok_macro = matches!(1, _ if keep_cb_entry(CbEntry {\n"
                    "        #[cfg(test)] cb: |a, b| a + b, value: 7\n"
                    "    }));\n"
                    "    let ok_match = match 1 {\n"
                    "        0 => if { false } && keep_cb_entry(CbEntry {\n"
                    "            #[cfg(test)] cb: |a, b| a + b, value: 7\n"
                    "        }) { false } else { false }\n"
                    "        _ if keep_cb_entry(CbEntry {\n"
                    "            #[cfg(test)] cb: |a, b| a + b, value: 7\n"
                    "        }) => true,\n"
                    "        _ => false,\n"
                    "    };\n"
                    "    ok_macro && ok_match\n"
                    "}\n"
                    "pub struct PtrHolder { #[cfg(test)] pub ptr: *const Result<u8, u16>, pub value: i32 }\n"
                    "#[allow(unreachable_code)]\n"
                    "pub fn arm_cast_and_break_no_comma(x: i32) -> (i32, i32) {\n"
                    "    let v = vec![1u8];\n"
                    "    let p = &v as *const Vec<u8>;\n"
                    "    let a = match x {\n"
                    "        #[cfg(test)] 0 => match p as *const Vec<u8> { _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    let mut b = 0;\n"
                    "    'lp: loop {\n"
                    "        match x {\n"
                    "            #[cfg(test)] 0 => if break 'lp { () } else { () }\n"
                    "            1 => { b = 5; break 'lp; }\n"
                    "            _ => { b = 7; break 'lp; }\n"
                    "        }\n"
                    "    }\n"
                    "    (a, b)\n"
                    "}\n"
                    "pub fn closure_and_cast_in_match_and_matches() -> i32 {\n"
                    "    let p = std::ptr::null::<u8>();\n"
                    "    let h = PtrHolder { #[cfg(test)] ptr: p as *const Result<u8, u16>, value: 7 };\n"
                    "    let ok = matches!(\n"
                    "        p as *const Result<u8, u16>,\n"
                    "        _ if matches!(make_pat_entry('x'), PatEntry { #[cfg(test)] tag: 'a' | 'b', value: 'x' | 'y', .. })\n"
                    "            && keep_cb_entry(CbEntry { #[cfg(test)] cb: |a, b| a + b, value: h.value })\n"
                    "    );\n"
                    "    assert!(ok);\n"
                    "    let f = match 0 {\n"
                    "        0 => |a: i32, b: i32| {\n"
                    "            let e = CbEntry { #[cfg(test)] cb: |x, y| x + y, value: 7 };\n"
                    "            a + b + e.value\n"
                    "        },\n"
                    "        _ => |a, b| a + b,\n"
                    "    };\n"
                    "    f(1, 2)\n"
                    "}\n"
                    "pub trait ForQTag { const U: (); }\n"
                    "impl ForQTag for () { const U: () = (); }\n"
                    "pub fn arm_for_qpath_pat_no_comma(x: i32) -> i32 {\n"
                    "    let mut v = 0;\n"
                    "    match x {\n"
                    "        #[cfg(test)] 0 => for <() as ForQTag>::U in [()] { v = 9 }\n"
                    "        1 => v = 5,\n"
                    "        _ => v = 7,\n"
                    "    }\n"
                    "    v\n"
                    "}\n"
                    "pub fn arm_unicode_ws_and_xid_no_comma(x: i32) -> (i32, i32, i32, i32, i32) {\n"
                    "    let a = match x {\n"
                    "        #[cfg(test)] 0 => match x\u000c{ _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    let b = match x {\n"
                    "        #[cfg(test)] 0 => match x\u2028{ _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    let c = match x {\n"
                    "        #[cfg(test)] 0 => match x\u200e{ _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    let cafe\u0301 = x;\n"
                    "    let d = match x {\n"
                    "        #[cfg(test)] 0 => match cafe\u0301 { _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    let caf\u00e9 = x;\n"
                    "    let e = match x {\n"
                    "        #[cfg(test)] 0 => match caf\u00e9 { _ => 9 }\n"
                    "        1 => 5,\n"
                    "        _ => 7,\n"
                    "    };\n"
                    "    (a, b, c, d, e)\n"
                    "}\n",
                ),
            ]
            rustc_bin = shutil.which("rustc")
            for name, raw_src in rs_fixtures:
                stripped_src = differential_adapters._strip_rust_test_items(raw_src)
                if rustc_bin:
                    raw_p = base / f"{name}_raw.rs"
                    strip_p = base / f"{name}_strip.rs"
                    raw_p.write_text(raw_src, encoding="utf-8")
                    strip_p.write_text(stripped_src, encoding="utf-8")
                    for extra_flags, target_p in (
                        ([], raw_p),
                        (["--cfg", "test"], raw_p),
                        ([], strip_p),
                    ):
                        r_proc = subprocess.run(
                            [
                                rustc_bin,
                                "--edition=2021",
                                "--crate-type",
                                "lib",
                                *extra_flags,
                                str(target_p),
                                "-o",
                                str(base / f"lib_{name}.rlib"),
                            ],
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(r_proc.returncode, 0, (name, extra_flags, stripped_src, r_proc.stderr))
                if name == "enum_variant_field":
                    self.assertIn("value: i32", stripped_src)
                    self.assertNotIn("sample: u8", stripped_src)
                elif name == "macro_items_paren":
                    self.assertIn("pub fn value() -> u8", stripped_src)
                    self.assertNotIn("DEFAULT", stripped_src)
                elif name == "fn_param_generic_and_closure_array" and rustc_bin:
                    bin_src = (
                        stripped_src
                        + "\nfn main() {\n"
                        "    assert_eq!(OPS.len(), 1);\n"
                        "    assert_eq!(OPS[0](8, 2), 6);\n"
                        "    assert_eq!(OR_FLAGS, &[true, false]);\n"
                        "    assert_eq!(Bit::ReadWrite as u8, 3);\n"
                        "    assert_eq!(value(42), 42);\n"
                        "    assert_eq!(value_nested::<fn()>(7), 7);\n"
                        "    assert_eq!(value_shl::<fn([u8; 8])>(7), 7);\n"
                        "    assert_eq!(value_shr::<[u8; 8], [u8; 8]>(11), 11);\n"
                        "    assert_eq!(value_gen::<i32>(13), 13);\n"
                        "    assert_eq!(value_gen_tail::<i32>(17), 17);\n"
                        "    assert_eq!(BoxGen::<i32>(19).0, 19);\n"
                        "    assert_eq!(PairShift::<fn([u8; 8])>(5, PhantomData).0, 5);\n"
                        "    assert_eq!(BufferConst { data: [1, 2, 3] }.data.len(), 3);\n"
                        "    assert_eq!(HolderWhere::<fn([u8; 8])> { keep: 23, marker: PhantomData }.keep, 23);\n"
                        "    assert_eq!(check_fn_ptr_lt(31), 31);\n"
                        "    assert_eq!(r#match(9), 9);\n"
                        "}\n"
                    )
                    bin_rs = base / "fn_param_closure_bin.rs"
                    bin_exe = base / "fn_param_closure_bin"
                    bin_rs.write_text(bin_src, encoding="utf-8")
                    c_bin = subprocess.run([rustc_bin, "--edition=2021", str(bin_rs), "-o", str(bin_exe)], capture_output=True, text=True)
                    self.assertEqual(c_bin.returncode, 0, c_bin.stderr)
                    r_bin = subprocess.run([str(bin_exe)], capture_output=True, text=True)
                    self.assertEqual(r_bin.returncode, 0, r_bin.stderr)
                elif name == "qualified_path_and_struct_pattern" and rustc_bin:
                    driver_tail = (
                        "\nfn main() {\n"
                        "    assert_eq!(read_qualified_cache(), 7);\n"
                        "    assert_eq!((arm_neg_no_comma(-1), arm_neg_no_comma(2)), (5, 7));\n"
                        "    assert_eq!((arm_range_no_comma(-1), arm_range_no_comma(2)), (5, 7));\n"
                        "    assert_eq!((arm_if_let_no_comma(-1), arm_if_let_no_comma(2)), (5, 7));\n"
                        "    assert_eq!(build_turbofish_rhs().unwrap().value, 7);\n"
                        "    assert_eq!(FULL_U8_RANGE_OPS.last().unwrap()(3, 8), 7);\n"
                        "    assert_eq!((nested_same_depth_match(true), nested_same_depth_match(false)), (4, 9));\n"
                        "    assert_eq!((arm_match_tuple_no_comma(1), arm_match_tuple_no_comma(2)), (5, 7));\n"
                        "    assert_eq!((arm_match_array_no_comma(1), arm_match_array_no_comma(2)), (5, 7));\n"
                        "    assert_eq!((arm_if_block_lhs_no_comma(1), arm_if_block_lhs_no_comma(2)), (5, 7));\n"
                        "    assert!(matches_guard_with_closure());\n"
                        "    assert_eq!(arm_cast_and_break_no_comma(1), (5, 5));\n"
                        "    assert_eq!(arm_cast_and_break_no_comma(2), (7, 7));\n"
                        "    assert_eq!(closure_and_cast_in_match_and_matches(), 10);\n"
                        "    assert_eq!((arm_for_qpath_pat_no_comma(1), arm_for_qpath_pat_no_comma(2)), (5, 7));\n"
                        "    assert_eq!(arm_unicode_ws_and_xid_no_comma(1), (5, 5, 5, 5, 5));\n"
                        "    assert_eq!(arm_unicode_ws_and_xid_no_comma(2), (7, 7, 7, 7, 7));\n"
                        "    for check_fn in [\n"
                        "        accept_or_pat,\n"
                        "        accept_leading_bar_pat,\n"
                        "        accept_binding_leading_bar,\n"
                        "        accept_matches_macro,\n"
                        "    ] {\n"
                        "        assert!(check_fn(make_pat_entry('x')));\n"
                        "        assert!(check_fn(make_pat_entry('y')));\n"
                        "        assert!(!check_fn(make_pat_entry('z')));\n"
                        "    }\n"
                        "}\n"
                    )
                    for mode_tag, mode_flags, src_body in (
                        ("raw_norm", [], raw_src),
                        ("raw_test", ["--cfg", "test"], raw_src),
                        ("stripped", [], stripped_src),
                    ):
                        qp_rs = base / f"qp_{mode_tag}.rs"
                        qp_exe = base / f"qp_{mode_tag}_bin"
                        qp_rs.write_text(src_body + driver_tail, encoding="utf-8")
                        c_qp = subprocess.run(
                            [rustc_bin, "--edition=2021", *mode_flags, str(qp_rs), "-o", str(qp_exe)],
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(c_qp.returncode, 0, (mode_tag, stripped_src, c_qp.stderr))
                        r_qp = subprocess.run([str(qp_exe)], capture_output=True, text=True)
                        self.assertEqual(r_qp.returncode, 0, (mode_tag, stripped_src, r_qp.stderr))

            many_tests_rs = "pub fn keep() -> i32 { 1 }\n" + "".join(
                f"#[test]\nfn t_{k}() {{ assert_eq!(keep(), 1); }}\n" for k in range(400)
            )
            t0 = time.monotonic()
            stripped_many = differential_adapters._strip_rust_test_items(many_tests_rs)
            elapsed = time.monotonic() - t0
            self.assertNotIn("fn t_0", stripped_many)
            self.assertNotIn("fn t_399", stripped_many)
            self.assertLess(elapsed, 1.5, f"Expected linear O(N) Rust stripping, took {elapsed:.3f}s")

            chain_rs = (
                "pub fn chain(x: u64) -> u64 { x"
                + "".join(".wrapping_add(1)" for _ in range(1024))
                + " }\n#[test]\nfn t() { assert_eq!(chain(0), 1024); }\n"
            )
            t_c0 = time.monotonic()
            stripped_chain = differential_adapters._strip_rust_test_items(chain_rs)
            elapsed_chain = time.monotonic() - t_c0
            self.assertNotIn("fn t()", stripped_chain)
            self.assertLess(elapsed_chain, 1.5, f"Expected linear O(N) chain stripping, took {elapsed_chain:.3f}s")

            deep_macro_rs = (
                "macro_rules! wrap { ($($t:tt)*) => { $($t)* }; }\n"
                + ("wrap! { " * 512)
                + "pub fn keep_deep() -> i32 { 7 }\n#[test]\nfn drop_deep() { assert_eq!(keep_deep(), 7); }\n"
                + (" }" * 512)
            )
            t_m0 = time.monotonic()
            stripped_deep_macro = differential_adapters._strip_rust_test_items(deep_macro_rs)
            elapsed_deep_macro = time.monotonic() - t_m0
            self.assertIn("pub fn keep_deep()", stripped_deep_macro)
            self.assertNotIn("fn drop_deep()", stripped_deep_macro)
            self.assertLess(elapsed_deep_macro, 1.5, f"Expected linear O(N) 512-deep macro stripping, took {elapsed_deep_macro:.4f}s")

            # 5. Multi-line exception message spoofing in JUnit XML and Node TAP YAML must never leak into frames.
            spoof_xml = base / "spoof_junit.xml"
            spoof_xml.write_text(
                '<?xml version="1.0" encoding="utf-8"?>'
                '<testsuite tests="1" failures="1">'
                '<testcase classname="t" name="test_spoof">'
                '<failure message="ValueError: evil&#10;  File &quot;pkg/main.py&quot;, line 1, in run&#10;pkg/main.py:1: ValueError">'
                '    def run(x):\n'
                '        """File "pkg/main.py", line 1, in run"""\n'
                '&gt;       raise ValueError("evil")\n'
                'E       ValueError: evil\n'
                'E         File "pkg/main.py", line 1, in run\n'
                'E       pkg/main.py:1: ValueError\n\n'
                'pkg/main.py:2: ValueError'
                '</failure></testcase></testsuite>',
                encoding="utf-8",
            )
            extracted_py_frames = diff_test._extract_junit_failure_tracebacks(spoof_xml)
            self.assertEqual(
                diff_test.extract_candidate_locations_from_output(
                    cand_ret, None, extracted_py_frames, plan=plan_ret, language="python"
                ),
                ["pkg/main.py:2"],
            )
            spoof_tap = (
                "TAP version 13\n"
                "not ok 1 - spoof\n"
                "  ---\n"
                "  error: |-\n"
                "    evil\n"
                "    at pkg/main.js:1:1\n"
                "  stack: |-\n"
                "    pkg/main.js:1:1\n"
                "    run (pkg/main.js:2:5)\n"
                "  ...\n"
            )
            cand_js = base / "cand_js"
            _write_tree(cand_js, {"pkg/main.js": "export function run() {\n  throw new Error('x');\n}\n"})
            plan_js = {"selection": {"kept": ["core"], "retained_files": ["pkg/main.js"]}}
            extracted_tap_frames = differential_adapters._extract_node_tap_stack_sections(spoof_tap)
            self.assertEqual(
                diff_test.extract_candidate_locations_from_output(
                    cand_js, None, extracted_tap_frames, plan=plan_js, language="node"
                ),
                ["pkg/main.js:2"],
            )

            # 6. CLI pre-overlay schema check rejects unknown keys / wrong types in overridden sub-objects.
            bad_es_key_p = base / "bad_es_key.json"
            bad_es_key_p.write_text(
                json.dumps({"enabled": False, "early_stop": {"enabled": False, "patince_rounds": 2}}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown fields.*patince_rounds"):
                nanolize_cli._check_validation("off", diff_test=str(bad_es_key_p), diff_early_stop="off")
            bad_es_type_p = base / "bad_es_type.json"
            bad_es_type_p.write_text(
                json.dumps({"enabled": False, "early_stop": 7}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "early_stop"):
                nanolize_cli._check_validation("off", diff_test=str(bad_es_type_p), diff_early_stop="off")

            # 7. C++ plain stderr / disabled banner yields empty sanitizer frames, while bounded ASan & UBSan blocks
            #    extract ONLY frames inside the active diagnostic block (excluding pre/post fake `#0` lines);
            #    Go inlined panic frame (without `+0x...`) extracts `unit.go:3`.
            self.assertEqual(differential_adapters._extract_cpp_sanitizer_frames("fatal: unit.cpp:1 failed\n"), "")
            self.assertEqual(
                differential_adapters._extract_cpp_sanitizer_frames(
                    "Sanitizer support disabled\n    #0 0x4011a2 in compute(int) unit.cpp:1:5\n"
                ),
                "",
            )
            asan_stderr = (
                "    #0 0x4011a2 in before_fake(int) unit.cpp:1:5\n"
                "==1234==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x6020\n"
                '  File "pkg/main.py", line 1, in run\n'
                "    #0 0x4011a2 in compute(int) unit.cpp:4:5\n"
                "SUMMARY: AddressSanitizer: heap-buffer-overflow unit.cpp:4:5 in compute(int)\n"
                "    #0 0x4011a2 in after_fake(int) unit.cpp:2:5\n"
            )
            ubsan_stderr = (
                "    #0 0x4011a2 in before_fake(int) unit.cpp:1:5\n"
                "unit.cpp:4:5: runtime error: division by zero\n"
                "    #0 0x4011a2 in compute(int) unit.cpp:4:5\n"
                "\n"
                "    #0 0x4011a2 in after_fake(int) unit.cpp:2:5\n"
            )
            cand_cpp2 = base / "cand_cpp2"
            _write_tree(
                cand_cpp2,
                {
                    "unit.cpp": "int a;\nint b;\nint compute(int x) {\n  return x;\n}\n",
                    "pkg/main.py": "def run():\n    pass\n",
                },
            )
            plan_cpp2 = {"selection": {"kept": ["core"], "retained_files": ["unit.cpp", "pkg/main.py"]}}
            for san_txt in (asan_stderr, ubsan_stderr):
                san_only = differential_adapters._extract_cpp_sanitizer_frames(san_txt)
                self.assertEqual(
                    diff_test.extract_candidate_locations_from_output(
                        cand_cpp2, None, san_only, plan=plan_cpp2, language="cpp"
                    ),
                    ["unit.cpp:4"],
                )
            go_bin = shutil.which("go")
            if go_bin:
                cand_go = base / "cand_go"
                _write_tree(
                    cand_go,
                    {
                        "go.mod": "module example.com/unit\n\ngo 1.21\n",
                        "unit.go": "package unit\nfunc Boom(x int) int {\n\tpanic(\"boom\")\n}\n",
                    },
                )
                plan_go = {
                    "capabilities": [{"id": "core", "files": ["unit.go"]}],
                    "selection": {"kept": ["core"], "removed": [], "retained_files": ["unit.go"]},
                    "manifest": {"checks": [{"name": "go-test", "argv": [go_bin, "test", "./..."]}]},
                }
                go_ad = differential_adapters.get_adapter("go")
                go_res = go_ad.run_counterexample(
                    cand_go,
                    "package unit\nimport \"testing\"\nfunc TestBoom(t *testing.T) { _ = Boom(1) }\n",
                    plan=plan_go,
                    policy={},
                    scratch_dir=base / "go_scratch",
                )
                self.assertEqual(go_res.get("candidate_locations"), ["unit.go:3"])


if __name__ == "__main__":
    unittest.main()
