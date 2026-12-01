"""
Dual-axis solar tracker - CadQuery model.

Builds the 3D-printable parts, the bought parts (MG996R servos, 110 x 60 mm
solar panel, Arduino Nano, LDRs) and a full assembly, then exports:
  ../Solar_Tracker_Assembly.step       open in SolidWorks / Fusion 360 / FreeCAD
  ../stl/*.stl                         printable parts, in print orientation

    pip install cadquery
    python3 solar_tracker_cad.py [pan_deg] [tilt_deg]      (assembly pose, default 120 115)

Units mm. Pan axis = Z through the origin. Tilt axis = Y at height TILT_Z.
Servo angles use the firmware convention: pan 90 / tilt 90 = panel flat, facing +X.
"""
import os
import sys

import cadquery as cq
from cadquery import Assembly, Color, Location, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)

# ---------------- key dimensions ----------------
BASE_W, BASE_H, WALL = 110.0, 50.0, 3.0
TOP_T = 4.0
TILT_Z = 160.0                    # tilt axis height
UPRIGHT_IN, UPRIGHT_T = 40.0, 5.0 # yoke upright inner face (|y|) and thickness
UPRIGHT_X = 18.0                  # half width of the uprights
YOKE_Z0 = 66.5                    # yoke plate bottom (top of the pan horn)
PANEL_L, PANEL_W, PANEL_T = 110.0, 60.0, 2.5
TRAY_RIM = 4.0
TRAY_OFFSET = 14.0                # tray bottom above the tilt axis (clears the horn)
TRAY_T = 3.0
LUG_Y = 28.0                      # lug inner face (|y|); outer face meets the tilt horn

PLA_WHITE = Color(0.93, 0.93, 0.93)
PLA_ORANGE = Color(0.95, 0.50, 0.10)
PLA_GREY = Color(0.35, 0.37, 0.40)
SERVO_BLACK = Color(0.10, 0.10, 0.10)
PANEL_BLUE = Color(0.08, 0.15, 0.40)
SILVER = Color(0.78, 0.78, 0.80)
NANO_BLUE = Color(0.05, 0.30, 0.70)
LDR_RED = Color(0.80, 0.25, 0.15)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(d, axis, a0, a1, c1=0.0, c2=0.0):
    """Cylinder along 'x', 'y' or 'z' from a0 to a1; (c1, c2) = the other two coordinates in xyz order."""
    if axis == "z":
        return cq.Workplane("XY").circle(d / 2).extrude(a1 - a0).translate((c1, c2, a0))
    if axis == "x":
        return cq.Workplane("YZ").circle(d / 2).extrude(a1 - a0).translate((a0, c1, c2))
    return cq.Workplane("XZ").circle(d / 2).extrude(-(a1 - a0)).translate((c1, a0, c2))


# ---------------- bought parts ----------------
def mg996r():
    """MG996R servo, shaft along +Z at the origin, body bottom at z = 0."""
    body = box(-10, 30.5, -10, 10, 0, 37)
    tabs = box(-17, 37.5, -10, 10, 26.5, 29)
    for hx in (-14, 34.5):
        for hy in (-5, 5):
            tabs = tabs.cut(cyl(4.4, "z", 26, 30, hx, hy))
    body = body.union(tabs).union(cyl(13, "z", 37, 39))
    spline = cyl(5.8, "z", 39, 43)
    return body, spline


def servo_horn():
    """Round horn on the spline: hub + 25 mm disc."""
    h = cyl(9, "z", 39, 43).union(cyl(25, "z", 41, 43))
    return h.cut(cyl(5.9, "z", 38, 44))


def servo_assy(name):
    body, spline = mg996r()
    a = Assembly(name=name)
    a.add(body, name="MG996R_Body", color=SERVO_BLACK)
    a.add(spline, name="Spline", color=Color(0.85, 0.75, 0.4))
    a.add(servo_horn(), name="Horn", color=PLA_WHITE)
    return a


