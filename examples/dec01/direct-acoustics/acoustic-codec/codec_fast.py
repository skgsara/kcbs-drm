"""Same official model with native ATen fallback for the four decoder upsamplers.

oneDNN's first-use shape-specific primitive on this CPU may be slow. Change
only ConvTranspose1d dispatch, leave encoder, model parameters, nominal hop
and all rounding untouched. Compare FP32 against native defaults per donor.
"""
from codec import Codec


class FastCodec(Codec):
    def __init__(self, block_frames=600, context_frames=150):
        super().__init__(block_frames, context_frames)
        dispatch = self.torch.backends.mkldnn.flags
        for layer in self.model.decoder.layers:
            if type(layer).__name__ == 'EncodecConvTranspose1d':
                old_forward = layer.conv.forward

                def forward(*args, original=old_forward, **kwargs):
                    with dispatch(enabled=False):
                        return original(*args, **kwargs)

                layer.conv.forward = forward
