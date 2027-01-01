#!/usr/bin/env python3
"""Unit tests for scripts/backend_perf_matrix.py."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import backend_perf_matrix as matrix


def evidence_record(backend: str = "ONNX_RUNTIME", device: str = "RTX 6000 Ada") -> dict:
    return {
        "schema_version": 1,
        "status": "ok",
        "backend": {"name": backend, "version": "1.28.0"},
        "hardware": {
            "device_name": device,
            "driver_version": "580.1",
            "memory_mib": 49140,
        },
        "compile": {
            "configure_seconds": 12.5,
            "build_seconds": 120.0,
            "total_seconds": 132.5,
        },
        "runtime": {
            "use_gpu": True,
            "benchmark_average_ms": 7.25,
            "single_inference_ms": 8.0,
        },
        "model": {"type": "gtr"},
    }


class ParseTests(unittest.TestCase):
    def test_parse_benchmark_uses_last_match(self) -> None:
        text = (
            "Average inference time over 2 iterations: 99.0ms\n"
            "Average inference time over 20 iterations: 7.25ms\n"
        )
        self.assertEqual(matrix.parse_benchmark_ms(text), (20, 7.25))

    def test_parse_benchmark_missing_returns_none(self) -> None:
        self.assertIsNone(matrix.parse_benchmark_ms("Inference time: 4 ms"))

    def test_parse_single_inference_uses_last_match(self) -> None:
        self.assertEqual(
            matrix.parse_single_inference_ms("Inference time: 4 ms\nInference time: 9 ms\n"),
            9.0,
        )


class RenderTests(unittest.TestCase):
    def test_render_contains_backend_hardware_and_timings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            path = root / "evidence.json"
            path.write_text(json.dumps(evidence_record()), encoding="ascii")
            content = matrix.render_evidence([path])
        self.assertIn("| `ONNX_RUNTIME` |", content)
        self.assertIn("RTX 6000 Ada (driver 580.1)", content)
        self.assertIn("132.5 s (configure 12.5 s, build 120.0 s)", content)
        self.assertIn("7.25 ms benchmark avg; 8 ms single run", content)
        self.assertIn("[evidence.json](", content)

    def test_render_handles_missing_timings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            record = evidence_record()
            record["compile"]["total_seconds"] = None
            record["runtime"]["benchmark_average_ms"] = None
            record["runtime"]["single_inference_ms"] = None
            path = root / "evidence.json"
            path.write_text(json.dumps(record), encoding="ascii")
            content = matrix.render_evidence([path])
        self.assertIn("| not measured | not measured |", content)

    def test_render_cli_writes_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "evidence.json"
            target = root / "matrix.md"
            source.write_text(json.dumps(evidence_record()), encoding="ascii")
            with redirect_stdout(io.StringIO()):
                code = matrix.main(
                    [
                        "render",
                        "--evidence",
                        str(source),
                        "--output",
                        str(target),
                    ]
                )
            self.assertEqual(code, 0)
            self.assertTrue(target.is_file())
            self.assertIn("# Backend performance", target.read_text(encoding="ascii"))


if __name__ == "__main__":
    unittest.main()
