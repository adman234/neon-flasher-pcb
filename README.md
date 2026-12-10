# Neon flasher PCB (9 channels, laser-engraved)

Nine NE-2 lamps on a 1.5" grid, each flashing at its own rate. The board is 4" × 4" single-sided FR-4,
with the copper removed on a galvo fiber laser. It is powered by an off-board ~100 V DC supply.

## Files
| File | What it is |
|---|---|
| `out/LASER_copper_side_MIRRORED.svg` (`.dxf`) | **The laser file.** Already mirrored, for engraving copper side up. Black = remove copper, red = board outline (don't burn it) |
| `out/check_print.pdf` | 1:1 pages: top view with part outlines and labels, copper side, case drill template, plus a parts-and-values page |
| `out/copper_top_view.svg`, `out/preview_*.png` | Pictures for review |
| `out/drill.csv` | Every hole: size and position (top-view and copper-side x) |
| `out/LASER_component_side_marking.svg` (`.dxf`) | Optional: part outlines and labels for the bare (component) side. Not mirrored. Use the lightest setting that leaves a visible mark |
| `out/schematic.svg` | Circuit |
| `out/drc_report.txt` | Clearance check result |
| `BOM.md` | Parts, the value for every resistor and cap, and the drill list |
| `gen_pcb.py`, `make_schematic.py` | Generators. Edit the numbers and re-run to change anything |

Regenerate: `.venv\Scripts\python.exe gen_pcb.py` (it prints the clearance check and exits non-zero if it fails).

## Circuit (per channel, ×9)
HV → R_T → node N. C from N to 0 V. N → R_B → lamp → 0 V. Plus one 1 MΩ bleeder across the input.
Every lamp has its own R_T, C and R_B.

Flash rate at 100 V, assuming the lamp strikes at about 73 V and goes out at about 55 V:

| R_T | Flashes |
|---|---|
| 2.2 MΩ | ~0.9 per second |
| 3.3 MΩ | ~0.6 per second |
| 4.7 MΩ | ~0.4 per second |

Below about 2 MΩ a lamp may latch on steadily. A lamp that strikes at 85–90 V will be much slower,
so tune by eye with the socketed R_T. Supply voltage matters a lot at 100 V: a few volts more speeds every channel up.

## Layout rules (all met, see `out/drc_report.txt`)
| Rule | Value |
|---|---|
| Holes | 1.0 mm for every part (mounting holes 3.2 mm for M3) |
| Pads | 5.0 mm round, each with a 0.6 mm bare centring dot for the drill |
| Traces | 3.0 mm |
| Gap between any two nets | at least 4.0 mm |
| Copper to board edge | at least 2.0 mm (ground). High voltage stays 14.5 mm from the edge, lamp and timing nodes 9 mm |
| Mounting holes | 5 mm of bare board all round each hole |
| Text | at least 1 mm from every pad, hole and copper edge |

- **Ground:** one continuous ground pour, no floating copper and no wire links. The 100 V trunks run between the lamp rows and never reach the edge, so the ground copper goes all the way round the board.
- **Copper-side labels:** every part (LP, RT, RB, C), RBL, +100V IN and GND, a high-voltage warning and a version line are cut into the ground copper in a thin single-stroke font (Hershey Simplex, 0.25 mm lines). They read correctly on the copper side, which also tells you the artwork wasn't flipped. A few designators (mostly RT) sit a little away from their part because the copper right next to them carries signal. The component-side marking and page 1 of the check print put every label right beside its part.

CH1 is top-left when you look at the lamp side. The numbers run left to right, top to bottom.
## Making the board
1. **Cut the blank** to 101.6 × 101.6 mm and clean the copper (scotch-brite, then IPA).
2. **Laser** (110 mm field, LightBurn):
   - Import `LASER_copper_side_MIRRORED.svg` at its true size (105.6 mm canvas, board in the middle).
   - Fill the black layer (cross-hatch helps). Set the red outline layer to no output, or use it only to frame.
   - Lay the blank copper side up and frame against the red outline.
   - Tune passes on a scrap first. Stop when the copper is gone: burning into the epoxy leaves carbon, which conducts and spoils the megohm timing nodes.
   - The board sits close to the edge of a 110 mm field, so check the corners on the scrap for distortion.
3. **Optional component-side marking:** flip the board, frame on the red outline of `LASER_component_side_marking.svg` and mark with the lightest setting that shows. Burnt fibreglass conducts, so don't go deep; the outlines already stop 1.5 mm short of every hole.
4. **Clean** with IPA and a stiff brush until the exposed fibreglass is light-coloured, with no black soot.
5. **Leakage test, bare board.** With a meter on its highest resistance range, measure from each channel's N and L copper and from the HV trunk to the ground pour. Every reading should be open / over-range. Anything under ~100 MΩ means soot or residue: clean again. An insulation tester at 250 V is better if you have one.
6. **Drill** from the copper side, following the dots. Sizes are in `BOM.md`; positions are in `drill.csv`.
7. **Print `check_print.pdf` at 100 %** and check the 100 mm ruler. Lay the real caps, resistors and lamps on page 1 to confirm the fit.

## Assembly
1. RBL, then the RT socket pins, then RB (values per channel are in `BOM.md` and on the last page of the check print).
2. Caps.
3. Supply wires into J1: + to the pad marked +100V IN, − to GND.
4. Lamps last, upright, leads spread to the two holes. No part sits under a lamp's footprint, so any height works. Set them to reach your front panel.
5. Optional: once the timing is tuned, conformal-coat the copper side (keep it out of the sockets).

## Testing
- Set the supply to about 100 V with a low current limit, and plug in the RT values from the table.
- Time the flashes rather than probing node N: a 10 MΩ meter stalls the oscillator.
- Neon lamps strike less reliably in the dark, so check the rates inside the closed case too.

## Safety
100 V DC is a shock hazard even from a weak supply. Each 1 µF cap holds about 55–70 V; the bleeder drains them
within seconds once the supply is off, but check before handling. Nothing at HV should be touchable once the board is in its case.
