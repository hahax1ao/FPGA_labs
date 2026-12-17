#!/usr/bin/env python3
"""E15: cross_correlator automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "cross_correlator.v"
TB_FILE = LAB_DIR / "sim" / "tb_cross_correlator.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

WINDOW_N = 8
RANDOM_SEED = 202615
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[int], list[str]]:
    """Return (xs, ys, labels) with directed corner cases + 1024 random pairs."""
    directed: list[tuple[int, int, str]] = []

    # 1. Negative correlation single impulse (-10 * 5 = -50), holds 8 cycles then returns to 0
    directed.append((-10, 5, "neg_imp_0"))
    for i in range(1, 10):
        directed.append((0, 0, f"neg_imp_{i}"))

    # 2. Positive correlation single impulse (10 * 5 = +50)
    directed.append((10, 5, "pos_imp_0"))
    for i in range(1, 10):
        directed.append((0, 0, f"pos_imp_{i}"))

    # 3. Orthogonal sequence (cancels to 0 when window fills with 4x(+100) and 4x(-100))
    for i in range(8):
        y_val = 10 if (i % 2 == 0) else -10
        directed.append((10, y_val, f"ortho_{i}"))

    # 4. Max positive peak stress: 10 cycles of (-128, -128) -> peak +131072 (needs 19-bit signed)
    for i in range(10):
        directed.append((-128, -128, f"pos_peak_{i:02d}"))

    # 5. Max negative peak stress: 10 cycles of (-128, +127) -> peak -130048
    for i in range(10):
        directed.append((-128, 127, f"neg_peak_{i:02d}"))

    # 6. Decay to zero (10 cycles): verify zero DC drift
    for i in range(10):
        directed.append((0, 0, f"decay_0_{i:02d}"))

    rng = random.Random(RANDOM_SEED)
    for _ in range(NUM_RANDOM):
        directed.append((rng.randint(-128, 127), rng.randint(-128, 127), "random"))

    xs = [a for a, _, _ in directed]
    ys = [b for _, b, _ in directed]
    lbls = [c for _, _, c in directed]
    return xs, ys, lbls


def golden_model(xs: list[int], ys: list[int], n_taps: int = WINDOW_N) -> list[int]:
    """Golden 8-point sliding signed cross-correlator."""
    delay_m = [0] * n_taps
    acc = 0
    out: list[int] = []
    for x, y in zip(xs, ys):
        m_cur = x * y
        m_old = delay_m[-1]
        acc = acc + m_cur - m_old
        out.append(acc)
        delay_m = [m_cur] + delay_m[:-1]
    return out


def run_cmd(cmd: list[str], step_name: str) -> None:
    proc = subprocess.run(
        cmd,
        cwd=LAB_DIR,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"{RED}{BOLD}[FAIL]{RESET} {step_name} failed (exit code {proc.returncode}):")
        if proc.stdout.strip():
            print(proc.stdout.rstrip())
        if proc.stderr.strip():
            print(proc.stderr.rstrip())
        sys.exit(1)
    if proc.stderr.strip():
        print(f"{YELLOW}[WARN]{RESET} {step_name} warnings:")
        print(proc.stderr.rstrip())


def main() -> None:
    t0 = time.perf_counter()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    xs, ys, labels = generate_stimulus()
    expected = golden_model(xs, ys, WINDOW_N)

    STIM_FILE.write_text(
        "\n".join(f"{x} {y}" for x, y in zip(xs, ys)) + "\n",
        encoding="utf-8",
    )

    run_cmd(
        [
            "iverilog",
            "-g2012",
            "-Wall",
            "-o",
            str(VVP_FILE),
            str(RTL_FILE),
            str(TB_FILE),
        ],
        "Compile (iverilog)",
    )
    run_cmd(["vvp", str(VVP_FILE)], "Simulate (vvp)")

    if not OUT_FILE.exists():
        print(f"{RED}{BOLD}[FAIL]{RESET} Simulation did not produce {OUT_FILE}")
        sys.exit(1)

    raw_lines = [line.strip() for line in OUT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(raw_lines) != len(expected):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(expected)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    mismatches: list[tuple[int, str, int, int, int, int, str]] = []
    has_unknown = False
    parsed_actual: list[int | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        m_cur = xs[idx] * ys[idx]
        if raw.upper() == "X":
            has_unknown = True
            parsed_actual.append(None)
            mismatches.append((idx, labels[idx], xs[idx], ys[idx], m_cur, exp, "X"))
        else:
            val = int(raw)
            parsed_actual.append(val)
            if val != exp:
                mismatches.append((idx, labels[idx], xs[idx], ys[idx], m_cur, exp, str(val)))

    elapsed = time.perf_counter() - t0
    num_directed = len(xs) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E15 cross_correlator — "
            f"{len(xs)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E15 cross_correlator — "
        f"{len(mismatches)} / {len(xs)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<12} | {'x[n]':>5} | {'y[n]':>5} | {'m[n]':>7} | {'Exp R[n]':>9} | {'Act R[n]':>9}")
    print("-" * 72)
    for idx, case, x_cur, y_cur, m_cur, exp_r, act in mismatches[:12]:
        print(f"{idx:>6} | {case:<12} | {x_cur:>5d} | {y_cur:>5d} | {m_cur:>7d} | {exp_r:>9d} | {act:>9}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查 8 级有符号延迟线与 corr_out 是否完整复位与驱动。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否多打了一拍寄存器。")
        else:
            r7 = golden_model(xs, ys, 7)
            r9 = golden_model(xs, ys, 9)
            if actual_ints == r7:
                print("  - 延迟线深度少了 1 拍（实际减的是 m[n-7] 而非 m[n-8]）。")
            elif actual_ints == r9:
                print("  - 延迟线深度多了 1 拍（实际减的是 m[n-9] 而非 m[n-8]）。")
            elif any(a > 0 and e < 0 for a, e in zip(actual_ints[:10], expected[:10])):
                print("  - 检测到负乘积符号错误：请确认延迟线声明为 signed，且扩展到 19 位时采用复制符号位而非补 0。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
