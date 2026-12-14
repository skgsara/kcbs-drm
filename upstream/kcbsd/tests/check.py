# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the receiver against synthetic inputs and the frozen wire vectors."""
import binascii
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zlib

BUILD = Path(sys.argv[1]).absolute()
VECTORS = Path(sys.argv[2]).absolute()
KEYS = sys.argv[3] == '1'
APP = BUILD / 'kcbsd'


def run(*args, data=b'', code=0, program=APP):
    p = subprocess.run([program, *args], input=data, capture_output=True, timeout=15)
    assert p.returncode == code, (args, p.returncode, p.stderr)
    assert not code or p.stderr
    assert b'runtime error:' not in p.stderr, (args, p.stderr)
    return p


def probe(op, data, *args):
    return run(op, *map(str, args), data=data, program=BUILD / 'probe').stdout


def vector(folder, prefix):
    return json.loads(next((VECTORS / folder).glob(prefix + '-*.json')).read_bytes())


def formats():
    for kind in ('g192', 'mime'):
        for i in range(1, 12):
            v = vector(kind, f'{kind[0].upper()}{i:02}')
            data = bytearray()
            good = 0
            for g in v['input']['groups']:
                data += struct.pack('<BI', g.get('new_count', False), g['counter'])
                data += bytes(g['states']) + bytes.fromhex(''.join(g['words']))
                good += g['states'].count(1)
            actual = probe(kind, data)
            e = v['expected']
            assert len(actual) == e['bytes'] and good == e['good_frames']
            assert hashlib.sha256(actual).hexdigest() == e['sha256'], v['id']
            assert e['hex'] is None or actual.hex() == e['hex']
            frames = (len(actual)-16-good*33) if kind == 'mime' else (len(actual)-good*528)//4
            assert frames == e['frames']
    records = {}
    for i in range(1, 10):
        v = vector('kcbx', f'K{i:02}')
        f = v['fields']
        raw = probe('write', bytes.fromhex(v['payload_hex']), f['kind'], f['source_id'],
                    f['seq'], f['rx_time_us'])
        assert raw.hex() == v['record_hex']
        records[v['id']] = dict(f, payload_hex=v['payload_hex'])
        for transport in ('stream', 'datagram'):
            result = json.loads(probe(transport, raw))
            assert result['records'] == [records[v['id']]]
            assert not result['error']
    for i in range(1, 23):
        v = vector('kcbx', f'R{i:02}')
        actual = json.loads(probe(v['transport'], bytes.fromhex(v['input_hex'])))
        e = v['expected']
        for j, record in enumerate(e['records']):
            if isinstance(record, str):
                e['records'][j] = records[record]
            else:
                del actual['records'][j]['crc32'], actual['records'][j]['payload_bytes']
        assert actual == e, v['id']
    for item in vector('kcbx', 'S01')['expected']:
        assert int(probe('id', item['name'].encode())) == item['source_id']
    crc = vector('kcbx', 'C01')
    assert int(probe('crc', bytes.fromhex(crc['input_hex']))) == crc['expected']['crc32']
    print('pass G01-G11 M01-M11 K01-K09 R01-R22 S01 C01')


