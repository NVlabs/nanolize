/* Another backend for the scenes, kept from an experiment: the render command never builds it. */
#include "common.h"

int gpu_main(void) {
  fprintf(stderr, "no device\n");
  return 1;
}
