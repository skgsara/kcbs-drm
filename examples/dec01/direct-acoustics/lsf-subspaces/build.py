"""Rebuild the research coefficient tables from public TS 26.443 source."""
from hashlib import file_digest
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'work/dec02-spectrum/lsf-subspaces'
SRC=ROOT/'work/ref/evs/src/c-code'

def build():
    WORK.mkdir(parents=True,exist_ok=True)
    tasks=[('tables.c',['mslvq_com.c','lsf_tools.c','tools.c','rom_com.c'],'public.bin',
            '6ca2fd3f405237630c870affd8e31d99048818b5635e816795a3e6717fda328b'),
           ('predictors.c',['lsf_tools.c','rom_com.c'],'predictors.txt',
            '28ea036eeaafbf0f884f3a8288b3b843a229f4ac65b2c6a984825476df00074b')]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        stage=Path(tmp)
        for source,public,dest,expected in tasks:
            exe=stage/source.removesuffix('.c')
            subprocess.run(['cc','-O2','-std=gnu99','-ffunction-sections','-fdata-sections',
                *['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')],HERE/source,
                *[SRC/'lib_com'/p for p in public],'-Wl,--gc-sections','-lm','-o',exe],check=True)
            with (stage/dest).open('wb') as fd:
                subprocess.run([exe],stdout=fd,check=True)
            with (stage/dest).open('rb') as fd:
                if file_digest(fd,'sha256').hexdigest()!=expected:
                    raise ValueError('Derived public coefficient table differs')
            if (WORK/dest).is_file():
                with (WORK/dest).open('rb') as fd:
                    if file_digest(fd,'sha256').hexdigest()!=expected:
                        raise ValueError('Existing coefficient file mismatch')
            else:
                (stage/dest).rename(WORK/dest)

if __name__=='__main__':
    build()
