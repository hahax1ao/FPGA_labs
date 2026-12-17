`timescale 1ns/1ps

// ============================================================================
// Lab E16: Fixed-Length 8-Sample Block Statistics (block_stats)
// Interface: V1 data + block_done pulse (clk, rst_n, data_in, sum_out, max_out, block_done)
// ============================================================================

module block_stats (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [7:0]  data_in,
    output reg  [10:0] sum_out,
    output reg  [7:0]  max_out,
    output reg         block_done
);

    // TODO: Implement 8-sample back-to-back block sum & max statistics
    //       with 1-cycle block_done pulse on sample index 7.

endmodule
