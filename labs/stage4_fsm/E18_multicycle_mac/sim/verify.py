#!/usr/bin/env python3
"""E18: multicycle_mac automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "multicycle_mac.v"
TB_FILE = LAB_DIR / "sim" / "tb_multicycle_mac.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

WEIGHTS = [
    [12, -25, 40, -18],
    [-30, 15, -10, 50],
]
BIASES = [120, -200]
NUM_NEURONS = 2
NUM_INPUTS = 4
MAC_CYCLES = NUM_NEURONS * NUM_INPUTS  # 8 cycles

RANDOM_SEED = 202618
NUM_RANDOM_FRAMES = 128

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def add_frame(
    stim: list[tuple[int, int, int, int, int]],
    labels: list[str],
    name: str,
    xs: tuple[int, int, int, int],
    *,
    idle_after: int = 1,
    disturb_during_calc: bool = False,
    rng: random.Random | None = None,
) -> None:
    """Append 1 start cycle + 8 MAC cycles + optional idle cycles."""
    stim.append((1, xs[0], xs[1], xs[2], xs[3]))
    labels.append(f"{name}_st")
    for k in range(MAC_CYCLES):
        if disturb_during_calc and rng is not None:
            # Randomly assert spurious start and change x0..x3 while DUT is busy
            spurious_start = 1 if rng.random() < 0.35 else 0
            dx = tuple(rng.randint(-128, 127) for _ in range(4))
            stim.append((spurious_start, dx[0], dx[1], dx[2], dx[3]))
        elif disturb_during_calc:
            # Deterministic disturbance during CALC
            spurious_start = 1 if k in (0, 3, 7) else 0
            stim.append((spurious_start, -128 + k * 20, 127 - k * 15, k * 10, -k * 12))
        else:
            stim.append((0, 0, 0, 0, 0))
        labels.append(f"{name}_c{k+1}")
    for i in range(idle_after):
        stim.append((0, 0, 0, 0, 0))
        labels.append(f"{name}_id{i}")


def generate_stimulus() -> tuple[list[tuple[int, int, int, int, int]], list[str], int]:
    """Return (stim_cycles, labels, num_directed_cycles)."""
    stim: list[tuple[int, int, int, int, int]] = []
    labels: list[str] = []

    # Initial idle cycles after reset
    for i in range(2):
        stim.append((0, 11, -22, 33, -44))
        labels.append(f"init_id{i}")

    # Directed corner cases
    # Case 1: Spec example (y0 = 576, y1 = 0)
    add_frame(stim, labels, "spec", (10, -4, 5, -2), idle_after=1)
    # Case 2: Disturbance during CALC (input changes + spurious start pulses ignored)
    add_frame(stim, labels, "disturb", (20, -10, 15, 12), idle_after=0, disturb_during_calc=True)
    # Case 3: Back-to-back launch (0 idle cycles after Case 2!) -> exact zero boundary s0 = 0, s1 = 100
    add_frame(stim, labels, "b2b_zero", (-10, 0, 0, 0), idle_after=0)
    # Case 4: Back-to-back all zeros -> pure bias + ReLU (y0 = 120, y1 = 0)
    add_frame(stim, labels, "all_zero", (0, 0, 0, 0), idle_after=1)
    # Case 5: Both positive
    add_frame(stim, labels, "both_pos", (10, -100, 100, 100), idle_after=1)
    # Case 6: Both negative (both clamped to 0 by ReLU)
    add_frame(stim, labels, "both_neg", (100, 100, -100, -100), idle_after=1)
    # Case 7: All signed min (-128)
    add_frame(stim, labels, "all_min", (-128, -128, -128, -128), idle_after=0)
    # Case 8: All signed max (+127)
    add_frame(stim, labels, "all_max", (127, 127, 127, 127), idle_after=1)
    # Case 9: Alternating extreme A
    add_frame(stim, labels, "alt_a", (-128, 127, -128, 127), idle_after=0, disturb_during_calc=True)
    # Case 10: Alternating extreme B
    add_frame(stim, labels, "alt_b", (127, -128, 127, -128), idle_after=2)

    num_directed = len(stim)

    # Random regression frames
    rng = random.Random(RANDOM_SEED)
    for f in range(NUM_RANDOM_FRAMES):
        xs = (
            rng.randint(-128, 127),
            rng.randint(-128, 127),
            rng.randint(-128, 127),
            rng.randint(-128, 127),
        )
        # Frequently test back-to-back (idle_after == 0) as well as 1..3 idle cycles
        idle_after = rng.choices([0, 1, 2, 3], weights=[40, 30, 20, 10])[0]
        add_frame(
            stim,
            labels,
            f"rnd{f:03d}",
            xs,
            idle_after=idle_after,
            disturb_during_calc=True,
            rng=rng,
        )

    # Final trailing idle cycle to verify done deasserts and outputs hold
    stim.append((0, 0, 0, 0, 0))
    labels.append("tail_id")

    return stim, labels, num_directed


def compute_mac(xs: list[int]) -> tuple[int, int]:
    res = []
    for i in range(NUM_NEURONS):
        acc = BIASES[i]
        for j in range(NUM_INPUTS):
            acc += xs[j] * WEIGHTS[i][j]
        res.append(max(0, acc))
    return res[0], res[1]


def golden_model(
    stim: list[tuple[int, int, int, int, int]],
) -> list[tuple[int, int, int | None, int | None]]:
    """Cycle-accurate golden model returning (busy, done, exp_y0_or_None, exp_y1_or_None).

    While busy == 1, y0/y1 are not constrained (allows either cycle-4 or cycle-8 y0 update).
    On done == 1 and subsequent IDLE cycles, y0 and y1 must match and hold steady.
    """
    state_calc = False
    step = 0
    latched_x = [0, 0, 0, 0]
    y0 = 0
    y1 = 0
    out: list[tuple[int, int, int | None, int | None]] = []

    for start, x0, x1, x2, x3 in stim:
        done = 0
        if not state_calc:
            if start == 1:
                latched_x = [x0, x1, x2, x3]
                state_calc = True
                step = 0
                busy = 1
                out.append((busy, done, None, None))
            else:
                busy = 0
                out.append((busy, done, y0, y1))
        else:
            step += 1
            if step == MAC_CYCLES:
                y0, y1 = compute_mac(latched_x)
                state_calc = False
                busy = 0
                done = 1
                out.append((busy, done, y0, y1))
            else:
                busy = 1
                out.append((busy, done, None, None))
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

    stim, labels, num_directed = generate_stimulus()
    expected = golden_model(stim)

    STIM_FILE.write_text(
        "\n".join(f"{st} {x0} {x1} {x2} {x3}" for st, x0, x1, x2, x3 in stim) + "\n",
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

    mismatches: list[tuple[int, str, tuple[int, int, int | None, int | None], str]] = []
    has_unknown = False
    done_count = 0

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        exp_busy, exp_done, exp_y0, exp_y1 = exp
        if exp_done == 1:
            done_count += 1
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        parts = raw.split()
        if len(parts) != 4:
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        act_busy, act_done, act_y0, act_y1 = (int(p) for p in parts)
        ok = (act_busy == exp_busy) and (act_done == exp_done)
        if exp_y0 is not None and act_y0 != exp_y0:
            ok = False
        if exp_y1 is not None and act_y1 != exp_y1:
            ok = False

        if not ok:
            mismatches.append((idx, labels[idx], exp, f"{act_busy} {act_done} {act_y0} {act_y1}"))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E18 multicycle_mac — "
            f"{len(stim)} cycles / {done_count} MAC frames verified "
            f"({num_directed} directed + {num_random} random cycles) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E18 multicycle_mac — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Label':<12} | {'Exp (busy done y0 y1)':<26} | {'Act (busy done y0 y1)':<26}")
    print("-" * 78)
    for idx, label, exp, act_str in mismatches[:12]:
        eb, ed, ey0, ey1 = exp
        ey0_s = "-" if ey0 is None else str(ey0)
        ey1_s = "-" if ey1 is None else str(ey1)
        exp_s = f"{eb} {ed} {ey0_s} {ey1_s}"
        print(f"{idx:>6} | {label:<12} | {exp_s:<26} | {act_str:<26}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 state、计数器 (ni/xj/widx)、acc、x_buf、done、y0/y1 是否全部在 !rst_n 时复位。")
    else:
        print("  - 若 done 晚 1 拍或早 1 拍：确认启动沿锁存后共经历 8 个 CALC 上升沿，在第 8 拍沿后同拍拉高 done 并回到 IDLE。")
        print("  - 若 disturb 帧出错：检查是否在 start 启动沿锁存了 x0~x3，并在 CALC 期间忽略外部 start。")
        print("  - 若 b2b_zero 帧出错：检查第 8 拍沿后是否已回到 IDLE，使得下一拍即可响应新的 start。")
        print("  - 若负数结果异常：检查乘法器、偏置 B0/B1 符号扩展及 ReLU (< 0 钳零) 是否全部为 signed 运算。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
