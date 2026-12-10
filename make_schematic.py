#!/usr/bin/env python3
"""Draws out/schematic.svg for the 9-channel neon flasher."""
import os

import schemdraw
import schemdraw.elements as elm

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "schematic.svg")

with schemdraw.Drawing(file=OUT, show=False) as d:
    d.config(fontsize=11, unit=2.6)
    d += elm.Dot(open=True).label("J1 +\n~100 V DC in", loc="left")
    d += elm.Line().right(1.5)
    d += (hv := elm.Dot().label("HV rail", loc="top"))
    d.push()
    d += elm.Resistor().down().label("RBL\n1 MΩ ½ W", loc="bottom")
    d += elm.Ground()
    d.pop()
    d += elm.Line().right(3.5)
    d += elm.Dot()
    d += (rt := elm.Resistor().down().label("R_T\n2.2–4.7 MΩ\nsocketed", loc="bottom"))
    d += (n := elm.Dot().label("N", loc="left"))
    d.push()
    d += (c := elm.Capacitor().down().label("C  1 µF\n250 V film", loc="bottom"))
    d += elm.Ground()
    d.pop()
    d += elm.Line().right(3)
    d += (rb := elm.Resistor().down().label("R_B\n4.7 kΩ", loc="bottom"))
    d += elm.Dot().label("L", loc="right")
    d += (lp := elm.Lamp().down().label("NE-2", loc="bottom"))
    d += elm.Ground()
    d += elm.EncircleBox([rt, n, c, rb, lp], padx=0.9, pady=0.6).linestyle("--").label(
        "×9 channels, CH1–CH9", loc="top")
    d += elm.Dot(open=True).at((0, -4.5)).label("J1 −\n0 V", loc="left")
    d += elm.Ground()
print("wrote", OUT)
