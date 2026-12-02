# Signed excitation and timing on the November 28 passage

A test of the strongest signed correlation recovered the expected sample origin on all four open source recordings. On *Anticipation* the first 9.5-second block peaked on the adjacent lobe with the opposite sign and magnitude 0.0157. It failed the registered polarity and strength requirements. The other three sources passed in every block. The scorer stopped before opening the broadcast AM, leaving the 38-second broadcast offset unverified at this precision. [Protocol](protocol.md) · [Results](result.json)

From the repository root, run `OPENBLAS_NUM_THREADS=1 python -B examples/dec01/direct-acoustics/simulcast-validation/pulse-timing/evaluate.py NEW_RESULT.json` with the local original source recordings, captured projection and donor model prepared as in the parent study. Each waveform estimate comes exclusively from the received DRM projection and frozen model. The original PCM recordings serve as timing references.
