# Does the signed excitation survive EVS gain and noise fill?

The November 28 recording fixes the sign of a component of the unit pulse shape in 2,296 native words. Applying the public EVS good-frame gain and noise model to those words leaves the final sign unresolved in all 2,296. Authored inputs show a real reversal at this stage. The measured difference excitation projected negatively on the original direction on 468 of 3,630 words, and adding adaptive excitation changed its sign on another comparison in 164 words. The mixed projection was negative on 538 words. [Unit-shape reconstruction](../README.md) · [Authored difference and mixed excitation](stock.json)

## Which public operations matter

Each 20 ms word uses three pulses in the sixteen 2.0–2.4 kHz bins. On the ordinary good-frame branch, fine-gain prediction and INACTIVE scaling leave a unit pulse vector. The codec adds pseudo-random noise to both coordinates of each pair whose original squared energy is below one half. It then normalizes the noisy vector and applies a positive band gain. Only the noise step can reverse the sign of the difference excitation along a fixed direction. An additive adaptive contribution can reverse the sign again in the mixed excitation. The tests below use the received mean index and every compatible band-shape gain index. The public PVQ error path uses different normalization and falls outside the amplitude claim. [Public equations and gain bounds](protocol.md) · [Implementation](bound.py)

| Test on November 28 IQ | Eligible words | Words with certified positive sign |
| --- | ---: | ---: |
| Original unit-shape direction, every allowed pairwise noise value | 2,296 | 0 |
| Same direction, finite public noise generator and compatible terminal reset signs | 2,296, including 177 proven resets | 0 |
| Any direction, chosen separately for each word, every allowed pairwise noise value | 2,748 | 0 |

For the first test, every conservative amplitude interval crossed zero. In the second test, each word admitted an explicit negative example using the public 16-bit generator and the compatible pulse-vector set. On proven resets the test also enforced the ordered sign updates for the final three vectors. Unknown earlier signs and index dependencies may exclude a particular example from a full encoded frame. The third test maximized the worst projected value across all candidate vectors and noise boxes. None exceeded the preregistered margin. Independent convex dual upper bounds agreed with the computed margins to within 4.93 × 10⁻¹⁶. These results leave the earlier native unit-shape WAVs as excitation-stage measurements. [Amplitude intervals](sealed.json) · [Finite-seed protocol](seed-protocol.md) · [Finite-seed results](seeds.json) · [Direction search](robust-protocol.md) · [Optimization results](robust-seal.json)

## Check against the public decoder

On eight authored recordings, passive logging preserved each stock decoder PCM file byte for byte. For all 4,340 eligible two-subframe words, using the true stock seed, clear shape and gain reproduced all sixteen difference-excitation coefficients. The largest single-coefficient error was 2.64 × 10⁻⁷ of that band's Euclidean norm. All 281 resets predicted from native fields agreed with the stock reset state and allowed seed class. Four authored words had a positive direction from the separate optimization, and each measured projection fell inside its predicted bounds. [Stock input and PCM hashes](observed-seeds.json) · [Row counts and reconstruction errors](seed-stock.json)

To reproduce the tests, run the parent range-prefix validation and prepare the eight authored public-codec traces used by the [neighboring-band stock check](../../next-band/README.md). From this directory run the study scripts in order. The broadcast stages use the November 28 receiver fields. The authored stages read full clear fields and passive traces as independent controls.

```sh
export OPENBLAS_NUM_THREADS=1
python -B bound.py
python -B check.py
python -B seeds.py
python -B robust.py
python -B observe_seed.py
python -B seed_check.py
```
