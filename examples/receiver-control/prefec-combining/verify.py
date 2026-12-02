"""Check published source, mixed-packet and coordinate claims without running Dream."""
from hashlib import sha256
import json
from pathlib import Path
import struct

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def crc(bits):
    # Direct x^16+x^12+x^5+1 arithmetic, separate from the production CRC helper.
    state=0xffff
    for octet in bits:
        state ^= octet<<8
        for _ in range(8):
            state=((state<<1)^(0x1021 if state&0x8000 else 0))&0xffff
    return state^0xffff


def load_rows(path):
    result=[]
    with path.open('rb') as stream:
        while header:=stream.read(4):
            assert len(header)==4
            size,=struct.unpack('<I',header); row=stream.read(size)
            assert len(row)==size
            result.append(row)
    return result


def main():
    results=json.loads((HERE/'results.json').read_bytes()); assert results['protocol']==digest(HERE/'protocol.md')
    records={}
    for name,rec in results['sources'].items():
        assert digest(ROOT/rec['input']['input'])==rec['input']['source']
        for snapshot,ordinal in ((rec['receiver_coordinates'],'mixed'),(rec['fixed_wiener_coordinates'],'wiener')):
            assert snapshot['ordinary_packets']==snapshot['combined_packets'] and not snapshot['extra_packets'],ordinal
            assert snapshot['ordinary_dus']==snapshot['combined_dus'] and not snapshot['extra_du_ticks'],ordinal
        history=set(); units=set()
        manifest=json.loads((HERE/'anchor/wider-history.json').read_bytes())['sources'][name]
        standard=[ROOT/f'work/dec02-spectrum/{name}-wide-replay',ROOT/f'work/dec02-spectrum/broadcast-prosody/current-{name}/radio']
        files=[f.relative_to(ROOT).as_posix() for folder in standard for f in sorted(folder.rglob('msc.bin'))]
        files += [r['path'] for r in manifest]; used=set()
        for f in files:
            path=ROOT/f; fingerprint=digest(path)
            if fingerprint in used: continue
            used.add(fingerprint); rows=load_rows(path); records[f]=rows
            for row in rows:
                if len(row)!=728: continue
                packets=[]
                for q,header in enumerate((128,1,2,67)):
                    wire=row[182*q:182*(q+1)]
                    if wire[0]==header and crc(wire[:-2])==int.from_bytes(wire[-2:],'big'):
                        history.add((q,wire)); packets.append(wire[1:-2])
                if len(packets)==4:
                    du=b''.join(packets)
                    if crc(du[:-2])==int.from_bytes(du[-2:],'big'): units.add(du)
        assert len(history)==rec['historical_union'] and len(units)==rec['historical_distinct_intact_dus']
        for r in rec['fixed_two_new']:
            wire=bytes.fromhex(r['wire']);q=r['ordinal']
            assert sha256(wire).hexdigest()==r['sha256'] and (q,wire) in history
            assert wire[0]==(128,1,2,67)[q] and crc(wire[:-2])==int.from_bytes(wire[-2:],'big')
            for witness in r['historical_receipts']:
                site=witness['site']
                rows=records.get(site)
                if rows is None: rows=load_rows(ROOT/site)
                assert rows[witness['row']][q*182:(q+1)*182]==wire
        assert rec['new_vs_all_distinct']==0
        assert rec['new_vs_two_distinct']==len(rec['fixed_two_new'])
        print(name, len(history), 'previously observed valid wires;', len(units), 'intact previous data units')


if __name__=='__main__':
    main()
