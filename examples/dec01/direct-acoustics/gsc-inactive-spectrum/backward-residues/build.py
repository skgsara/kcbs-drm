"""Build deterministic public signed codebooks and their backward residue statistics."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'next-band'))
from stock import SRC, OUT as FIRST_OUT, digest

OUT = FIRST_OUT.parent/'backward-residues'
OUT.mkdir(parents=True,exist_ok=True)
# Forward start, physical group, L1 pulse count, leading-sign position, carried low rank bits.
LAYOUT = ((74,2,6,196,12),(74,3,5,218,10),(98,5,3,222,4),(98,3,5,217,9),(98,1,7,195,11))
SIZES = {3:2736,5:142544,6:774912,7:3644272}
PROTOCOL = '31ea682950fd4d94dfdcad532663951916461c7006309f27b5ca4a333e36fb96'


def build():
    units = ['gs_bitallocation','pvq_com','index_pvq_opt','tools','rom_com',
             'basop_util','basop32','basop_mpy','range_com','enh1632']
    files=[SRC/'lib_com'/(name+'.c') for name in units]
    includes=['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]
    subprocess.run(['gcc','-std=gnu99','-O2','-ffunction-sections','-fdata-sections',*includes,
                    HERE/'geometry.c',*(p for p in files if p.exists()),'-Wl,--gc-sections',
                    '-lm','-o',OUT/'geometry'],check=True)
    subprocess.run([OUT/'geometry',OUT],check=True)


if __name__=='__main__':
    build()
