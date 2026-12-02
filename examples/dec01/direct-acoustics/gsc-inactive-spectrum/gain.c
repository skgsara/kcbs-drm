#include <stdio.h>
extern int watch,gsc_frame;
void __real_Comp_and_apply_gain(float *,float *,float *,short,short);

/* Observe difference excitation following stock gain, before adding the adaptive term. */
void __wrap_Comp_and_apply_gain(float *difference,float *target,float *current,short bands,short reuse)
{
    __real_Comp_and_apply_gain(difference,target,current,bands,reuse);
    if(watch && !reuse) {
        fprintf(stderr,"D %d",gsc_frame);
        for(int i=0;i<256;i++) fprintf(stderr," %a",(double)difference[i]);
        fputc('\n',stderr);
    }
}
