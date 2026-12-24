#!/usr/bin/env python3
"""E24: Vivado OOC synthesis runner and timing/resource report dashboard."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
TCL_FILE = LAB_DIR / "synth" / "synth_ooc.tcl"
DEFAULT_PART = "xc7z020clg400-2"

TARGETS = {
    "base": ("fir8_baseline", LAB_DIR / "rtl" / "fir8_baseline.v", 1),
    "pipe": ("fir8_pipe", LAB_DIR / "rtl" / "fir8_pipe.v", 4),
}

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def find_vivado() -> str:
    env_v = os.environ.get("VIVADO", "").strip()
    if env_v and Path(env_v).exists():
        return env_v
    which_v = shutil.which("vivado") or shutil.which("vivado.bat")
    if which_v:
        return which_v
    candidates = [
        r"D:\FPGA\AMD\Vivado\2023.1\bin\vivado.bat",
        r"C:\Xilinx\Vivado\2023.1\bin\vivado.bat",
        r"D:\Xilinx\Vivado\2023.1\bin\vivado.bat",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    print(f"{RED}{BOLD}[ERROR]{RESET} Cannot find vivado executable. Set VIVADO=/path/to/vivado.bat.")
    sys.exit(1)


def parse_reports(out_dir: Path, top_name: str, period_ns: float, latency: int, elapsed: float) -> dict:
    ts_text = (out_dir / "timing_summary.rpt").read_text(encoding="utf-8", errors="replace")
    tp_text = (out_dir / "timing_paths.rpt").read_text(encoding="utf-8", errors="replace")
    ut_text = (out_dir / "utilization.rpt").read_text(encoding="utf-8", errors="replace")
    log_text = (out_dir / "vivado_console.log").read_text(encoding="utf-8", errors="replace")

    wns = tns = whs = None
    fail_ep = total_ep = None

    # Parse Design Timing Summary row
    m = re.search(
        r"WNS\(ns\)\s+TNS\(ns\).*?\n\s*-+.*?\n\s*([-\d.NA]+)\s+([-\d.NA]+)\s+(\d+)\s+(\d+)\s+([-\d.NA]+)",
        ts_text,
        re.S,
    )
    if m:
        wns = None if "NA" in m.group(1) else float(m.group(1))
        tns = None if "NA" in m.group(2) else float(m.group(2))
        fail_ep = int(m.group(3))
        total_ep = int(m.group(4))
        whs = None if "NA" in m.group(5) else float(m.group(5))

    # Parse worst path details
    data_delay = logic_delay = route_delay = None
    logic_levels = None
    logic_breakdown = ""
    src_pin = dst_pin = ""

    m_src = re.search(r"Source:\s+(\S+)", tp_text)
    m_dst = re.search(r"Destination:\s+(\S+)", tp_text)
    if m_src:
        src_pin = m_src.group(1)
    if m_dst:
        dst_pin = m_dst.group(1)

    m_dp = re.search(
        r"Data Path Delay:\s+([\d.]+)ns\s+\(logic\s+([\d.]+)ns.*?route\s+([\d.]+)ns",
        tp_text,
    )
    if m_dp:
        data_delay = float(m_dp.group(1))
        logic_delay = float(m_dp.group(2))
        route_delay = float(m_dp.group(3))

    m_ll = re.search(r"Logic Levels:\s+(\d+)(?:\s+\(([^)]+)\))?", tp_text)
    if m_ll:
        logic_levels = int(m_ll.group(1))
        logic_breakdown = m_ll.group(2) or ""

    # Parse utilization
    def get_util(label: str) -> int:
        pat = rf"\|\s*{re.escape(label)}\s*\|\s*(\d+)\s*\|"
        mm = re.search(pat, ut_text)
        return int(mm.group(1)) if mm else 0

    luts = get_util("Slice LUTs*")
    ffs = get_util("Register as Flip Flop")
    latches = get_util("Register as Latch")
    dsps = get_util("DSPs")
    carry4 = get_util("CARRY4")

    # Parse DSP Final Report for MREG/PREG absorption
    dsp_mreg = 0
    dsp_preg = 0
    dsp_block = re.search(
        r"DSP Final Report.*?\n\+[+-]+\+\s*\n\|.*?\n\+[+-]+\+\s*\n(.*?)\n\+[+-]+\+",
        log_text,
        re.S,
    )
    if dsp_block:
        for line in dsp_block.group(1).splitlines():
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) >= 14:
                if cols[-2] not in ("0", "-", ""):
                    dsp_mreg += 1
                if cols[-1] not in ("0", "-", ""):
                    dsp_preg += 1

    fmax = None
    if wns is not None and (period_ns - wns) > 0:
        fmax = 1000.0 / (period_ns - wns)

    return {
        "top": top_name,
        "part": DEFAULT_PART,
        "period_ns": period_ns,
        "target_mhz": 1000.0 / period_ns,
        "latency": latency,
        "wns": wns,
        "tns": tns,
        "fail_ep": fail_ep,
        "total_ep": total_ep,
        "whs": whs,
        "fmax_mhz": fmax,
        "data_delay_ns": data_delay,
        "logic_delay_ns": logic_delay,
        "route_delay_ns": route_delay,
        "logic_levels": logic_levels,
        "logic_breakdown": logic_breakdown,
        "src_pin": src_pin,
        "dst_pin": dst_pin,
        "luts": luts,
        "ffs": ffs,
        "latches": latches,
        "carry4": carry4,
        "dsps": dsps,
        "dsp_mreg": dsp_mreg,
        "dsp_preg": dsp_preg,
        "elapsed_s": round(elapsed, 1),
    }


def print_single_summary(info: dict, out_dir: Path) -> None:
    met = info["wns"] is not None and info["wns"] >= 0.0 and (info["fail_ep"] or 0) == 0
    status_str = f"{GREEN}{BOLD}[TIMING MET]{RESET}" if met else f"{RED}{BOLD}[TIMING VIOLATED]{RESET}"
    wns_str = "N/A" if info["wns"] is None else f"{info['wns']:+.3f} ns"
    whs_str = "N/A" if info["whs"] is None else f"{info['whs']:+.3f} ns"
    fmax_str = "N/A" if info["fmax_mhz"] is None else f"{info['fmax_mhz']:.1f} MHz"

    print(f"\n{status_str} {BOLD}{info['top']}{RESET} @ {info['target_mhz']:.1f} MHz ({info['period_ns']:.3f} ns) on {info['part']}  [{info['elapsed_s']}s]")
    print("-" * 76)
    print(f"  Timing   : WNS = {wns_str}  |  WHS = {whs_str}  |  Failing = {info['fail_ep']}/{info['total_ep']}  |  Est. fmax = {BOLD}{fmax_str}{RESET}")
    if info["data_delay_ns"] is not None:
        print(
            f"  CritPath : Data Delay = {info['data_delay_ns']:.3f} ns "
            f"(Logic {info['logic_delay_ns']:.3f} ns + Route {info['route_delay_ns']:.3f} ns)  |  "
            f"Levels = {info['logic_levels']} ({info['logic_breakdown']})"
        )
        print(f"             {info['src_pin']}  -->  {info['dst_pin']}")
    print(
        f"  Resource : DSP48E1 = {info['dsps']} (MREG={info['dsp_mreg']}, PREG={info['dsp_preg']})  |  "
        f"LUT = {info['luts']}  |  FF = {info['ffs']}  |  CARRY4 = {info['carry4']}  |  Latch = {info['latches']}"
    )
    print(f"  Reports  : {out_dir / 'timing_summary.rpt'}")
    print(f"             {out_dir / 'timing_paths.rpt'}")
    print(f"             {out_dir / 'utilization.rpt'}")


def print_comparison(base: dict, pipe: dict) -> None:
    print(f"\n{CYAN}{BOLD}=== Before vs After Comparison ({pipe['part']} @ {pipe['target_mhz']:.1f} MHz) ==={RESET}")
    print(f"{'Metric':<24} | {'fir8_baseline (Before)':>22} | {'fir8_pipe (After)':>22}")
    print("-" * 74)

    def fmt_opt(val, fmt: str) -> str:
        return "N/A" if val is None else fmt.format(val)

    rows = [
        ("Latency (cycles)", f"{base['latency']}", f"{pipe['latency']}"),
        ("Throughput (smp/clk)", "1", "1"),
        ("WNS (ns)", fmt_opt(base["wns"], "{:+.3f}"), fmt_opt(pipe["wns"], "{:+.3f}")),
        ("Failing Endpoints", f"{base['fail_ep']} / {base['total_ep']}", f"{pipe['fail_ep']} / {pipe['total_ep']}"),
        ("Est. fmax (MHz)", fmt_opt(base["fmax_mhz"], "{:.1f}"), fmt_opt(pipe["fmax_mhz"], "{:.1f}")),
        ("Data Path Delay (ns)", fmt_opt(base["data_delay_ns"], "{:.3f}"), fmt_opt(pipe["data_delay_ns"], "{:.3f}")),
        ("Logic Levels", str(base["logic_levels"]), str(pipe["logic_levels"])),
        ("DSP48E1 (MREG/PREG)", f"{base['dsps']} ({base['dsp_mreg']}/{base['dsp_preg']})", f"{pipe['dsps']} ({pipe['dsp_mreg']}/{pipe['dsp_preg']})"),
        ("Slice LUTs", str(base["luts"]), str(pipe["luts"])),
        ("Slice Registers (FF)", str(base["ffs"]), str(pipe["ffs"])),
        ("CARRY4", str(base["carry4"]), str(pipe["carry4"])),
    ]
    for name, b_val, p_val in rows:
        print(f"{name:<24} | {b_val:>22} | {p_val:>22}")


def run_one(mode: str, period_ns: float, vivado_bin: str) -> dict:
    top_name, rtl_file, latency = TARGETS[mode]
    out_dir = BUILD_DIR / f"vivado_{mode}"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"{CYAN}[Vivado OOC]{RESET} Synthesizing {BOLD}{top_name}{RESET} ({rtl_file.name}) @ {1000.0/period_ns:.1f} MHz ({period_ns:.3f} ns)...")
    t0 = time.perf_counter()

    cmd = [
        vivado_bin,
        "-mode", "batch",
        "-nojournal",
        "-nolog",
        "-source", TCL_FILE.as_posix(),
        "-tclargs",
        top_name,
        rtl_file.as_posix(),
        f"{period_ns:.3f}",
        out_dir.as_posix(),
        DEFAULT_PART,
    ]

    proc = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True)
    elapsed = time.perf_counter() - t0

    log_file = out_dir / "vivado_console.log"
    log_file.write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")

    if proc.returncode != 0:
        print(f"{RED}{BOLD}[ERROR]{RESET} Vivado synthesis failed for {top_name} (exit code {proc.returncode}).")
        print(f"See full log: {log_file}")
        for line in (proc.stdout + "\n" + proc.stderr).splitlines():
            if line.lstrip().startswith("ERROR:"):
                print(f"  {RED}{line.strip()}{RESET}")
        sys.exit(1)

    info = parse_reports(out_dir, top_name, period_ns, latency, elapsed)
    (out_dir / "summary.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print_single_summary(info, out_dir)
    return info


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("base", "pipe", "both"):
        print("Usage: python synth/run_vivado.py <base|pipe|both> [period_ns=8.0]")
        sys.exit(1)

    mode = sys.argv[1]
    period_ns = float(sys.argv[2]) if len(sys.argv) >= 3 else 8.0
    vivado_bin = find_vivado()

    if mode == "both":
        base_info = run_one("base", period_ns, vivado_bin)
        pipe_info = run_one("pipe", period_ns, vivado_bin)
        print_comparison(base_info, pipe_info)
    else:
        info = run_one(mode, period_ns, vivado_bin)
        other = "pipe" if mode == "base" else "base"
        other_json = BUILD_DIR / f"vivado_{other}" / "summary.json"
        if other_json.exists():
            other_info = json.loads(other_json.read_text(encoding="utf-8"))
            if abs(other_info.get("period_ns", -1) - period_ns) < 1e-6:
                if mode == "pipe":
                    print_comparison(other_info, info)
                else:
                    print_comparison(info, other_info)


if __name__ == "__main__":
    main()
