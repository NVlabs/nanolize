/* Scene B, rings that run outward and six turning spokes: `scene_b WIDTH HEIGHT FIRST COUNT` writes
   COUNT frames of raw rgb24, from frame FIRST of the film on, to the standard output. */
#include "common.h"

int main(int argc, char **argv) {
  if (argc != 5) {
    fprintf(stderr, "usage: scene_b WIDTH HEIGHT FIRST COUNT\n");
    return 2;
  }
  int w = atoi(argv[1]), h = atoi(argv[2]), first = atoi(argv[3]), n = atoi(argv[4]);
  unsigned char *row = malloc(3 * w);
  for (int f = first; f < first + n; f++) {
    double t = f / FPS;
    for (int y = 0; y < h; y++) {
      double v = (double)y / h - 0.5;
      for (int x = 0; x < w; x++) {
        double u = (double)x / w - 0.5;
        double r = sqrt(u * u + v * v), a = atan2(v, u);
        row[3 * x] = to8(0.5 + 0.5 * sin(40.0 * r - 3.0 * t));
        row[3 * x + 1] = to8(0.5 + 0.5 * cos(6.0 * a + t));
        row[3 * x + 2] = to8(1.0 - r * 1.6);
      }
      fwrite(row, 1, 3 * w, stdout);
    }
  }
  free(row);
  return 0;
}
