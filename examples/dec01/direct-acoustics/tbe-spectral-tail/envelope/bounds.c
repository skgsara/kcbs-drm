/* Quantized ten-component TBE LSF bounds, TS 26.443 floating-point reference.
 * Index tuples here describe public acoustic response alternatives only.
 * All arithmetic is float32. Build with -ffp-contract=off.
 */
#include <float.h>
#include <stddef.h>
#include <stdint.h>

enum { ORDER = 10 };
static const float q4bit[16] = {
    .01798018f,.02359377f,.02790103f,.03181538f,.03579450f,.03974377f,.04364637f,.04754591f,
    .05181858f,.05624165f,.06022101f,.06419064f,.06889389f,.07539274f,.08504436f,.10014875f
};
static const float q3bit[8] = {.02070812f,.02978384f,.03800822f,.04548685f,.05307309f,.06137543f,.07216742f,.09013262f};
static const float mirror_offset[4] = {.01436178f,.02111641f,.02735687f,.03712105f};
static const float grid[4][5] = {
    {.15998503f,.31215086f,.47349756f,.66540429f,.84043882f},
    {.15614473f,.30697672f,.45619822f,.62493785f,.77798001f},
    {.14185823f,.26648724f,.39740108f,.55685745f,.74688616f},
    {.15416561f,.27238427f,.39376780f,.59287916f,.86613986f}
};
static const float smoothing[5] = {.2f,.35f,.5f,.75f,.8f};

static void spaced(float f[ORDER])
{
    const float gap = .0234952f;
    int again;
    do {
        again=0;
        for (int i=0; i<=ORDER; ++i) {
            float left = i ? f[i-1] : 0.0f;
            float right = i<ORDER ? f[i] : .5f;
            float delta = right-left;
            if (delta>=gap) continue;
            again=1;
            delta -= gap*1.001f;
            if (i==0) f[0] -= delta;
            else if (i==ORDER) f[ORDER-1] += delta;
            else {
                delta *= .5f;
                f[i-1] += delta;
                f[i] -= delta;
            }
        }
    } while (again);
}

static void response(const uint8_t *key, int a, int b, int c, float result[ORDER])
{
    float prototype[ORDER], mapped[5];
    prototype[0] = q4bit[key[0]];
    prototype[1] = prototype[0]+q4bit[a];
    prototype[2] = prototype[1]+q3bit[b];
    prototype[3] = prototype[2]+q3bit[c];
    prototype[4] = prototype[3]+q3bit[key[3]];
    float mirror = prototype[4]+mirror_offset[key[4]];
    if (mirror>.5f) mirror=.5f;
    for (int i=0;i<5;++i) mapped[i]=2*mirror-prototype[4-i];
    if (mirror>.25f) {
        const float scale=(.5f-mirror)/mirror;
        const float offset=mapped[0];
        for (int i=0;i<5;++i) mapped[i]=(mapped[i]-offset)*scale+offset;
    }
    for (int i=0;i<5;++i) {
        float target=grid[key[5]][i]*(.5f-prototype[4])+prototype[4];
        prototype[5+i]=(1-smoothing[i])*mapped[i]+smoothing[i]*target;
    }
    for (int i=0;i<ORDER;++i) {
        float value=prototype[ORDER-1-i];
        result[i]=.5f-(value>.5f ? .5f : value);
    }
    spaced(result);
}

void spectral_bounds(size_t n, const uint8_t *keys, float *lo, float *hi)
{
    for (size_t k=0;k<n;++k) {
        const uint8_t *key=keys+6*k;
        float *lower=lo+ORDER*k, *upper=hi+ORDER*k;
        for (int i=0;i<ORDER;++i) { lower[i]=FLT_MAX; upper[i]=-FLT_MAX; }
        for (int a=8*key[1];a<8*key[1]+8;++a)
            for (int b=0;b<8;++b)
                for (int c=key[2];c<8;c+=2) {
                    float x[ORDER]; response(key,a,b,c,x);
                    for (int i=0;i<ORDER;++i) {
                        if (x[i]<lower[i]) lower[i]=x[i];
                        if (x[i]>upper[i]) upper[i]=x[i];
                    }
                }
    }
}
