# Float and fixed EVS decoder agreement on two authored clips

Both independently composed 24-second music clips passed the reported group criterion in all 20 of their 1.2-second groups. Issue 4 gives a group threshold of **Pearson r > 0.999** and separately reports **r = 0.999997** for its selected result. The two 24-second correlations below are measured on each whole clip. [Issue 4](https://github.com/skgsara/kcbs-drm/issues/4) · [Per-group scores, sample counts and checksums](results.json)

| Clip | Whole-clip float vs fixed | Groups above 0.999 | Float vs its source | Fixed vs its source | Float vs other composition |
|---|---:|---:|---:|---:|---:|
| A | 0.999987821 | 20/20 | 0.961168 | 0.961139 | −0.008987 |
| B | 0.999996419 | 20/20 | 0.947911 | 0.947911 | −0.005084 |

Each clip has a different melody, bass line, beat and deterministic percussion sequence. The stock floating-point encoder encoded each separately at 13.2 kbps, with SWB enabled and DTX disabled. The untouched floating-point and fixed-point decoders each started cold and processed the same G.192 stream continuously at 32 kHz with default delay compensation. Both clips produced zero signed-16-bit full-scale samples in either decode.

The scorer estimates one lag per whole-clip comparison using mean-removed cross-correlation within ±80 ms. It computes Pearson r on the common extent and retains the same lag for each complete 38,400-sample group. Float and fixed outputs aligned at zero lag. Both aligned to their own source at −1 sample. The comparison to the other composition uses that measured source lag. High agreement between decoder implementations demonstrates consistency on the supplied words. Both unrelated compositions passed the gate, so agreement alone cannot identify the transmitted programme or establish the accuracy of unknown broadcast octets.

## Reproduce

Run from the repository root on Linux. The Python dependencies are NumPy and SciPy. The recorded run used Python 3.12.14, NumPy 2.3.5 and SciPy 1.17.0 on x86-64. The fixed decoder was built with GCC 14.2.0. The fixed source is the ETSI TS 126 442 V19.0.0 attachment, containing the 3GPP November 2021 fixed-point implementation. The commands verify both the outer archive and the nested source archive. [Official fixed-point source](https://www.etsi.org/deliver/etsi_ts/126400_126499/126442/19.00.00_60/ts_126442v190000p0.zip)

```sh
work=work/issue4-decoder-control
mkdir -p "$work"
(
    cd "$work" || exit 1
    curl -fLsS -o ts_126442v190000p0.zip https://www.etsi.org/deliver/etsi_ts/126400_126499/126442/19.00.00_60/ts_126442v190000p0.zip &&
    echo '17a167277c41d4d5267f4d2d0e4e20f847cb092c577491c04056b1116d3086d5  ts_126442v190000p0.zip' | sha256sum -c - &&
    unzip -qo ts_126442v190000p0.zip &&
    echo 'c2621dbd02969e6d2cbe20c8c34068d83604f5bc7bccf691110b58d198987e9f  26442-i00-ANSI-C_source_code.zip' | sha256sum -c - &&
    unzip -qo 26442-i00-ANSI-C_source_code.zip &&
    make -C c-code -j5 EVS_dec DEBUG=0 OPTIM=1
)
```

The reference encoder and floating-point decoder are the project's TS 26.443 binaries in `work/evs_gcc_independent`. To build them on a fresh checkout, place the unmodified floating-point c-code directory at `work/ref/evs/src/c-code`, then run `python scripts/build_evs_gcc_independent.py --out work/evs_gcc_independent`. The floating-point source attachment SHA-256 is `f3e0928f917fe67a620a37578757b0db00e0ca216481a96a99ea8ff5e3b8271b`. The builder uses GCC with `-O0 -std=gnu99 -fno-strict-aliasing`. [Official floating-point source](https://www.etsi.org/deliver/etsi_ts/126400_126499/126443/19.00.00_60/ts_126443v190000p0.zip) · [Project builder](../../../scripts/build_evs_gcc_independent.py)

Choose a new output directory for each run. The script writes the input PCM, G.192, decoded PCM, codec logs and scores there. This command also accepts explicit `--encoder` and `--float-decoder` paths.

```sh
python examples/dec01/issue4-decoder-control/controls.py "$work/replay" \
    --fixed-decoder "$work/c-code/EVS_dec"
```