def solar_panel():
    p = box(-PANEL_L / 2, PANEL_L / 2, -PANEL_W / 2, PANEL_W / 2, 0, PANEL_T)
    bus = box(-PANEL_L / 2 + 3, PANEL_L / 2 - 3, -0.6, 0.6, PANEL_T, PANEL_T + 0.2)
    for x in (-36, 0, 36):
        bus = bus.union(box(x - 0.5, x + 0.5, -PANEL_W / 2 + 3, PANEL_W / 2 - 3, PANEL_T, PANEL_T + 0.2))
    return p, bus


def arduino_nano():
    a = Assembly(name="Arduino_Nano")
    a.add(box(0, 45, 0, 18, 0, 1.6), name="Nano_PCB", color=NANO_BLUE)
    a.add(box(-1.5, 7.5, 5, 13, 1.6, 5.6), name="Mini_USB", color=SILVER)
    a.add(box(18, 30, 4, 14, 1.6, 2.8), name="ATmega328P", color=SERVO_BLACK)
    a.add(box(3, 42, 0.2, 2.6, -8.5, 0).union(box(3, 42, 15.4, 17.8, -8.5, 0)), name="Pin_Headers", color=SERVO_BLACK)
    return a


# ---------------- printed parts ----------------
SERVO_X0, SERVO_X1 = -10.5, 31.0          # cut-out around the pan servo body
TAB_HOLES = [(-14, -5), (-14, 5), (34.5, -5), (34.5, 5)]
CORNER = BASE_W / 2 - WALL - 4            # corner screw boss centre


def base_shell():
    """Box with the top closed, open at the bottom (the lid screws on). Print upside down."""
    h = BASE_W / 2
    s = box(-h, h, -h, h, 0, BASE_H).edges("|Z").fillet(6)
    s = s.cut(box(-h + WALL, h - WALL, -h + WALL, h - WALL, -1, BASE_H - TOP_T).edges("|Z").fillet(3))
    s = s.cut(box(SERVO_X0, SERVO_X1, -10.5, 10.5, BASE_H - TOP_T - 1, BASE_H + 1))       # servo window
    for hx, hy in TAB_HOLES:
        s = s.cut(cyl(2.5, "z", BASE_H - 6, BASE_H + 1, hx, hy))                      # M2.5 tab screws
    s = s.cut(cyl(10, "z", BASE_H - 6, BASE_H + 1, -38, 32))                            # cable hole
    for cx in (-CORNER, CORNER):                                                         # lid screw bosses
        for cy in (-CORNER, CORNER):
            s = s.union(cyl(8, "z", 0, BASE_H - TOP_T, cx, cy).cut(cyl(2.6, "z", -1, 20, cx, cy)))
    s = s.cut(box(-h - 1, -h + WALL + 1, -29, -17, 9, 18))                              # Nano USB slot
    s = s.cut(cyl(8, "y", -h - 1, -h + WALL + 1, 25, 14))                                # DC jack
    return s


def base_lid():
    h = BASE_W / 2
    lid = box(-h, h, -h, h, -3, 0).edges("|Z").fillet(6)
    for cx in (-CORNER, CORNER):
        for cy in (-CORNER, CORNER):
            lid = lid.cut(cyl(3.2, "z", -4, 1, cx, cy))
    for sx, sy in ((-46, -23), (-11, -23)):                                             # Nano standoffs (between header rows)
        lid = lid.union(cyl(5, "z", 0, 10, sx, sy))
    return lid


