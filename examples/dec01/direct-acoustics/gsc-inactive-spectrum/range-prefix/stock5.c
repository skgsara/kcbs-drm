#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include "prot.h"

static Decoder_State state;
static uint32_t rank;
void __real_mpvq_decode_vec(const PvqEntry *,unsigned int *,short *);

void __wrap_mpvq_decode_vec(const PvqEntry *entry,unsigned int *offset,short *shape)
{
    rank=entry->index;
    __real_mpvq_decode_vec(entry,offset,shape);
}

int main(int argc,char **argv)
{
    short shape[16], k74[]={1,3,4,5,5},k98[]={1,2,4,3,5};
    uint8_t word[33];
    float unit[16];
    if (argc!=2) return 1;
    int start=atoi(argv[1]);
    if (start!=74 && start!=98) return 2;
    short *k=start==74?k74:k98;
    state.total_brate=13200;
    while(fread(word,sizeof(word),1,stdin)==1) {
        for(int b=0;b<264;b++) state.bit_stream[b]=(word[b/8]>>(7-b%8))&1;
        state.next_bit_pos=start;
        state.BER_detect=state.ber_occured_in_pvq=0;
        rc_dec_init(&state,233-start);
        for(int j=0;j<5;j++) {
            pvq_decode(&state,unit,shape,k[j],16,1.f);
            if(j>=2 && fwrite(&rank,sizeof(rank),1,stdout)!=1) return 3;
        }
    }
    return ferror(stdin)?4:0;
}
