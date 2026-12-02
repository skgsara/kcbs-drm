# Release replay of the original November 15 3205 kHz IQ

The clock-enabled listener consumed all 2,398,720 complex samples and produced **167.52 seconds** of supported speech and music estimates from the 199.89-second IQ. It checked 13,597 native witnesses for 1,677 placed packets. All four native transport archives matched the previous reception byte-for-byte. The recording supplied 8,376 observations containing all 22 carried octets. [Native comparisons, clocks and hashes](results.json)

The pilot spectra supplied insufficient independent evidence for a rate adjustment, so the new option preserved the earlier single-IQ result. Each signed output matched all **6,297,600** samples of its previously verified counterpart. The replay used the final 120-file manifest, the repository's bundled pitch renderer and the stable music renderer. The station spectral correction was excluded because some of its training speech comes from the November 15 archive. [Listen to twelve seconds of the reproduced music](../../../../programme-listening/original-auditions/bundled-stable/3205-music.flac) · [Previous independent synthesis](../../../../programme-listening/original-auditions/bundled-stable/README.md)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-3205 --recover-sample-clock --bundled-pitch --stable-music
```

To repeat the isolated runtime and independent sample comparisons from the repository root, run the following in the project Python environment.

```sh
python -B examples/receiver-control/fade-recovery/sample-clock/delivery/original-3205/replay.py /dev/shm/kcbs-original-3205
```