def verify():
    for i in range(1, 34):
        path = next((VECTORS / 'l1').glob(f'S{i:02}-*.json'))
        v = json.loads(path.read_bytes())
        assert run('--verify', path).stdout == f"pass {v['id']}\n".encode()
        args = ['--allow-truncated-tail'] if v['allow_truncated_tail'] else []
        for j, src in enumerate(v['sources']):
            p = Path(f'source-{j}')
            p.write_bytes(bytes.fromhex(src['hex']))
            args += ['--dump', p]
        expected = v['expected']
        p = run(*args, '--result=-', code=3 if 'error' in expected else 0)
        assert json.loads(p.stdout) == expected, path
    for i in range(1, 8):
        path = next((VECTORS / 'recorded').glob(f'R{i:02}-*.json'))
        v = json.loads(path.read_bytes())
        p = run('--verify', path, '--dumps', '.')
        assert p.stdout == f"skipped {v['id']}\n".encode() and b'skipped' in p.stderr
    v = vector('l1', 'S01')
    v['expected']['report']['units'] += 1
    Path('mismatch').write_text(json.dumps(v))
    assert run('--verify=mismatch', code=1).stdout.startswith(b'fail ')
    run('--verify', VECTORS / 'kcbx/K01-msc.json', code=2)
    # Exercise recorded-path matching with a synthetic container.
    payload = bytes.fromhex(v['sources'][0]['hex'])
    Path('dumps').mkdir()
    Path('dumps/test').write_bytes(payload)
    v['id'] = 'R01-synthetic'
    v['sources'] = [dict(path='dumps/test', sha256=hashlib.sha256(payload).hexdigest())]
    del v['expected']['units'], v['expected']['packet_rows']
    v['expected']['report']['units'] -= 1
    Path('synthetic').write_text(json.dumps(v))
    assert run('--verify', 'synthetic').stdout == b'pass R01-synthetic\n'
    Path('dumps/test').write_bytes(b'changed')
    assert run('--verify', 'synthetic').stdout.startswith(b'skipped ')
    v['sources'][0]['hex'] = ''
    Path('mixed').write_text(json.dumps(v))
    run('--verify=mixed', code=2)
    print('pass S01-S33 for --result and --verify, skipped recorded R01-R07')


def wire(kind, data, source=1, seq=0, rx=0):
    buf = struct.pack('<4sBBHIIIqI', b'KCBX', 1, kind, 32, len(data), source, seq, rx, 0)
    return buf[:28] + struct.pack('<I', zlib.crc32(buf+data)) + data


def unpack(raw):
    records = []
    while raw:
        size = 32+struct.unpack_from('<I', raw, 8)[0]
        data = raw[32:size]
        src, seq, rx = struct.unpack_from('<IIq', raw, 12)
        assert raw[:size] == wire(raw[5], data, src, seq, rx)
        records.append((raw[5], seq, rx, data))
        raw = raw[size:]
    return records


def unit(phase, counter, tail, marker=0):
    data = bytearray(714)
    data[1:3] = bytes([phase*16, marker])
    data[664:668] = counter.to_bytes(4, 'big')
    data[698:] = tail
    return crc16(data)


def crc16(data):
    return data + (binascii.crc_hqx(data, 65535) ^ 65535).to_bytes(2, 'big')


def group(counter=1, tails=(bytes(16),)*3, marker=0, source=1, rx=0):
    meta = struct.pack('<IhBBII', 3205000, 1234, 2, 255, 0xfffffff8, 0xffffffff)
    return b''.join(wire(2, meta+b'\xff\0\0\0'+unit(i, counter, tail, marker),
                         source, counter*3+i, rx+i if rx else 0)
                    for i, tail in enumerate(tails))


def status(raw):
    lines = [json.loads(line) for line in raw.splitlines()]
    for obj in lines:
        assert set(obj) == {'timestamp', 'drm_time', 'status', 'signal', 'frequency', 'media', 'kcbs'}
        k = obj['kcbs']
        assert k['schema'] == ('kcbs-status-2' if KEYS else 'kcbs-status-1')
        assert k['build']['keys'] == KEYS and k['build']['demod'] is False
        assert ('text' in k) == KEYS and ('evs_audit' in k['build']) == KEYS
        assert len(k['stages']) == (4 if KEYS else 2)
        assert len(k['counters']) == 29
        if not KEYS:
            assert k['keys'] == {'enabled': False}
        if k['cadence'] == 'group':
            assert all(v is None for v in k['latency_ms'].values())
    return lines


