`timescale 1ns/1ps

// ============================================================================
// Lab E14: 4-Tap Direct-Form FIR Filter (fir_filter_4)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// ============================================================================

module fir_filter_4 #(
    parameter signed [7:0] H0 =  8'sd3,
    parameter signed [7:0] H1 = -8'sd5,
    parameter signed [7:0] H2 =  8'sd7,
    parameter signed [7:0] H3 = -8'sd2
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  data_in,
    output reg  signed [17:0] data_out
);

    // TODO: Implement 4-tap direct-form signed FIR filter:
    //       y[n] = H0*x[n] + H1*x[n-1] + H2*x[n-2] + H3*x[n-3]

endmodule
