#!/usr/bin/env python3
"""Neon flasher PCB generator.

9-channel NE-2 relaxation flasher (GE Glow Lamp Manual Fig. 2.1a), single-sided FR-4,
copper removed with a galvo fiber laser. Every coordinate is in mm, top view
(component side), origin at the top-left corner of the board, y pointing down.

Run:  .venv\\Scripts\\python.exe gen_pcb.py
Writes everything into out/ and prints a clearance (DRC) report. Exits non-zero if a rule fails.
"""
import csv
import functools
import itertools
import os
import sys

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.prepared import prep

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# ---------------------------------------------------------------- rules
B = 101.6                 # board is B x B (4.0 in)
LAMP = [12.7, 50.8, 88.9]  # 3 x 3 lamp grid, 1.5 in pitch, centred
HOLE = 1.0                # every component hole
PAD_D = 5.0               # every pad
TRACE_W = 3.0             # every trace
CLEAR = 4.0               # minimum copper gap between any two nets
EDGE_SETBACK = 2.0        # copper kept this far from the board edge
LASER_OVERRUN = 1.0       # removal area extends this far past the edge
DRILL_DOT = 0.6           # bare centring dot in every pad
SLIVER = 1.2              # GND pour narrower than this is removed
MOUNT = [(4.0, 4.0), (B - 4.0, 4.0), (4.0, B - 4.0), (B - 4.0, B - 4.0)]
MOUNT_HOLE = 3.2          # M3
MOUNT_CLEAR = 5.0         # bare board around the edge of each mounting hole
MOUNT_KEEPOUT = MOUNT_HOLE / 2 + MOUNT_CLEAR
BODY_GAP_WARN = 0.3       # warn if two part bodies come closer than this

FONT = "futural"          # Hershey Simplex: the classic single-stroke PCB legend font
TEXT_STROKE = 0.25        # width of the cut that forms each letter stroke
TEXT_CLEAR = 1.0          # text stays this far from pads, holes and the edge of the copper
LABEL_H = 1.5             # cap height of part designators
POWER_H = 1.8             # cap height of the power input labels
MARK_W = 0.25             # component-side marking line width
MARK_HOLE_CLEAR = 1.5     # component-side marks stay this far from any hole edge

# R_T value (MOhm) for each channel: mixed so that neighbouring lamps flash at different rates.
RT_VALUES = {1: 2.2, 2: 3.9, 3: 2.7, 4: 4.7, 5: 3.3, 6: 4.7, 7: 2.7, 8: 2.2, 9: 3.9}
RATE = {2.2: "0.9", 2.7: "0.7", 3.3: "0.6", 3.9: "0.5", 4.7: "0.4"}  # flashes per second, ~100 V

# Which way each column / row of clusters faces. +x side of a cluster holds the L / N / HV
# copper, -x side the GND pads; +y points from the lamp toward its HV trunk.
SX = [1, -1, -1]
SY = [1, -1, -1]
TRUNK_Y = [31.75, 69.85]           # HV trunks between the lamp rows
ROW_TRUNK = [0, 0, 1]              # which trunk each lamp row hangs from
LINK_X = 66.45                     # vertical HV link between the two trunks

pads, traces, bodies, labels = [], [], [], []


def pad(ref, pin, x, y, net, hole=HOLE, d=PAD_D):
    pads.append(dict(ref=ref, pin=pin, x=x, y=y, net=net, hole=hole, d=d))


def trace(net, pts, w=TRACE_W):
    traces.append(dict(net=net, pts=pts, w=w))


def body(ref, geom, value=""):
    bodies.append(dict(ref=ref, geom=geom, value=value))


def rect(cx, cy, w, h):
    return box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


