#!/usr/bin/env python3
"""Measure and report per-backend compile time and runtime inference time.

The measurement is deliberately split into two clocks:

* compile time: a fresh CMake configure plus Release build of
  ``neuriplo-infer`` with ``-DDEFAULT_BACKEND=<BACKEND>`` (ccache disabled);
* runtime inference time: the same binary run on one still image with
  ``--benchmark --iterations=N`` and the stage timings from
  ``data/output/run_report.json``.

The result is one JSON evidence record per backend and hardware/GPU. Use the
``render`` subcommand to turn evidence records into the Markdown matrix.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
BENCHMARK_RE = re.compile(
    r"Average inference time over (\d+) iterations: ([0-9]+(?:\.[0-9]+)?)ms"
)
SINGLE_INFERENCE_RE = re.compile(r"Inference time: ([0-9]+) ms")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_optional(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def command_output(command: list[str]) -> str | None:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def git_commit(repo: Path) -> str | None:
    return command_output(["git", "-C", str(repo), "rev-parse", "HEAD"])


def detect_hardware() -> dict[str, Any]:
    cpu_model = platform.processor() or ""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                _, _, value = line.partition(":")
                if value.strip():
                    cpu_model = value.strip()
                break

    gpus: list[dict[str, Any]] = []
    nvidia_smi = (
        "nvidia-smi --query-gpu=name,driver_version,memory.total "
        "--format=csv,noheader,nounits"
    )
    output = command_output(["bash", "-lc", nvidia_smi])
    if output:
        for line in output.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) < 3:
                continue
            memory_mib: int | None = None
            try:
                memory_mib = int(float(parts[2]))
            except ValueError:
                memory_mib = None
            gpus.append(
                {
                    "device_name": parts[0],
                    "driver_version": parts[1],
                    "memory_mib": memory_mib,
                }
            )

    os_release = "/etc/os-release"
    os_name = platform.platform()
    if Path(os_release).is_file():
        for line in Path(os_release).read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip().strip('"')
                break

    primary = gpus[0] if gpus else {
        "device_name": cpu_model or platform.machine(),
        "driver_version": None,
        "memory_mib": None,
    }
    return {
        "device_name": primary["device_name"],
        "driver_version": primary["driver_version"],
        "memory_mib": primary["memory_mib"],
        "cpu_model": cpu_model,
        "cpu_count": os.cpu_count(),
        "os": os_name,
        "gpus": gpus,
    }


def parse_benchmark_ms(log_text: str) -> tuple[int, float] | None:
    matches = BENCHMARK_RE.findall(log_text)
    if not matches:
        return None
    iterations, average = matches[-1]
    return int(iterations), float(average)


def parse_single_inference_ms(log_text: str) -> float | None:
    matches = SINGLE_INFERENCE_RE.findall(log_text)
    if not matches:
        return None
    return float(matches[-1])


def run_timed(
    command: list[str],
    cwd: Path,
    log_path: Path,
    timeout: int | None = None,
    env: dict[str, str] | None = None,
) -> tuple[int, float, str]:
    started = time.monotonic()
    try:
        result = subprocess.run(
            command,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
        exit_code = result.returncode
        output = result.stdout + result.stderr
    except subprocess.TimeoutExpired as expired:
        exit_code = 124
        output = (expired.stdout or "") + (expired.stderr or "")
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
    elapsed = time.monotonic() - started
    log_path.write_text(output, encoding="utf-8")
    return exit_code, elapsed, output


def read_run_report(work_dir: Path) -> dict[str, Any] | None:
    report_path = work_dir / "data" / "output" / "run_report.json"
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def measure(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    build_dir = args.build_dir.resolve()
    output_path = args.output.resolve()
    weights = args.weights.resolve()
    image = args.image.resolve()

    for label, path in (("repo", repo), ("weights", weights), ("image", image)):
        if not path.exists():
            print(f"error: {label} not found: {path}", file=sys.stderr)
            return 2
    if args.labels is not None:
        args.labels = args.labels.resolve()
        if not args.labels.is_file():
            print(f"error: labels not found: {args.labels}", file=sys.stderr)
            return 2

    output_path.parent.mkdir(parents=True, exist_ok=True)
    log_dir = (args.logs_dir.resolve() if args.logs_dir else
               build_dir.parent / (output_path.stem + "-logs"))
    log_dir.mkdir(parents=True, exist_ok=True)

    if not args.skip_build and build_dir.exists():
        print(
            f"error: build directory already exists (use a fresh path): {build_dir}",
            file=sys.stderr,
        )
        return 2
    if args.skip_build and not (build_dir / "app" / "neuriplo-infer").is_file():
        print(f"error: no built binary under {build_dir}", file=sys.stderr)
        return 2

    hardware = detect_hardware()
    if args.hardware_json is not None:
        hardware.update(json.loads(args.hardware_json.resolve().read_text(encoding="utf-8")))

    evidence: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now(),
        "backend": {
            "name": args.backend,
            "version": args.backend_version,
        },
        "infer": {
            "version": read_optional(repo / "VERSION"),
            "commit": git_commit(repo),
        },
        "hardware": hardware,
        "model": {
            "type": args.model_type,
            "weights": str(weights),
            "weights_sha256": sha256_file(weights),
            "image": str(image),
            "image_sha256": sha256_file(image),
            "labels": str(args.labels) if args.labels else None,
            "input_sizes": args.input_sizes,
        },
        "compile": {
            "skipped": bool(args.skip_build),
            "build_type": "Release",
            "jobs": args.jobs or os.cpu_count() or 1,
            "configure_exit_code": None,
            "build_exit_code": None,
            "configure_seconds": None,
            "build_seconds": None,
            "total_seconds": None,
            "cmake_args": [],
        },
        "runtime": {
            "use_gpu": args.use_gpu,
            "iterations": args.iterations,
            "exit_code": None,
            "benchmark_average_ms": None,
            "single_inference_ms": None,
            "stages_ms": None,
            "wall_time_ms": None,
            "throughput_per_second": None,
            "command": [],
        },
        "status": "failed",
    }

    if not args.skip_build:
        generator = ["-G", "Ninja"] if shutil.which("ninja") else []
        cmake_args = [
            "cmake",
            "-S",
            str(repo),
            "-B",
            str(build_dir),
            *generator,
            "-DCMAKE_BUILD_TYPE=Release",
            f"-DDEFAULT_BACKEND={args.backend}",
            "-DENABLE_APP_TESTS=OFF",
            "-DNEURIPLO_INFER_ENABLE_KSERVE=OFF",
            "-DNEURIPLO_INFER_ENABLE_GRPC=OFF",
            "-DENABLE_CCACHE=OFF",
            *args.cmake_arg,
        ]
        evidence["compile"]["cmake_args"] = cmake_args
        env = os.environ.copy()
        env["CCACHE_DISABLE"] = "1"
        exit_code, seconds, _ = run_timed(
            cmake_args, cwd=repo, log_path=log_dir / "configure.log", env=env
        )
        evidence["compile"]["configure_exit_code"] = exit_code
        evidence["compile"]["configure_seconds"] = round(seconds, 3)
        if exit_code != 0:
            write_json(output_path, evidence)
            print(f"configure failed (exit {exit_code}): {log_dir / 'configure.log'}", file=sys.stderr)
            return 1
        build_command = [
            "cmake",
            "--build",
            str(build_dir),
            "--config",
            "Release",
            "--parallel",
            str(evidence["compile"]["jobs"]),
        ]
        exit_code, seconds, _ = run_timed(
            build_command, cwd=repo, log_path=log_dir / "build.log", env=env
        )
        evidence["compile"]["build_exit_code"] = exit_code
        evidence["compile"]["build_seconds"] = round(seconds, 3)
        evidence["compile"]["total_seconds"] = round(
            evidence["compile"]["configure_seconds"] + seconds, 3
        )
        if exit_code != 0:
            write_json(output_path, evidence)
            print(f"build failed (exit {exit_code}): {log_dir / 'build.log'}", file=sys.stderr)
            return 1

    binary = build_dir / "app" / "neuriplo-infer"
    if not binary.is_file():
        write_json(output_path, evidence)
        print(f"error: built binary not found: {binary}", file=sys.stderr)
        return 1

    work_dir = log_dir / "run"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)
    command = [
        str(binary),
        f"--type={args.model_type}",
        f"--weights={weights}",
        f"--source={image}",
        "--no_display=true",
        "--no_gif=true",
        f"--use-gpu={'true' if args.use_gpu else 'false'}",
        "--benchmark=true",
        f"--iterations={args.iterations}",
    ]
    if args.labels is not None:
        command.append(f"--labels={args.labels}")
    if args.input_sizes:
        command.append(f"--input_sizes={args.input_sizes}")
    for extra in args.run_arg:
        command.append(extra)
    evidence["runtime"]["command"] = command

    exit_code, seconds, output = run_timed(
        command,
        cwd=work_dir,
        log_path=log_dir / "run.log",
        timeout=args.timeout,
    )
    evidence["runtime"]["exit_code"] = exit_code
    benchmark = parse_benchmark_ms(output)
    if benchmark is not None:
        _, evidence["runtime"]["benchmark_average_ms"] = benchmark
    evidence["runtime"]["single_inference_ms"] = parse_single_inference_ms(output)
    report = read_run_report(work_dir)
    if isinstance(report, dict):
        metrics = report.get("metrics")
        if isinstance(metrics, dict):
            evidence["runtime"]["stages_ms"] = metrics.get("stages_ms")
            evidence["runtime"]["wall_time_ms"] = metrics.get("wall_time_ms")
            evidence["runtime"]["throughput_per_second"] = metrics.get(
                "throughput_per_second"
            )

    if exit_code != 0:
        write_json(output_path, evidence)
        print(f"inference failed (exit {exit_code}): {log_dir / 'run.log'}", file=sys.stderr)
        return 1
    if evidence["runtime"]["benchmark_average_ms"] is None:
        evidence["status"] = "missing_benchmark"
        write_json(output_path, evidence)
        print(f"error: benchmark average not found in output: {log_dir / 'run.log'}", file=sys.stderr)
        return 1

    evidence["status"] = "ok"
    write_json(output_path, evidence)
    compile_text = (
        "skipped"
        if evidence["compile"]["skipped"]
        else f"{evidence['compile']['total_seconds']}s"
    )
    print(
        f"{args.backend} on {evidence['hardware']['device_name']}: "
        f"compile={compile_text} "
        f"inference={evidence['runtime']['benchmark_average_ms']}ms "
        f"evidence={output_path}"
    )
    return 0


def write_json(path: Path, document: dict[str, Any]) -> None:
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="ascii")


def format_seconds(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "not measured"
    return f"{value:.1f} s"


def format_ms(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "not measured"
    return f"{value:g} ms"


def render_evidence(paths: list[Path]) -> str:
    records: list[dict[str, Any]] = []
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        records.append(record | {"_evidence": str(path)})

    def sort_key(record: dict[str, Any]) -> tuple[str, str]:
        return (
            str(record.get("backend", {}).get("name", "")),
            str(record.get("hardware", {}).get("device_name", "")),
        )

    lines = [
        "# Backend performance",
        "",
        "Compile time is a fresh Release configure plus build of",
        "`neuriplo-infer` with `-DDEFAULT_BACKEND=<backend>` and ccache disabled.",
        "Inference time is the runtime `--benchmark` average over a still image;",
        "the single-run stage timing is from `data/output/run_report.json`.",
        "This file is generated from evidence JSON records by",
        "`scripts/backend_perf_matrix.py render`.",
        "",
        "| Backend | Hardware / GPU | Compile time | Inference time | Model | Evidence |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for record in sorted(records, key=sort_key):
        backend = record.get("backend", {})
        hardware = record.get("hardware", {})
        compile_info = record.get("compile", {})
        runtime = record.get("runtime", {})
        model = record.get("model", {})
        device = hardware.get("device_name", "unknown")
        driver = hardware.get("driver_version")
        if driver:
            device = f"{device} (driver {driver})"
        compile_cell = format_seconds(compile_info.get("total_seconds"))
        if isinstance(compile_info.get("total_seconds"), (int, float)):
            compile_cell += (
                f" (configure {format_seconds(compile_info.get('configure_seconds'))}, "
                f"build {format_seconds(compile_info.get('build_seconds'))})"
            )
        benchmark_ms = runtime.get("benchmark_average_ms")
        single_ms = runtime.get("single_inference_ms")
        inference_cell = format_ms(benchmark_ms)
        if benchmark_ms is not None and single_ms is not None:
            inference_cell += f" benchmark avg; {format_ms(single_ms)} single run"
        model_cell = f"`{model.get('type', '?')}`"
        if runtime.get("use_gpu"):
            model_cell += " (GPU)"
        evidence_path = Path(str(record.get("_evidence", "")))
        evidence_rel = os.path.relpath(evidence_path, Path(__file__).resolve().parents[1] / "docs")
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{backend.get('name', '?')}`",
                    device,
                    compile_cell,
                    inference_cell,
                    model_cell,
                    f"[{evidence_path.name}]({evidence_rel})",
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def render(args: argparse.Namespace) -> int:
    paths = [path.resolve() for path in args.evidence]
    if not paths:
        print("error: no evidence files given", file=sys.stderr)
        return 2
    for path in paths:
        if not path.is_file():
            print(f"error: evidence file not found: {path}", file=sys.stderr)
            return 2
    content = render_evidence(paths)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="ascii")
        print(f"wrote {args.output}")
    else:
        print(content)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    measure_parser = subparsers.add_parser("measure", help="measure one backend on this machine")
    measure_parser.add_argument("--backend", required=True)
    measure_parser.add_argument("--backend-version", default=None)
    measure_parser.add_argument("--model-type", required=True)
    measure_parser.add_argument("--weights", type=Path, required=True)
    measure_parser.add_argument("--image", type=Path, required=True)
    measure_parser.add_argument("--labels", type=Path, default=None)
    measure_parser.add_argument("--input-sizes", default=None)
    measure_parser.add_argument("--use-gpu", action="store_true")
    measure_parser.add_argument("--iterations", type=int, default=10)
    measure_parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    measure_parser.add_argument("--build-dir", type=Path, required=True)
    measure_parser.add_argument("--output", type=Path, required=True)
    measure_parser.add_argument("--logs-dir", type=Path, default=None)
    measure_parser.add_argument("--cmake-arg", action="append", default=[])
    measure_parser.add_argument("--run-arg", action="append", default=[])
    measure_parser.add_argument("--hardware-json", type=Path, default=None)
    measure_parser.add_argument("--jobs", type=int, default=None)
    measure_parser.add_argument("--timeout", type=int, default=900)
    measure_parser.add_argument("--skip-build", action="store_true")
    measure_parser.set_defaults(func=measure)

    render_parser = subparsers.add_parser("render", help="render evidence as Markdown")
    render_parser.add_argument("--evidence", type=Path, nargs="+", required=True)
    render_parser.add_argument("--output", type=Path)
    render_parser.set_defaults(func=render)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "measure" and args.iterations < 1:
        parser.error("--iterations must be at least 1")
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
