`timescale 1ns/1ps

// ============================================================================
// Lab E13: 8-Point Sliding Window Energy Detector (sliding_energy_detect)
// Interface: V1 pure functional (clk, rst_n, data_in, threshold, energy_out, detect_out)
// ============================================================================

module sliding_energy_detect (
    input  wire              clk,
    input  wire              rst_n,
    input  wire signed [7:0] data_in,
    input  wire       [17:0] threshold,
    output reg        [17:0] energy_out,
    output reg               detect_out
);

    // TODO: Implement 8-point sliding window energy calculation and
    //       same-cycle threshold comparison (energy_out >= threshold).

endmodule
