"""Author a continuous read-speech IQ fixture from FLEURS recordings outside the training prompts."""
import argparse
from collections import Counter
import csv
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'partial-speech-rf'))
from transmit import DIRECT_COLUMNS, FIRST_COUNTER, MODULATOR, pack

WORK = ROOT/'work/dec02-spectrum/korean-readback'
ARCHIVE = ROOT/'work/dec01-iq/speech-generalization/fleurs/ko-dev.tar.gz'
ARCHIVE_SHA = '496edcb5323e75b4a2830f5b5623684a0baf86d3728101853fd4fe503372157c'
TABLE_SHA = '6b236de107c6a1672233f6d710d26adfdb55570a3e6e35aca9dc4ff2be01cea4'
PROTOCOL = 'fd3009d187cafa3aa25e2dd9d806afd7857f1f93194fc9404ad264b520d57fa7'
ENCODER = ROOT/'work/evs_gcc_independent/EVS_cod'
HOP = 640


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path, checksum):
    if digest(path) != checksum:
        raise ValueError(f'unexpected file: {path}')
    return path


def save(path, values):
    with path.open('x') as f:
        f.write(json.dumps(values,indent=2,allow_nan=False)+'\n')


def select(table):
    training = json.loads((HERE.parent/'speech-generalization/korean-training-manifest.json').read_bytes())
    excluded = {Path(r['id']).name for r in training['sources']}
    with table.open() as f:
        meta = [(r[0],r[1],int(r[-2]),r[-1]) for r in csv.reader(f,delimiter='\t')
                if len(r)>=6 and r[-2].isdecimal() and r[-1] in ('FEMALE','MALE')]
    prompts = {prompt for prompt,name,_,_ in meta if name in excluded}
    if len(excluded) != 121 or sum(row[1] in excluded for row in meta)!=121:
        raise ValueError('incomplete prior-source exclusion')
    selected, counts = [], Counter()
    for prompt,name,n,sex in sorted(meta,key=lambda r:sha256(r[1].encode()).digest()):
        if prompt not in prompts and counts[sex]<12:
            selected.append(dict(filename=name,prompt_id=prompt,sex=sex,original_samples=n))
            prompts.add(prompt)
            counts[sex] += 1
    if counts != {'MALE':12,'FEMALE':12}:
        raise ValueError('insufficient disjoint prompts')
    return selected


def encode(work):
    check(HERE/'protocol.md',PROTOCOL)
    items = select(check(work/'dev.tsv',TABLE_SHA))
    names = {'dev/'+r['filename'] for r in items}
    with tarfile.open(check(ARCHIVE,ARCHIVE_SHA),'r|gz') as tar:
        files = {m.name:tar.extractfile(m).read() for m in tar if m.name in names}
    def load(row):
        content = files['dev/'+row['filename']]
        samples,rate = sf.read(BytesIO(content),dtype='float64')
        if rate!=16000 or samples.shape!=(row['original_samples'],):
            raise ValueError('wrong source WAV clock')
        return resample_poly(samples,2,1),sha256(content).hexdigest()
    programme = assemble(items,load)
    transmit(work,items,programme,PROTOCOL,2026120212,dict(archive_sha256=ARCHIVE_SHA,metadata_sha256=TABLE_SHA))


def assemble(items,load):
    blocks = []
    clock = 0
    for i,row in enumerate(items):
        up,fingerprint = load(row)
        gain = min(.1/np.sqrt(np.mean(up**2)),10**(-1/20)/np.max(abs(up)))
        pcm = np.clip(np.rint(up*gain*32768),-32768,32767).astype('<i2')
        row.update(start_sample=clock,end_sample=clock+len(pcm),input_gain=float(gain),source_wav_sha256=fingerprint)
        padding = (-len(pcm))%HOP + (40*HOP if i+1<len(items) else 0)
        blocks.extend((pcm,np.zeros(padding,'<i2')))
        clock += len(pcm)+padding
    blocks.append(np.zeros((-clock)%(60*HOP),'<i2'))
    return np.concatenate(blocks)


def transmit(work,items,programme,protocol,seed,provenance):
    check(ENCODER,'3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7')
    check(MODULATOR,'2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3')
    programme.tofile(work/'input.pcm')
    with (work/'clean.wav').open('xb') as f:
        wavfile.write(f,32000,programme)
    stream = work/'speech.192'
    subprocess.run([ENCODER,'-q','-max_band','SWB','13200','32',work/'input.pcm',stream],check=True,capture_output=True)
    words = np.fromfile(stream,'<u2').reshape(-1,266)
    if len(words)*HOP != len(programme) or not (words[:,:2]==[0x6b21,264]).all():
        raise ValueError('unexpected stock EVS duration or format')
    bits = words[:,2:][:,np.repeat(DIRECT_COLUMNS,8)]
    if not np.isin(bits,[0x7f,0x81]).all():
        raise ValueError('invalid G.192 symbols')
    visible = np.packbits(bits==0x81,axis=1)
    packets,filler = pack(visible,seed)
    raw,iq = work/'rows.bin',work/'challenge.wav'
    raw.write_bytes(packets)
    with (work/'modulator.log').open('x') as log:
        subprocess.run([MODULATOR,raw,iq],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True)
    info = sf.info(iq)
    if info.channels!=2 or info.samplerate!=48000 or info.frames!=(len(words)//20+54)*19200:
        raise ValueError('different guarded IQ duration')
    save(work/'sender.json',dict(protocol_sha256=protocol,utterances=items,**provenance,source_words=len(words),iq_pairs=info.frames,iq_sha256=digest(iq),
         packets_sha256=digest(raw),stream_sha256=digest(stream),clean_wav_sha256=digest(work/'clean.wav'),
         visible_sha256=sha256(visible.tobytes()).hexdigest(),filler_sha256=sha256(filler.tobytes()).hexdigest()))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    encode(p.parse_args().work.resolve())
