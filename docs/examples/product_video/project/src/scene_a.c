/* Scene A, two travelling waves over a slow ramp: `scene_a WIDTH HEIGHT FIRST COUNT` writes COUNT
   frames of raw rgb24, from frame FIRST of the film on, to the standard output. */
#include "common.h"

int main(int argc, char **argv) {
  if (argc != 5) {
    fprintf(stderr, "usage: scene_a WIDTH HEIGHT FIRST COUNT\n");
    return 2;
  }
  int w = atoi(argv[1]), h = atoi(argv[2]), first = atoi(argv[3]), n = atoi(argv[4]);
  unsigned char *row = malloc(3 * w);
  for (int f = first; f < first + n; f++) {
    double t = f / FPS;
    for (int y = 0; y < h; y++) {
      double v = (double)y / h;
      for (int x = 0; x < w; x++) {
        double u = (double)x / w;
        row[3 * x] = to8(wave(u, v, t));
        row[3 * x + 1] = to8(wave(v, u, t * 0.7));
        row[3 * x + 2] = to8(u * v + 0.2 * sin(t));
      }
      fwrite(row, 1, 3 * w, stdout);
    }
  }
  free(row);
  return 0;
}