# ---------------------------------------------------------------- channels
# Cluster in local coordinates: lamp at (0, 0). Pads (x, y):
#   lamp  B GND (-5.08, 0)     A L (5.08, 0)          0.4 in apart
#   R_B   L (10.8, -1.16)  ->  N (10.8, 9.0)          0.4 in
#   C     - GND (-7.5, 9.0)    + N (7.5, 9.0)         15 mm film cap
#   R_T   N (14.3, 9.0)    ->  HV (14.3, trunk)       socketed, sits on the HV trunk
hv_x = []
for row in range(3):
    for col in range(3):
        i = row * 3 + col + 1
        lx, ly, sx, sy = LAMP[col], LAMP[row], SX[col], SY[row]
        ty = abs(TRUNK_Y[ROW_TRUNK[row]] - ly)

        def T(x, y, lx=lx, ly=ly, sx=sx, sy=sy):
            return (lx + sx * x, ly + sy * y)

        n, l = f"N{i}", f"L{i}"
        pad(f"LP{i}", "A", *T(5.08, 0), l)
        pad(f"LP{i}", "B", *T(-5.08, 0), "GND")
        pad(f"RB{i}", "1", *T(10.8, 9.0), n)
        pad(f"RB{i}", "2", *T(10.8, -1.16), l)
        pad(f"C{i}", "+", *T(7.5, 9.0), n)
        pad(f"C{i}", "-", *T(-7.5, 9.0), "GND")
        pad(f"RT{i}", "1", *T(14.3, ty), "HV")
        pad(f"RT{i}", "2", *T(14.3, 9.0), n)
        trace(l, [T(5.08, 0), T(10.8, -1.16)])
        trace(n, [T(7.5, 9.0), T(14.3, 9.0)])
        body(f"LP{i}", Point(T(0, 0)).buffer(3.1, 32), "NE-2")
        body(f"RT{i}", rect(*T(14.3, (9.0 + ty) / 2), 2.5, 6.5), f"{RT_VALUES[i]}M")
        body(f"RB{i}", rect(*T(10.8, 3.92), 2.5, 6.5), "4.7k")
        body(f"C{i}", rect(*T(0, 9.0), 18.0, 10.5), "1uF 250V")
        labels += [dict(s=f"LP{i}", at=T(0, -4.5), ref=f"LP{i}", h=LABEL_H),
                   dict(s=f"RT{i}", at=T(14.3, (9.0 + ty) / 2), ref=f"RT{i}", h=LABEL_H),
                   dict(s=f"RB{i}", at=T(10.8, 3.92), ref=f"RB{i}", h=LABEL_H),
                   dict(s=f"C{i}", at=T(-3.0, 9.0), ref=f"C{i}", h=LABEL_H)]
        if row == 0:
            hv_x.append(T(14.3, 0)[0])

# ---------------------------------------------------------------- input section
# J1: two wire pads, 0.4 in apart (no screw terminal: its pins would need bigger holes).
J1 = [(17.0, TRUNK_Y[0]), (17.0 - 10.16, TRUNK_Y[0])]
RBL = [(19.0, TRUNK_Y[1]), (19.0 - 12.7, TRUNK_Y[1])]
pad("J1", "+", *J1[0], "HV")
pad("J1", "-", *J1[1], "GND")
pad("RBL", "1", *RBL[0], "HV")
pad("RBL", "2", *RBL[1], "GND")
body("RBL", rect((RBL[0][0] + RBL[1][0]) / 2, TRUNK_Y[1], 9.5, 3.4), "1M 1/2W")

# ---------------------------------------------------------------- HV distribution
# Two trunks joined by one link: a tree that never touches the board edge, so the GND
# pour runs all the way round the board in one piece.
trace("HV", [(J1[0][0], TRUNK_Y[0]), (max(hv_x), TRUNK_Y[0])])
trace("HV", [(RBL[0][0], TRUNK_Y[1]), (max(hv_x), TRUNK_Y[1])])
trace("HV", [(LINK_X, TRUNK_Y[0]), (LINK_X, TRUNK_Y[1])])

# ---------------------------------------------------------------- labels
# Placed first (they need the most room), then the part designators. 'at' is where the
# search starts; each label goes to the nearest spot with room for it.
ORDER = {"RT": 0, "RB": 1, "LP": 2, "C": 3}
labels.sort(key=lambda lb: ORDER[lb["s"].rstrip("0123456789")])
for lb in labels:
    lb.update(sizes=(LABEL_H, 1.2), radius=20)
