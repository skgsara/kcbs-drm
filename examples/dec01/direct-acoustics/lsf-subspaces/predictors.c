#include <stdio.h>
#include "prot.h"
#include "rom_com.h"

int main(void) {
    short mean_id, pred_id;
    if (find_pred_mode(AUDIO, SWB, INT_FS_12k8, &mean_id, &pred_id,13200)!=2) return 1;
    for (int i=0;i<M;i++) printf("%.9g %.9g %.9g\n",ModeMeans[mean_id][i],Predictors[pred_id][i],sigma_p[pred_id][i]);
    return 0;
}