def cli():
    assert b'--dump' in run('--help').stdout
    version = run('--version').stdout.splitlines()
    assert version[0] == b'kcbsd 1.0.0; keys: ' + (b'yes' if KEYS else b'no') + b'; evs: no; demod: no'
    assert len(version) == 2+KEYS
    for name in ('dream', 'kcbs-receiver'):
        alias = BUILD / name
        lines = run('--version', program=alias).stdout.splitlines()
        assert lines[0].startswith(b'kcbs-receiver ') and lines[-1] == b'none'
        for args in (['--help'], [], ['-c', '6', '-I', '-', '-O', '-']):
            p = run(*args, program=alias, code=2)
            assert not p.stdout and len(p.stderr.splitlines()) == 1
            assert b'demodulator' in p.stderr and b'--status-socket' not in p.stderr
    for args in ('', '--bad', '--dump', '--dump - --dump -', '--dump - --mime - --g192 -',
                 '--dump - --deadline-ms 0', '--dump - --idle-ms 1 --realtime',
                 '--dump - --max-sources 1025', '--dump - --finality horizon --horizon-groups 257',
                 '--dump - --horizon-groups 1', '--dump - --realtime --finality at-flush',
                 '--dump - --replay --realtime', '--dump - --max-held-groups 1',
                 '--dump - --realtime --result -', '--kcbx - --result -',
                 '--kcbx tcp::7777 --replay', '--kcbx udp::99999', '--dump - --kcbx-name missing',
                 '--dump - --max-sources 0', '--dump - --max-sources 2 --max-sources 2',
                 '--dump - --text-out -', '--dump - --no-prev-unit', '--dump - --no-text-charset-gate',
                 '--dump - --model x --result -'):
        run(*args.split(), code=2)
    if not KEYS:
        run('--version', '--evs-lib=x', code=2)
        run('--dump=-', '--model=x', code=2)
    run('--dump=missing', code=3)
    run('--dump=-', '--mime=missing/path', code=4)
    payload = bytes.fromhex(vector('l1', 'S01')['sources'][0]['hex'])
    Path('input').write_bytes(payload)
    os.link('input', 'alias')
    run('--dump=input', '--g192=alias', '--overwrite', code=2)
    os.symlink('input', 'link')
    run('--dump=input', '--g192=link', '--overwrite', code=2)
    run('--dump=input', '--mime=input', code=2)
    assert Path('input').read_bytes() == payload
    run('--dump=input', '--g192=frames')
    run('--dump=input', '--g192=frames', code=2)
    p = run('--dump=-', '--g192=frames', '--overwrite', '--mime=mime', '--kcbx-out=wire',
            '--status-file=-', data=payload)
    assert b'units=3' in p.stderr
    assert Path('frames').read_bytes() == b'\x20\x6b\0\0'*60
    assert Path('mime').read_bytes() == b'#!EVS_MC1.0\n\0\0\0\1'+b'\x0e'*60
    records = unpack(Path('wire').read_bytes())
    assert [x[0] for x in records] == [4, 6, 5]
    assert json.loads(records[0][3])['name'] == 'kcbsd'
    lines = status(p.stdout)
    assert len(lines) == 2 and lines[-1]['kcbs']['sources'][0]['name'] == 'file:-'
    assert lines[-1]['kcbs']['service']['detected'] == 'bytes'
    assert lines[-1]['kcbs']['words']['masked_unknown'] == 60
    broken = run('--kcbx=-', '--kcbx-out=-', data=b'bad!'*8, code=3)
    assert unpack(broken.stdout)[-1] == (5, 0, 0, bytes([2, 0, 0, 0]))
    for options, expected_code in (([], 4), (['--realtime'], 0)):
        rd, wr = os.pipe()
        os.close(rd)
        with os.fdopen(wr, 'wb') as sink:
            p = subprocess.run([APP, '--dump=-', '--g192=-', *options], stdout=sink,
                               stderr=subprocess.PIPE, input=payload, timeout=5)
            assert p.returncode == expected_code and b'Broken pipe' in p.stderr, p.stderr
    raw = bytes.fromhex(vector('kcbx', 'R01')['input_hex'])
    lines = status(run('--kcbx=-', '--status-file=-', data=raw).stdout)
    k = lines[-1]['kcbs']
    assert k['service']['detected'] == 'signalling' and k['service']['id'] == 'A00002'
    assert k['sources'][0]['name'].startswith('file:') and k['sources'][0]['ended'] == 'disconnect'
    data = (wire(4, b'{"name":"a\\uD83D\\uDE00\\n","ignored":[null,1.5e-10]}') +
            group(rx=1000000) + group(source=2) + group(source=0) + b'partial')
    lines = status(run('--kcbx=-', '--status-file=-', '--max-sources=1', data=data).stdout)
    k = lines[-1]['kcbs']
    assert k['rejected_input'] == 6 and k['inputs'][0]['truncated_bytes'] == 7
    assert k['sources'][0]['name'] == 'a\U0001f600\n' and lines[0]['timestamp'] == 1
    assert lines[0]['signal']['snr_db'] == 12.34 and k['counters']['units'] == 3
    many = b''.join(group(source=i)+wire(5, bytes(4), i) for i in range(1, 70))
    k = status(run('--kcbx=-', '--status-file=-', '--max-sources=1', data=many).stdout)[-1]['kcbs']
    assert len(k['sources']) == 64 and k['sources'][0]['id'] == '00000006'
    data = (b'\1\0\0\0x')*100
    k = status(run('--dump=-', '--realtime', '--status-file=-', data=data).stdout)[-1]['kcbs']
    assert k['drops'] == k['sources'][0]['drops'] == 36 and k['counters']['records_read'] == 64
    # A discontinuity starts a new count. Do not fill across it.
    epoch = group(2000) + group(3, source=2) + group(5, source=2)
    p = run('--kcbx=-', '--finality=horizon', '--mime=-', data=epoch)
    assert len(p.stdout) == 16+4*60
    print('pass CLI, aliases, files, status, queues, metadata and source limits')