labels[:0] = [dict(s="+100V IN", at=(J1[0][0], TRUNK_Y[0] + 6), ref="J1+", h=POWER_H, sizes=(POWER_H, 1.5),
                   radius=20),
              dict(s="GND", at=(J1[1][0], TRUNK_Y[0] + 6), ref="J1-", h=POWER_H),
              dict(s="RBL", at=((RBL[0][0] + RBL[1][0]) / 2, TRUNK_Y[1] + 5), ref="RBL", h=LABEL_H),
              dict(s="HIGH VOLTAGE 100V DC", at=(B / 2, 61.0), h=2.0, radius=60, step=1.0),
              dict(s="NEON FLASHER v2", at=(B / 2, 3.5), h=1.6, radius=60, step=1.0)]
# Small anchor bodies for the J1 pads so their labels sit next to the right pad.
anchors = {"J1+": Point(J1[0]).buffer(PAD_D / 2), "J1-": Point(J1[1]).buffer(PAD_D / 2)}


# ---------------------------------------------------------------- geometry
def polys(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


@functools.lru_cache(maxsize=None)
def text_geom(s, h, rot=0):
    """Text centred on (0, 0), y down, cap height h, as cut strokes; rot 90 reads bottom to top."""
    from HersheyFonts import HersheyFonts
    f = HersheyFonts()
    f.load_default_font(FONT)
    f.normalize_rendering(10.0)
    ys = [y for seg in f.lines_for_text("H") for _, y in seg]
    k = h / (max(ys) - min(ys))
    g = unary_union([LineString([(x * k, -y * k) for x, y in seg]).buffer(TEXT_STROKE / 2, 8)
                     for seg in f.lines_for_text(s)])
    x0, y0, x1, y1 = g.bounds
    g = affinity.translate(g, -(x0 + x1) / 2, -(y0 + y1) / 2)
    return affinity.rotate(g, -rot, origin=(0, 0)) if rot else g


def place(s, x, y, h, rot, mirrored):
    g = affinity.translate(text_geom(s, h, rot), x, y)
    return affinity.scale(g, -1, 1, origin=(x, y)) if mirrored else g


def place_labels(room, mirrored):
    """Put every label at the nearest spot inside room, preferring spots closest to its own part."""
    texts, placed, failed = [], [], []
    used = Polygon()
    owners = {b_["ref"]: b_["geom"] for b_ in bodies}
    owners.update(anchors)
    for lb in labels:
        ok_room = prep(room.difference(used))
        ax_, ay_ = lb["at"]
        step, rad = lb.get("step", 0.4), lb.get("radius", 16)
        n = int(rad / step)
        cands = [(ax_ + dx * step, ay_ + dy * step) for dx in range(-n, n + 1) for dy in range(-n, n + 1)]
        cands = sorted((c for c in cands if (c[0] - ax_) ** 2 + (c[1] - ay_) ** 2 <= rad * rad),
                       key=lambda c: (c[0] - ax_) ** 2 + (c[1] - ay_) ** 2)
        own = owners.get(lb.get("ref"))
        found = None
        for strict, h in [(st, h) for st in ([True, False] if own is not None else [False])
                          for h in lb.get("sizes", (lb["h"],))]:
            for cx, cy in cands:
                for rot in lb.get("rots", (0, 90)):
                    g = place(lb["s"], cx, cy, h, rot, mirrored)
                    if not ok_room.contains(box(*g.bounds)):
                        continue
                    if strict:
                        c = Point(cx, cy)
                        d_own = c.distance(own)
                        if any(c.distance(v) < d_own for r, v in owners.items() if r != lb["ref"]):
                            continue
                    found = (cx, cy, rot, g, strict, h)
                    break
                if found:
                    break
            if found:
                break
        if not found:
            failed.append(lb["s"])
            continue
        cx, cy, rot, g, strict, h = found
        placed.append(dict(s=lb["s"], x=cx, y=cy, h=h, rot=rot, near=strict, ref=lb.get("ref")))
        texts.append(g)
        used = used.union(box(*g.bounds).buffer(TEXT_CLEAR))
    return placed, failed, texts


def build():
    net_parts = {}
    for p in pads:
        net_parts.setdefault(p["net"], []).append(Point(p["x"], p["y"]).buffer(p["d"] / 2, 48))
    for t in traces:
        net_parts.setdefault(t["net"], []).append(LineString(t["pts"]).buffer(t["w"] / 2, 24))
    nets = {k: unary_union(v) for k, v in net_parts.items()}

    board = box(0, 0, B, B)
    area = board.buffer(-EDGE_SETBACK, join_style=2)
    mounts = unary_union([Point(m).buffer(MOUNT_KEEPOUT, 64) for m in MOUNT])
    keepout = unary_union([g.buffer(CLEAR, 24) for k, g in nets.items() if k != "GND"]).union(mounts)
    gnd = area.difference(keepout)
    gnd = gnd.buffer(-SLIVER / 2, 16).buffer(SLIVER / 2, 16)  # drop slivers
    gnd = gnd.union(nets.get("GND", Polygon())).intersection(area).difference(mounts)

    # text room: inside the pour, TEXT_CLEAR from its edge and from every pad
    pad_zone = unary_union([Point(p["x"], p["y"]).buffer(p["d"] / 2 + TEXT_CLEAR, 32) for p in pads])
    room = gnd.buffer(-TEXT_CLEAR, 16).difference(pad_zone)
    placed, failed, texts = place_labels(room, True)
    # component side: no copper limits there, so labels go right next to their parts
    holes = unary_union([Point(p["x"], p["y"]).buffer(p["hole"] / 2 + MARK_HOLE_CLEAR, 24) for p in pads]
                        + [Point(m).buffer(MOUNT_HOLE / 2 + MARK_HOLE_CLEAR, 32) for m in MOUNT])
    outl = unary_union([b_["geom"].boundary.buffer(MARK_W / 2 + 0.5, 8) for b_ in bodies])
    cs_room = box(0, 0, B, B).buffer(-EDGE_SETBACK, join_style=2).difference(holes).difference(outl)
    cs_placed, cs_failed, _ = place_labels(cs_room, False)
    txt = unary_union(texts) if texts else Polygon()
    gnd = gnd.difference(txt)

    gnd_pts = [Point(p["x"], p["y"]) for p in pads if p["net"] == "GND"]
    pieces = polys(gnd)
    kept = [g for g in pieces if any(g.intersects(pt) for pt in gnd_pts)]
    # letter counters (inside of O, A, 0 ...) stay, so letters keep their shape
    zone = unary_union([box(*t.bounds).buffer(0.3) for t in texts]) if texts else Polygon()
    counters = [g for g in pieces if g not in kept and g.within(zone)]
    floating = len(pieces) - len(kept) - len(counters)
    nets["GND"] = unary_union(kept)

    for p in pads:  # bare drill-centring dot in every pad
        nets[p["net"]] = nets[p["net"]].difference(Point(p["x"], p["y"]).buffer(DRILL_DOT / 2, 16))
    extra = unary_union([Point(m).buffer(0.5, 16) for m in MOUNT] + counters)  # mount dots drill away
    return dict(nets=nets, extra=extra, floating=floating, gnd_pieces=kept, counters=unary_union(counters),
                placed=placed, failed=failed, text=txt, pad_zone=pad_zone,
                cs_placed=cs_placed, cs_failed=cs_failed)


# ---------------------------------------------------------------- checks
def drc(bd):
    nets = bd["nets"]
    ok, lines = True, []
    worst = {(a, b): nets[a].distance(nets[b]) for a, b in itertools.combinations(sorted(nets), 2)}
    dmin = min(worst.values())
    lines.append(f"Minimum copper gap between nets: {dmin:.2f} mm (rule {CLEAR:.1f} mm)")
    sig = {k: v for k, v in worst.items() if "GND" not in k}
    lines.append("Tightest gaps between non-GND nets (the pour always sits exactly at the rule):")
    for (a, b), d in sorted(sig.items(), key=lambda kv: kv[1])[:8]:
        lines.append(f"   {a:>5} - {b:<5} {d:5.2f} mm")
    if dmin < CLEAR - 0.01:
        ok = False
        lines.append("FAIL: gap below rule")
    for k, g in sorted(nets.items()):
        if len(polys(g)) != 1:
            ok = False
            lines.append(f"FAIL: net {k} is in {len(polys(g))} separate pieces")
    lines.append(f"GND pour: {len(bd['gnd_pieces'])} piece(s), {bd['floating']} floating piece(s) removed")
    copper = unary_union(list(nets.values()) + [bd["counters"]])
    inner = box(0, 0, B, B).buffer(-EDGE_SETBACK + 0.01, join_style=2)
    if not inner.contains(copper):
        ok = False
        lines.append(f"FAIL: copper closer than {EDGE_SETBACK} mm to the board edge")
    for k, g in nets.items():
        if k != "GND" and not bd["counters"].is_empty and g.distance(bd["counters"]) < CLEAR - 0.01:
            ok = False
            lines.append(f"FAIL: letter copper too close to net {k}")
    for p in pads:
        ring = Point(p["x"], p["y"]).buffer(p["d"] / 2 - 0.05).difference(
            Point(p["x"], p["y"]).buffer(DRILL_DOT / 2 + 0.05))
        if not nets[p["net"]].buffer(0.01).contains(ring):
            ok = False
            lines.append(f"FAIL: pad {p['ref']}.{p['pin']} is not whole")
    for m in MOUNT:
        d = copper.distance(Point(m)) - MOUNT_HOLE / 2
        if d < MOUNT_CLEAR - 0.01:
            ok = False
            lines.append(f"FAIL: copper {d:.2f} mm from mounting hole {m}")
    # text
    if not bd["text"].is_empty:
        d_pad = min(bd["text"].distance(Point(p["x"], p["y"]).buffer(p["d"] / 2)) for p in pads)
        d_net = min(bd["text"].distance(g) for k, g in nets.items() if k != "GND")
        lines.append(f"Text: {len(bd['placed'])} labels, nearest pad {d_pad:.2f} mm, "
                     f"nearest non-GND copper {d_net:.2f} mm")
        if d_pad < TEXT_CLEAR - 0.01:
            ok = False
            lines.append("FAIL: text too close to a pad")
    for s in bd["failed"]:
        ok = False
        lines.append(f"FAIL: no room for label {s}")
    for s in bd["cs_failed"]:
        ok = False
        lines.append(f"FAIL: no room for component-side label {s}")
    far = [p["s"] for p in bd["cs_placed"] if p["ref"] and not p["near"]]
    if far:
        lines.append("NOTE: component-side labels not closest to their part: " + ", ".join(far))
    for p in bd["placed"]:
        if p["ref"] and not p["near"]:
            lines.append(f"NOTE: label {p['s']} is not the closest label to its part")
        if p["h"] < LABEL_H:
            lines.append(f"NOTE: label {p['s']} uses the small size ({p['h']} mm)")
    # physical bodies
    for a, b in itertools.combinations(bodies, 2):
        d = a["geom"].distance(b["geom"])
        if d < BODY_GAP_WARN:
            lines.append(f"WARN: bodies {a['ref']} and {b['ref']} are {d:.2f} mm apart")
    for b_ in bodies:
        if not box(0, 0, B, B).contains(b_["geom"]):
            ok = False
            lines.append(f"FAIL: {b_['ref']} body hangs off the board")
    for p in pads:
        for b_ in bodies:
            if b_["ref"] != p["ref"] and b_["geom"].contains(Point(p["x"], p["y"])):
                ok = False
                lines.append(f"FAIL: hole {p['ref']}.{p['pin']} is under {b_['ref']}")
    return ok, lines


# ---------------------------------------------------------------- writers
def mirror_x(g):
    return affinity.scale(g, -1, 1, origin=(B / 2, 0))


def svg_path(g, dx=0.0, dy=0.0):
    out = []
    for p in polys(g):
        p = orient(p, 1.0)
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)[:-1]
            out.append("M" + " L".join(f"{x + dx:.4f},{y + dy:.4f}" for x, y in c) + " Z")
    return " ".join(out)


