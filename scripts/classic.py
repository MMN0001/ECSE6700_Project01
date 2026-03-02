#!/usr/bin/env python3
import os
import shlex
import subprocess
from pathlib import Path

GEM5_ROOT = Path("/workspace/gem5")
PROJECT1 = Path("/workspace/Project1")

GEM5_BIN = GEM5_ROOT / "build/X86/gem5.opt"
SE_PY = GEM5_ROOT / "configs/deprecated/example/se.py"

WORKLOADS = PROJECT1 / "workloads"
RESULTS = PROJECT1 / "results"

CPU_COUNTS = [1, 2, 4]

BASE_CACHE_ARGS = [
    "--cpu-type=TimingSimpleCPU",
    "--caches",
    "--l2cache",
    "--l1i_size=32kB",
    "--l1d_size=32kB",
    "--l2_size=256kB",
    "--cacheline_size=64",
    "--maxinsts=200000000",
]

NO_L2_CACHE_ARGS = [
    "--cpu-type=TimingSimpleCPU",
    "--caches",
    "--l1i_size=32kB",
    "--l1d_size=32kB",
    "--cacheline_size=64",
    "--maxinsts=200000000",
]

LINE_SIZES = [32, 64, 128]


def check_exists(p: Path, what: str) -> None:
    if not p.exists():
        raise FileNotFoundError(f"{what} not found: {p}")


def run_cmd(cmd: list[str]) -> None:
    printable = " ".join(shlex.quote(x) for x in cmd)
    print(f"\n[RUN] {printable}\n")
    subprocess.run(cmd, check=True)


def run_gem5(
    outdir: Path,
    bench_path: Path,
    num_cpus: int,
    gem5_args: list[str],
    options: str | None = None,
) -> None:
    outdir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(GEM5_BIN),
        "-d",
        str(outdir),
        str(SE_PY),
        f"--cmd={bench_path}",
        f"--num-cpus={num_cpus}",
    ]
    if options is not None:
        cmd.append(f"--options={options}")
    cmd += gem5_args

    run_cmd(cmd)

    stats = outdir / "stats.txt"
    if not stats.exists():
        raise RuntimeError(f"Run finished but stats.txt missing: {stats}")


def _progress_bar(done: int, total: int, width: int = 30) -> str:
    if total <= 0:
        return "[??????????????????????????????]"
    filled = int(width * done / total)
    filled = max(0, min(width, filled))
    return "[" + ("#" * filled) + ("-" * (width - filled)) + "]"


def main() -> None:
    check_exists(GEM5_BIN, "gem5 binary")
    check_exists(SE_PY, "se.py script")
    check_exists(WORKLOADS, "workloads directory")

    benches = ["false_sharing", "true_sharing", "lock_contend"]
    for b in benches:
        check_exists(WORKLOADS / b, f"workload executable ({b})")

    RESULTS.mkdir(parents=True, exist_ok=True)

    plan: list[tuple[str, Path, int, list[str], str | None]] = []

    for b in benches:
        bench_path = WORKLOADS / b
        for n in CPU_COUNTS:
            outdir = RESULTS / b / "scaling_L2" / f"n{n}"
            plan.append((b, outdir, n, BASE_CACHE_ARGS, str(n)))

    for b in benches:
        bench_path = WORKLOADS / b
        for n in CPU_COUNTS:
            outdir = RESULTS / b / "scaling_noL2" / f"n{n}"
            plan.append((b, outdir, n, NO_L2_CACHE_ARGS, str(n)))

    b = "false_sharing"
    bench_path = WORKLOADS / b
    for line in LINE_SIZES:
        outdir = RESULTS / b / "lineSweep" / f"line{line}"
        args = BASE_CACHE_ARGS.copy()
        args = [a for a in args if not a.startswith("--cacheline_size=")]
        args.append(f"--cacheline_size={line}")
        plan.append((f"{b}(line={line})", outdir, 2, args, "2"))

    total = len(plan)
    for i, (label, outdir, ncpu, args, opts) in enumerate(plan, start=1):
        bar = _progress_bar(i - 1, total)
        print(f"{bar} {i-1}/{total} starting: {label}, ncpu={ncpu}, out={outdir}")
        run_gem5(outdir, WORKLOADS / label.split("(")[0], ncpu, args, options=opts)
        bar = _progress_bar(i, total)
        print(f"{bar} {i}/{total} done: {label}")

    print("\n✅ All runs finished.")
    print(f"Results saved under: {RESULTS}")


if __name__ == "__main__":
    main()