/*
 * Copyright (c) 2026 Anthony Firn
 * SPDX-License-Identifier: Apache-2.0
 *
 * Tiny Tapeout wrapper for mini8, the 8-bit accumulator CPU from Emergence
 * (https://github.com/anthony-firn/emergence, fluid/projects/mini-cpu/mini8.v).
 * mini8.v is copied unchanged; this file only connects it to the tile's pins.
 *
 * mini8 has no input port: its program (Fibonacci) is in a 16-word ROM inside
 * the CPU. So ui_in and uio_in are unused, and the wrapper exposes what the
 * CPU drives: the output port and the program counter.
 */

`default_nettype none

module tt_um_anthony_firn_mini8 (
    input  wire [7:0] ui_in,    // Dedicated inputs (unused)
    output wire [7:0] uo_out,   // Dedicated outputs: the CPU's output port
    input  wire [7:0] uio_in,   // IOs: Input path (unused)
    output wire [7:0] uio_out,  // IOs: Output path: pc and a strobe
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  wire [7:0] port;  // last value the OUT instruction wrote
  wire [3:0] pc;    // program counter

  // mini8's reset is synchronous and active high.
  mini8 cpu (
      .clk(clk),
      .rst(~rst_n),
      .out(port),
      .at (pc)
  );

  // OUT is at ROM address 6, so the port has just been written whenever the
  // program counter reads 7: a one-cycle "new value" strobe for whoever is
  // sampling uo_out.
  wire new_value = (pc == 4'd7);

  assign uo_out  = port;
  assign uio_out = {3'b000, new_value, pc};
  assign uio_oe  = 8'b0001_1111;  // uio[4:0] are outputs, uio[7:5] stay inputs

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, ui_in, uio_in, 1'b0};

endmodule
