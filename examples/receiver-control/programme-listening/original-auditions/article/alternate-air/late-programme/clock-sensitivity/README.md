# Effect of timing uncertainty on November 15 eSTOI

Both 8-second IQ blocks reached their highest eSTOI when the clean archive was read **7 ms earlier**. Choosing that offset from the first block and applying it to the disjoint second block raised the second score from 0.3402 to 0.3560. Even a separate best offset for each block fell well below 0.60. [Registration](protocol.md) · [All 810 scores](results.json)

| Publisher interval | Fixed eSTOI | Range over ±20 ms | Range over ±40 ms | Best offset | Highest displaced-reference score over ±40 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 60–68 s | 0.3337 | 0.2423–0.3430 | 0.1330–0.3430 | −7 ms | 0.0453 |
| 68–76 s | 0.3402 | 0.2258–0.3560 | 0.0847–0.3560 | −7 ms | 0.0282 |

The reverse transfer also chose −7 ms, raising the first block by 0.0093. At that offset the highest wrong-time scores were −0.0139 and 0.0102 for the first and second block. Each false clock at −10, −5, +5 and +10 s received the same complete sweep. The less favourable offsets show why these results should not be interpreted as a sample-accurate UTC registration.

All 400 native slots in each block were received. The IQ samples, the word times and the original archive PCM stayed fixed. The test read a separately decoded archive shoulder only for lags extending outside the signed 18-second reference. Starting the archive decoder a second earlier can change samples at the beginning of a crop; retaining the original centre reproduced all ten zero-millisecond reference scores exactly. The word results and interpretation of the fixed-clock programme comparison remain as registered. [Original two-block comparison](../README.md)

Run `python -B sweep.py` in the project environment with the open-speech Python packages on `PYTHONPATH`. The result records the SHA-256 of every 18-second centre and extended archive segment, both signed IQ block hashes, the dither-seeded parent result and each 1 ms measurement.
