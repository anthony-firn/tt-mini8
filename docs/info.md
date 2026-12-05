## How it works

mini8 is the 8-bit CPU from [Emergence](https://github.com/anthony-firn/emergence),
a simulation project in which the same Verilog is synthesized onto
transistor-simulated cells and checked for timing, power and temperature
(see its [chip write-up](https://github.com/anthony-firn/emergence/blob/main/analysis/chip.md)).
In Emergence its program is a fixed 16-word ROM. In this tile the ROM is
replaced by a 16-word program memory that you write through the pins, so the
chip runs any program of up to 16 instructions and every instruction is in
the layout.

The CPU has a 4-bit program counter, an accumulator, four 8-bit registers
(r0-r3), a zero flag and an 8-bit output port. It runs one instruction per
clock. Instructions are 12 bits, `{op[3:0], arg[7:0]}`:

| op | instruction | | op | instruction |
|----|-------------|-|----|-------------|
| 1 | LDI k: acc = k | | 7 | OR r: acc = acc \| r |
| 2 | LD r: acc = r | | 8 | XOR r: acc = acc ^ r |
| 3 | ST r: r = acc | | 9 | OUT: port = acc |
| 4 | ADD r: acc = acc + r | | A | JMP a: pc = a |
| 5 | SUB r: acc = acc - r | | B | JZ a: if zero, pc = a |
| 6 | AND r: acc = acc & r | | 0, C-F | no operation |

`r` is `arg[1:0]` and `a` is `arg[3:0]`; the other arg bits are ignored.
Arithmetic is 8-bit and wraps. The zero flag is set by every instruction that
writes acc (LDI, LD and the ALU operations) and is left alone by the others.

**Run mode** (`uio[7]` low): `uo_out` is the output port, `uio[3:0]` the
program counter, and `uio[4]` is high for the one cycle after OUT wrote the
port.

**Load mode** (`uio[7]` high): the CPU stops and the program counter becomes
the load address. Each rising clock edge takes one byte from `ui_in`: first
the op byte (opcode in `ui[3:0]`, `ui[7:4]` ignored), then the arg byte,
after which the address moves to the next word. `uio[5]` shows which byte
comes next (0 = op, 1 = arg) and `uio[3:0]` the word. `uo_out` shows the byte
stored at that position before the clock overwrites it. With `uio[6]` high
the clock steps through the memory without writing, so the whole program
can be read back.

Reset (`rst_n` low) clears the CPU's registers, the program counter and the
byte phase. It does not clear the program memory.

Always enter load mode through a reset to start at word 0. Load and run mode
share the program counter: without a reset, loading goes on at the CPU's
current pc (op byte first, since run mode clears the byte phase), and
dropping `uio[7]` mid-word runs the half-written word. `uio[5]` is 0 in run
mode and `uio[4]` is 0 in load mode, from the moment `uio[7]` changes.

## How to test

1. Set a clock: 30 MHz or slower. The flow signs off setup and hold at all
   9 corners at 30 MHz (33.3 ns; the slow corner, ss, 125 °C, 3.0 V, is
   the limit); the typical corner alone reaches about 64 MHz. Hold `rst_n`
   low for at least one rising edge.
2. Set `uio[7]` = 1 and `uio[6]` = 0, release `rst_n`, and present 32 bytes
   on `ui_in`, one per rising edge: op, arg, op, arg, ... for words 0 to 15.
3. Optional readback: hold `rst_n` low for one edge, set `uio[6]` = 1, and
   read `uo_out` before each of the next 32 rising edges.
4. Set `uio[7]` = 0. After exactly 32 bytes the address has wrapped to 0, so
   the program starts on the next edge, as after a reset. After a partial
   load, pulse `rst_n` to start from word 0.
5. Sample `uo_out` on a rising clock edge while `uio[4]` is high.

Fibonacci, the program of the fixed-ROM version of this chip
(1, 2, 3, 5, 8, 13, ..., wrapping at 256):

```
01 00  03 00  01 01  03 01  02 00  04 01  09 00  03 02
02 01  03 00  02 02  03 01  0A 04  00 00  00 00  00 00
```

Countdown with SUB and JZ (10, 9, ..., 1, 0, then it stops):

```
01 01  03 01  01 0A  09 00  05 01  0B 07  0A 03  09 00
0A 08  00 00  00 00  00 00  00 00  00 00  00 00  00 00
```

In simulation: `cd test && make` runs the cocotb tests on the RTL, and
`make GATES=yes` runs the same tests on the gate-level netlist after
hardening. They load and read back each program through the pins and check
every pin, every cycle, against an instruction-set model
(`test/mini8_model.py`): Fibonacci (identical to the fixed-ROM chip, cycle
for cycle), the countdown, AND/OR/XOR/ADD, 300 seeded random programs (with
the readback checked while each one is written), leaving and re-entering
load mode mid-word, and a reset during a load and during a run.

## External hardware

None. The demo board's RP2040 can drive `ui_in` and `uio[7:6]` to load a
program and read `uo_out` and `uio[5:0]`; a logic analyzer works too.

## Limits

- No silicon yet: the layout passes the flow's checks, but it has not been
  fabricated or measured.
- The program memory is 192 flip-flops, which is most of the tile. Its
  contents are random after power-up, so load a program before running.
- At the slow corner only, 67 pins on 8 fanout nets exceed the flow's 3 ns
  max-transition limit (worst 4.39 ns). LibreLane reports them as warnings,
  the sign-off slack includes their delay, and there are none at the
  typical or fast corner.
