## How it works

mini8 is the 8-bit CPU from [Emergence](https://github.com/anthony-firn/emergence),
a simulation project in which this same Verilog is synthesized onto
transistor-simulated cells and checked for timing, power and temperature
(see its [chip write-up](https://github.com/anthony-firn/emergence/blob/main/analysis/chip.md)).
This tile takes the RTL, unchanged, through the Tiny Tapeout flow
(LibreLane: Yosys, OpenROAD, Magic, KLayout, Netgen) on the GlobalFoundries
180 nm PDK (gf180mcuD).

The CPU has a 4-bit program counter, an accumulator, four 8-bit registers, a
zero flag, an 8-bit output port and a 16-word ROM of 12-bit instructions
`{op[3:0], arg[7:0]}`:

| op | instruction | | op | instruction |
|----|-------------|-|----|-------------|
| 1 | LDI k: acc = k | | 7 | OR r |
| 2 | LD r: acc = r | | 8 | XOR r |
| 3 | ST r: r = acc | | 9 | OUT: port = acc |
| 4 | ADD r | | A | JMP a |
| 5 | SUB r | | B | JZ a |
| 6 | AND r | | 0 | NOP |

The ROM holds a Fibonacci program. Addresses 0-3 set r0 = 0 and r1 = 1;
addresses 4-12 loop: acc = r0 + r1, OUT, then shift r1 into r0 and the sum
into r1. The first value appears 7 clock cycles after reset and a new one
every 9 cycles. Arithmetic is 8-bit and wraps:
1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 121, 98, ...

The wrapper (`src/project.v`) adds no logic to the CPU. It puts the output
port on `uo_out`, the program counter on `uio[3:0]`, and a strobe on `uio[4]`
that is high for the one cycle after OUT writes the port (program counter = 7).

Because the program is fixed in ROM, synthesis keeps only the hardware the
program can reach. Register r3, the zero flag and the SUB, AND, OR, XOR and
JZ paths are never used, so they are optimized away: the tile is the
Fibonacci machine the ROM describes, not the full instruction set.
(Emergence's own synthesis keeps every register.)

## How to test

1. Select the project and set a clock. The default is 10 MHz. The layout
   meets timing at 40 MHz at every corner the flow checks (slow corner:
   ss, 125 °C, 3.0 V). A slow or hand-stepped clock works too.
2. Hold `rst_n` low for at least one rising clock edge, then release it.
3. Sample `uo_out` on a rising clock edge while `uio[4]` is high. Expect
   1, 2, 3, 5, 8, 13, ... `uio[3:0]` counts 0 to 12, then 4 to 12 repeatedly.

On the demo board `uo_out` also drives the seven-segment display, which will
show segment patterns rather than digits.

In simulation: `cd test && make` runs the cocotb tests on the RTL, and
`make GATES=yes` runs the same tests on the gate-level netlist after
hardening (functional, unit-delay cells). They check every pin cycle by
cycle against the program for more than 40 outputs, the reset state, and a
reset in the middle of a run.

## External hardware

None. A logic analyzer, or the demo board's RP2040 reading `uo_out` and
`uio[4:0]`, is enough.

## Limits

- No silicon yet: the layout passes the flow's checks, but it has not been
  fabricated or measured.
- The timing and power numbers in the Emergence write-up come from its own
  150 nm transistor-simulated cell library. They do not describe this
  GF180 layout.
