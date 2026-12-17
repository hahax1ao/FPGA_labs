`timescale 1ns/1ps

// ============================================================================
// Lab E15: 8-Point Two-Channel Sliding Cross-Correlator (cross_correlator)
// Interface: V1 pure functional (clk, rst_n, data_x, data_y, corr_out)
// ============================================================================

module cross_correlator (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  data_x,
    input  wire signed [7:0]  data_y,
    output reg  signed [18:0] corr_out
);

    // TODO: Implement 8-point signed sliding cross-correlator:
    //       R[n] = sum_{i=0}^{7} (x[n-i] * y[n-i])
    //            = R[n-1] + m[n] - m[n-8]

endmodule
