"""Check matching master and continuous intact stock audio on the frozen comparison clock."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt

import quality


def run():
    wave,mask = quality.native()
    pcm,levels = quality.master(wave,mask)
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        frames = quality.stock.bits_from(pcm,folder)
        serial_hash = quality.stock.digest(folder/"stock.192")
    stock = quality.stock.decode(b"".join(frames),len(frames))
    metrics = {}
    # The same 22 one-second windows at the centres of successive 5-second
    # intervals limit memory while sampling the complete paired comparison.
    for name,band in {"full":(50,7950),"lower":(100,1200),"mid":(500,4000)}.items():
        sos = butter(4,band,fs=32000,btype="bandpass",output="sos")
        correlations = []
        powers = []
        for second in range(2,110,5):
            first = quality.START+second*32000
            section = slice(first-1600,first+32000+1600)
            a = sosfiltfilt(sos,pcm[section].astype(float))[1600:-1600]
            b = sosfiltfilt(sos,stock[section].astype(float))[1600:-1600]
            a -= a.mean()
            b -= b.mean()
            c = correlate(b,a,mode="full",method="fft")
            correlations.append(c[len(a)-1-640:len(a)+640])
            powers.append((a@a,b@b))
        norms = np.sqrt(np.prod(np.sum(powers,axis=0)))
        pooled = np.sum(correlations,axis=0)/norms
        best = int(np.argmax(abs(pooled)))
        metrics[name] = dict(at_zero=float(pooled[640]),best_lag_samples=best-640,best_correlation=float(pooled[best]))
    quality.stock.write(quality.HERE/"clock.json",dict(scorer=quality.stock.digest(Path(__file__)),
        performance=quality.ARCHIVE,protocol=quality.REGISTER,queries=quality.QUERIES,
        master_pcm_sha256=levels["master_pcm_sha256"],stock_g192=serial_hash,
        stock_pcm_sha256=quality.digest_array(stock),comparison_start=quality.START,
        sampled_window_seconds=list(range(2,110,5)),window_samples=32000,clock=metrics))


if __name__ == "__main__":
    run()