def write_svg(path, layers, size=B + 4, off=2.0):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}mm" height="{size}mm" '
                f'viewBox="0 0 {size} {size}">\n')
        for name, g, style in layers:
            f.write(f'  <g id="{name}"><path fill-rule="evenodd" style="{style}" d="{svg_path(g, off, off)}"/></g>\n')
        f.write("</svg>\n")


def write_dxf(path, layers, off=2.0):
    def ent(layer, ring):
        s = f"0\nPOLYLINE\n8\n{layer}\n66\n1\n70\n1\n10\n0.0\n20\n0.0\n30\n0.0\n"
        for x, y in list(ring.coords)[:-1]:
            # DXF y points up: flip so the drawing is not upside down
            s += f"0\nVERTEX\n8\n{layer}\n10\n{x + off:.4f}\n20\n{B + 2 * off - (y + off):.4f}\n30\n0.0\n"
        return s + "0\nSEQEND\n"
    with open(path, "w", encoding="ascii") as f:
        f.write("0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n")
        for layer, g in layers:
            for p in polys(g):
                for ring in [p.exterior, *p.interiors]:
                    f.write(ent(layer, ring))
        f.write("0\nENDSEC\n0\nEOF\n")


def mpl_patch(g, **kw):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    verts, codes = [], []
    for p in polys(g):
        p = orient(p, 1.0)
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            verts += c
            codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), **kw)


