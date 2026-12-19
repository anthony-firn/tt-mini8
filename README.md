# mini8 on Tiny Tapeout (GF180MCU): loadable-program variant

[![gds workflow status](https://github.com/anthony-firn/tt-mini8/actions/workflows/gds.yaml/badge.svg)](https://github.com/anthony-firn/tt-mini8/actions/workflows/gds.yaml) [![docs workflow status](https://github.com/anthony-firn/tt-mini8/actions/workflows/docs.yaml/badge.svg)](https://github.com/anthony-firn/tt-mini8/actions/workflows/docs.yaml) [![test workflow status](https://github.com/anthony-firn/tt-mini8/actions/workflows/test.yaml/badge.svg)](https://github.com/anthony-firn/tt-mini8/actions/workflows/test.yaml)

mini8 is the 8-bit accumulator CPU from
[Emergence](https://github.com/anthony-firn/emergence)
([`fluid/projects/mini-cpu/mini8.v`](https://github.com/anthony-firn/emergence/blob/main/fluid/projects/mini-cpu/mini8.v),
[chip write-up](https://github.com/anthony-firn/emergence/blob/main/analysis/chip.md)).
This repository replaces mini8's fixed Fibonacci ROM with a 16-word
program memory written through the pins: the chip runs any program of up to
16 instructions, and every instruction of mini8's instruction set is in the
layout. The earlier fixed-ROM build, which kept only the hardware the
Fibonacci program uses, is tag
[`fixed-rom`](https://github.com/anthony-firn/tt-mini8/tree/fixed-rom).
The flow is the official
[Tiny Tapeout](https://tinytapeout.com) GF180 Verilog template, hardened by
LibreLane (Yosys, OpenROAD, Magic, KLayout, Netgen) on the GlobalFoundries
180 nm PDK (gf180mcuD), in GitHub Actions.

Not submitted; nothing fabricated.

![Layout of the 1x1 tile, rendered from the GDS by the gds workflow](docs/layout.png)

The routed tile, 346.6 x 160.7 µm, rendered from the GDS by the flow. Most
of the area is the program memory: 192 flip-flops, each with a write-enable
multiplexer.

## Results

From the hardening run of commit `1f48121`
([run 47579486417](https://github.com/anthony-firn/tt-mini8/actions/runs/47579486417),
2026-12-05). Every job passed: `gds`, `precheck`, `gl_test`, `test`, `docs`,
`emergence`. The commits after it change only documentation, the layout
picture and the Emergence commit the `emergence` workflow checks out. The
fixed-ROM column is from run
[47563709466](https://github.com/anthony-firn/tt-mini8/actions/runs/47563709466)
of `5a20020`, the design tagged `fixed-rom` (the tag adds only
documentation), read from the same metrics.

| | loadable (`main`) | fixed ROM (tag `fixed-rom`) |
|---|---|---|
| Timing | **Signed off at 30 MHz: post-route STA meets setup and hold at all 9 corners (worst setup slack +2.57 ns, slow corner); the typical corner alone reaches about 64 MHz.** Tile logic only; the chip's pads and Tiny Tapeout's multiplexer are not modelled. 25 ns is a deliberately tight place-and-route target | Meets every corner at 40 MHz (25 ns), about 69 MHz typical |
| Fits | **1x1**: die 346.64 x 160.72 µm, core 51,967 µm² | 1x1, same die |
| Synthesis (Yosys) | 947 cells, 247 flip-flops (192 program memory, 55 CPU), 32,406 µm² | 276 cells, 44 flip-flops, 6,579 µm² |
| After place and route | 1,644 cells: the 947 logic cells, 243 timing-repair buffers, 28 clock-tree cells, 348 tap and 78 endcap; plus 1,128 fill | 766 cells; plus 1,059 fill |
| Utilization | 83.0 % of the core | 21.6 % |
| Routed wire length | 51,408 µm | 10,446 µm |
| Hold slack, worst | +0.45 ns (ff). No violations at any corner | +0.42 ns |
| Critical path (ss) | pc -> 16-to-1 program-memory multiplexer -> register select -> 8-bit add/subtract -> zero flag | pc -> ROM decode -> register select -> add -> `acc[7]` |
| DRC | 0: Magic, the KLayout GF180MCU deck (in precheck) and the router | 0 |
| LVS (Netgen) | 0 errors | 0 |
| Antenna | 0 violating nets | 0 |
| Tiny Tapeout precheck | 13 of 13 checks pass | 13 of 13 |
| Gate-level simulation | 8 of 8 cocotb tests pass on the netlist from the layout, 300 random programs included | 3 of 3 |
| Power (OpenROAD estimate, default activity) | 5.3 mW typical, 6.4 mW fast corner, at 30 MHz | 1.4 / 1.7 mW at 40 MHz |
| Max-slew warnings | At the slow corner only, 67 pins on 8 fanout nets exceed the flow's 3 ns max-transition limit (worst 4.39 ns); LibreLane reports them as warnings, the sign-off slack above includes their delay, and there are none at tt or ff; 13 max-fanout warnings; no max-capacitance | 34 at ss (up to 3.56 ns), 1 max-capacitance |

**Fits 1x1: yes**, at 83 % utilization, with DRC, LVS and antenna clean. The
program memory dominates: its 192 flip-flops (12,200 µm²), their 192
write-enable multiplexers (6,300 µm²) and the read multiplexer are about two
thirds of the 32,400 µm² of logic.

**Timing.** Place and route aims at 25 ns (40 MHz) on purpose: a looser
target gave a slower layout (history below). The post-route sign-off STA then
checks the layout at 33.3 ns (30 MHz), with LibreLane's own `base.sdc` and
only the period changed ([`src/signoff.sdc`](src/signoff.sdc),
`SIGNOFF_SDC_FILE`). It meets setup and hold at all 9 corners (ss, tt and ff,
each with minimum, nominal and maximum parasitics). Worst of the three per
process corner:

| corner | setup slack at 33.3 ns | hold slack | shortest clock, register to register |
|---|---|---|---|
| ss, 125 °C, 3.0 V | +2.57 ns | +2.25 ns | 30.8 ns (32.5 MHz) |
| tt, 25 °C, 3.3 V | +14.78 ns | +0.99 ns | 15.6 ns (64 MHz) |
| ff, -40 °C, 3.6 V | +16.95 ns | +0.45 ns | 9.1 ns (110 MHz) |

The last column is OpenSTA's `report_clock_min_period` in the same run. The
slow corner sets the limit: its longest path, pc through the 16-to-1 memory
multiplexer, the register select and the add/subtract to the zero flag,
needs 30.8 ns. Paths to and from the pins scale differently, because the
SDC's input and output delays are 20 % of the period: they gain only 0.8 ns
per ns of period; by that rule they still meet 15.6 ns at the typical
corner. The 67
slow-corner slew warnings make the slow-corner figures less precise, which
is why 30 MHz is advertised, not 32.5. Tiny Tapeout lets the user pick the
clock (the default in info.yaml is 10 MHz). The fixed-ROM version meets 40 MHz
everywhere because synthesis turns its ROM into a few gates; here the pc
first selects one of 16 stored words.

How it got here, all in GitHub Actions:

| run | settings | slow-corner setup slack | slow-corner slew warnings |
|---|---|---|---|
| [47572904332](https://github.com/anthony-firn/tt-mini8/actions/runs/47572904332) | template flow, 25 ns | -7.92 ns | 332 (up to 7.86 ns) |
| [47573829666](https://github.com/anthony-firn/tt-mini8/actions/runs/47573829666) | template flow, 35 ns | -5.31 ns (needs 40.3 ns) | 374 (up to 8.53 ns) |
| 47574523698 | delay cells excluded, 25 ns | -8.63 ns | 342 (up to 7.69 ns) |
| [47574523721](https://github.com/anthony-firn/tt-mini8/actions/runs/47574523721) | delay cells excluded, 35 ns | -4.11 ns (needs 39.1 ns) | 326 (up to 7.87 ns) |
| 47575174967 | + post-route repair, 35 ns | -2.14 ns (needs 37.1 ns) | 28 (up to 3.81 ns) |
| [47575175247](https://github.com/anthony-firn/tt-mini8/actions/runs/47575175247) | + post-route repair, 25 ns | -7.19 ns (needs 32.2 ns) | 52 (up to 3.91 ns) |
| [47579486417](https://github.com/anthony-firn/tt-mini8/actions/runs/47579486417) | the same, with run mode clearing the byte phase (`main`); sign-off at 33.3 ns | +2.57 ns at 33.3 ns (needs 30.8 ns) | 67 (up to 4.39 ns) |

Two things came out of this. First, relaxing the constraint makes the
layout slower at the slow corner: the resizer stops once its estimate meets
the constraint, and at this density the estimate is about 3 ns optimistic at
the slow corner, so a tighter target gives a faster layout and 25 ns stays.
Second, the template's flow stops repairing before routing, and fanout nets
that looked fine on the placement estimate ended up with slews of 7-8 ns at
the slow corner.
Running the repair again after global routing (`RUN_POST_GRT_DESIGN_REPAIR`,
`RUN_POST_GRT_RESIZER_TIMING`) brings the worst slew to 3.9-4.4 ns. The last
two rows differ only by the byte-phase change, a few gates, yet the slow
corner needs 1.4 ns less: small changes move this figure by about that much.
Runs
47574523698 and 47575174967 were on temporary probe branches, since deleted.

**3D viewer.** When GitHub Pages is enabled for the repository (Settings >
Pages > Source: GitHub Actions), the template's `viewer` job publishes the GDS
from CI to the repository's Pages site, a page that opens it in the
[Tiny Tapeout GDS viewer](https://gds-viewer.tinytapeout.com). Pages is not
enabled for this repository, so the job skips the deploy and leaves a notice.
The GDS, OASIS, LEF, SPEF files and netlist are in each `gds` run's
`tt_submission` artifact.

## What is on the pins

| pin | run mode (`uio[7]` = 0) | load mode (`uio[7]` = 1) |
|-----|-----|-----|
| `ui_in[7:0]` | unused | program byte in: op byte (opcode in `ui[3:0]`), then arg byte |
| `uo_out[7:0]` | the CPU's output port | readback: the stored byte at the load position |
| `uio[3:0]` (out) | program counter | word address (the program counter is the load address) |
| `uio[4]` (out) | high for the one cycle after OUT writes the port | 0, from the moment `uio[7]` rises |
| `uio[5]` (out) | 0, from the moment `uio[7]` falls | byte phase: 0 = op byte next, 1 = arg byte next |
| `uio[6]` (in) | ignored | 1 = step through without writing (read back) |
| `uio[7]` (in) | 0 = run | 1 = load: the CPU stops |
| `rst_n` | low = synchronous reset (mini8's `rst` is `~rst_n`): clears the CPU, the program counter and the byte phase, not the program | |

Run mode keeps the fixed-ROM build's mapping: output port on `uo_out`,
program counter on `uio[3:0]`, "new value" strobe on `uio[4]`. In the
fixed-ROM build the strobe was
`pc == 7`, because the ROM's OUT sits at address 6; here it is a flip-flop
set by OUT, since OUT can be anywhere.

**Loading.** Hold `rst_n` low for one rising edge, set `uio[7]` = 1, release
`rst_n`, then present 32 bytes on `ui_in`, one per rising edge: op byte and
arg byte of word 0, then word 1, and so on. A word `{op, arg}` in mini8's hex
notation (`12'hA04` = JMP 4) goes in as `0A 04`. After 32 bytes the address
has wrapped to 0; drop `uio[7]` and the next edge executes word 0, exactly as
after a reset. After a partial load, pulse `rst_n` to start at word 0 (the
other words keep what they held). To read the program back: reset, set
`uio[7]` = `uio[6]` = 1, and read `uo_out` before each of 32 edges. Byte
sequences for the Fibonacci and countdown programs are in
[docs/info.md](docs/info.md).

**Changing mode mid-word.** Load mode and run mode share the program counter,
so a reset is the way to start a load at word 0. Without one:

- Dropping `uio[7]` after an op byte runs the program from that word, which
  now holds the new op and the old arg.
- Run mode clears the byte phase, so raising `uio[7]` again without a reset
  goes on loading at the CPU's current pc, op byte first.
- `uio[5]` shows the byte phase only in load mode and `uio[4]` the strobe
  only in run mode, so both follow `uio[7]` at once.

## Design choices

- **16 words of 12 bits, loaded as two bytes each.** mini8's instructions are
  12 bits (`LDI` carries an 8-bit immediate), so a 16 x 8-bit memory would
  have meant a new encoding. Loading 12 bits in one clock would need 13 input
  pins with the load strobe; the tile has 8 dedicated inputs, and `uio[5:0]`
  stay outputs to keep the fixed-ROM build's run-mode pins. Two bytes per word over
  `ui_in` costs 32 clocks per program and no extra logic beyond a byte-phase
  flip-flop.
- **Flip-flops, not latches.** Latches would take less area but need a
  glitch-free write pulse and latch-aware timing; flip-flops with an enable
  are what every step of the flow handles routinely.
- **The program counter is the load address.** In load mode the CPU stops
  and `pc` steps once per two bytes, so there is no second address counter,
  `uio[3:0]` shows the load address for free, and the memory's one read
  multiplexer serves both instruction fetch and readback.
- **Reset does not clear the program**, so a reset restarts the loaded
  program. The CPU's registers hold during load mode, so after a full load
  from reset the CPU is exactly in its reset state.
- **The read multiplexer is written as a balanced tree on the pc bits**
  (`a0`..`a7`, `b0`..`b3`, `c0`, `c1`). Written as a 16-deep `?:` chain like
  the ROM, it would reach ABC as a priority chain.
- **Emergence's Verilog subset.** Its parser has no arrays and only constant
  bit selects, so the memory is sixteen named registers `m0`..`m15` with a
  `case` on `pc` for the writes.

## Changes to the RTL

[`src/mini8_load.v`](src/mini8_load.v) is [`src/mini8.v`](src/mini8.v)
(byte-identical to Emergence at commit `70fcb754`, kept for reference and
for the diff; it is not built) with the ROM replaced
(`git diff --no-index src/mini8.v src/mini8_load.v`: 51 lines added, 18
removed):

- the 14-line ROM becomes the memory registers and their read tree;
- new ports: `load`, `wen`, `din` in; `wrote` (the strobe), `half` (byte
  phase) and `rdata` (readback) out;
- the clocked block gains an `else if (load)` branch that writes the byte and
  steps the address; run mode sets `wrote` on OUT and clears `half`. The
  datapath lines (register select, ALU, `writes_acc`, zero flag,
  `case (op)`) are unchanged.

[`src/project.v`](src/project.v) connects it to the pins, muxes `uo_out`
between the port and the readback byte, and shows the byte phase only in
load mode and the strobe only in run mode.

## Emergence's own flow

Emergence can synthesize this CPU: `mini8_load.v` stays inside the Verilog
subset its parser reads. The `emergence` workflow
([`.github/workflows/emergence.yaml`](.github/workflows/emergence.yaml), under
a minute) checks out Emergence at `ebf5e7e`, builds its `report` example
and runs it on both CPUs. Emergence's flow takes one module, so it covers
the CPU, not the Tiny Tapeout wrapper. On its own 150 nm transistor-level
cells:

| | `mini8.v` (ROM) | `mini8_load.v` |
|---|---|---|
| cells | 53 DFF, 7 FA, 403 NAND2, 205 INV, 59 NOR2, 11 XOR2 | 247 DFF, 14 FA, 8,434 NAND2, 297 INV (125 of them fan-out buffers), 72 NOR2, 16 XOR2 |
| transistors | 3,696 | 39,936 |
| equivalence, gate netlist vs RTL | 20,000 sampled points: ok | 20,000 sampled points: ok |
| fmax, Emergence's STA (1.2 V, 300 K) | 431 MHz (417 MHz with OpenSTA's worst-slew convention) | 230 MHz (223 MHz with worst slew) |
| lookups outside the 1-250 fF tables | 0 (largest load 186 fF) | 0 after fan-out repair (largest load 197 fF; 884 fF before) |

Emergence keeps r3 and the zero flag in the ROM version too: its synthesis
does not remove registers that nothing reads, which Yosys does. Unrepaired,
29 of the loadable CPU's driven nets carry more than the 250 fF Emergence's
cells are characterised for, up to 884 fF. Since Emergence
[PR #10](https://github.com/anthony-firn/emergence/pull/10) its synthesis
splits every net that a cell or flip-flop drives past 200 fF into inverter
trees (32 nets, 125 inverters here), so every timing lookup stays inside the
tables. Module inputs are left to the timing engine's ideal drive: the
`load` input carries 884 fF, and `rst` and `wen` 691 fF each. Emergence
checks the repaired netlist against this Verilog with a Yosys induction
proof and against OpenSTA (4486.0 vs 4486.4 ps); see its
[external-checks.md](https://github.com/anthony-firn/emergence/blob/main/analysis/external-checks.md).
The clock is ideal there and nothing is placed. These numbers describe
Emergence's 150 nm cells, not this GF180 layout; the GF180 timing above
comes from OpenROAD.

## Tests

[`test/test.py`](test/test.py) (cocotb) drives only the tile's pins, so the
same tests run on the RTL (`test` workflow) and on the gate-level netlist from
the layout (`gl_test` job). Each test loads its program through the pins,
reads it back with `uio[6]`, runs it, and compares `uo_out`, the program
counter, the strobe and the byte phase at every cycle with an
instruction-set model,
[`test/mini8_model.py`](test/mini8_model.py), written from the instruction
table rather than from the RTL.

- `test_reset`: while `rst_n` is low the CPU sits at pc 0 with the port
  cleared.
- `test_fibonacci`: the ROM program, read out of `src/mini8.v`, loaded and run
  for 394 cycles (43 outputs, including the 8-bit wrap). Every pin equals
  the fixed-ROM chip's at every cycle (the expectation is the fixed-ROM build's test, not
  the model) and the model's.
- `test_countdown`: SUB and JZ count 10, 9, ..., 1, 0, then the program
  stops on a JMP to itself.
- `test_bit_ops`: AND, OR, XOR and ADD on r2 and r3 (0x30, 0xFC, 0xCC, 0x08),
  started by a reset after loading.
- `test_random_programs`: 300 seeded random programs (seed 20261205; the
  `RANDOM_PROGRAMS` and `RANDOM_SEED` environment variables change them).
  Each is loaded with junk in the op bytes' ignored top nibble (checking
  that `uo_out` shows the previous program's byte before each write), read
  back, and run for 64 cycles, 19,200 instructions in all, every opcode
  including the unused C-F. Half start by dropping `uio[7]` after the load
  wraps to word 0, half by a reset. Opcodes are weighted towards LDI, ST and OUT, and half
  the LDI immediates are edge values (0, 1, 0x7F, 0x80, 0xFF, powers of two),
  so ALU results and the zero flag reach the pins.
- `test_load_mode_mid_word`: `uio[7]` dropped after an op byte runs the
  half-written word (new op, old arg); raised again without a reset after
  an OUT, it shows the strobe off and the byte phase at 0, and the next word
  goes in at the CPU's pc. The whole memory is then read back.
- `test_reset_mid_load`: a reset halfway through a word, with `uio[7]` high
  and 0xFF on `ui_in`, writes nothing and clears the address and the byte
  phase; the words already loaded survive, and loading restarts at word 0.
- `test_reset_mid_run`: a reset mid-program restarts it from word 0 with the
  program intact.

Do the random programs catch bugs? Seven one-line bugs were put into
`mini8_load.v` one at a time (OR computing XOR, XOR not writing acc, ST r2
writing r3, SUB reversed, JZ inverted, the zero flag ignoring bit 7, JMP
dropping address bit 0), and 300 programs from the same generator ran on
each in Icarus Verilog: every bug changed the pins in 4 to 122 of them.
Some are caught by the directed tests too, but not all: the zero flag
ignoring bit 7 is caught only by the random programs (4 of 300), because no
directed program produces 0x80. The readback checks catch load-path bugs.
A readback that shows the other byte of the word while writing passed all
300 programs until the write-pass check was added; with the check, all 300
catch it in an Icarus harness that runs the same programs and checks. The
cocotb test can check 299 of them, since the first program has no known
predecessor to compare against.

Locally: `cd test && make` (needs Icarus Verilog and
`pip install -r test/requirements.txt`).

## Changes to the Tiny Tapeout template

- `.github/workflows/gds.yaml`: the `viewer` job runs only while the
  repository is public, because it publishes the GDS on GitHub Pages, which
  is public. It deploys only if Pages is enabled (Settings > Pages > Source:
  GitHub Actions) and skips with a notice otherwise. It is
  `continue-on-error`, so the `gds` result reports the build, precheck and
  GL test, not the Pages deploy.
- `.github/workflows/emergence.yaml`: added (above). Not part of the
  template's flow.
- Every workflow: Actions pinned to commit SHAs (tag in a comment), and a
  read-only `GITHUB_TOKEN` (`permissions: contents: read`).
- `src/config.json`: `CLOCK_PERIOD` 20 -> 25 ns as in the fixed-ROM build;
  `RUN_POST_GRT_DESIGN_REPAIR` and `RUN_POST_GRT_RESIZER_TIMING` on, and
  `EXTRA_EXCLUDED_CELLS` keeps the delay cells (`dly*`) out of buffering;
  `SIGNOFF_SDC_FILE` points the post-route STA at
  [`src/signoff.sdc`](src/signoff.sdc), LibreLane's own `base.sdc` at
  33.3 ns (see Results). Everything else is the template's flow and
  configuration.

## Credits and license

Template and flow: [Tiny Tapeout](https://tinytapeout.com)
([ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template),
[tt-gds-action](https://github.com/TinyTapeout/tt-gds-action)).
mini8 comes from Emergence. Both are Apache-2.0, and so is this repository
([LICENSE](LICENSE)).