def yoke():
    """U-shaped yoke: plate on the pan horn + two uprights carrying the tilt axis."""
    y0, y1 = UPRIGHT_IN, UPRIGHT_IN + UPRIGHT_T
    plate = box(-UPRIGHT_X, UPRIGHT_X, -y1, y1, YOKE_Z0, YOKE_Z0 + 5)
    plate = plate.cut(cyl(9.5, "z", YOKE_Z0 - 1, YOKE_Z0 + 6))                                 # horn hub
    for hx, hy in ((8.5, 0), (-8.5, 0), (0, 8.5), (0, -8.5)):
        plate = plate.cut(cyl(2.2, "z", YOKE_Z0 - 1, YOKE_Z0 + 6, hx, hy))
    top = TILT_Z + 22
    for sign in (1, -1):
        up = box(-UPRIGHT_X, UPRIGHT_X, y0, y1, YOKE_Z0, top - UPRIGHT_X)
        up = up.union(cyl(2 * UPRIGHT_X, "y", y0, y1, 0, top - UPRIGHT_X))
        if sign < 0:
            up = up.mirror("XZ")
        plate = plate.union(up)
    # +Y upright: window for the tilt servo body and its tab screw holes
    plate = plate.cut(box(-10.5, 10.5, y0 - 1, y1 + 1, TILT_Z - 31, TILT_Z + 10.5))
    for hz in (TILT_Z + 14, TILT_Z - 34.5):
        for hx in (-5, 5):
            plate = plate.cut(cyl(2.5, "y", y0 - 1, y1 + 1, hx, hz))
    # -Y upright: pivot hole for the M3 pin
    plate = plate.cut(cyl(3.3, "y", -y1 - 1, -y0 + 1, 0, TILT_Z))
    # gussets between plate and uprights
    for sign in (1, -1):
        g = box(-3, 3, y0 - 12, y0, YOKE_Z0 + 5, YOKE_Z0 + 17)
        plate = plate.union(g if sign > 0 else g.mirror("XZ"))
    return plate


def panel_tray():
    """Holds the panel; lugs reach down to the tilt axis; tab at +X carries the sensor head."""
    z0 = TILT_Z + TRAY_OFFSET
    lx, ly = PANEL_L / 2 + TRAY_RIM, PANEL_W / 2 + TRAY_RIM
    t = box(-lx, lx, -ly, ly, z0, z0 + TRAY_T + 3).edges("|Z").fillet(4)
    t = t.cut(box(-PANEL_L / 2 - 0.3, PANEL_L / 2 + 0.3, -PANEL_W / 2 - 0.3, PANEL_W / 2 + 0.3, z0 + TRAY_T, z0 + 10))
    t = t.cut(box(-40, 40, -18, 18, z0 - 1, z0 + TRAY_T + 1))                       # lighter, cable access
    t = t.union(box(lx - 2, lx + 26, -15, 15, z0, z0 + TRAY_T).edges("|Z").fillet(3))   # sensor tab
    for sign in (1, -1):                                                              # lugs
        lug = box(-10, 10, LUG_Y, LUG_Y + 3, TILT_Z, z0).union(cyl(20, "y", LUG_Y, LUG_Y + 3, 0, TILT_Z))
        t = t.union(lug if sign > 0 else lug.mirror("XZ"))
    t = t.cut(cyl(5.9, "y", LUG_Y - 1, LUG_Y + 4, 0, TILT_Z))                          # spline / horn
    for hx, hz in ((8.5, 0), (-8.5, 0), (0, 8.5)):
        t = t.cut(cyl(2.2, "y", LUG_Y - 1, LUG_Y + 4, hx, TILT_Z + hz))
    t = t.cut(cyl(3.3, "y", -LUG_Y - 4, -LUG_Y + 1, 0, TILT_Z))                        # pivot pin
    return t


SENSOR_X = PANEL_L / 2 + TRAY_RIM + 13


def sensor_head():
    """Disc with four LDR holes and a cross-shaped shade wall. Glue onto the tray tab."""
    z0 = TILT_Z + TRAY_OFFSET + TRAY_T
    s = cyl(26, "z", z0, z0 + 4, SENSOR_X, 0)
    s = s.union(box(SENSOR_X - 13, SENSOR_X + 13, -1, 1, z0 + 4, z0 + 22))
    s = s.union(box(SENSOR_X - 1, SENSOR_X + 1, -13, 13, z0 + 4, z0 + 22))
    for dx in (-6, 6):
        for dy in (-6, 6):
            s = s.cut(cyl(5.3, "z", z0 - 1, z0 + 5, SENSOR_X + dx, dy))
    return s


def ldrs():
    z0 = TILT_Z + TRAY_OFFSET + TRAY_T
    out = None
    for dx in (-6, 6):
        for dy in (-6, 6):
            c = cyl(5, "z", z0 + 2, z0 + 4.5, SENSOR_X + dx, dy)
            out = c if out is None else out.union(c)
    return out