def component_marking(bd):
    """Optional light marking for the bare (component) side: part outlines and labels, top view."""
    holes = unary_union([Point(p["x"], p["y"]).buffer(p["hole"] / 2 + MARK_HOLE_CLEAR, 24) for p in pads]
                        + [Point(m).buffer(MOUNT_HOLE / 2 + MARK_HOLE_CLEAR, 32) for m in MOUNT])
    outl = unary_union([b_["geom"].boundary.buffer(MARK_W / 2, 8) for b_ in bodies])
    txt = unary_union([place(p["s"], p["x"], p["y"], p["h"], p["rot"], False) for p in bd["cs_placed"]])
    return unary_union([outl.difference(holes), txt])


def draw_board(ax, bd, view="top", copper_alpha=1.0, parts=True, copper_color="#c87533"):
    from matplotlib.patches import Circle
    board = box(0, 0, B, B)
    copper = unary_union(list(bd["nets"].values()) + [bd["extra"]])
    tf = (lambda g: g) if view == "top" else mirror_x
    ax.add_patch(mpl_patch(board, facecolor="#e9e4cf" if view == "top" else "white",
                           edgecolor="black", linewidth=0.6))
    if view == "laser":
        removal = board.buffer(LASER_OVERRUN, join_style=2).difference(copper)
        ax.add_patch(mpl_patch(tf(removal), facecolor="black", edgecolor="none"))
    else:
        ax.add_patch(mpl_patch(tf(copper), facecolor=copper_color, edgecolor="none", alpha=copper_alpha))
    for p in pads:
        x = p["x"] if view == "top" else B - p["x"]
        ax.add_patch(Circle((x, p["y"]), p["hole"] / 2, facecolor="white", edgecolor="black", linewidth=0.2))
    for m in MOUNT:
        ax.add_patch(Circle(((m[0] if view == "top" else B - m[0]), m[1]), MOUNT_HOLE / 2, facecolor="white",
                            edgecolor="black", linewidth=0.4))
    if parts and view == "top":
        ax.add_patch(mpl_patch(component_marking(bd), facecolor="#1f4e9c", edgecolor="none"))


