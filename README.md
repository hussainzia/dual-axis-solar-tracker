# Dual-Axis Solar Tracker – CAD + Embedded Systems

A 3D-printable solar tracker that turns a small solar panel to face the sun all day. Four light sensors (LDRs) behind a cross-shaped shade wall tell which way the sun is; an Arduino Nano drives two servos (pan and tilt) until all four sensors see the same light.

![Solar tracker 3D model](docs/solar_tracker_preview.png)

| Part of the project | What is included |
|---------------------|------------------|
| **CAD** | Full assembly as a STEP file for SolidWorks, 5 printable parts as STL, and the Python (CadQuery) source that generates them |
| **Embedded** | Arduino firmware with the tracking logic in a separate C++ library (`tracker.h`) |
| **Testing** | PC simulation of a sun crossing the sky that checks the tracker follows it |
| **Electronics** | Circuit diagram and bill of materials |

## How it works

```
 sun ──► 4 LDRs behind a cross wall ──► Arduino Nano (A0–A3)
                                            │  compares top vs bottom  → tilt servo (D10)
                                            │  compares left vs right  → pan servo  (D9)
                                            └─ panel voltage on A6 for logging
```

- A sensor on the sunny side of the wall reads more light than one in the wall's shadow. The difference, divided by the average light, tells the servo which way to move. This means it works in dim and bright light.
- Bigger difference → bigger step (1–3° per update). Inside a ±4 % dead band it holds still, so the servos don't jitter.
- When the panel leans the other way (tilt below 90°), the pan direction is automatically reversed. This lets it reach the whole sky with a 180° pan servo.
- At night (dark for about 7 seconds), it parks flat and waits. A passing cloud does not make it park.

## Results (simulation)

`firmware/test/test_tracker.cpp` runs the real `tracker.h` code against a simulated sun and sensor head:

| Test | Result |
|------|--------|
| Fixed sun at 8 positions around the sky | Points within 1.0–1.4° |
| A full day, sunrise to sunset | Worst error 3.0° while the sun is above 15° |
| Passing cloud / night | Cloud ignored; parks flat at night |
| Very low sun | Stays inside the servo limits (tilt 10–170°) |
| Balanced light | No servo movement (no jitter) |
| Park / auto commands | Parks flat on command, then resumes tracking |

```bash
cd firmware/test
g++ -std=c++11 -O2 -Wall -Wextra -o test_tracker test_tracker.cpp && ./test_tracker
```

## Bill of materials

| Qty | Part | Notes |
|-----|------|-------|
| 1 | Arduino Nano (or Uno) | ATmega328P |
| 2 | MG996R servo (metal gear) | Pan and tilt; SG90s are too weak for the panel |
| 1 | Solar panel 6 V, 110 × 60 mm (about 1 W) | Fits the tray pocket |
| 4 | LDR GL5528 (5 mm) | Light sensors |
| 6 | 10 kΩ resistor | 4 for the LDRs, 2 for the panel voltage divider |
| 1 | 1000 µF 10 V capacitor | Across the servo supply |
| 1 | 5 V 3 A supply | Buck converter from 2 × 18650 cells, or a 5 V adapter |
| 1 | M3 × 25 mm bolt + nut | Tilt pivot |
| — | M2.5 / M3 screws, jumper wires, perfboard | |
| — | PLA filament | About 100–150 g at 20 % infill (estimate) |

## 3D printing

| Part (`cad/stl/`) | Size (mm) | Notes |
|-------------------|-----------|-------|
| `base.stl` | 110 × 110 × 50 | Already flipped: prints top-down, no supports |
| `base_lid.stl` | 110 × 110 × 13 | Nano standoffs included |
| `yoke.stl` | 36 × 90 × 116 | Plate on the bed, uprights vertical |
| `panel_tray.stl` | 144 × 68 × 30 | Flipped: rim on the bed, lugs up |
| `sensor_head.stl` | 26 × 26 × 22 | Glue onto the tray's front tab; print in a dark or opaque colour |

