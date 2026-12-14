# SPDX-License-Identifier: AGPL-3.0-only
"""Primary mode for the original OpenWebRX mono client."""

from csdr.chain.demodulator import (
    BaseDemodulatorChain, FixedAudioRateChain, FixedIfSampleRateChain, HdAudio,
)
from pycsdr.modules import Convert, Downmix, ExecModule
from pycsdr.types import Format


class Kcbs(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, HdAudio):
    def __init__(self):
        args = ["kcbs-receiver", "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
                "-I", "-", "-O", "-"]
        # The external process emits two signed shorts per frame. Downmix
        # consumes adjacent left/right shorts for this host's mono output.
        process = ExecModule(Format.COMPLEX_SHORT, Format.SHORT, args)
        to_mono = Downmix(Format.SHORT)
        to_iq = Convert(Format.COMPLEX_FLOAT, Format.COMPLEX_SHORT)
        super().__init__([to_iq, process, to_mono])

    def getFixedIfSampleRate(self):
        return 48000

    def getFixedAudioRate(self):
        return 48000

    def supportsSquelch(self):
        return False