def keys():
    model = bytearray.fromhex(vector('l2', 'L204')['valid_kmtk_hex'])
    Path('model').write_bytes(model)
    Path('bad').write_bytes(b'bad')
    run('--dump=-', '--model=bad', code=3)
    run('--dump=-', '--model=missing', code=3)
    stubs = [BUILD / 'stub0.so', BUILD / 'stub1.so']
    for path in stubs:
        assert b'evs: yes' in run('--version', '--evs-lib', path).stdout
    assert b'evs: no' in run('--version', '--evs-lib=bad').stdout
    assert b'evs: no' in run('--version', '--evs-lib=missing').stdout
    assert b'without --model' in run('--dump=-', '--evs-lib', stubs[1]).stderr
    args = ['--kcbx=-', '--model=model', '--status-file=-']
    idle = list(map(bytes.fromhex, vector('l2', 'L201')['cases'][0]['tails_hex']))
    for plugin in ([], ['--evs-lib', stubs[0]], ['--evs-lib', 'bad']):
        k = status(run(*args, *plugin, data=group(tails=idle)).stdout)[-1]['kcbs']
        assert k['keys']['last']['decision'] == 'no_audit' and k['words']['exact'] == 0
    args += ['--evs-lib', stubs[1]]
    data = group(1, idle)+group(2, idle, 255)+group(3, idle, 254)+group(4, idle[:1])
    p = run(*args, '--kcbx-out=l2', '--mime=audio', '--g192=bits', data=data)
    lines = status(p.stdout)
    results = [x['kcbs']['keys']['last'] for x in lines[:-1]]
    assert [x['decision'] for x in results] == ['accepted', 'audit_failed', 'audit_error', 'incomplete']
    assert [x['audit_flags'] for x in results] == [0, 3, -5, None]
    assert all(x['margin5'] is None for x in results)
    assert lines[-1]['kcbs']['words']['exact'] == 15
    assert lines[-1]['kcbs']['keys']['role1_partial'] is False
    assert len(lines[-1]['kcbs']['keys']['counts']) == 16
    records = unpack(Path('l2').read_bytes())
    assert [x[3][4] for x in records if x[0] == 6] == [31, 3, 3, 0]
    assert Path('audio').stat().st_size == 16+240+33*15
    assert Path('bits').stat().st_size == 4*240+528*15
    data = b''.join(group(i, idle) for i in range(20))
    k = status(run(*args, data=data).stdout)[-1]['kcbs']['keys']
    assert len(k['candidates']) == 16 and k['candidates'][0]['counter'] == 4
    tails = list(map(bytes.fromhex, vector('l2', 'L205')['cases'][2]['tails_hex']))
    k = status(run(*args, data=group(8, tails)).stdout)[-1]['kcbs']['keys']
    assert k['last']['accepted'] and abs(k['last']['margin5']-22.25294) < .001
    # Give two zero tails more weight than the single synthetic text block.
    for off in (64, 64+4*65536):
        model[off:off+4*65536] = bytes(4)+struct.pack('<f', -100.)*65535
    model[56:60] = bytes(4)
    struct.pack_into('<I', model, 56, zlib.crc32(model))
    Path('model').write_bytes(model)
    block = crc16(b'\xa0\x32A\0').ljust(16, b'\0')
    data = group(7, [block, bytes(16), bytes(16)], rx=2345678)
    p = run(*args, '--text-out=events', '--kcbx-out=with-text', '--no-prev-unit',
            '--no-text-charset-gate', data=data)
    k = status(p.stdout)[-1]['kcbs']
    assert not k['text']['charset_gate'] and not k['keys']['prev_unit_context']
    assert k['text']['records'] == 1, k['keys']
    assert k['text']['last'] == json.loads(Path('events').read_bytes()) == dict(
        start_counter=7, start_phase=0, block_count=1, sequence=3, item_toggle=True,
        final=True, body_length=2, text='A')
    record = unpack(Path('with-text').read_bytes())[2]
    assert record == (8, 0, 2345680, struct.pack('<IBBBBBBHHH', 7, 0, 1, 160, 50, 3, 3, 2, 1, 0)+b'A')
    # A live solver may need longer than one tick to process a burst.
    process = subprocess.Popen([APP, '--kcbx=unix:burst', '--status-socket=tick', *args[1:2],
                                '--evs-lib', stubs[1]], stderr=subprocess.PIPE)
    try:
        wait_for('tick')
        with socket.socket(socket.AF_UNIX) as monitor, socket.socket(socket.AF_UNIX) as sender:
            monitor.settimeout(.65)
            monitor.connect('tick')
            sender.connect('burst')
            sender.sendall(b''.join(group(i, tails) for i in range(20)))
            with monitor.makefile('rb') as stream:
                first = status(stream.readline())[0]['kcbs']
                assert first['cadence'] == 'host-500ms'
                assert first['keys']['enabled']
        process.terminate()
        _, stderr = process.communicate(timeout=15)
        assert process.returncode == 0 and b'runtime error:' not in stderr, stderr
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    print('pass KMTK, audit, candidates, exact frames, status and TEXT')


