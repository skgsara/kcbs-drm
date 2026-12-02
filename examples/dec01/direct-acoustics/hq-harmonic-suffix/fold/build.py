"""Build a passive observer of the actual stock harmonic reconstruction."""
import subprocess
from common import DATA, HERE, SOURCE, WORK, save, sha

START = "        imin =(short) get_next_indice( st, 2);"
FINAL = "        if(flag_dis == 0)\n        {\n            *prev_frm_hfe2 = 0;"
COLLECT = r'''
        FILE *fold_probe = fopen("fold.bin", "ab");
        if (!fold_probe) abort();
        int fold_meta[] = {(int)frame, fLenLow, fLenHigh, lagIndices[0], lagIndices[1]};
        fwrite(fold_meta,sizeof(int),5,fold_probe);
        fwrite(sspectra_diff,sizeof(float), fLenLow,fold_probe);
        fwrite(xSynth_har,sizeof(float), fLenHigh,fold_probe);
        /* Run the unmodified stock copy a second time with a signed, injective
           sample tag at every source bin. All work buffers and output are private. */
        float fold_tag[L_FRAME32k], fold_out[L_FRAME32k]={0};
        short fold_res[NB_SWB_SUBBANDS]={0};
        GainItem fold_peaks[NB_SWB_SUBBANDS*8];
        for (int ii=0;ii<fLenLow;ii++) fold_tag[ii]=(ii%2 ? -1 : 1)*(ii+1);
        genhf_noise(fold_tag,fold_out,sspectra,BANDS,har_bands,har_freq_est2,pos_max_hfe2,
                    fold_res,fold_peaks,fLenLow,fLenHigh,sbWidth,lagIndices,subband_offsets,subband_search_offset);
        fwrite(fold_out,sizeof(float), fLenHigh,fold_probe);
'''
FINISH = r'''
        fwrite(xSynth_har,sizeof(float), fLenHigh,fold_probe);
        fwrite(p2a_flags+har_bands,sizeof(short), BANDS-har_bands,fold_probe);
        fwrite(band_start+har_bands,sizeof(short), BANDS-har_bands,fold_probe);
        fwrite(band_end+har_bands,sizeof(short), BANDS-har_bands,fold_probe);
        fclose(fold_probe);
'''
def main():
    WORK.mkdir(exist_ok=True,parents=True)
    src=SOURCE/"lib_dec/swb_bwe_dec_lr.c"
    orig=src.read_text()
    assert orig.count(START)==orig.count(FINAL)==1
    probe=WORK/src.name
    probe.write_text("#include <stdio.h>\n#include <stdlib.h>\nextern long frame;\n"+orig.replace(START,COLLECT+START).replace(FINAL,FINISH+FINAL))
    files=sorted((SOURCE/"lib_com").glob("*.c"))+sorted((SOURCE/"lib_dec").glob("*.c"))
    args=["gcc","-O0","-std=gnu99","-fno-strict-aliasing",*["-I"+str(SOURCE/d) for d in ("lib_com","lib_dec","lib_enc")],
          *[str(probe if f==src else f) for f in files],"-lm","-o",str(WORK/"observer")]
    with (WORK/"build.log").open("w") as out:
        subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,check=True)
    save(WORK/"build.json",dict(source=sha(src),fold_source=sha(SOURCE/"lib_com/swb_bwe_com_lr.c"),
          tables=sha(SOURCE/"lib_com/rom_com.c"),instrumentation=sha(HERE/"build.py"),observer_source=sha(probe)))
if __name__=="__main__":
    main()
