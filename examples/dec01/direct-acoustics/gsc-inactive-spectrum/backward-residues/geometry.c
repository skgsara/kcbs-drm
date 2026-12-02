#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "prot.h"

static int geometry(short flag,short noise,short pitch,short selected)
{
    short expected74[][3] = {{7,1,232},{6,3,231},{4,4,226},{3,5,218},{5,5,207},{2,6,196},{1,10,183}};
    short expected98[][3] = {{7,1,232},{6,2,231},{4,4,230},{5,3,222},{3,5,217},{2,5,206},{1,7,195}};
    short (*expected)[3] = pitch ? expected98 : expected74;
    short physical[16],budgets[16],sorted[16],order[16],count,length;
    float energy[16];
    short used = pitch ? 71 : 47, bits=used;
    for (int i=0; i<16; i++) energy[i]=-1.f;
    if (selected) energy[7+selected]=1.f;
    bands_and_bit_alloc(flag,noise,ACELP_11k60,pitch ? 1 : 0,used,&bits,energy,physical,budgets,
                       &count,NULL,NULL,&length,INACTIVE,SWB,0);
    if (count!=8 || bits!=(pitch ? 135 : 159)) return 1;
    srt_vec_ind(budgets, sorted, order, count);
    unsigned range=0xffffffffu;
    short raw=233, consumed=0, pool=0;
    for (int j=0; j<7; j++) {
        short adj,left,k,pulses=0,part;
        bandBitsAdjustment(consumed,range,(bits-RC_BITS_RESERVED)*8,8,8-j,16,sorted[j],pool,&adj,&left,&pool);
        conservativeL1Norm(16,adj,1,left,0,0,&k,&left,&part,&pulses);
        if (order[j]!=expected[j][0] || k!=expected[j][1] || adj>=268 || raw-1!=expected[j][2]) return 2;
        if (j && physical[order[j]]!=order[j]) return 3;
        unsigned mem[1+KMAX_NON_DIRECT+1];
        PvqEntry entry=get_size_mpvq_calc_offset(16,k,mem);
        short rawbits=0;
        for (unsigned a=entry.size-1; a>=256; a>>=1) rawbits++;
        unsigned tot=rawbits ? (entry.size>>rawbits)+1 : entry.size;
        short exp;
        unsigned inv=UL_inverse(tot,&exp);
        range=UMult_32_32(range,inv)>>(exp-32);
        while(range < (1u<<24)) {
            range<<=8;
            consumed+=8;
        }
        raw-=1+rawbits;
        consumed+=1+rawbits;
    }
    return 0;
}

int main(int argc,char **argv)
{
    if (argc!=2) return 1;
    int checks=0;
    for (short noise=8; noise<=15; noise++) for(short pitch=0; pitch<=10; pitch++)
        for (short flag=0; flag <= (pitch==0); flag++) for(short sel=0; sel<4; sel++) {
            int error=geometry(flag,noise,pitch,sel);
            if (error) return 1+error;
            checks++;
        }
    int ks[]={3,5,6,7};
    for (int j=0; j<4; j++) {
        int k=ks[j];
        char path[4096];
        if (snprintf(path,sizeof(path),"%s/k%d.i8",argv[1],k)>=(int)sizeof(path)) return 5;
        FILE *out=fopen(path,"wb");
        if (!out) return 6;
        unsigned init[1+KMAX_NON_DIRECT+1]={0};
        PvqEntry entry=get_size_mpvq_calc_offset(16,k,init);
        for (int sign=0; sign<2; sign++) for (unsigned rank=0; rank<entry.size; rank++) {
            unsigned mem[1+KMAX_NON_DIRECT+1];
            short vec[16];
            int8_t tiny[16];
            memcpy(mem,init,sizeof(mem));
            entry.index=rank;
            entry.lead_sign_ind=sign;
            mpvq_decode_vec(&entry,mem,vec);
            for (int i=0; i<16; i++) tiny[i]=(int8_t)vec[i];
            if (fwrite(tiny,sizeof(tiny),1,out)!=1) return 7;
        }
        if (fclose(out)) return 8;
        printf("K=%d: %u ranks, both leading signs\n",k,entry.size);
    }
    printf("Verified seven successive PVQ allocations and trailing coordinates on %d layouts.\n",checks);
    return 0;
}
