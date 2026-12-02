"""Transmit and freeze all source-qualified domestic excerpts, including failed source counts."""
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path

from threadpoolctl import threadpool_limits
from source_screen import HERE,WORK,ROOT,sha,check
from second_screen import REG, SPANS
s=spec_from_file_location('file_only_air_sender',HERE/'transmit.py')
tx=module_from_spec(s);s.loader.exec_module(tx)


def run():
    check(HERE/'second-protocol.md',REG)
    s=json.loads((WORK/'second-screen.json').read_bytes())
    if s['protocol_sha256']!=REG or s['screen_sha256']!=sha(HERE/'second_screen.py'):
        raise ValueError('Unrecognized qualified original excerpts')
    origins=json.loads(check(WORK/'originals.json',s['originals_sha256']).read_bytes())
    check(tx.ENC,'3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7')
    check(tx.sender.MODULATOR,'2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3')
    speech,state=tx.listen.prepare_speech(tx.listen.GRAPH)
    out={}
    for i,name in enumerate(SPANS):
        if name in s['admitted']:
            out[name]=tx.prepare(name,s['sources'][name],speech,state,2026120521+i,ROOT/origins[name]['path'])
    if not out:raise ValueError('No admissible source to transmit')
    pins={k:sha(p) for k,p in [('encoder',tx.ENC),('decoder',tx.DEC),('modulator',tx.sender.MODULATOR),('dream',tx.DREAM),
                               ('rf_reader',tx.AC/'vowel-rf/receive.py'),('pack',tx.AC/'partial-speech-rf/transmit.py'),
                               ('speech_renderer',ROOT/'scripts/estimate_kcbs_speech.py')]}
    simple={}
    for n,row in out.items():
        simple[n]=dict(files=row['files'],source_sha256=row['source_sha256'],source_rate=row['source_rate'],
                       source_url=row['source_url'],source_seconds=row['source_seconds'],clip_seconds=row['actual_seconds'],
                       speech_seconds=row['source_vad_seconds'],words=row['native_20ms_words'],recovered_observed_octets=row['observed_octets'],
                       mode_histogram=row['source_mode_counts'],bandwidth=row['bandwidth'],missing_words=row['missing_source_words'],
                       receipt_sha256=sha(WORK/n/'receipt.json'),visible_sha256=row['visible_row_major_sha256'])
    manifest=dict(emission='new file-only EF0201 experiment with a historical KCBS listening recording as transmitter input',
                  protocol_sha256=REG,initial_speech_screen_sha256=sha(WORK/'screen.json'),
                  source_manifest_sha256=sha(WORK/'originals.json'),secondary_screen_sha256=sha(WORK/'second-screen.json'),
                  transmitter_sha256=sha(HERE/'transmit.py'),controller_sha256=sha(Path(__file__)),tool_sha256=pins,
                  protected_graph_sha256=speech.GRAPH_SHA,protected_equalizer_sha256=speech.WEIGHT_SHA,
                  initial_admitted=[],admitted=list(out),sources=simple)
    tx.write(WORK/'sealed.json',manifest)
    print('SEALED',sha(WORK/'sealed.json'),flush=True)


if __name__=='__main__':
    with threadpool_limits(1):run()