def pivot_pin():
    return cyl(3, "y", -UPRIGHT_IN - UPRIGHT_T - 2, -LUG_Y + 1, 0, TILT_Z).union(
        cyl(5.5, "y", -UPRIGHT_IN - UPRIGHT_T - 4, -UPRIGHT_IN - UPRIGHT_T, 0, TILT_Z))


# ---------------- placement ----------------
def tilt_servo_loc():
    """Shaft along -Y at the tilt axis, body hanging down outside the +Y upright."""
    y_shaft = UPRIGHT_IN + UPRIGHT_T + 29            # tabs screwed to the outer face of the +Y upright
    return (Location(Vector(0, y_shaft, TILT_Z)) * Location(Vector(0, 0, 0), Vector(0, 1, 0), 90)
            * Location(Vector(0, 0, 0), Vector(1, 0, 0), 90))


def build(pan=120, tilt=115):
    pan_loc = Location(Vector(0, 0, 0), Vector(0, 0, 1), pan - 90)
    tilt_loc = (Location(Vector(0, 0, TILT_Z)) * Location(Vector(0, 0, 0), Vector(0, 1, 0), tilt - 90)
                * Location(Vector(0, 0, -TILT_Z)))

    a = Assembly(name="Dual_Axis_Solar_Tracker")
    a.add(base_shell(), name="Base", color=PLA_GREY)
    a.add(base_lid(), name="Base_Lid", color=PLA_GREY)
    a.add(arduino_nano(), name="Arduino_Nano", loc=Location(Vector(-51, -32, 10)))
    a.add(servo_assy("Pan_Servo"), name="Pan_Servo", loc=Location(Vector(0, 0, BASE_H - 26.5)))   # body fixed; round horn

    head = Assembly(name="Pan_Head")
    head.add(yoke(), name="Yoke", color=PLA_ORANGE)
    head.add(servo_assy("Tilt_Servo"), name="Tilt_Servo", loc=tilt_servo_loc())
    head.add(pivot_pin(), name="M3_Pivot_Pin", color=SILVER)

    tilting = Assembly(name="Panel_Assembly")
    tilting.add(panel_tray(), name="Panel_Tray", color=PLA_WHITE)
    pv, bus = solar_panel()
    z_panel = TILT_Z + TRAY_OFFSET + TRAY_T
    tilting.add(pv, name="Solar_Panel_6V", loc=Location(Vector(0, 0, z_panel)), color=PANEL_BLUE)
    tilting.add(bus, name="Panel_Busbars", loc=Location(Vector(0, 0, z_panel)), color=SILVER)
    tilting.add(sensor_head(), name="Sensor_Head", color=PLA_ORANGE)
    tilting.add(ldrs(), name="LDRs", color=LDR_RED)
    head.add(tilting, name="Panel_Assembly", loc=tilt_loc)

    a.add(head, name="Pan_Head", loc=pan_loc)
    return a


def export_stls():
    os.makedirs(os.path.join(OUT, "stl"), exist_ok=True)
    parts = {
        "base.stl": base_shell().rotate((0, 0, 0), (1, 0, 0), 180),     # print upside down
        "base_lid.stl": base_lid(),
        "yoke.stl": yoke(),
        "panel_tray.stl": panel_tray().rotate((0, 0, 0), (1, 0, 0), 180),   # rim face down, lugs up
        "sensor_head.stl": sensor_head(),
    }
    for name, shape in parts.items():
        cq.exporters.export(shape, os.path.join(OUT, "stl", name), tolerance=0.05, angularTolerance=0.1)
    return list(parts)


if __name__ == "__main__":
    pan = float(sys.argv[1]) if len(sys.argv) > 1 else 120
    tilt = float(sys.argv[2]) if len(sys.argv) > 2 else 115
    build(pan, tilt).save(os.path.join(OUT, "Solar_Tracker_Assembly.step"), exportType="STEP")
    print("saved Solar_Tracker_Assembly.step and", export_stls())
