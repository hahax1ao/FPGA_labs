#!/usr/bin/env python3
"""E24: fir8_pipe automated verification script (8-tap 16-bit 4-stage pipelined FIR)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
BASE_RTL = LAB_DIR / "rtl" / "fir8_baseline.v"
PIPE_RTL = LAB_DIR / "rtl" / "fir8_pipe.v"
TB_FILE = LAB_DIR / "sim" / "tb_fir8_pipe.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

TAPS = [3719, -9421, 17351, 29147, -14893, 22619, -7129, 5381]
NUM_TAPS = len(TAPS)
PIPE_LATENCY = 4  # 4 clock edges (3 extra pipeline cycles over baseline Latency=1)
RANDOM_SEED = 202624
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[str], int]:
    """Return (stim_samples, labels, num_directed)."""
    directed: list[tuple[str, int]] = []

    # 1. Positive unit impulse + 9 zeros (directly checks H0..H7 order & exact Latency=4)
    directed.append(("imp_pos_0", 1))
    for k in range(1, 10):
        directed.append((f"imp_pos_{k}", 0))

    # 2. Negative unit impulse + 8 zeros
    directed.append(("imp_neg_0", -1))
    for k in range(1, 9):
        directed.append((f"imp_neg_{k}", 0))

    # 3. DC step response (100 for 10 cycles -> steady state = 100 * sum(H))
    for k in range(10):
        directed.append((f"dc_step_{k}", 100))

    # 4. Sign-matched worst-case positive peak (input sign matches H_k in reverse arrival order)
    # After 8 cycles, dly[6]=x[0] aligns with H7, ..., data_in=x[7] aligns with H0
    for k in range(NUM_TAPS):
        tap_idx = NUM_TAPS - 1 - k
        val = 32767 if TAPS[tap_idx] >= 0 else -32768
        directed.append((f"peak_pos_{k}", val))

    # 5. Sign-inverted worst-case negative peak
    for k in range(NUM_TAPS):
        tap_idx = NUM_TAPS - 1 - k
        val = -32768 if TAPS[tap_idx] >= 0 else 32767
        directed.append((f"peak_neg_{k}", val))

    # 6. All-min (-32768) & alternating extreme toggles + zero recovery
    for k in range(8):
        directed.append((f"all_min_{k}", -32768))
    for k in range(8):
        directed.append((f"alt_ext_{k}", 32767 if (k % 2 == 0) else -32768))
    for k in range(4):
        directed.append((f"zero_rec_{k}", 0))

    stim = [v for _, v in directed]
    labels = [name for name, _ in directed]
    num_directed = len(stim)

    rng = random.Random(RANDOM_SEED)
    for i in range(NUM_RANDOM):
        mode = i % 4
        if mode == 0:
            v = rng.choice([-32768, -32767, -1, 0, 1, 32766, 32767])
        elif mode == 1:
            v = rng.randint(-256, 256)
        else:
            v = rng.randint(-32768, 32767)
        stim.append(v)
        labels.append(f"rnd_{i:04d}")

    # Flush pipeline tail (3 extra cycles for Latency=4)
    for k in range(PIPE_LATENCY - 1):
        stim.append(0)
        labels.append(f"flush_{k}")

    return stim, labels, num_directed


def golden_fir(stim: list[int]) -> tuple[list[int], list[int]]:
    """Return (expected_base_latency1, expected_pipe_latency4)."""
    hist = [0] * NUM_TAPS
    base_exp: list[int] = []

    for x in stim:
        hist = [x] + hist[:-1]
        y = sum(h * xk for h, xk in zip(TAPS, hist))
        base_exp.append(y)

    # 4-stage pipeline adds exactly 3 extra register stages (reset to 0) over Latency=1 baseline
    extra_dly = PIPE_LATENCY - 1
    pipe_exp = [0] * extra_dly + base_exp[:-extra_dly]
    return base_exp, pipe_exp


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

    stim, labels, num_directed = generate_stimulus()
    base_exp, pipe_exp = golden_fir(stim)

    STIM_FILE.write_text("\n".join(str(v) for v in stim) + "\n", encoding="utf-8")

    run_cmd(
        [
            "iverilog",
            "-g2012",
            "-Wall",
            "-o",
            str(VVP_FILE),
            str(BASE_RTL),
            str(PIPE_RTL),
            str(TB_FILE),
        ],
        "Compile (iverilog)",
    )
    run_cmd(["vvp", str(VVP_FILE)], "Simulate (vvp)")

    if not OUT_FILE.exists():
        print(f"{RED}{BOLD}[FAIL]{RESET} Simulation did not produce {OUT_FILE}")
        sys.exit(1)

    raw_lines = [line.strip() for line in OUT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(raw_lines) != len(stim):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(stim)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    base_mismatches = 0
    pipe_mismatches: list[tuple[int, str, int, int, str]] = []
    has_unknown = False

    for idx, (raw, b_exp, p_exp) in enumerate(zip(raw_lines, base_exp, pipe_exp)):
        parts = raw.split()
        if len(parts) != 2:
            pipe_mismatches.append((idx, labels[idx], stim[idx], p_exp, raw))
            continue

        b_str, p_str = parts
        if "X" in b_str.upper() or int(b_str) != b_exp:
            base_mismatches += 1

        if "X" in p_str.upper():
            has_unknown = True
            pipe_mismatches.append((idx, labels[idx], stim[idx], p_exp, p_str))
            continue

        p_act = int(p_str)
        if p_act != p_exp:
            pipe_mismatches.append((idx, labels[idx], stim[idx], p_exp, str(p_act)))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if base_mismatches > 0:
        print(f"{YELLOW}[WARN]{RESET} fir8_baseline had {base_mismatches} mismatches (please keep rtl/fir8_baseline.v unmodified).")

    if not pipe_mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E24 fir8_pipe — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {num_random} random/flush, "
            f"Latency=4, bit-exact with fir8_baseline) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E24 fir8_pipe — "
        f"{len(pipe_mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Label':<12} | {'data_in':>8} | {'Expected (L=4)':>16} | {'Actual':>16}")
    print("-" * 69)
    for idx, label, din, exp, act_str in pipe_mismatches[:14]:
        print(f"{idx:>6} | {label:<12} | {din:>8} | {exp:>16} | {act_str:>16}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查延迟线 dly[0:6]、Stage 1~3 流水寄存器与 data_out 在 !rst_n 时是否全部清零。")
    else:
        print("  - 观察 imp_pos_0..10 的输出位置：H0(+3719) 必须在 Cycle 3 沿后首次出现（Cycle 0/1/2 为 0），之后依次为 H1..H7。")
        print("  - 若 H0 提前或推迟出现：检查是否严格切分为 4 级流水寄存器（乘法级 -> 8->4 -> 4->2 -> 2->1 输出）。")
        print("  - 若 imp_pos 正确但 peak_pos / peak_neg / random 出错：检查各级位宽（32 -> 33 -> 34 -> 35）与显式符号扩展，避免无符号降级。")
    print("  - 运行 `make wave` 可在 GTKWave 中并排对比 base_out（Latency=1）与 pipe_out（Latency=4）。")
    sys.exit(1)


if __name__ == "__main__":
    main()
