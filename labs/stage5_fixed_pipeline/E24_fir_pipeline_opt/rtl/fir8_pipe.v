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
    reg signed [15:0] dly [0:6];
    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 7; i = i + 1) begin
                dly[i] <= 16'sd0;
            end
        end else begin
            dly[0] <= data_in;
            dly[1] <= dly[0];
            dly[2] <= dly[1];
            dly[3] <= dly[2];
            dly[4] <= dly[3];
            dly[5] <= dly[4];
            dly[6] <= dly[5];
        end
    end

    // TODO: 2. Stage 1 — 8 parallel 16x16 signed multiplications (registered)
    reg signed [31:0] p0, p1, p2, p3, p4, p5, p6, p7;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p0 <= 32'sd0;
            p1 <= 32'sd0;
            p2 <= 32'sd0;
            p3 <= 32'sd0;
            p4 <= 32'sd0;
            p5 <= 32'sd0;
            p6 <= 32'sd0;
            p7 <= 32'sd0;
        end else begin
            p0 <= data_in * H0;
            p1 <= dly[0]  * H1;
            p2 <= dly[1]  * H2;
            p3 <= dly[2]  * H3;
            p4 <= dly[3]  * H4;
            p5 <= dly[4]  * H5;
            p6 <= dly[5]  * H6;
            p7 <= dly[6]  * H7;
        end
    end    
    // TODO: 3. Stage 2 — 8->4 balanced signed adder stage (registered)
    reg signed [32:0] s0, s1, s2, s3;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            s0 <= 33'sd0;
            s1 <= 33'sd0;
            s2 <= 33'sd0;
            s3 <= 33'sd0;
        end else begin
            s0 <= $signed({p0[31], p0}) + $signed({p1[31], p1});
            s1 <= $signed({p2[31], p2}) + $signed({p3[31], p3});
            s2 <= $signed({p4[31], p4}) + $signed({p5[31], p5});
            s3 <= $signed({p6[31], p6}) + $signed({p7[31], p7});
        end
    end

    // TODO: 4. Stage 3 — 4->2 balanced signed adder stage (registered)
    reg signed [33:0] t0, t1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            t0 <= 34'sd0;
            t1 <= 34'sd0;
        end else begin
            t0 <= $signed({s0[32], s0}) + $signed({s1[32], s1});
            t1 <= $signed({s2[32], s2}) + $signed({s3[32], s3});
        end
    end
    // TODO: 5. Stage 4 — 2->1 final signed adder -> data_out (registered)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_out <= 35'sd0;
        end else begin
            data_out <= $signed({t0[33], t0}) + $signed({t1[33], t1});
        end
    end
endmodule
