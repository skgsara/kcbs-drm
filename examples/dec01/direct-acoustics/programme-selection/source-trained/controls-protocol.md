# Second independent programme change test

Register before assembling the second source or inspecting any estimated waveform. All eight recordings are withheld from both the source-trained selector and earlier specialist fits. The first montage is development material, and remains available with its original failed decision and replication. The four second-montage speech speakers and four second-montage recordings appear in neither the first mixed transmission nor the new selector’s donors. These labels describe source type and known edit times. Keep them completely separate from public receiver features and inferred profiles.

Begin the second programme with music. Within content classes, PCG64 seeded 20270117 independently permutes the four music items in the initial order quartet/nocturne/choir/djembe then four speech items s15/s20/s30/s35, without reseeding between permutations. Alternate the resulting lists, retaining the following frozen durations and source cuts. Each interval is half-open in seconds.

| Programme seconds | Class | Original material | Source seconds |
| --- | --- | --- | --- |
| [0,12.4) | music | Mozart string quartet K. 465, II. Andante Cantabile excerpt | [24,36.4) |
| [12.4,23.6) | speech | Seoul s15m22m1 | [145,156.2) |
| [23.6,32.4) | music | Michi Henning, Djembe accompaniment | [2,10.8) |
| [32.4,48.8) | speech | Seoul s35m43f1 | [163,179.4) |
| [48.8,63.6) | music | Les Petits Chanteurs de Montigny singing Fauré’s Cantique de Jean Racine | [75,89.8) |
| [63.6,71.2) | speech | Seoul s30f38m1 | [181,188.6) |
| [71.2,82.0) | music | Chopin Nocturne No. 20 in C-sharp minor, Op. posth., solo piano | [37,47.8) |
| [82.0,93.6) | speech | Seoul s20f24f1 | [199,210.6) |

Use the public recordings, performer/author credits and original SHA-1 and SHA-256 values in controls-sources.json. Mozart’s quartet excerpt recorded by Dieter Leckschat is CC BY-SA 4.0. Michi Henning’s djembe pattern is CC0. The Petits Chanteurs choral performance is CC BY-SA 2.0 and the Chopin piano recording is CC BY 3.0. All four original OGG or MP3 files are held in the local work directory. Seoul Corpus recording-1 FLACs are separately pinned in the existing eight-speaker register, drawn from OpenSLR 113 under CC BY-NC 2.0. Speaker excerpts are beyond the first minute. [Music source URLs and author credits](controls-sources.json) · [Seoul speech collection](https://www.openslr.org/113/)

Use unmodified specialist models from the first test. Match its preprocessing: libsndfile native decode and mean over channels, direct source-interval cut, default scipy rational resampling to 32 kHz, peak-capped RMS 0.10, 160-sample squared-sine fades and signed PCM16. Concatenate exactly 2,995,200 signed samples with no inserted gaps. One uninterrupted stock EVS encoder run, G.192 13.2 kb/s primary SWB at 32 kHz, must emit 4,680 native words. Generate two independent EF0201 IQ files using random 11-octet placeholder seeds [20270117,819,0] and [20270117,819,1]. Both traverse full single-signal Dream receptions with 234 program rows and 936 native packets. Confirm the complete direct 22-octet source identity afresh, every received clock, independent fillers and 93.6-second programme length. Complete native word coordinates [90000000,90004680). No RF, codec, specialist or selector resets at content transitions.

Independently freeze and hash the complete signed speech specialist, music specialist, the earlier unfitted mode-only selector, its weights and received words for both IQ signals. Keep this specialist freeze before classifier scoring and separate from receiver-side training material. The parent’s source-trained test protocol d840dc1c71373233f3a163a6294e79bce79ff36cc01e606f8fbbac8c94a458b0 requires a second sealed set of predictions including both actual authored-IQ mixtures and all other registered held-out forecasts before this programme’s stock decoder may be opened. Verify both freezes and input hashes before producing the complete, unshifted normal-delay 32 kHz reference. The seven exact source cuts and every source label remain offline evaluation data only.
