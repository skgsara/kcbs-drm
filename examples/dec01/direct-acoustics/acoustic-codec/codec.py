"""Pinned mono EnCodec 24 kHz research runtime on the receiver's 32 kHz signed PCM grid."""
from hashlib import file_digest
import os
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DEPS = ROOT / 'work/dec02-spectrum/acoustic-codec/deps'
CHECKPOINT = '37a7cb100f71a29e6c1d815aca8666a1d7ea8885ebe44c306c751a5103559d57'
CONFIG = 'cd7da7da3b3b34daee262e213e3daa24dc01b4fdc3aadd38ed760f0d6f955871'
QUANTIZERS = (0, 2, 4, 8, 16, 32)
HOP = 320

def digest(path):
    with Path(path).open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def hz24_samples(samples):
    return (samples * 3 + 3) // 4


def frames(samples):
    return (hz24_samples(samples) + HOP - 1) // HOP


def pcm16(signal):
    return np.clip(np.rint(signal), -32768, 32767).astype('<i2')


class Codec:
    """Eight-second owned intervals with two seconds of acoustic context on each side.

    Set block_frames=None for a short whole-recording numerical reference.
    encode consumes mono 32 kHz signed int16. decode_float returns 32 kHz
    float32 in *signed-sample units*, including any excursions beyond the rails.
    """
    def __init__(self, block_frames=600, context_frames=150):
        if block_frames is not None and block_frames < 1:
            raise ValueError('block_frames must be positive or None')
        if context_frames < 0:
            raise ValueError('context_frames must be nonnegative')
        if digest(DEPS / 'model.safetensors') != CHECKPOINT or digest(DEPS / 'config.json') != CONFIG:
            raise ValueError('Unrecognized public EnCodec checkpoint or configuration')
        sys.path[:0] = [str(DEPS / 'python'), str(DEPS / 'hf')]
        os.environ.setdefault('HF_HOME', str(DEPS / 'cache'))
        os.environ['HF_HUB_OFFLINE'] = '1'
        import torch
        from transformers import EncodecModel, __version__ as transformers_version
        if torch.__version__ != '2.5.1+cpu' or transformers_version != '4.48.3':
            raise RuntimeError('EnCodec needs the pinned CPU torch and transformers runtimes')
        torch.set_num_threads(1)
        self.torch = torch
        self.model, info = EncodecModel.from_pretrained(
            str(DEPS), local_files_only=True, use_safetensors=True, output_loading_info=True
        )
        if any(info.get(key) for key in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')):
            raise ValueError(f'EnCodec weight mismatch: {info}')
        self.model.eval()
        self.block_frames = block_frames
        self.context_frames = context_frames

    def _windows(self, total):
        if total:
            step = self.block_frames or total
            for start in range(0, total, step):
                end = min(total, start + step)
                yield start, end, max(0, start - self.context_frames), min(total, end + self.context_frames)

    def encode(self, pcm32):
        pcm32 = np.asarray(pcm32)
        if pcm32.ndim != 1 or pcm32.dtype != np.int16:
            raise ValueError('Expected one-dimensional signed int16 PCM at 32 kHz')
        count = frames(len(pcm32))
        out = np.empty((count, 128), dtype=np.float32)
        if not count:
            return out
        audio = resample_poly(pcm32.astype(np.float32) / 32768, 3, 4)
        with self.torch.inference_mode():
            for start, end, left, right in self._windows(count):
                x = self.torch.from_numpy(audio[left * HOP:right * HOP])[None, None, :]
                z = self.model.encoder(x).squeeze(0).transpose(0, 1)
                if z.shape != (right - left, 128):
                    raise ValueError(f'Unexpected EnCodec encoder shape {z.shape}')
                out[start:end] = z[start - left:end - left].numpy()
        return out

    def decode_float(self, latents, samples, quantizers=0):
        z = np.asarray(latents, dtype=np.float32)
        if samples < 0 or z.shape != (frames(samples), 128) or not np.isfinite(z).all():
            raise ValueError('EnCodec latent values, dimensions, or sample clock are invalid')
        if quantizers not in QUANTIZERS:
            raise ValueError(f'Expected a supported official quantizer count in {QUANTIZERS}')
        if not samples:
            return np.empty(0, dtype=np.float32)
        audio = np.empty(len(z) * HOP, dtype=np.float32)
        with self.torch.inference_mode():
            for start, end, left, right in self._windows(len(z)):
                state = self.torch.from_numpy(np.ascontiguousarray(z[left:right].T))[None, :, :]
                if quantizers:
                    rvq = self.model.quantizer
                    codes = rvq.encode(state, bandwidth=quantizers * 0.75)
                    if len(codes) != quantizers:
                        raise ValueError('Unexpected official EnCodec bitrate')
                    state = rvq.decode(codes)
                block = self.model.decoder(state)[0, 0]
                if len(block) != (right - left) * HOP:
                    raise ValueError('Unexpected EnCodec decoder clock')
                audio[start * HOP:end * HOP] = block[(start - left) * HOP:(end - left) * HOP].numpy()
        out = resample_poly(audio[:hz24_samples(samples)], 4, 3)[:samples] * 32768
        if out.shape != (samples,) or not np.isfinite(out).all():
            raise ValueError('Unexpected EnCodec sample output')
        return out

    def decode_pcm(self, latents, samples, quantizers=0):
        return pcm16(self.decode_float(latents, samples, quantizers))