Settings: PLA, 0.2 mm layers, 3 walls, 20 % infill. PETG or ASA is better if the tracker will stay outdoors in hot sun.

## Wiring

![Circuit diagram](docs/circuit_diagram.png)

| From | To |
|------|----|
| LDR TL / TR / BL / BR (other leg to 5 V) | A0 / A1 / A2 / A3, each with 10 kΩ to GND |
| Pan servo signal | D9 |
| Tilt servo signal | D10 |
| Panel + through 10 kΩ / 10 kΩ divider | A6 |
| Servo + and − | 5 V supply (not the Nano's 5V pin) |
| All grounds | Connected together |

"Top" (TL/TR) is the sensor pair nearest the panel's front edge. "Left" (TL/BL) is the +Y side, as drawn in `tracker.h`.

## Assembly

1. Screw the pan servo into the base top (tabs on top, body inside) and fit the round horn.
2. Screw the yoke plate onto the pan horn.
3. Mount the tilt servo on the outer face of the yoke's window upright, then fit its horn.
4. Screw the tray's lug to the tilt horn and fit the M3 pivot bolt through the other upright.
5. Put the 4 LDRs into the sensor head, glue it onto the tray tab, and run the wires down past the yoke into the cable hole.
6. Glue the panel into the tray pocket.
7. Wire the Nano on the lid, then close the base.

Before fitting the horns, centre both servos at 90° (upload the firmware with the LDRs covered). This makes the panel flat at 90/90.

## Firmware

1. Open `firmware/solar_tracker/solar_tracker.ino` in the Arduino IDE. `tracker.h` opens as a second tab.
2. Choose **Arduino Nano**, processor **ATmega328P** (or **Old Bootloader** for most clones), and click **Upload**.
3. Open the Serial Monitor at **115200 baud** to see the four light readings, the servo angles and the panel voltage.
4. **Calibrate:** cover all four LDRs with the same sheet of paper. If one reads lower, raise its value in `CAL[]` (100 = no change).
5. **Tune** in `tracker.h`: `tolerancePct` (dead band), `maxStep` (speed) and `nightLevel` (when to park).
6. **Commands:** type `park` or `auto` in the Serial Monitor (newline ending) to park the panel flat or resume tracking.

**Phone app:** the [IoT Dashboard](https://github.com/hussainzia/iot-dashboard-node-react-native) shows the tracker live on your phone (voltage chart, angles, light sensors) and has Park / Track buttons, through a small Node.js serial bridge.

## CAD (SolidWorks)

- `cad/Solar_Tracker_Assembly.step` opens in SolidWorks as an assembly. Use **File → Open → STEP**, then **Save As .sldasm → Save all**. It also opens in Fusion 360 and FreeCAD.
- The parts were checked for collisions across the whole pan and tilt range (tilt 10–170°).
- To change the design, edit `cad/cad-source/solar_tracker_cad.py` and run `python3 solar_tracker_cad.py [pan] [tilt]` (requires `pip install cadquery`). This regenerates the STEP and STL files. The two numbers set the pose of the exported assembly.

## Folder layout

```
cad/
  Solar_Tracker_Assembly.step        full assembly
  stl/                               printable parts
  cad-source/solar_tracker_cad.py    parametric model (CadQuery)
firmware/
  solar_tracker/solar_tracker.ino    Arduino sketch
  solar_tracker/tracker.h            tracking logic (no Arduino dependencies)
  test/test_tracker.cpp              PC simulation tests
docs/                                circuit diagram, renders
```

## Team

| Member | Responsibility |
|--------|----------------|
| Hussain Zia | Project lead, design, documentation, technical coordination, soldering |

## Acknowledgements

- Code, documentation, diagrams and 3D models were developed with the help of Claude, an AI assistant by Anthropic. Commits are marked as co-authored.

## License

[MIT](LICENSE)