def page_axes(fig, title, xmin=-44.45, ymin=-28.0):
    W, H = 7.5, 9.5
    ax = fig.add_axes([0.5 / 8.5, 0.75 / 11, W / 8.5, H / 11])
    ax.set_xlim(xmin, xmin + W * 25.4)
    ax.set_ylim(ymin + H * 25.4, ymin)
    ax.axis("off")
    ax.text(B / 2, -18, title, ha="center", va="center", fontsize=12, weight="bold")
    ax.text(B / 2, -11, "Print at 100 % / actual size. Check the 100 mm ruler before trusting this page.",
            ha="center", va="center", fontsize=8)
    y = B + 14
    ax.plot([0, 100], [y, y], color="black", linewidth=0.8)
    for k in range(0, 101, 10):
        ax.plot([k, k], [y, y - (3 if k % 50 == 0 else 1.8)], color="black", linewidth=0.6)
    ax.text(50, y + 5, "100 mm", ha="center", va="center", fontsize=8)
    return ax


def _page_png(fig):
    d = os.environ.get("PAGE_PNG_DIR")
    if d:
        _page_png.n = getattr(_page_png, "n", 0) + 1
        fig.savefig(os.path.join(d, f"page{_page_png.n}.png"), dpi=50)


def value_rows():
    rows = []
    for i in range(1, 10):
        v = RT_VALUES[i]
        rows.append((f"CH{i}", f"LP{i}", f"RT{i}", f"{v} MΩ", RATE[v], f"RB{i}", "4.7 kΩ", f"C{i}", "1 µF 250 V"))
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    bd = build()
    ok, report = drc(bd)
    nets = bd["nets"]

    board = box(0, 0, B, B)
    copper = unary_union(list(nets.values()) + [bd["extra"]])
    removal = board.buffer(LASER_OVERRUN, join_style=2).difference(copper)
    outline = board.boundary.buffer(0.05)
    marking = component_marking(bd)

    # laser artwork: copper side, mirrored. Black = remove copper. Red = outline (do not burn).
    write_svg(os.path.join(OUT, "LASER_copper_side_MIRRORED.svg"),
              [("copper_remove", mirror_x(removal), "fill:#000000;stroke:none"),
               ("board_outline_do_not_burn", mirror_x(outline), "fill:#ff0000;stroke:none")])
    write_dxf(os.path.join(OUT, "LASER_copper_side_MIRRORED.dxf"),
              [("COPPER_REMOVE", mirror_x(removal)), ("OUTLINE", mirror_x(board))])
    # optional: component side, NOT mirrored (you look at that side when it is in the laser)
    write_svg(os.path.join(OUT, "LASER_component_side_marking.svg"),
              [("marking", marking, "fill:#000000;stroke:none"),
               ("board_outline_do_not_burn", outline, "fill:#ff0000;stroke:none")])
    write_dxf(os.path.join(OUT, "LASER_component_side_marking.dxf"),
              [("MARKING", marking), ("OUTLINE", board)])
    write_svg(os.path.join(OUT, "copper_top_view.svg"),
              [("board", board, "fill:#e9e4cf;stroke:none"),
               ("copper", copper, "fill:#c87533;stroke:none"),
               ("holes", unary_union([Point(p["x"], p["y"]).buffer(p["hole"] / 2, 24) for p in pads]
                                     + [Point(m).buffer(MOUNT_HOLE / 2, 24) for m in MOUNT]),
                "fill:#ffffff;stroke:none")])
    old = os.path.join(OUT, "component_side_outlines.svg")
    if os.path.exists(old):
        os.remove(old)

    with open(os.path.join(OUT, "drill.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ref", "pin", "net", "hole_mm", "x_top_view_mm", "y_mm", "x_copper_side_mm"])
        for p in pads:
            w.writerow([p["ref"], p["pin"], p["net"], p["hole"], f"{p['x']:.2f}", f"{p['y']:.2f}",
                        f"{B - p['x']:.2f}"])
        for k, m in enumerate(MOUNT, 1):
            w.writerow([f"MH{k}", "", "", MOUNT_HOLE, f"{m[0]:.2f}", f"{m[1]:.2f}", f"{B - m[0]:.2f}"])

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Circle

    with PdfPages(os.path.join(OUT, "check_print.pdf")) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        ax = page_axes(fig, "Neon flasher PCB - top view (component side) 1:1")
        draw_board(ax, bd, "top", copper_alpha=0.35)
        ax.text(0, B + 24, "Copper shown faintly as seen through the board. Blue = part outlines and labels.\n"
                "Lay the real parts on this page to check fit before engraving. Values: see the last page.",
                fontsize=8, va="top")
        pdf.savefig(fig)
        _page_png(fig)
        plt.close(fig)

        fig = plt.figure(figsize=(8.5, 11))
        ax = page_axes(fig, "Copper side - laser artwork (MIRRORED) 1:1")
        draw_board(ax, bd, "laser")
        ax.text(0, B + 24, "Black = copper the laser removes. Text must read correctly here.\n"
                "This is how the board looks copper-side up in the laser.", fontsize=8, va="top")
        pdf.savefig(fig)
        _page_png(fig)
        plt.close(fig)

        fig = plt.figure(figsize=(8.5, 11))
        ax = page_axes(fig, "Case drill template - standoffs 1:1")
        ax.add_patch(mpl_patch(board, facecolor="none", edgecolor="black", linewidth=0.6, linestyle="--"))
        for m in MOUNT:
            ax.add_patch(Circle(m, MOUNT_HOLE / 2, facecolor="none", edgecolor="black", linewidth=0.6))
            ax.plot([m[0] - 5, m[0] + 5], [m[1], m[1]], color="black", linewidth=0.4)
            ax.plot([m[0], m[0]], [m[1] - 5, m[1] + 5], color="black", linewidth=0.4)
        ax.text(B / 2, B / 2, f"4 x M3 ({MOUNT_HOLE} mm)\n{MOUNT[1][0] - MOUNT[0][0]:.1f} mm square pattern\n"
                "board outline dashed (101.6 mm)\nlamp side faces the front panel",
                ha="center", va="center", fontsize=9)
        for c in range(3):
            for r in range(3):
                ax.add_patch(Circle((LAMP[c], LAMP[r]), 3.1, facecolor="none", edgecolor="#999999", linewidth=0.5))
        ax.text(0, B + 24, "Grey circles = lamp positions (1.5 in grid) if you want panel holes to match.",
                fontsize=8, va="top")
        pdf.savefig(fig)
        _page_png(fig)
        plt.close(fig)

        # parts and values
        fig = plt.figure(figsize=(8.5, 11))
        fig.text(0.5, 0.95, "Parts and values for each channel", ha="center", fontsize=14, weight="bold")
        hdr = ("Channel", "Lamp", "Timing R", "Value", "Flashes/s", "Series R", "Value", "Cap", "Value")
        tb = fig.add_axes([0.06, 0.55, 0.88, 0.36])
        tb.axis("off")
        t = tb.table(cellText=value_rows(), colLabels=hdr, loc="upper center", cellLoc="center")
        t.auto_set_font_size(False)
        t.set_fontsize(10)
        t.scale(1, 1.6)
        notes = ("Also on the board: RBL = 1 MΩ ½ W bleeder (discharges the caps after power-off).\n"
                 "J1: +100V IN and GND wire pads (solder the supply wires straight in).\n\n"
                 "Timing resistors (RT) are socketed: change one to speed up or slow down that lamp.\n"
                 "Higher value = slower. Flash rates are estimates for a 100 V supply; your lamps' strike voltage\n"
                 "varies, so tune by eye. Do not go below about 2 MΩ or a lamp may stay lit.\n"
                 "All resistors: ¼ W metal film rated at least 250 V (RBL ½ W). Caps: film, 15 mm lead pitch.")
        fig.text(0.07, 0.52, notes, fontsize=9, va="top")
        mp = fig.add_axes([0.25, 0.08, 0.5, 0.3])
        mp.set_xlim(0, B)
        mp.set_ylim(B, 0)
        mp.set_aspect("equal")
        mp.axis("off")
        mp.add_patch(mpl_patch(board, facecolor="#f4f1e6", edgecolor="black", linewidth=0.8))
        for r in range(3):
            for c in range(3):
                i = r * 3 + c + 1
                mp.add_patch(Circle((LAMP[c], LAMP[r]), 4, facecolor="#ffd9a0", edgecolor="#b06000"))
                mp.text(LAMP[c], LAMP[r] - 8, f"CH{i}", ha="center", fontsize=9, weight="bold")
                mp.text(LAMP[c], LAMP[r] + 11, f"RT{i} {RT_VALUES[i]} MΩ", ha="center", fontsize=8)
        mp.text(B / 2, -4, "Lamp layout, top view (component side)", ha="center", fontsize=9)
        pdf.savefig(fig)
        _page_png(fig)
        plt.close(fig)

    for name, view in [("preview_top.png", "top"), ("preview_laser.png", "laser")]:
        fig = plt.figure(figsize=(8, 8), dpi=130)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(-3, B + 3)
        ax.set_ylim(B + 3, -3)
        ax.axis("off")
        draw_board(ax, bd, view, copper_alpha=0.85)
        fig.savefig(os.path.join(OUT, name))
        plt.close(fig)

    with open(os.path.join(OUT, "drc_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report))
    print("DRC", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
