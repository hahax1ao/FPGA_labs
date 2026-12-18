`timescale 1ns/1ps

module tb_multicycle_mac;
    reg                clk;
    reg                rst_n;
    reg                start;
    reg  signed [7:0]  x0;
    reg  signed [7:0]  x1;
    reg  signed [7:0]  x2;
    reg  signed [7:0]  x3;
    wire               busy;
    wire               done;
    wire signed [17:0] y0;
    wire signed [17:0] y1;

    multicycle_mac dut (
        .clk   (clk),
        .rst_n (rst_n),
        .start (start),
        .x0    (x0),
        .x1    (x1),
        .x2    (x2),
        .x3    (x3),
        .busy  (busy),
        .done  (done),
        .y0    (y0),
        .y1    (y1)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer st_val;
    integer v0, v1, v2, v3;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_multicycle_mac);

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

        // Apply reset across 2 rising clock edges
        rst_n     = 1'b0;
        start     = 1'b0;
        x0        = 8'sd0;
        x1        = 8'sd0;
        x2        = 8'sd0;
        x3        = 8'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d %d %d %d\n", st_val, v0, v1, v2, v3);
            if (scan_ret == 5) begin
                start = st_val[0];
                x0    = v0[7:0];
                x1    = v1[7:0];
                x2    = v2[7:0];
                x3    = v3[7:0];
                @(posedge clk);
                #1;
                if ((busy === 1'bx) || (done === 1'bx) || (^y0 === 1'bx) || (^y1 === 1'bx)) begin
                    $fdisplay(out_fd, "X X X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d %0d %0d", busy, done, y0, y1);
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