def wait_for(path):
    until = time.monotonic()+4
    while not Path(path).exists():
        assert time.monotonic() < until, path
        time.sleep(.02)


def transports(kind):
    unix, udp = kind == 'unix', kind == 'udp'
    family = socket.AF_UNIX if unix else socket.AF_INET
    typ = socket.SOCK_DGRAM if udp else socket.SOCK_STREAM
    with socket.socket(family, typ) as client, socket.socket(family, typ) as output:
        if unix:
            address = 'incoming'
            out_address = 'outgoing'
            incoming, outgoing = 'unix:incoming', 'unix:outgoing'
        else:
            with socket.socket(family, typ) as tmp:
                tmp.bind(('127.0.0.1', 0))
                address = tmp.getsockname()
                incoming = f'{kind}::{address[1]}'
            out_address = ('127.0.0.1', 0)
        output.bind(out_address)
        if not unix:
            outgoing = f'{kind}:127.0.0.1:{output.getsockname()[1]}'
        output.settimeout(4)
        if not udp:
            output.listen()
        cmd = [APP, '--kcbx', incoming, '--kcbx-out', outgoing, '--status-socket=socket',
               '--status-file=-', '--idle-ms=180', '--deadline-ms=100']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            wait_for('socket')
            with socket.socket(socket.AF_UNIX) as monitor:
                monitor.settimeout(4)
                monitor.connect('socket')
                client.connect(address)
                raw = group(rx=int(time.time()*1000000)-10000)
                if udp:
                    client.send(b'short')
                    bad = bytearray(raw[:768])
                    bad[32] ^= 1
                    client.send(bad)
                    for offset in range(0, len(raw), 768):
                        client.send(raw[offset:offset+768])
                else:
                    with socket.socket(family) as broken:
                        broken.connect(address)
                        broken.sendall(bytes(32))
                    client.sendall(raw[:11])
                    client.sendall(raw[11:])
                with monitor.makefile('rb') as stream:
                    k = status(stream.readline())[0]['kcbs']
                    assert k['counters']['units'] == 3 and k['sources'][0]['ended'] == 'disconnect'
                    assert k['latency_ms']['group_final']['p50'] > 0
                    if udp:
                        assert k['inputs'][0]['dropped_datagrams'] == 1
                        assert k['inputs'][0]['dropped_crc'] == 1
                    else:
                        assert k['inputs'][0]['streams_stopped'] == 1
            p.send_signal(signal.SIGINT if udp else signal.SIGTERM)
            stdout, stderr = p.communicate(timeout=4)
            assert p.returncode == 0 and b'runtime error:' not in stderr, stderr
            assert not Path('socket').exists() and len(status(stdout)) >= 2
            if udp:
                raw = b''.join(output.recv(4096) for _ in range(3))
            else:
                with output.accept()[0] as peer:
                    peer.settimeout(4)
                    with peer.makefile('rb') as f:
                        raw = f.read()
            assert [x[0] for x in unpack(raw)] == [4, 6, 5]
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    print('pass', kind, 'loopback, status socket, stall and idle timers, signal')


