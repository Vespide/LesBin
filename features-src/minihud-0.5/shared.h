// Memory shared by the minihud process (writes the picture) and the layer (writes the frame counter and the time of each frame, ns). Keep in step with minihud.
#include <stdint.h>
#define MAX_W 512
#define MAX_H 384
#define MAX_RECTS 8192
#define RING 16384 // frame times kept, a power of two
typedef struct { uint16_t x, y, w, h; } Rect;
typedef struct { uint32_t x, y, w, h, n; Rect rect[MAX_RECTS]; uint32_t pixel[MAX_W * MAX_H]; } Frame;
typedef struct { uint64_t frames; uint32_t version, fps_limit; uint64_t time[RING]; Frame frame; } Shared; // version: 0 = no picture yet, odd = being written; fps_limit: 0 = none, else frames per second
