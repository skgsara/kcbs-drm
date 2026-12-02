import json
from pathlib import Path
import subprocess

import numpy as np

from alternate import ORIGIN
from daily import MEDIA,wave
from edits import HERE,RATE,HOP_S,assessment,levels,panel_grid,path,sha,source

def main():
    origin=ORIGIN-80
    raw=subprocess.check_output(["ffmpeg","-v","error","-ss",str(origin),"-i",MEDIA,"-t","240","-ac","1","-ar",str(RATE),"-f","f32le","-"])
    x=np.frombuffer(raw,"<f4")
    y,_=source("receiver")
    curves=panel_grid(levels(y),levels(x))
    d,h=curves[::2],curves[1::2]
    route=path(d)
    result=[]
    for i,j in enumerate(route):
        rows={k:assessment(d[i],h[i],idx,HOP_S) for k,idx in (("path",j),("unrestricted",int(d[i].argmax())),
                                                               ("fixed",round((80+10*i)/HOP_S)))}
        for r in rows.values():
            r["archive_s"]=origin+r["origin_s"]
        if rows["path"]["qualifies"]:
            rows["wave"]=wave(y[10*i*RATE:10*(i+1)*RATE],origin+j*HOP_S)
        result.append(dict(start_s=10*i,**rows))
    output=dict(protocol=sha((HERE/"alternate-edits-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
                prior=sha((HERE/"alternate.json").read_bytes()),archive_buffer_sha256=sha(raw),reference_start_s=origin,
                reference_seconds=240,panels=result)
    (HERE/"alternate-edits.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    for r in result:
        v=r["path"]; print(r["start_s"],round(v["archive_s"]-r["start_s"],3),round(v["discovery"],3),round(v["held"],3),
             round(v["discovery_margin"],3),round(v["held_margin"],3),v["qualifies"])

if __name__=="__main__":
    main()
