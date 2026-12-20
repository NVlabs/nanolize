/* What the two scene programs share: a colour channel as a byte and the wave scene A is drawn with. */
#ifndef COMMON_H
#define COMMON_H
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define FPS 24.0

static inline unsigned char to8(double v) {
  v = v < 0 ? 0 : v > 1 ? 1 : v;
  return (unsigned char)(v * 255.0 + 0.5);
}

static inline double wave(double x, double y, double t) {
  return 0.5 + 0.5 * sin(x * 9.0 + t * 2.0) * cos(y * 7.0 - t);
}

/* An easing curve of an earlier cut of the film: no scene calls it. */
static inline double ease(double t) {
  return t * t * (3.0 - 2.0 * t);
}
#endif
