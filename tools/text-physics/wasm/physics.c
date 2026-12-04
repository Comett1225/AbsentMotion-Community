#define EXPORT(name) __attribute__((export_name(#name)))
#define MAX_BODIES 64
#define MAX_FRAMES 600
#define BODY 8
#define SUBSTEPS 4

static float bodies[MAX_BODIES * BODY];
static float track[MAX_BODIES * MAX_FRAMES * 3];

EXPORT(bodies_ptr) float* bodies_ptr(void) { return bodies; }
EXPORT(track_ptr) float* track_ptr(void) { return track; }

static float absf(float v) { return v < 0 ? -v : v; }

EXPORT(simulate) int simulate(int n, int frames, float fps, float gravity, float bounce, float floor_y, float left, float right, int walls) {
    if (n < 0) n = 0;
    if (n > MAX_BODIES) n = MAX_BODIES;
    if (frames < 1) frames = 1;
    if (frames > MAX_FRAMES) frames = MAX_FRAMES;
    if (fps < 1) fps = 1;
    float dt = 1.0f / fps;
    float h = dt / SUBSTEPS;
    for (int i = 0; i < n; i++) {
        float* b = bodies + i * BODY;
        float hw = b[2], hh = b[3], ox = b[4], oy = b[5], delay = b[6], spin = b[7];
        float x = b[0] + ox, y = b[1] + oy;
        float vx = (float)((i * 37) % 11 - 5) * 12.0f, vy = 0, angle = 0, av = (i % 2 ? -spin : spin);
        for (int f = 0; f < frames; f++) {
            float t = (float)f * dt;
            if (t >= delay) {
                for (int s = 0; s < SUBSTEPS; s++) {
                    vy += gravity * h;
                    x += vx * h;
                    y += vy * h;
                    angle += av * h;
                    if (y + hh > floor_y) {
                        y = floor_y - hh;
                        if (vy > 0) vy = -vy * bounce;
                        if (absf(vy) < gravity * h * 2) vy = 0;
                        vx *= 0.85f;
                        av *= bounce * 0.6f;
                    }
                    if (walls) {
                        if (x - hw < left) { x = left + hw; vx = -vx * bounce; }
                        if (x + hw > right) { x = right - hw; vx = -vx * bounce; }
                    }
                    if (vy == 0 && y + hh >= floor_y - 0.5f) {
                        angle *= 0.92f;
                        av *= 0.8f;
                    }
                }
            }
            float* out = track + (i * MAX_FRAMES + f) * 3;
            out[0] = x - ox;
            out[1] = y - oy;
            out[2] = angle;
        }
    }
    return frames;
}

EXPORT(frame_stride) int frame_stride(void) { return MAX_FRAMES; }
