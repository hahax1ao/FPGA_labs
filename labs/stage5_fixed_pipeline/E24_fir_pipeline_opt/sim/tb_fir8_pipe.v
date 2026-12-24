`timescale 1ns/1ps

module tb_fir8_pipe;
    localparam signed [15:0] H0 =  16'sd3719;
    localparam signed [15:0] H1 = -16'sd9421;
    localparam signed [15:0] H2 =  16'sd17351;
    localparam signed [15:0] H3 =  16'sd29147;
    localparam signed [15:0] H4 = -16'sd14893;
    localparam signed [15:0] H5 =  16'sd22619;
    localparam signed [15:0] H6 = -16'sd7129;
    localparam signed [15:0] H7 =  16'sd5381;

    reg                clk;
    reg                rst_n;
    reg  signed [15:0] data_in;
    wire signed [34:0] base_out;
    wire signed [34:0] pipe_out;

    fir8_baseline #(
        .H0(H0), .H1(H1), .H2(H2), .H3(H3),
        .H4(H4), .H5(H5), .H6(H6), .H7(H7)
    ) u_base (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (base_out)
    );

    fir8_pipe #(
        .H0(H0), .H1(H1), .H2(H2), .H3(H3),
        .H4(H4), .H5(H5), .H6(H6), .H7(H7)
    ) dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_in  (data_in),
        .data_out (pipe_out)
    );

    // 125 MHz clock (period = 8 ns)
    initial clk = 1'b0;
    always #4 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer val_in;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_fir8_pipe);

        stim_fd = $fopen("build/stim.txt", "r");
        if (stim_fd == 0) begin
            $display("[TB ERROR] Cannot open build/stim.txt");
            $finish;
        end

        out_fd = $fopen("build/sim_out.txt", "w");
        if (out_fd == 0) begin
            $display("[TB ERROR] Cannot open build/sim_out.txt");
            $finish;
        end

        // Hold reset across 2 rising clock edges (compatible with both async & sync reset)
        rst_n     = 1'b0;
        data_in   = 16'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d\n", val_in);
            if (scan_ret == 1) begin
                data_in = val_in[15:0];
                @(posedge clk);
                #1;
                if ((^base_out === 1'bx) && (^pipe_out === 1'bx)) begin
                    $fdisplay(out_fd, "X X");
                end else if (^base_out === 1'bx) begin
                    $fdisplay(out_fd, "X %0d", pipe_out);
                end else if (^pipe_out === 1'bx) begin
                    $fdisplay(out_fd, "%0d X", base_out);
                end else begin
                    $fdisplay(out_fd, "%0d %0d", base_out, pipe_out);
                end
                cycle_cnt = cycle_cnt + 1;
                @(negedge clk);
            end
        end

        $fclose(stim_fd);
        $fclose(out_fd);
        $finish;
    end
endmodule
