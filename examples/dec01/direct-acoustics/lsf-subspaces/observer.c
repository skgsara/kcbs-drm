#include <stdio.h>
extern long frame;
short __real_vq_dec_lvq(short,float*,short*,short,short,short,short,unsigned*,unsigned*,unsigned*,unsigned*,short*,short*);
short __wrap_vq_dec_lvq(short sf,float *v,short* indices,short stages,short n,short mode,short bits,
                       unsigned *a,unsigned *b,unsigned *c,unsigned *d,short *e,short *f) {
    short ber=__real_vq_dec_lvq(sf,v,indices,stages,n,mode,bits,a,b,c,d,e,f);
    if (n==16 && (mode==6 || mode==11) && (bits==26 || bits==30)) {
        fprintf(stderr,"RV %ld %d %d %d %d",frame,mode,sf,bits,ber);
        for (short i=0;i<16;i++) fprintf(stderr," %.9g",v[i]);
        fputc('\n',stderr);
    }
    return ber;
}
