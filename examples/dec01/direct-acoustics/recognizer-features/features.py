"""Twelve time-varying cepstral coefficients and their gradient in 32 kHz PCM units."""
import numpy as np
from scipy.fft import dct
from scipy.signal import firwin

FIR = firwin(31, .48, window='hann')
WIDTH = 400
HOP = 160
FFT = 512
WINDOW = np.hanning(WIDTH) ** .85
DCT = dct(np.eye(40), type=2, norm='ortho', axis=1)[:, 1:13]


def mel(frequency):
    return 1127 * np.log1p(frequency / 700)


def filters():
    centers = np.linspace(mel(20), mel(7600), 42)
    bins = mel(np.fft.rfftfreq(FFT, 1 / 16000))[:, None]
    rising = (bins - centers[:-2]) / np.diff(centers)[:-1]
    falling = (centers[2:] - bins) / np.diff(centers)[1:]
    return np.maximum(0, np.minimum(rising, falling))


BANK = filters()


def forward(wave):
    wave = np.asarray(wave, dtype=np.float64)
    if wave.ndim != 1 or len(wave) < 2 * WIDTH or not np.isfinite(wave).all():
        raise ValueError('expected finite mono 32 kHz speech')
    down = np.convolve(wave, FIR, mode='same')[::2]
    frames = np.lib.stride_tricks.sliding_window_view(down, WIDTH)[::HOP]
    centered = frames - frames.mean(axis=1, keepdims=True)
    emphasized = centered.copy()
    emphasized[:, 0] *= .03
    emphasized[:, 1:] -= .97 * centered[:, :-1]
    spectrum = np.fft.rfft(emphasized * WINDOW, n=FFT)
    energies = np.abs(spectrum) ** 2 @ BANK
    coefficients = np.log(np.maximum(energies, 1)) @ DCT
    return coefficients, spectrum, energies


def features(wave):
    return forward(wave)[0]


def adjoint(gradient, spectrum, energies, length):
    log_energy_grad = gradient @ DCT.T
    power_grad = ((log_energy_grad / np.maximum(energies, 1)) * (energies > 1)) @ BANK.T
    # irfft doubles interior bins. The derivative of squared magnitude doubles all bins.
    fft_grad = power_grad * spectrum
    fft_grad[:, [0, -1]] *= 2
    emphasized_grad = np.fft.irfft(fft_grad, n=FFT)[:, :WIDTH] * FFT * WINDOW
    frame_grad = emphasized_grad.copy()
    frame_grad[:, 0] *= .03
    frame_grad[:, :-1] -= .97 * emphasized_grad[:, 1:]
    frame_grad -= frame_grad.mean(axis=1, keepdims=True)
    down_grad = np.zeros((length+1)//2)
    for offset in range(0, WIDTH, HOP):
        width = min(HOP, WIDTH-offset)
        span = (len(frame_grad)-1)*HOP + width
        view = np.lib.stride_tricks.sliding_window_view(down_grad[offset:offset+span],width,writeable=True)[::HOP]
        view += frame_grad[:,offset:offset+width]
    full = np.zeros(length)
    full[::2] = down_grad
    return np.convolve(full, FIR, mode='same')


class CepstralLoss:
    def __init__(self, reference):
        self.length = len(reference)
        coefficients = features(reference)
        if len(coefficients) < 2:
            raise ValueError('at least two cepstral frames are needed')
        self.centered = coefficients - coefficients.mean(axis=0)
        self.scale = np.maximum(1, np.sqrt(np.mean(self.centered**2, axis=0)))

    def loss_gradient(self, wave):
        if len(wave) != self.length:
            raise ValueError('different reference and estimate sample clocks')
        coefficients, spectrum, energies = forward(wave)
        residual = (coefficients - coefficients.mean(axis=0) - self.centered) / self.scale
        change = np.diff(residual, axis=0)
        loss = np.mean(residual**2) + .5 * np.mean(change**2)
        gradient = 2 * residual / residual.size
        gradient[:-1] -= change / change.size
        gradient[1:] += change / change.size
        gradient = (gradient - gradient.mean(axis=0)) / self.scale
        return float(loss), adjoint(gradient, spectrum, energies, self.length)
