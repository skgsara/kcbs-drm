# Music spectra on a 10 ms clock

A temporal convolution inferred a spectrum for each received 20 ms codec word and another for the overlapping window 10 ms later. On 16 independent FMA artists and eight other musical excerpts, its signed waveforms improved every whole-band comparison against the 119-source bass receiver. Median gains were 0.320 and 0.313 dB. On the main November 27 broadcast passage, distance against the historical EVS reference increased from 9.101 to 9.107 dB. The two independent CD comparisons also increased. These results kept the 119-source bass renderer in the listening command. [Protocol](protocol.md) · [All signed-waveform comparisons](results.json) · [Listen to the deployed receiver](../bass/3205-augmented-bass.wav)

| Real broadcast comparison | Deployed 119-source bass (dB) | Full temporal estimate (dB) | Temporal changes displaced by 2 s (dB) |
| --- | ---: | ---: | ---: |
| November 27, 12-second historical EVS reference | 9.101 | 9.107 | 9.261 |
| November 27, first CD window | 10.703 | 10.837 | 11.049 |
| November 27, next CD window | 15.749 | 15.760 | 16.074 |
| November 27, 1.92 s of additional historical reference | 10.104 | 10.024 | 10.219 |

The primary centered spectral-shape error fell from 8.887 to 8.836 dB. CD repeat-rate matches changed from 253 to 254 of 473 and from 81 to 88 of 553 on the two intervals. All trained predictions, including both independent radio frequencies, were sealed before scoring. The two receivers agreed on every primary output sample. [Forecast hashes](forecasts.json)

A follow-up transferred only the finer spectral changes to the original waveform and retained its smooth spectrum and phase. On the first November 27 comparison the historical score improved by 0.025 dB to 9.076 dB. The second CD window and the median on the eight other test pieces deteriorated. A separate six-second November 19 IQ recording of *Longing Is My Happiness* supplied a prospective test of that procedure. At 43.96 seconds on the archived performance, the deployed receiver scored **9.537 dB**, the full temporal predictor 9.636, and the fine-detail treatment 9.546. Comparisons 20 ms earlier and later also favored the deployed receiver. A common gain was fixed by the deployed waveform for all estimates, and the original 43.96-second clock came from an earlier independent study. [Follow-up protocol](within-band/protocol.md) · [Duet and all four treatments](within-band/results.json) · [Original duet clock and held-out recording](../../../nov19-duet/received-period/fixed-clock/README.md)

## Reproduce the test

The temporal adjustment used 111 training recordings. Eight separate artists from the earlier 119-source fit were retained for monitoring. They had already contributed to the frozen baseline regression. The 16 external test artists and eight independent musical excerpts contributed to neither fit. The five dilated convolutional blocks consumed the directly received octet nibbles, physical fields and prior spectral coefficients. The numerical inference matched PyTorch on 162,816 output values from a training recording to within 0.00000144 absolute log magnitude. [Training inputs](training.json) · [Frozen weights and learning curve](fit.json) · [Independent numerical verification](numpy.json)

From the repository root, with the parent study inputs and fixed November 19 extracts prepared, run the following with the scientific Python environment. The training and numeric check use PyTorch 2.5.1 CPU. Inference, waveform scoring and the deployed receiver use NumPy and SciPy. All forecasts are evaluated on signed 32 kHz PCM.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/temporal-spectrum
scratch=work/dec02-spectrum/music-artist-diversity/temporal
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$scratch"
python "$study/data.py" "$scratch/training"
python "$study/train.py" "$scratch/model"
python "$study/forecast.py" "$scratch/forecasts"
python "$study/verify_net.py" "$scratch/numpy.json"
python "$study/score_temporal.py" "$scratch/scored.json"
python "$study/within-band/within.py" "$scratch/within-band"
python "$study/within-band/score_detail.py" "$scratch/detail-results.json"
```
