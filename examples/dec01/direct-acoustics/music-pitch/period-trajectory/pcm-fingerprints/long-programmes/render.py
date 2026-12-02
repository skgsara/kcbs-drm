"""Render current music from the previously received native packets in each complete IQ."""
from pathlib import Path
import sys

from scan import NAMES, W, fp

sys.path.insert(0,str(fp.ROOT/"scripts"))
import listen_kcbs_iq as listener


if __name__ == "__main__":
    module = listener.playback_module("kcbs_half_hop_music",listener.MUSIC/"half-hop/half_hop_runtime.py")
    for name in NAMES:
        native = fp.FIELD/"programme-listening"/name/"radio"
        output = W/("updated-"+name)
        data = module.render_received(native,output)
        fp.write(output/"full-report.json",data)
