// Host-side tests for tracker.h with a simulated sun and sensor head.
// Build and run on a PC:   g++ -std=c++11 -O2 -Wall -Wextra -o test_tracker test_tracker.cpp && ./test_tracker
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include "../solar_tracker/tracker.h"

static const double PI = 3.14159265358979;
static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { std::printf("FAIL: " __VA_ARGS__); std::printf("\n"); failures++; } } while (0)

struct V { double x, y, z; };
static double rad(double d) { return d * PI / 180; }
static double deg(double r) { return r * 180 / PI; }

// Sun direction from azimuth (deg, CCW from +X) and elevation (deg).
static V sunDir(double az, double el) {
  return {std::cos(rad(el)) * std::cos(rad(az)), std::cos(rad(el)) * std::sin(rad(az)), std::sin(rad(el))};
}

// World -> panel frame. Panel = Rz(pan-90) * Ry(tilt-90); we apply the inverse.
static V toPanel(V w, int pan, int tilt) {
  double p = rad(pan - 90), t = rad(tilt - 90);
  V a = {std::cos(p) * w.x + std::sin(p) * w.y, -std::sin(p) * w.x + std::cos(p) * w.y, w.z};   // Rz(-p)
  return {std::cos(t) * a.x - std::sin(t) * a.z, a.y, std::sin(t) * a.x + std::cos(t) * a.z};   // Ry(-t)
}

static double pointingError(V sun, int pan, int tilt) {
  V s = toPanel(sun, pan, tilt);
  double c = s.z < -1 ? -1 : (s.z > 1 ? 1 : s.z);
  return deg(std::acos(c));
}

// Sensor head model: each LDR sits in one quadrant beside a cross-shaped wall.
// Light from the opposite side of a wall casts a shadow on that LDR.
static void readSensors(V sun, int pan, int tilt, int ambient, int r[4]) {
  V s = toPanel(sun, pan, tilt);
  const double K = 2.0;                    // wall height / LDR distance from the wall
  const int sx[4] = {+1, +1, -1, -1};      // TL TR BL BR : +X = top
  const int sy[4] = {+1, -1, +1, -1};      //               +Y = left
  double sz = s.z > 0.05 ? s.z : 0.05;
  for (int i = 0; i < 4; i++) {
    double shadeX = (s.x * sx[i] < 0) ? K * std::fabs(s.x) / sz : 0;
    double shadeY = (s.y * sy[i] < 0) ? K * std::fabs(s.y) / sz : 0;
    double lit = 1 - shadeX - shadeY;
    if (lit < 0) lit = 0;
    double direct = s.z > 0 ? 900 * s.z * lit : 0;
    r[i] = ambient + (int)direct + (std::rand() % 11 - 5);   // +/- 5 counts of noise
    if (r[i] < 0) r[i] = 0;
    if (r[i] > 1023) r[i] = 1023;
  }
}

static void step(Tracker &t, V sun, int ambient = 40) {
  int r[4];
  readSensors(sun, t.panAngle(), t.tiltAngle(), ambient, r);
  t.update(r[0], r[1], r[2], r[3]);
}

int main() {
  std::srand(1);

  // 1. Converges to fixed suns all around the sky, including behind (tilt < 90).
  const double suns[][2] = {{0, 60}, {45, 30}, {120, 50}, {180, 25}, {-60, 40}, {-150, 70}, {90, 15}, {0, 89}};
  for (auto &p : suns) {
    Tracker t;
    V sun = sunDir(p[0], p[1]);
    for (int i = 0; i < 600; i++) step(t, sun);
    double err = pointingError(sun, t.panAngle(), t.tiltAngle());
    std::printf("fixed sun az %6.1f el %4.1f -> pan %3d tilt %3d, error %.1f deg\n",
                p[0], p[1], t.panAngle(), t.tiltAngle(), err);
    CHECK(err < 5.0, "fixed sun az %.0f el %.0f: error %.1f deg", p[0], p[1], err);
  }

  // 2. Follows the sun across a whole day (east -> overhead-ish -> west).
  {
    Tracker t;
    const int N = 20000;                     // updates in one simulated day
    double worst = 0;
    for (int i = 0; i <= N; i++) {
      double f = (double)i / N;
      double el = 65 * std::sin(PI * f);     // sunrise to sunset
      double az = -90 + 180 * f;             // east (-90) to west (+90) through +X
      V sun = sunDir(az, el);
      step(t, sun, 40 + (int)(el * 2));
      if (i > 500 && el > 15) {
        double e = pointingError(sun, t.panAngle(), t.tiltAngle());
        if (e > worst) worst = e;
      }
    }
    std::printf("day tracking: worst error while sun > 15 deg = %.1f deg\n", worst);
    CHECK(worst < 6.0, "day tracking worst error %.1f deg", worst);
  }

  // 3. A passing cloud does not park the tracker, real night does.
  {
    TrackerConfig cfg;
    Tracker t(cfg);
    V sun = sunDir(30, 40);
    for (int i = 0; i < 600; i++) step(t, sun);
    int p = t.panAngle(), tl = t.tiltAngle();
    for (int i = 0; i < cfg.nightDelay - 10; i++) t.update(20, 20, 20, 20);   // cloud
    CHECK(!t.isNight() && t.panAngle() == p && t.tiltAngle() == tl, "cloud parked the tracker");
    for (int i = 0; i < 400; i++) t.update(10, 10, 10, 10);                   // night
    CHECK(t.isNight() && t.panAngle() == cfg.parkPan && t.tiltAngle() == cfg.parkTilt,
          "night park failed: pan %d tilt %d", t.panAngle(), t.tiltAngle());
    std::printf("cloud ignored, night parks at pan %d tilt %d\n", t.panAngle(), t.tiltAngle());
  }

  // 4. Never drives past the mechanical limits, even with a sun below the horizon of the yoke.
  {
    TrackerConfig cfg;
    Tracker t(cfg);
    V sun = sunDir(0, 3);
    bool ok = true;
    for (int i = 0; i < 2000; i++) {
      step(t, sun, 200);
      ok = ok && t.tiltAngle() >= cfg.tiltMin && t.tiltAngle() <= cfg.tiltMax &&
           t.panAngle() >= cfg.panMin && t.panAngle() <= cfg.panMax;
    }
    CHECK(ok, "limits exceeded");
    std::printf("low sun: stays inside limits at pan %d tilt %d\n", t.panAngle(), t.tiltAngle());
  }

  // 5. Balanced light inside the tolerance band does not move the servos (no jitter).
  {
    Tracker t;
    bool moved = false;
    for (int i = 0; i < 100; i++) moved |= t.update(500, 505, 498, 503);
    CHECK(!moved, "tracker jitters on balanced light");
  }

  // 6. Remote park / resume commands.
  {
    TrackerConfig cfg;
    Tracker t(cfg);
    V sun = sunDir(45, 30);
    for (int i = 0; i < 600; i++) step(t, sun);
    t.park();
    for (int i = 0; i < 200; i++) step(t, sun);
    CHECK(t.panAngle() == cfg.parkPan && t.tiltAngle() == cfg.parkTilt, "park command ignored");
    t.resume();
    for (int i = 0; i < 600; i++) step(t, sun);
    CHECK(pointingError(sun, t.panAngle(), t.tiltAngle()) < 5.0, "did not resume tracking");
    std::printf("park / auto commands work\n");
  }

  std::printf(failures ? "\n%d TEST(S) FAILED\n" : "\nALL TESTS PASSED\n", failures);
  return failures ? 1 : 0;
}
