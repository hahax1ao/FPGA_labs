`timescale 1ns/1ps

// ============================================================================
// Lab E24: 8-Tap 16-bit Pipelined FIR Filter (fir8_pipe)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// Target   : 4-stage pipeline (Latency = 4 clock edges, Throughput = 1/cycle)
//            Meet 125 MHz (8.0 ns) timing on xc7z020clg400-2 with WNS > 0.
// ============================================================================

module fir8_pipe #(
    parameter signed [15:0] H0 =  16'sd3719,
    parameter signed [15:0] H1 = -16'sd9421,
    parameter signed [15:0] H2 =  16'sd17351,
    parameter signed [15:0] H3 =  16'sd29147,
    parameter signed [15:0] H4 = -16'sd14893,
    parameter signed [15:0] H5 =  16'sd22619,
    parameter signed [15:0] H6 = -16'sd7129,
    parameter signed [15:0] H7 =  16'sd5381
) (
    input  wire                clk,
    input  wire                rst_n,
    input  wire signed [15:0]  data_in,
    output reg  signed [34:0]  data_out
);

    // TODO: 1. Input delay line (storing x[n-1] .. x[n-7])

    // TODO: 2. Stage 1 — 8 parallel 16x16 signed multiplications (registered)

    // TODO: 3. Stage 2 — 8->4 balanced signed adder stage (registered)

    // TODO: 4. Stage 3 — 4->2 balanced signed adder stage (registered)

    // TODO: 5. Stage 4 — 2->1 final signed adder -> data_out (registered)

endmodule
