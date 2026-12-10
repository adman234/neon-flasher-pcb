# Neon flasher PCB: bill of materials

| Ref | Qty | Part | Notes |
|---|---|---|---|
| LP1–LP9 | 9 | NE-2 neon lamp, wire leads | Stand upright. Spread the leads to holes 0.4" (10.16 mm) apart |
| C1–C9 | 9 | 1 µF, ≥ 250 V DC film (polyester or polypropylene) | **15 mm lead pitch**, body ≤ 18 × 10.5 mm. No electrolytics, no ceramics |
| RT1–RT9 | 9 | ¼ W metal film, rated ≥ 250 V | About 10 mm lead spacing. Values per channel in the table below |
| RT sockets | 18 | Turned-pin (machined) socket contacts | Cut single pins from a round-pin SIP strip. Check the pin fits a 1.0 mm hole; drill up if yours are fatter |
| RB1–RB9 | 9 | 4.7 kΩ ¼ W | 0.4" (10.16 mm) lead spacing |
| RBL | 1 | 1 MΩ ½ W, rated ≥ 250 V | 0.5" (12.7 mm) lead spacing. Drains the caps after power-off |
| J1 | – | Supply wires, soldered in | Two pads 0.4" apart, marked +100V IN and GND. No screw terminal: its pins need bigger holes than 1.0 mm |
| MH1–MH4 | 4 | M3 nylon standoffs and nylon screws | 3.2 mm holes, 93.6 mm square pattern |
| PCB | 1 | Single-sided FR-4, 1 oz copper, 1.6 mm thick | Cut to 101.6 × 101.6 mm (4.0") |

## Values for each channel

Timing resistors are mixed so that neighbouring lamps flash at different rates.
The kit is 2 each of 2.2, 2.7, 3.9 and 4.7 MΩ, plus one 3.3 MΩ.

| Channel | Lamp | Timing R | Value | ≈ Flashes/s | Series R | Value | Cap | Value |
|---|---|---|---|---|---|---|---|---|
| CH1 | LP1 | RT1 | 2.2 MΩ | 0.9 | RB1 | 4.7 kΩ | C1 | 1 µF 250 V |
| CH2 | LP2 | RT2 | 3.9 MΩ | 0.5 | RB2 | 4.7 kΩ | C2 | 1 µF 250 V |
| CH3 | LP3 | RT3 | 2.7 MΩ | 0.7 | RB3 | 4.7 kΩ | C3 | 1 µF 250 V |
| CH4 | LP4 | RT4 | 4.7 MΩ | 0.4 | RB4 | 4.7 kΩ | C4 | 1 µF 250 V |
| CH5 | LP5 | RT5 | 3.3 MΩ | 0.6 | RB5 | 4.7 kΩ | C5 | 1 µF 250 V |
| CH6 | LP6 | RT6 | 4.7 MΩ | 0.4 | RB6 | 4.7 kΩ | C6 | 1 µF 250 V |
| CH7 | LP7 | RT7 | 2.7 MΩ | 0.7 | RB7 | 4.7 kΩ | C7 | 1 µF 250 V |
| CH8 | LP8 | RT8 | 2.2 MΩ | 0.9 | RB8 | 4.7 kΩ | C8 | 1 µF 250 V |
| CH9 | LP9 | RT9 | 3.9 MΩ | 0.5 | RB9 | 4.7 kΩ | C9 | 1 µF 250 V |

Flash rates are estimates at 100 V. Lamps vary, so tune by eye with the socketed RT: higher value = slower.
Don't go below about 2 MΩ, or a lamp may stay lit.

Off-board (yours): 12 V supply, fuse and boost converter set to about 100 V DC, current-limited.
If your boost can deliver more than a few mA, add a 47 kΩ 1 W resistor in series with its output
as a touch-current limit.

## Drill list
| Hole | Count | For |
|---|---|---|
| 1.0 mm | 76 | Everything: lamps, RT, RB, caps, RBL, J1 |
| 3.2 mm | 4 | Mounting |

Every coordinate is in `out/drill.csv`.
