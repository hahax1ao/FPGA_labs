`timescale 1ns/1ps

// ============================================================================
// Lab E17: Threshold Detection & Consecutive Exceedance FSM (threshold_detect)
// Interface: V1 data (clk, rst_n, data_in, threshold, alarm_out)
// ============================================================================

module threshold_detect (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire [7:0] threshold,
    output reg        alarm_out
);

    // TODO: Implement 2-state debounce/hysteresis threshold alarm FSM:
    //       - Assert alarm_out after 4 consecutive cycles of (data_in >= threshold)
    //       - Hold alarm_out until 2 consecutive cycles of (data_in < threshold)

endmodule
