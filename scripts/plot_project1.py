#!/usr/bin/env python3
import re
import argparse
from pathlib import Path
import matplotlib.pyplot as plt

PROJECT1 = Path("/workspace/Project1")
RESULTS = PROJECT1 / "results"

CPU_COUNTS_DEFAULT = [1, 2, 4, 8]
BENCHES_DEFAULT = ["false_sharing", "true_sharing", "lock_contend"]

STAT_LINE_RE = re.compile(r"^\s*([A-Za-z0-9_\.\:\-]+)\s+([-+eE0-9\.]+)\s*(#.*)?$")

def parse_stats(stats_path: Path) -> dict[str, float]:
    """Parse gem5 stats.txt into {stat_name: float}."""
    out = {}
    if not stats_path.exists():
        return out
    for line in stats_path.read_text(errors="ignore").splitlines():
        m = STAT_LINE_RE.match(line)
        if not m:
            continue
        k, v = m.group(1), m.group(2)
        try:
            out[k] = float(v)
        except ValueError:
            pass
    return out

def get_first_present(stats: dict[str, float], keys: list[str]) -> tuple[str, float] | tuple[None, None]:
    for k in keys:
        if k in stats:
            return k, stats[k]
    return None, None

def compute_ipc(stats: dict[str, float]) -> tuple[str, float] | tuple[None, None]:
    k, v = get_first_present(stats, [
        "system.cpu.ipc",
        "system.cpu0.ipc",  
    ])
    if k is not None:
        return k, v

    inst_k, inst = get_first_present(stats, ["simInsts", "system.cpu.numInsts"])
    cyc_k, cyc = get_first_present(stats, ["system.cpu.numCycles", "system.cpu0.numCycles"])
    if inst is not None and cyc is not None and cyc != 0:
        return f"{inst_k}/{cyc_k}", inst / cyc

    return None, None

def compute_l1d_miss_rate(stats: dict[str, float]) -> tuple[str, float] | tuple[None, None]:
    candidates = [
        "system.cpu.dcache.overallMissRate::total",
        "system.cpu.dcache.overallMissRate",
        "system.cpu.dcache.miss_rate::total",
        "system.cpu.dcache.missRate::total",
        "system.cpu.dcache.missRate",
    ]
    k, v = get_first_present(stats, candidates)
    if k is not None:
        return k, v

    miss_k, misses = get_first_present(stats, [
        "system.cpu.dcache.overallMisses::total",
        "system.cpu.dcache.overallMisses",
        "system.cpu.dcache.misses::total",
        "system.cpu.dcache.misses",
    ])
    acc_k, acc = get_first_present(stats, [
        "system.cpu.dcache.overallAccesses::total",
        "system.cpu.dcache.overallAccesses",
        "system.cpu.dcache.accesses::total",
        "system.cpu.dcache.accesses",
    ])
    if misses is not None and acc is not None and acc != 0:
        return f"{miss_k}/{acc_k}", misses / acc

    return None, None

def find_candidate_stats(stats: dict[str, float], keywords: list[str]) -> list[str]:
    keys = list(stats.keys())
    hits = []
    for k in keys:
        lk = k.lower()
        if any(kw in lk for kw in keywords):
            hits.append(k)
    return sorted(hits)

def stats_path_for(bench: str, config: str, ncpu: int) -> Path:
    return RESULTS / bench / config / f"n{ncpu}" / "stats.txt"

def stats_path_line_sweep(bench: str, line: int) -> Path:
    return RESULTS / bench / "lineSweep" / f"line{line}" / "stats.txt"

def plot_lines(x, series_dict, xlabel, ylabel, title, out_png: Path):
    plt.figure()
    for label, y in series_dict.items():
        plt.plot(x, y, marker="o", label=label)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.grid(True, linestyle="--", linewidth=0.5)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"[OK] saved: {out_png}")

