#include <stdint.h>

/* All five uniform alphabets and reciprocal-derived rc_help values are checked
   against stock geometry. Prefix bits are MSB first in the low 56 bits. */
static inline unsigned symbol(unsigned *state,unsigned step,unsigned alphabet)
{
    unsigned q=*state/step;
    if (q>alphabet) q=0;
    *state-=q*step;
    return q;
}

static inline void validity(unsigned q,unsigned size,unsigned bits,unsigned lowest,unsigned highest,
                            int *live,int *failed)
{
    if (*live && ((q<<bits)|highest)>=size) *failed=1;
    if (((q<<bits)|lowest)>=size) *live=0;
}

static inline void save(unsigned q,int live,int failed,uint8_t *out)
{
    if (live) out[q]=1;
    if (failed) out[257]=1;
}

#define FOLLOW(STEP,TOT,SIZE,BITS,SHIFT,J) \
    state=(state<<8)|(unsigned)((code>>(SHIFT))&255u); \
    q=symbol(&state,(STEP),(TOT)); \
    save(q,live,failed,out+((J)-2)*258); \
    validity(q,(SIZE),(BITS),low[J],high[J],&live,&failed)

void prefixes(uint64_t pattern,uint64_t unknown,int pitch,const int *low,const int *high,uint8_t *out)
{
    uint64_t subset=0;
    do {
        uint64_t code=pattern|subset;
        unsigned state=(unsigned)(code>>24);
        int live=1,failed=0;
        unsigned q=symbol(&state,268435455u,16);
        validity(q,16,0,0,0,&live,&failed);
        if (pitch) {
            q=symbol(&state,1048575u,256);
            validity(q,256,0,0,0,&live,&failed);
            FOLLOW(1551648u,173,22016,7,16,2);
            FOLLOW(2309429u,172,2736,4,8,3);
            FOLLOW(4222955u,140,142544,10,0,4);
        } else {
            q=symbol(&state,1560671u,172);
            validity(q,2736,4,low[1],high[1],&live,&failed);
            FOLLOW(2309432u,173,22016,7,16,2);
            FOLLOW(4222961u,140,142544,10,8,3);
            FOLLOW(7721985u,140,142544,10,0,4);
        }
        subset=(subset-unknown)&unknown;
    } while(subset);
}
