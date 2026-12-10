/* Method A: call installed libplCurve octrope_thickness on one closed component. */
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include <string.h>
#include "plCurve.h"
#include "octrope.h"

static int read_xyz(const char *path, double **buf, int *n) {
  FILE *f = fopen(path, "r");
  char line[1024];
  size_t cap = 256, cnt = 0;
  double *a;
  if (!f) return 0;
  a = (double *)malloc(cap * 3 * sizeof(double));
  if (!a) { fclose(f); return 0; }
  while (fgets(line, sizeof line, f)) {
    double x, y, z;
    if (line[0] == '#' || line[0] == '\n' || line[0] == '\r') continue;
    if (sscanf(line, "%lf %lf %lf", &x, &y, &z) != 3) continue;
    if (cnt >= cap) {
      cap *= 2;
      a = (double *)realloc(a, cap * 3 * sizeof(double));
      if (!a) { fclose(f); return 0; }
    }
    a[3 * cnt] = x;
    a[3 * cnt + 1] = y;
    a[3 * cnt + 2] = z;
    cnt++;
  }
  fclose(f);
  *buf = a;
  *n = (int)cnt;
  return 1;
}

int main(int argc, char **argv) {
  double *buf = NULL;
  double lambda = 1.0;
  double rop = 0, thi = 0, len = 0, mr = 0, poca = 0;
  int n = 0, nv, cc = 0;
  bool open = false;
  plCurve *L;
  if (argc < 2) {
    fprintf(stderr, "usage: octrope_thickness xyz [lambda]\n");
    return 2;
  }
  if (argc >= 3) lambda = atof(argv[2]);
  if (!read_xyz(argv[1], &buf, &n) || n < 4) {
    fprintf(stderr, "failed to read %s\n", argv[1]);
    free(buf);
    return 3;
  }
  nv = n;
  L = plc_new(1, &nv, &open, &cc);
  if (!L) { free(buf); return 4; }
  /* plc_read_vertex_buffer is declared in plCurve.h but is not in libplCurve.a. */
  for (int i = 0; i < n; i++) {
    L->cp[0].vt[i].c[0] = buf[3 * i];
    L->cp[0].vt[i].c[1] = buf[3 * i + 1];
    L->cp[0].vt[i].c[2] = buf[3 * i + 2];
  }
  octrope(L, &rop, &thi, &len, &mr, &poca,
           0, 0, NULL, 0, NULL,
           0, 0, NULL, 0, NULL,
           NULL, 0, lambda);
  printf("{\"n\":%d,\"lambda\":%.17g,\"minrad\":%.17g,\"poca\":%.17g,"
         "\"thickness\":%.17g,\"ropelength\":%.17g,\"length\":%.17g,"
         "\"method\":\"octrope\",\"lambda_convention\":\"Thi=min(poca/2, MinRad/lambda)\"}\n",
         n, lambda, mr, poca, thi, rop, len);
  plc_free(L);
  free(buf);
  return 0;
}