def plot_two_configs_core_scaling(metric_name, benches, cpu_counts, configA, configB, metric_fn, out_dir: Path):
   
    for b in benches:
        x = []
        yA = []
        yB = []
        for n in cpu_counts:
            sA = parse_stats(stats_path_for(b, configA, n))
            sB = parse_stats(stats_path_for(b, configB, n))
            _, vA = metric_fn(sA)
            _, vB = metric_fn(sB)
            if vA is None or vB is None:
                continue
            x.append(n)
            yA.append(vA)
            yB.append(vB)

        if not x:
            print(f"[WARN] no data for {b} ({configA} vs {configB})")
            continue

        plot_lines(
            x,
            {configA: yA, configB: yB},
            xlabel="Core count",
            ylabel=metric_name,
            title=f"{b}: {metric_name} vs cores ({configA} vs {configB})",
            out_png=out_dir / f"{b}_{metric_name.replace(' ','_')}_{configA}_vs_{configB}.png",
        )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=str, default=str(RESULTS), help="results root")
    ap.add_argument("--benches", nargs="+", default=BENCHES_DEFAULT)
    ap.add_argument("--cpu-counts", nargs="+", type=int, default=CPU_COUNTS_DEFAULT)
    ap.add_argument("--traffic-stat", type=str, default=None,
                    help="Exact stats.txt key to use as coherence/traffic indicator (Classic path).")
    ap.add_argument("--traffic-regex", type=str, default=None,
                help="Regex over stats keys; sum all matched values as traffic indicator.")
    ap.add_argument("--list-traffic-candidates", action="store_true",
                    help="List candidate traffic-related stats from one sample run and exit.")
    ap.add_argument("--sample-bench", type=str, default="false_sharing")
    ap.add_argument("--sample-config", type=str, default="scaling_L2")
    ap.add_argument("--sample-ncpu", type=int, default=4)
    args = ap.parse_args()


    out_dir = RESULTS / "_plots"

    if args.list_traffic_candidates:
        sp = stats_path_for(args.sample_bench, args.sample_config, args.sample_ncpu)
        stats = parse_stats(sp)
        if not stats:
            raise RuntimeError(f"Cannot read stats from {sp}")
        keywords = ["inv", "invalidate", "snoop", "coher", "probe", "writeback", "wb", "upgrade", "shared", "mshr"]
        hits = find_candidate_stats(stats, keywords)
        print(f"Sample stats: {sp}")
        print("\nPossible traffic/coherence-related counters (keyword filtered):")
        for k in hits[:200]:
            print("  ", k)
        print(f"\nTotal hits: {len(hits)} (showing up to 200)")
        return

    x = args.cpu_counts
    ipc_series = {}
    ipc_stat_used = {}
    for b in args.benches:
        y = []
        used = None
        for n in x:
            s = parse_stats(stats_path_for(b, "scaling_L2", n))
            k, v = compute_ipc(s)
            if v is None:
                y.append(float("nan"))
            else:
                used = used or k
                y.append(v)
        ipc_series[b] = y
        ipc_stat_used[b] = used

    plot_lines(
        x,
        ipc_series,
        xlabel="Core count",
        ylabel="IPC",
        title="IPC vs core count (scaling_L2)",
        out_png=out_dir / "required_ipc_vs_cores.png",
    )
    print("[INFO] IPC stat used (per bench):", ipc_stat_used)

    if args.traffic_stat is None and args.traffic_regex is None:
        print("\n[NEED] Provide either --traffic-stat or --traffic-regex.")
        print(r'Example: --traffic-regex "^system\.cpu\d+\.dcache\.writebacks::total$"')
    else:
        traffic_series = {}

        for b in args.benches:
            y = []
            for n in x:
                s = parse_stats(stats_path_for(b, "scaling_L2", n))

                if args.traffic_stat:
                    y.append(s.get(args.traffic_stat, float("nan")))
                else:
                    rgx = re.compile(args.traffic_regex)
                    total = 0.0
                    for k, v in s.items():
                        if rgx.match(k):
                            total += v
                    y.append(total)

            traffic_series[b] = y

        plot_lines(
            x,
            traffic_series,
            xlabel="Core count",
            ylabel="Total D$ writebacks (sum over cores)",
            title="Traffic indicator (writebacks) vs core count",
            out_png=out_dir / "traffic_vs_cores.png",
        )

    line_sizes = [32, 64, 128]
    sweep_ipc = []
    used = None
    for line in line_sizes:
        s = parse_stats(stats_path_line_sweep("false_sharing", line))
        k, v = compute_ipc(s)
        used = used or k
        sweep_ipc.append(v if v is not None else float("nan"))

    plot_lines(
        line_sizes,
        {"false_sharing (ncpu=2)": sweep_ipc},
        xlabel="Cache line size (B)",
        ylabel="IPC",
        title=f"Sensitivity sweep: IPC vs line size (stat={used})",
        out_png=out_dir / "sweep_ipc_vs_linesize_false_sharing.png",
    )

    plot_two_configs_core_scaling(
        metric_name="IPC",
        benches=args.benches,
        cpu_counts=args.cpu_counts,
        configA="scaling_L2",
        configB="scaling_noL2",
        metric_fn=compute_ipc,
        out_dir=out_dir,
    )


    l1_series = {}
    l1_used = {}
    for b in args.benches:
        y = []
        used = None
        for n in x:
            s = parse_stats(stats_path_for(b, "scaling_L2", n))
            k, v = compute_l1d_miss_rate(s)
            if v is None:
                y.append(float("nan"))
            else:
                used = used or k
                y.append(v)
        l1_series[b] = y
        l1_used[b] = used

    plot_lines(
        x,
        l1_series,
        xlabel="Core count",
        ylabel="L1D miss rate",
        title="L1D miss rate vs core count (scaling_L2) [optional but recommended]",
        out_png=out_dir / "optional_l1d_missrate_vs_cores.png",
    )
    print("[INFO] L1D miss stat used (per bench):", l1_used)

if __name__ == "__main__":
    main()