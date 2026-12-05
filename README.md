![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# mini8 on Tiny Tapeout (GF180MCU)

mini8 is the 8-bit accumulator CPU from
[Emergence](https://github.com/anthony-firn/emergence)
([`fluid/projects/mini-cpu/mini8.v`](https://github.com/anthony-firn/emergence/blob/main/fluid/projects/mini-cpu/mini8.v),
[chip write-up](https://github.com/anthony-firn/emergence/blob/main/analysis/chip.md)).
Emergence synthesizes it onto its own transistor-simulated cells. This
repository takes the same RTL through an industry-style open-source ASIC flow
to a layout that could be manufactured: the official
[Tiny Tapeout](https://tinytapeout.com) GF180 Verilog template, hardened by
LibreLane (Yosys, OpenROAD, Magic, KLayout, Netgen) on the GlobalFoundries
180 nm PDK (gf180mcuD), in GitHub Actions.

Nothing has been fabricated. Submitting it is an open decision (below).

![Layout of the 1x1 tile, rendered from the GDS by the gds workflow](docs/layout.png)

The routed tile, 346.6 x 160.7 µm, rendered from the GDS by the flow. The
CPU's logic sits in the middle; the regular rows around it are tap, endcap
and fill cells.

## Results

From the hardening run of commit `5a20020`
([run 47563709466](https://github.com/anthony-firn/tt-mini8/actions/runs/47563709466),
2026-12-05). Every job passed: `gds`, `precheck`, `gl_test`, `test`, `docs`.

| | |
|---|---|
| PDK, cells | GF180MCU (`gf180mcuD`), `gf180mcu_fd_sc_mcu7t5v0` |
| Flow | LibreLane 3.0.14, through `tt-gds-action@ttgf26c` |
| Tile | 1x1: die 346.64 x 160.72 µm (55,712 µm²) |
| Synthesis (Yosys) | 276 cells, 44 of them flip-flops |
| After place and route | 766 standard cells: the 276 logic cells, 48 timing-repair buffers, 16 clock-tree cells, 348 tap and 78 endcap cells; plus 1,059 fill cells |
| Utilization | 21.6 % of the core area |
| Routed wire length | 10,446 µm |
| Clock constraint | 25 ns (40 MHz) |
| Setup slack, worst | +0.34 ns at ss, 125 °C, 3.0 V; +10.6 ns at tt, 25 °C, 3.3 V; +14.7 ns at ff, -40 °C, 3.6 V. No violations at any of the 9 corners (3 process/voltage/temperature x 3 extraction) |
| Hold slack, worst | +0.42 ns (ff). No violations |
| Max frequency, from the slack | about 69 MHz typical (14.4 ns), about 40.5 MHz at the slow corner (24.7 ns). An estimate from one run's slack, not a sweep |
| Critical path | program counter -> ROM decode -> register select -> ripple-carry add -> `acc[7]` |
| DRC | 0 errors: Magic, the KLayout GF180MCU deck (163 rule groups, in precheck) and the router |
| LVS (Netgen) | 0 errors: the layout matches the netlist |
| Antenna | 0 violating nets |
| Tiny Tapeout precheck | 13 of 13 checks pass |
| Gate-level simulation | 3 of 3 cocotb tests pass on the netlist from the layout (functional, unit-delay cells) |
| Power | 1.4 mW at the typical corner (1.7 mW at the fast corner, 3.6 V), at 40 MHz: OpenROAD's estimate with its default switching activity, not a measurement |
| Warnings | 34 max-slew warnings at the slow corner (up to 3.74 ns against a 3.0 ns limit) on two high-fanout select nets, and 1 max-capacitance warning at the fast corner. LibreLane's GF180 settings do not treat these as errors. |

The first hardening used the template's 20 ns clock
([run 47562700527](https://github.com/anthony-firn/tt-mini8/actions/runs/47562700527)).
It also passed DRC, LVS, precheck and the gate-level tests, and met setup at
the typical (+7.5 ns) and fast corners, but missed it at the slow corner by
2.4 ns on the same path. LibreLane's GF180 settings only flag typical-corner
violations, so the run was green anyway. The clock constraint was relaxed to
25 ns so that every corner passes.

The flip-flop count checks out against Emergence: its synthesis keeps 53
flip-flops (pc 4, acc, r0-r3 and port 8 each, zero flag 1). Here r3 (8) and
the zero flag (1) are removed because the ROM never uses them, leaving 44.
The routed netlist still has `cpu.acc`, `cpu.r0`, `cpu.r1` and `cpu.r2`.

**3D viewer.** The template's `viewer` job publishes the GDS to GitHub Pages
and links it into the [Tiny Tapeout GDS viewer](https://gds-viewer.tinytapeout.com).
It is skipped while this repository is private (see below). The GDS, OASIS,
LEF, SPEF files and netlist are in each `gds` run's `tt_submission` artifact.

## What is on the pins

| pin | signal |
|-----|--------|
| `uo_out[7:0]` | the CPU's output port: 1, 2, 3, 5, 8, 13, ... (8-bit, wraps) |
| `uio_out[3:0]` | program counter: 0 to 12, then 4 to 12 repeatedly |
| `uio_out[4]` | high for the one cycle after OUT writes the port |
| `uio[7:5]`, `ui_in[7:0]` | unused (inputs) |
| `rst_n` | low = synchronous reset (mini8's `rst` is `~rst_n`) |

mini8 has no input port: its program is a 16-word ROM inside the CPU. So the
wrapper ([`src/project.v`](src/project.v)) only connects what the CPU drives,
and there is no way to load another program without changing the CPU. How it
works and how to test it: [docs/info.md](docs/info.md).

## Changes to the RTL

None. [`src/mini8.v`](src/mini8.v) is byte-identical to Emergence at commit
`70fcb754` (sha256 `21ff866e43aa658f91e7b20923abda3328ea7c60b3d5701b8a0d6fb93f6222c3`).
It already met the flow's needs: synchronous reset, no `initial` blocks,
one clock. The flow's Verilator lint gives one warning on it,
`CASEINCOMPLETE` at line 52: `case (op)` has no `default`. Opcodes it does
not list leave the registers unchanged, which is the intent; a `default: ;`
in Emergence would silence the warning.

Because the program is fixed in ROM, synthesis removes what the program never
reaches: register r3, the zero flag and the SUB, AND, OR, XOR and JZ paths.
The layout is the Fibonacci machine the ROM describes, not the full
instruction set.

## Tests

[`test/test.py`](test/test.py) (cocotb) drives only the tile's pins, so the
same tests run on the RTL (`test` workflow) and on the gate-level netlist from
the layout (`gl_test` job):

- `test_reset`: while `rst_n` is low the CPU sits at pc 0 with the port cleared.
- `test_fibonacci`: every pin checked cycle by cycle against the program for
  43 outputs (about 390 cycles), including the 8-bit wrap
  (... 144, 233, 121, 98, 219, ...).
- `test_reset_mid_run`: reset in the middle of the program clears the CPU on
  the next clock edge and the sequence restarts at 1.

Locally: `cd test && make` (needs Icarus Verilog and `pip install -r test/requirements.txt`).

## Submit to Tiny Tapeout: open decision

Nothing has been submitted, ordered or paid for. Checked on 2026-12-05:

| | |
|---|---|
| Open shuttles | GF26c and GF26e: GF180MCU, run with [wafer.space](https://wafer.space). This repository is built for them (gf180mcuD). |
| Deadline | Both close 2026-12-07 20:00 UTC |
| Tiles left | GF26c: 0 of 159. GF26e: 1 of 160 |
| Price | EUR 70 per tile. A devkit (the chip on a carrier board, plus the demo board) is EUR 300, or EUR 100 for one subsidized devkit per order while they last (GF26e: 181 of 200 left), plus EUR 15 shipping per devkit. One tile and one subsidized devkit: EUR 185. Tax, if any, is added at checkout. |
| Delivery | Tiny Tapeout's FAQ: 6 to 9 months to manufacture, up to a year in total |
| Next shuttles | The SKY130 (ChipFoundry, `ttsky27a`) and IHP (`ttihp27a`) templates were updated on 2026-12-03/04, but those shuttles were not open yet |

Sources: the "Our open shuttles" list on [tinytapeout.com](https://tinytapeout.com)
([source](https://github.com/TinyTapeout/tinytapeout_www/blob/main/content/_index.en.md));
tiles and deadlines from `https://app.tinytapeout.com/api/shuttles/ttgf26c`
and `.../ttgf26e`; prices from the price table behind the
[calculator](https://app.tinytapeout.com/calculator?tiles=1&pcbs=1); delivery
from the [FAQ](https://tinytapeout.com/faq/#when-will-the-chips-get-manufactured).

What submitting would involve:

- Tiny Tapeout's [terms](https://tinytapeout.com/terms/) publish every
  submitted design and its documentation, under Apache-2.0. So this repository
  would go public first, and the viewer job would then need GitHub Pages
  (Settings > Pages > Source: GitHub Actions).
- Sign in at [app.tinytapeout.com](https://app.tinytapeout.com) with GitHub,
  pay, create the project from this repository, and submit before the
  deadline. Fixes after that need a new submission, still before the deadline.
- For a later SKY130 or IHP shuttle: take that template's workflows (action
  tag and `pdk`), its gate-level library paths in `test/Makefile` and its
  `src/config.json`, then re-harden. The RTL, tests and docs carry over.

## Changes to the Tiny Tapeout template

- `.github/workflows/gds.yaml`: the `viewer` job is skipped while the
  repository is private, because it publishes the GDS on GitHub Pages, which
  is public. To use it once the repository is public, enable Pages
  (Settings > Pages > Source: GitHub Actions) and push.
- `src/config.json`: `CLOCK_PERIOD` 20 -> 25 ns, so that setup is met at the
  slow corner too (see Results). Everything else is the template's flow and
  configuration, unchanged.

## Credits and license

Template and flow: [Tiny Tapeout](https://tinytapeout.com)
([ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template),
[tt-gds-action](https://github.com/TinyTapeout/tt-gds-action)).
mini8 comes from Emergence. Both are Apache-2.0, and so is this repository
([LICENSE](LICENSE)).
