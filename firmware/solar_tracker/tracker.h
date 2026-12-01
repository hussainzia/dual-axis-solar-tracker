// tracker.h - dual-axis solar tracking logic (no Arduino dependencies)
//
// Kept separate from the .ino so it can be unit-tested on a PC with g++
// (see firmware/test/test_tracker.cpp).
//
// Sensor head seen from above the panel (cross-shaped shade wall between LDRs):
//
//            +X  "top" (tilt side)
//        +--------+--------+
//        |   TL   |   TR   |
//  +Y    +--------+--------+
// "left" |   BL   |   BR   |
//        +--------+--------+
//
// Servo angles: tilt 90 = panel flat; tilt > 90 leans the panel toward +X.
//               pan  90 = +X points along the base's +X; pan rotates about the vertical axis.
#pragma once

struct TrackerConfig {
  int tolerancePct = 4;   // ignore differences smaller than this % of the average light
  int maxStep = 3;        // largest servo move per update (degrees)
  int panMin = 0, panMax = 180;
  int tiltMin = 10, tiltMax = 170;   // mechanical limits of the yoke
  int nightLevel = 60;    // average ADC reading below this = night (0..1023)
  int nightDelay = 120;   // updates below nightLevel before parking (avoids parking for a cloud)
  int parkPan = 90, parkTilt = 90;   // where to wait at night (flat)
};

class Tracker {
 public:
  explicit Tracker(const TrackerConfig &c = TrackerConfig()) : cfg(c), pan(c.parkPan), tilt(c.parkTilt) {}

  // Call with the four LDR readings (0..1023, higher = brighter). Returns true if a servo moved.
  bool update(int tl, int tr, int bl, int br) {
    if (holdPark) return moveToward(cfg.parkPan, cfg.parkTilt);   // parked by command
    int avg = (tl + tr + bl + br) / 4;

    if (avg < cfg.nightLevel) {
      if (darkCount < cfg.nightDelay) darkCount++;
      if (darkCount >= cfg.nightDelay) {
        night = true;
        return moveToward(cfg.parkPan, cfg.parkTilt);
      }
      return false;
    }
    darkCount = 0;
    night = false;

    // Normalised errors in % of the average, so the tracker works in dim and bright light.
    int errTilt = (int)(((long)(tl + tr) - (bl + br)) * 50 / (avg + 1));   // + : sun toward "top" (+X)
    int errPan  = (int)(((long)(tl + bl) - (tr + br)) * 50 / (avg + 1));   // + : sun toward "left" (+Y)

    bool moved = false;
    if (abs_(errTilt) > cfg.tolerancePct) {
      tilt = clamp(tilt + stepFor(errTilt), cfg.tiltMin, cfg.tiltMax);
      moved = true;
    }
    if (abs_(errPan) > cfg.tolerancePct) {
      // When the panel leans toward -X (tilt < 90) the pan direction is mirrored.
      int dir = (tilt >= 90) ? 1 : -1;
      int newPan = clamp(pan + dir * stepFor(errPan), cfg.panMin, cfg.panMax);
      moved = moved || newPan != pan;
      pan = newPan;
    }
    return moved;
  }

  // Remote control (e.g. from the phone app via the serial bridge).
  void park() { holdPark = true; }
  void resume() { holdPark = false; }
  bool isParkedByCommand() const { return holdPark; }

  int panAngle() const { return pan; }
  int tiltAngle() const { return tilt; }
  bool isNight() const { return night; }

 private:
  TrackerConfig cfg;
  int pan, tilt;
  int darkCount = 0;
  bool night = false;
  bool holdPark = false;

  static int abs_(int v) { return v < 0 ? -v : v; }
  static int clamp(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

  // Bigger error -> bigger step (1..maxStep), with the sign of the error.
  int stepFor(int err) const {
    int s = abs_(err) / 8 + 1;
    if (s > cfg.maxStep) s = cfg.maxStep;
    return err > 0 ? s : -s;
  }

  bool moveToward(int p, int t) {
    int oldP = pan, oldT = tilt;
    pan += (p > pan) - (p < pan);
    tilt += (t > tilt) - (t < tilt);
    return pan != oldP || tilt != oldT;
  }
};
