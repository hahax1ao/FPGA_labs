#!/usr/bin/env python3
"""E19: multistage_feature automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "multistage_feature.v"
TB_FILE = LAB_DIR / "sim" / "tb_multistage_feature.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

BLOCK_LEN = 8
BACKEND_LATENCY = 4  # S_MUL_I -> S_MUL_Q -> S_MUL_IQ -> S_OUT
RANDOM_SEED = 202619
NUM_RANDOM_BLOCKS = 160

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def add_block(
    stim: list[tuple[int, int]],
    labels: list[str],
    name: str,
    samples: list[tuple[int, int]],
) -> None:
    assert len(samples) == BLOCK_LEN
    for idx, (vi, vq) in enumerate(samples):
        stim.append((vi, vq))
        labels.append(f"{name}[{idx}]")


def generate_stimulus() -> tuple[list[tuple[int, int]], list[str], int]:
    """Return (stim_cycles, labels, num_directed_cycles)."""
    stim: list[tuple[int, int]] = []
    labels: list[str] = []

    # Directed corner blocks (12 blocks = 96 cycles)
    # 1. Spec Block 0: I = +24, Q = -16 -> pwr=832, diff=320, cross=-384
    add_block(stim, labels, "spec0", [(3, -2)] * 8)
    # 2. Spec Block 1: I = -8, Q = +16 -> pwr=320, diff=-192, cross=-128
    add_block(stim, labels, "spec1", [(-1, 2)] * 8)
    # 3. All zeros
    add_block(stim, labels, "zeros", [(0, 0)] * 8)
    # 4. Pure I max positive: I = +1016, Q = 0
    add_block(stim, labels, "pos_i", [(127, 0)] * 8)
    # 5. Pure Q min negative: I = 0, Q = -1024 -> diff = -1048576 (-2^20)
    add_block(stim, labels, "min_q", [(0, -128)] * 8)
    # 6. Pure I min negative: I = -1024, Q = 0 -> diff = +1048576 (+2^20)
    add_block(stim, labels, "min_i", [(-128, 0)] * 8)
    # 7. Both signed min: I = -1024, Q = -1024 -> pwr = 2097152 (2^21!), cross = +1048576 (2^20!)
    add_block(stim, labels, "both_min", [(-128, -128)] * 8)
    # 8. Both signed max: I = +1016, Q = +1016
    add_block(stim, labels, "both_max", [(127, 127)] * 8)
    # 9. Opposite extreme A: I = -1024, Q = +1016 -> negative cross, positive diff
    add_block(stim, labels, "opp_a", [(-128, 127)] * 8)
    # 10. Opposite extreme B: I = +1016, Q = -1024 -> negative cross, negative diff
    add_block(stim, labels, "opp_b", [(127, -128)] * 8)
    # 11. Last-sample-only impulse (catches dropping sample 7 at window snapshot!)
    add_block(stim, labels, "last_imp", [(0, 0)] * 7 + [(-128, 127)])
    # 12. First-sample-only impulse (catches failing to clear sum_i/sum_q at boundary!)
    add_block(stim, labels, "first_imp", [(127, -128)] + [(0, 0)] * 7)
    # 13. Zero-sum alternating block (cancellation check)
    add_block(
        stim,
        labels,
        "cancel",
        [(127, -100), (-127, 100), (64, -33), (-64, 33), (12, -12), (-12, 12), (5, -1), (-5, 1)],
    )

    num_directed = len(stim)

    # Random regression blocks (160 blocks = 1280 cycles)
    rng = random.Random(RANDOM_SEED)
    for b in range(NUM_RANDOM_BLOCKS):
        # Mix uniform random blocks and high-magnitude bias blocks
        mode = b % 5
        if mode == 0:
            samples = [(rng.randint(-128, -96), rng.randint(-128, -96)) for _ in range(BLOCK_LEN)]
        elif mode == 1:
            samples = [(rng.randint(96, 127), rng.randint(-128, -96)) for _ in range(BLOCK_LEN)]
        else:
            samples = [(rng.randint(-128, 127), rng.randint(-128, 127)) for _ in range(BLOCK_LEN)]
        add_block(stim, labels, f"rnd{b:03d}", samples)

    # Flush trailing cycles so the last random block's backend FSM completes and holds
    for k in range(BLOCK_LEN):
        stim.append((0, 0))
        labels.append(f"flush[{k}]")

    return stim, labels, num_directed


def golden_model(stim: list[tuple[int, int]]) -> list[tuple[int, int, int, int]]:
    """Cycle-accurate golden model returning (feat_done, pwr_out, diff_out, cross_out)."""
    cnt = 0
    sum_i = 0
    sum_q = 0
    snap_i = 0
    snap_q = 0

    # Backend FSM states: 0=IDLE, 1=MUL_I, 2=MUL_Q, 3=MUL_IQ, 4=OUT
    state = 0
    reg_pi = 0
    reg_pq = 0
    reg_iq = 0

    pwr_out = 0
    diff_out = 0
    cross_out = 0

    out: list[tuple[int, int, int, int]] = []

    for vi, vq in stim:
        # Combinational next frontend sums & win_done (pre-edge)
        next_sum_i = sum_i + vi
        next_sum_q = sum_q + vq
        win_done = cnt == (BLOCK_LEN - 1)

        # Evaluate backend pre-edge state -> post-edge updates
        feat_done = 0
        next_state = state
        next_reg_pi = reg_pi
        next_reg_pq = reg_pq
        next_reg_iq = reg_iq
        next_pwr = pwr_out
        next_diff = diff_out
        next_cross = cross_out

        if state == 0:  # S_IDLE
            if win_done:
                next_state = 1
        elif state == 1:  # S_MUL_I
            next_reg_pi = snap_i * snap_i
            next_state = 2
        elif state == 2:  # S_MUL_Q
            next_reg_pq = snap_q * snap_q
            next_state = 3
        elif state == 3:  # S_MUL_IQ
            next_reg_iq = snap_i * snap_q
            next_state = 4
        elif state == 4:  # S_OUT
            next_pwr = reg_pi + reg_pq
            next_diff = reg_pi - reg_pq
            next_cross = reg_iq
            feat_done = 1
            next_state = 0

        # Frontend post-edge update
        if win_done:
            snap_i = next_sum_i
            snap_q = next_sum_q
            sum_i = 0
            sum_q = 0
            cnt = 0
        else:
            sum_i = next_sum_i
            sum_q = next_sum_q
            cnt += 1

        # Commit backend registers
        state = next_state
        reg_pi = next_reg_pi
        reg_pq = next_reg_pq
        reg_iq = next_reg_iq
        pwr_out = next_pwr
        diff_out = next_diff
        cross_out = next_cross

        out.append((feat_done, pwr_out, diff_out, cross_out))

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
        "\n".join(f"{vi} {vq}" for vi, vq in stim) + "\n",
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

    mismatches: list[tuple[int, str, tuple[int, int, int, int], str]] = []
    has_unknown = False
    done_count = 0

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        if exp[0] == 1:
            done_count += 1
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        parts = raw.split()
        if len(parts) != 4:
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        act = tuple(int(p) for p in parts)
        if act != exp:
            mismatches.append((idx, labels[idx], exp, f"{act[0]} {act[1]} {act[2]} {act[3]}"))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E19 multistage_feature — "
            f"{len(stim)} cycles / {done_count} feature blocks verified "
            f"({num_directed} directed + {num_random} random/flush cycles) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E19 multistage_feature — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(
        f"{'Cycle':>6} | {'Label':<12} | {'Exp (done pwr diff cross)':<32} | {'Act (done pwr diff cross)':<32}"
    )
    print("-" * 92)
    for idx, label, exp, act_str in mismatches[:12]:
        exp_s = f"{exp[0]} {exp[1]} {exp[2]} {exp[3]}"
        print(f"{idx:>6} | {label:<12} | {exp_s:<32} | {act_str:<32}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 cnt、sum_i/q、snap_i/q、state、reg_pi/pq/iq、输出寄存器是否全部在 !rst_n 时复位。")
    else:
        print("  - 若 feat_done 晚 1 拍或早 1 拍：确认 cnt==7 上升沿同拍锁存快照并转入 S_MUL_I，经 4 拍后在 Cycle 11/19/27 拉高 feat_done。")
        print("  - 若 last_imp 出错：检查 cnt==7 锁存快照时是否包含了当前第 7 拍的 i_in/q_in（即锁存 next_sum 而非旧 sum）。")
        print("  - 若 first_imp 出错：检查 cnt==7 上升沿是否将 sum_i/sum_q 清零，避免把上一块残留带入下一块。")
        print("  - 若 both_min / min_i / min_q 出错：检查 22 位有符号/无符号位宽（I=Q=-1024 时 I^2=2^20，I^2+Q^2=2^21）。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
