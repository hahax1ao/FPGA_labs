`timescale 1ns/1ps

module tb_fixed_q_mul;
    reg                clk;
    reg                rst_n;
    reg  signed [15:0] x_in;
    reg  signed [15:0] w_in;
    reg  signed [19:0] b_in;
    wire signed [31:0] prod_out;
    wire signed [32:0] y_out;

    fixed_q_mul #(
        .FX       (9),
        .FW       (12),
        .FB       (9),
        .K_OFFSET (-32'sd38426)
    ) dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .x_in     (x_in),
        .w_in     (w_in),
        .b_in     (b_in),
        .prod_out (prod_out),
        .y_out    (y_out)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer vx, vw, vb;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_fixed_q_mul);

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
        x_in      = 16'sd0;
        w_in      = 16'sd0;
        b_in      = 20'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d %d\n", vx, vw, vb);
            if (scan_ret == 3) begin
                x_in = vx[15:0];
                w_in = vw[15:0];
                b_in = vb[19:0];
                @(posedge clk);
                #1;
                if ((^prod_out === 1'bx) || (^y_out === 1'bx)) begin
                    $fdisplay(out_fd, "X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d", prod_out, y_out);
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
