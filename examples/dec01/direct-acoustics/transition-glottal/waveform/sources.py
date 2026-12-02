"""Frozen direct inputs, predicted spectra, delivered PCM, and separate scoring references."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[5]
WORK = ROOT / "work/dec02-spectrum/intelligibility-training"
SEOUL_IQ = ROOT / "work/dec02-spectrum/korean-word-wave"
A1_DATA = ROOT / "work/dec01-iq/issue4-acelp/run1"
SEOUL_DATA = ROOT / "work/dec01-iq/seoul-speech/prepared"
DIRECT = np.arange(33) % 3 != 1


@dataclass(frozen=True)
class Input:
    fold: int
    frames: int
    word_file_sha256: str
    prediction_file_sha256: str
    wav_sha256: str
    pcm_sha256: str


# Copy only source fingerprints from the published training, calibrated delivery,
# A1 and Seoul waveform receipts. Inference never opens a scoring receipt.
A1 = ('librivox-ko-hyun-01', 'librivox-en-spc160-duringmusic', 'librivox-en-spc160-withaflower', 'librivox-en-spc160-anticipation')
SEOUL = ('s02', 's11', 's27', 's36')
SOURCES = A1 + SEOUL
WEIGHT_HASHES = (
    "90a1e443c06036b31abaf87bb27facbac4f431da44064456c44eefcf42176627",
    "959a04430f535590fa78c70d02e16229f236987d2a6794b0d3e46367a2320af7",
    "4ba2bbc20fdb5af0d106cd6952694c27b5aa273ba206024f7a4091a3230a3a61",
    "a137e5f4cf90093a55b4da68bc03aa4f38801b583ba607b67746043321d96947",
)
GAINS = (2.374780461594655, 2.5853073165971328, 2.747702076796931, 2.481536206628812)
INPUTS = {
    "librivox-ko-hyun-01": Input(0, 7500,
        "b4c2bfb0b5d55bc439e1ca05ad2cdb24079229e290916e1cce4704b534f1cbf3",
        "e7ecea70ad51e4dac7fbd405cdc91c01513e50260e40e66b7ac30dc5283a2b7b",
        "5fc323172062b6ef8acfa392a8841643f28ab88382d600fc597b6f479c90984f",
        "30b088d29fed19bdd549aabbb743a2999b7e1dafc37b85c3f137cd6be92993fc",
    ),
    "librivox-en-spc160-duringmusic": Input(1, 2284,
        "e32be02b138700c038a2fdaec058795e62cf7492d76fee8204c0d38a9252dbf7",
        "18eea18c7c243145b5a0a900543e90954e2d7110176a1ab1c2ae822ed431a614",
        "761606c9c35663dee239c61a657f6d51ffa215249f8322435a6e2b11e8003537",
        "9a6bf38bf8d71c47e714ee070c0e867a440bed614df671f09a59f99d46a3dacb",
    ),
    "librivox-en-spc160-withaflower": Input(2, 2412,
        "54767e310b47bca2f62c6f9f252aac581d275439424eea245134206db18608ff",
        "9b540a1e39c7337906f50081c60f6b5db414ea748aea80e857ed67e4f23b8287",
        "75796464956aba1b092bf90487d1e4e9187e60a0e59beb2546e404e4413c0799",
        "d7efc67f7202ec29b0d757b071c1e47a8520960ae357e816d64b1425e9ab3da9",
    ),
    "librivox-en-spc160-anticipation": Input(3, 2422,
        "7e04d59a58dff251f128891501d12105133e170f22c5e09357415fc4cc16769b",
        "60e9b759ab9a4ac8d10256f8ccd3320a8428cab616ab2dd1e3892f98a76872b2",
        "7c554f41172f54ccb63a66349e6f90baf55ae18c0c84999584a4b8c001fafa0d",
        "984fe9f07e3ac8dd71513cf2c93c9fcac1918e7f438f3445969753dfedaeb05c",
    ),
    "s02": Input(0, 3000,
        "7d9dd06373d73c64fd08c74e505064d35fb52afaf0aef216ada4818454b6fc42",
        "36100a73eb77d743f28cf294f1d5cec04ee30da676244d9ecbe5e80a5fdb2f43",
        "c85493f771747212caa7ab43c1500c459b76b09277b8d047e64ec8790e9b5a2f",
        "469e6755b177595e3b908bf31e69d95a0563c08e10d2cae63323d89e750f6336",
    ),
    "s11": Input(0, 3000,
        "80754159c41b3fbf906b6833f0d7df28b08217f7aec9ef4eb9e200e0d404ef1b",
        "ec063723030ac3f9f9d0e37548c1c070a8fa7a563858bc5a683e27a637a1d91a",
        "b31e26e141795be9e934f62b3e60f7cad865c5747ac0aae43577f1bd98ded40f",
        "06d620dd27bbc0938c66036534bb663470d85cc8d2bec7e82c878bf9bfd74856",
    ),
    "s27": Input(0, 3000,
        "0b04b572aa84fb5f80378d6f241a865df28e4bc5cb24f767a7228d654d533520",
        "49099384196347b9cbd5087ea486e42023236e70a0fbbf6088cffad0156fca48",
        "3043e7812397e33200536539c1f8b3fc03a093bc05d1c884aee8fb1c3070b99d",
        "ab1266d7e06b36597494c101f7a298c1dee5f2d2f1e9d18c719b2efe7a6a5d35",
    ),
    "s36": Input(0, 3000,
        "b720a813dfcb1f9ccf34bde45b9e4dfc3be284419f5dc4a8d6858a8241ebbdc6",
        "f5ee2e2f033def08be15cb82df85965f4ad67aac3c524a1f4bd0e4283da3a6e5",
        "d960f408a4fe35c56e54ba3f9b2ac1c38f5d7e29b5ffe9f733adebb87dfa0ec4",
        "f5eb495af82bf38ad30959f8af9c05f50c452fab0f7f26481348da07439280ce",
    ),
}

# Full comparison-only encoded stream and normal 32 kHz stock PCM fingerprints.
REFERENCE_HASHES = {
    "librivox-ko-hyun-01": (
        "b4c2bfb0b5d55bc439e1ca05ad2cdb24079229e290916e1cce4704b534f1cbf3",
        "8106cd8a71d2cdb6c98f1ac4f198cddc6705860e0d4def939a9a80a44f6dcf28",
    ),
    "librivox-en-spc160-duringmusic": (
        "e32be02b138700c038a2fdaec058795e62cf7492d76fee8204c0d38a9252dbf7",
        "99fa684dae568fe1eaa6c6fe76dbf11d6b53d93fb54b6e252d502028426f8e1e",
    ),
    "librivox-en-spc160-withaflower": (
        "54767e310b47bca2f62c6f9f252aac581d275439424eea245134206db18608ff",
        "2be88a1f155b0b404a1423c49e400aef128259633e56281f349f6dfc7a5e713c",
    ),
    "librivox-en-spc160-anticipation": (
        "7e04d59a58dff251f128891501d12105133e170f22c5e09357415fc4cc16769b",
        "2e2fdce7980c2826e86a2adaba69068519453a7c8bbff90e102268788fe0e8de",
    ),
    "s02": (
        "1025371246225219df0716cc3e5a28f10639b7f8fb7e9a0c929fa2a2c722e275",
        "dd73b96f61a07d0ce70d92ff2c886cf31fec76396d60ea294f5e28da37b767e3",
    ),
    "s11": (
        "d54a8ed01bd62d857edcabe69eaa75d70b8125903e279bb84c4ad35072120881",
        "bef964d9cfea57a78b5a25901781b2403b9efe3b5d31bdd515bae68e4f98ac8c",
    ),
    "s27": (
        "eacc582613183f8771ad5069053ddefb3f450d49baa5914d7c488cdf80f1f600",
        "434789f8f7c3587ecf5771846be713c6834bc34ed95b7532492ff4b7ff857a93",
    ),
    "s36": (
        "470904b93002d4e23f582aefb33e6687cebd7100a56472d27d3e06f9a21c527f",
        "a18ba49674b0c5ec24449fe3cb3b1ebaa381ecb1691a5be0421d07fe54aeec09",
    ),
}


def file_hash(path):
    with path.open("rb") as f:
        digest = sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path, expected):
    if file_hash(path) != expected:
        raise ValueError(f"source fingerprint differs: {path}")


def _words(name, source):
    if name in A1:
        path = A1_DATA / name / "speech.192"
        verify(path, source.word_file_sha256)
        serial = np.fromfile(path, "<u2").reshape(-1, 266)
        if len(serial) != source.frames or not np.all(serial[:, :2] == [0x6b21, 264]):
            raise ValueError("A1 speech requires all 264-bit authored words")
        bits = serial[:, 2:][:, np.repeat(DIRECT, 8)]
        if not np.all((bits == 0x7f) | (bits == 0x81)):
            raise ValueError("unexpected direct G.192 bit")
        words = np.zeros((len(bits), 33), dtype=np.uint8)
        words[:, DIRECT] = np.packbits(bits == 0x81, axis=1)
        return words
    path = SEOUL_IQ / name / "rx/native/direct-slots.npz"
    verify(path, source.word_file_sha256)
    with np.load(path, allow_pickle=False) as data:
        ticks = data["ticks"].astype(np.int64)
        included = ~np.isin((ticks // 3) >> 16, [0x0f80, 0x0f81])
        mask = data["direct_octet_mask"][included]
        if (mask.shape != (600, 20, 33) or not np.all(mask == DIRECT)
                or not np.all(np.diff(ticks[included]) == 1) or not data["packet_ok"][included].all()):
            raise ValueError("authored Seoul IQ lacks a complete, contiguous received data block")
        return np.where(mask, data["direct_octets"][included], np.uint8(0)).reshape(-1, 33)[:source.frames]


def load_estimate(name):
    """Return received word values, donor log-RMS bands, delivered S16LE PCM and provenance."""
    source = INPUTS[name]
    words = _words(name, source)
    prediction = WORK / "models" / (name + ".npz")
    verify(WORK / "models" / f"fold-{source.fold}-weights.npz", WEIGHT_HASHES[source.fold])
    verify(prediction, source.prediction_file_sha256)
    with np.load(prediction, allow_pickle=False) as data:
        bands = data["intelligibility"]
    wave = WORK / "calibrated-wavs" / (name + ".wav")
    verify(wave, source.wav_sha256)
    rate, pcm = wavfile.read(wave)
    if (rate != 32000 or pcm.dtype != np.int16 or pcm.shape != (source.frames*640,)
            or bands.dtype != np.float32 or bands.shape != (source.frames, 32)
            or words.shape != (source.frames, 33) or not np.isfinite(bands).all()):
        raise ValueError("spectrum, words, duration or calibrated PCM format differs")
    if sha256(pcm.astype("<i2", copy=False).tobytes()).hexdigest() != source.pcm_sha256:
        raise ValueError("calibrated sample hash differs")
    provenance = dict(name=name, fold=source.fold, gain=GAINS[source.fold], frames=source.frames,
                      word_source="authored A1 projection" if name in A1 else "received Seoul IQ projection",
                      word_file_sha256=source.word_file_sha256, weights_sha256=WEIGHT_HASHES[source.fold],
                      prediction_file_sha256=source.prediction_file_sha256, wav_sha256=source.wav_sha256,
                      pcm_sha256=source.pcm_sha256, direct_octets_sha256=sha256(words[:, DIRECT].tobytes()).hexdigest(),
                      predicted_log_bands_sha256=sha256(bands.astype("<f4", copy=False).tobytes()).hexdigest())
    return words, bands, pcm, provenance


def load_reference(name):
    """Offline only. Return the normal-delay signed 16-bit stock PCM on the frozen frame grid."""
    source = INPUTS[name]
    stream_hash, full_pcm_hash = REFERENCE_HASHES[name]
    if name in A1:
        reference = A1_DATA / name / "clean.pcm"
        verify(reference, full_pcm_hash)
        pcm = np.fromfile(reference, "<i2")
    else:
        stream = SEOUL_DATA / name / "speech.192"
        verify(stream, stream_hash)
        with TemporaryDirectory() as scratch:
            reference = Path(scratch) / "stock.pcm"
            subprocess.run([ROOT / "work/evs_gcc_independent/EVS_dec", "-q", "32", stream, reference],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
            verify(reference, full_pcm_hash)
            pcm = np.fromfile(reference, "<i2", count=source.frames*640)
    if pcm.shape != (source.frames*640,):
        raise ValueError("normal stock reference duration differs")
    return pcm
