#include <stdio.h>
#include "prot.h"

/* Save the exact stock length-256 inverse EDCT responses of the 32 lower bins. */
int main(void) {
    for(int bin=0; bin<32; bin++) {
        float spectrum[256]={0}, out[256];
        spectrum[bin]=1;
        edct(spectrum,out,256);
        if (fwrite(out,sizeof(float),256,stdout)!=256) return 1;
    }
    return 0;
}
