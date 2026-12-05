/*
 * Copyright (c) 2026 Anthony Firn
 * SPDX-License-Identifier: Apache-2.0
 *
 * Tiny Tapeout wrapper for mini8_load: mini8, the 8-bit accumulator CPU from
 * Emergence (https://github.com/anthony-firn/emergence,
 * fluid/projects/mini-cpu/mini8.v), with its ROM replaced by a 16-word
 * program memory that is loaded through the pins. This file only connects
 * the CPU to the tile's pins.
 *
 * Run mode (uio[7] low): uo_out is the CPU's output port, uio[3:0] the
 * program counter, uio[4] is high for the one cycle after OUT.
 * Load mode (uio[7] high): the CPU stops and each rising clock writes the
 * byte on ui_in into the program memory (two bytes per instruction, op
 * first); uo_out reads the memory back, uio[3:0] is the word address and
 * uio[5] says which byte comes next. uio[6] high = step without writing.
 */

`default_nettype none

module tt_um_anthony_firn_mini8 (
    input  wire [7:0] ui_in,    // Dedicated inputs: program byte (load mode)
    output wire [7:0] uo_out,   // Dedicated outputs: output port, or readback
    input  wire [7:0] uio_in,   // IOs: Input path: uio[7] load, uio[6] read only
    output wire [7:0] uio_out,  // IOs: Output path: pc, strobe, byte phase
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  wire load = uio_in[7];      // 1: load (or read back) the program; the CPU stops
  wire wen = ~uio_in[6];      // 0 while loading: step through without writing
  wire [7:0] port;            // last value the OUT instruction wrote
  wire [7:0] rdata;           // program byte at the load address
  wire [3:0] pc;              // program counter, also the load address
  wire wrote;                 // OUT executed on the last clock edge
  wire half;                  // load mode: 0 = op byte next, 1 = arg byte next

  // mini8's reset is synchronous and active high.
  mini8_load cpu (
      .clk  (clk),
      .rst  (~rst_n),
      .load (load),
      .wen  (wen),
      .din  (ui_in),
      .out  (port),
      .at   (pc),
      .wrote(wrote),
      .half (half),
      .rdata(rdata)
  );

  // The strobe shows only in run mode and the byte phase only in load mode,
  // from the moment uio[7] changes.
  assign uo_out  = load ? rdata : port;
  assign uio_out = {2'b00, half & load, wrote & ~load, pc};
  assign uio_oe  = 8'b0011_1111;  // uio[5:0] are outputs, uio[7:6] inputs

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, uio_in[5:0], 1'b0};

endmodule
