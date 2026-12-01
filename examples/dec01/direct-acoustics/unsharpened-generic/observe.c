#include <math.h>
#include "prot.h"
static int slot=-1,p=0;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State*s,FILE*f,short rw) {
    if (!rw && slot>=0) fprintf(stderr, "BER %d %d %d\n",slot,s->BER_detect,s->bfi);
    short ok=__real_read_indices(s,f,rw);
    if(ok && !rw) ++slot;
    return ok;
}
unsigned short __real_get_next_indice(Decoder_State*,short);
unsigned short __wrap_get_next_indice(Decoder_State*s,short n){
    p=s->next_bit_pos;
    return __real_get_next_indice(s,n);
}
void __real_Es_pred_dec(float*,int,short,short);
void __wrap_Es_pred_dec(float*e,int idx,short n,short nl){
    __real_Es_pred_dec(e,idx,n,nl);
    fprintf(stderr,"ES %d %d %d %d %.9g\n",slot,p,n,idx,*e);
}
float __real_pit_decode(Decoder_State*,long,short,short,short,short,short*,short*,short*,short*,short*,short);
float __wrap_pit_decode(Decoder_State*s,long br,short io,short len,short sub,short ct,short*limit,
                        short*t,short*frac,short*lo,short*hi,short size){
    int start=s->next_bit_pos;
    float lag=__real_pit_decode(s,br,io,len,sub,ct,limit,t,frac,lo,hi,size);
    int n=s->next_bit_pos-start;
    fprintf(stderr,"PIT %d %d %d %d %u %.9g %d\n",slot,sub/64,start,n,get_indice(s,start,n),lag,*limit);
    return lag;
}
void __real_gain_dec_mless(Decoder_State*,long,short,short,short,short,const float*,float,float*,float*,float*,float*);
void __wrap_gain_dec_mless(Decoder_State*s,long br,short len,short ct,short sub,short tc,
                           const float*c,float e,float*gp,float*gc,float*gi,float*norm){
    int start=s->next_bit_pos;
    __real_gain_dec_mless(s,br,len,ct,sub,tc,c,e,gp,gc,gi,norm);
    int n=s->next_bit_pos-start;
    fprintf(stderr,"GAIN %d %d %d %d %u %.9g %.9g\n",slot,sub/64,start,n,get_indice(s,start,n),
            *gp,*norm/pow(10.0,e/20.0));
}
void __real_dec_acelp_4t64(Decoder_State*,short,float*,short);
void __wrap_dec_acelp_4t64(Decoder_State*s,short n,float*c,short io){
    int start=s->next_bit_pos;
    __real_dec_acelp_4t64(s,n,c,io);
    fprintf(stderr,"PULSE %d %d %d",slot,start,n);
    for(int i=0; i<64; ++i) fprintf(stderr," %g",c[i]);
    fputc('\n',stderr);
}
