`timescale 1ns/1ps

// ============================================================================
// Lab E24 (Provided Baseline): 8-Tap 16-bit Direct-Form FIR Filter (Unpipelined)
// Purpose : Benchmark "Before" design that violates 125 MHz (8.0 ns) timing on
//           xc7z020clg400-2 so you can analyze real Vivado critical paths.
// Latency : 1 clock edge  |  Throughput: 1 sample/cycle
// ============================================================================

module fir8_baseline #(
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

    reg signed [15:0] dly [0:6];
    integer i;

    // 8 parallel 16x16 signed products (all combinational in a single cycle)
    wire signed [31:0] p0 = data_in * H0;
    wire signed [31:0] p1 = dly[0]  * H1;
    wire signed [31:0] p2 = dly[1]  * H2;
    wire signed [31:0] p3 = dly[2]  * H3;
    wire signed [31:0] p4 = dly[3]  * H4;
    wire signed [31:0] p5 = dly[4]  * H5;
    wire signed [31:0] p6 = dly[5]  * H6;
    wire signed [31:0] p7 = dly[6]  * H7;

    // 3-level combinational adder tree in the SAME clock cycle -> Timing Violation @ 125 MHz!
    wire signed [32:0] s0 = {p0[31], p0} + {p1[31], p1};
    wire signed [32:0] s1 = {p2[31], p2} + {p3[31], p3};
    wire signed [32:0] s2 = {p4[31], p4} + {p5[31], p5};
    wire signed [32:0] s3 = {p6[31], p6} + {p7[31], p7};

    wire signed [33:0] t0 = {s0[32], s0} + {s1[32], s1};
    wire signed [33:0] t1 = {s2[32], s2} + {s3[32], s3};

    wire signed [34:0] sum_all = {t0[33], t0} + {t1[33], t1};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 7; i = i + 1) begin
                dly[i] <= 16'sd0;
            end
            data_out <= 35'sd0;
        end else begin
            for (i = 6; i > 0; i = i - 1) begin
                dly[i] <= dly[i - 1];
            end
            dly[0]   <= data_in;
            data_out <= sum_all;
        end
    end

endmodule