def reconnect():
    # Produce the first GROUP while the peer is down. The second group
    # must retain sequence 1 after the two-second connection retry.
    args = [APP, '--kcbx=unix:feed', '--kcbx-out=unix:peer', '--deadline-ms=80',
            '--kcbx-name=loop', '--status-socket=connected']
    p = subprocess.Popen(args, stderr=subprocess.PIPE)
    try:
        wait_for('connected')
        with socket.socket(socket.AF_UNIX) as sender, socket.socket(socket.AF_UNIX) as listener:
            sender.connect('feed')
            sender.sendall(group(1))
            time.sleep(.3)
            listener.bind('peer')
            listener.listen()
            listener.settimeout(4)
            with listener.accept()[0] as conn:
                conn.settimeout(4)
                sender.sendall(group(2))
                with conn.makefile('rb') as f:
                    raw = bytearray()
                    for _ in range(2):
                        h = f.read(32)
                        raw += h + f.read(struct.unpack_from('<I', h, 8)[0])
                    p.terminate()
                    raw += f.read()
                    records = unpack(raw)
                    assert [x[0] for x in records] == [4, 6, 5]
                    assert json.loads(records[0][3])['name'] == 'loop' and records[1][1] == 1
        _, err = p.communicate(timeout=4)
        assert not p.returncode and b'kcbx_output_drops=1' in err, err
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    print('pass connection retry and sequence gap')


with tempfile.TemporaryDirectory(prefix='receiver-', dir=BUILD) as work:
    os.chdir(work)
    formats()
    verify()
    cli()
    if KEYS:
        keys()
    for transport in ('tcp', 'unix', 'udp'):
        transports(transport)
    reconnect()
