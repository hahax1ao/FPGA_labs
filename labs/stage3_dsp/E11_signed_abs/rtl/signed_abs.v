`timescale 1ns/1ps

// ============================================================================
// Lab E11: Signed Signal Absolute Value (signed_abs)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// ============================================================================

module signed_abs (
    input  wire              clk,
    input  wire              rst_n,
    input  wire signed [7:0] data_in,
    output reg         [7:0] data_out
);

    // TODO: Implement 8-bit signed to 8-bit unsigned absolute value
    //       with synchronous/asynchronous active-low reset.

endmodule
