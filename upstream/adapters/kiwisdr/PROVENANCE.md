<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# Sources and checks for KiwiSDR

The owner chose GPL-2.0-or-later for fresh recognition and a simulated
notice only. The [step 7 record](../../../docs/upstream-adapter-checks.md)
lists the common project reads and preflight at `8b19399`.
The adapter uses the [public header](../../libkcbs-core/include/kcbs.h)
for `kcbs_sdc_info`, the [interface](../../spec/KCBS-ABI.md#10-detection)
and [format](../../spec/L1-FORMAT.md#4-detecting-the-kcbs-2-service) for
the decision, and [D01 to D14](../../vectors/detect/) for expected results.

## Host reads

`git ls-remote --exit-code https://github.com/jks-prv/KiwiSDR.git refs/heads/develop`
returned [dcc2ae912b93b38d17938b6afd853049edb94537](https://github.com/jks-prv/KiwiSDR/tree/dcc2ae912b93b38d17938b6afd853049edb94537).
The GitHub file reader used that revision for all paths below. I screened
the returned files for station and decoder terms before displaying selected
licence and interface lines. No match required opening any additional source.

| Path | Purpose and evidence |
|---|---|
| `extensions/DRM/dream/Parameter.h` | Licence line 25, service and stream fields and lengths, lines 123 to 296 and 1041 to 1046 |
| `extensions/DRM/dream/datadecoding/DataDecoder.h` | Licence line 15 and generic application dispatch declarations |
| `extensions/DRM/dream/SDC/SDCReceive.cpp` | Licence line 22 and type 5 fields at lines 629 to 722. Lines 704 to 707 skip five bits and read eleven. |
| `extensions/DRM/DRM.cpp` | Check for a licence header and the status message boundary |
| `web/extensions/DRM/DRM.js` | Check for a licence header and the status callback and service rows at lines 310 to 414 |
| `README.md` | Check for project licence language. Requests for root `LICENSE` and `COPYING` returned no text. |

The three embedded Dream files grant version 2 or later of the GNU General
Public License. I found no licence header in either glue file. The licence
references in the JavaScript help text do not settle the glue terms.
I used interface facts only. No host source or station data is in the draft.

## Results

The [build and run instructions](README.md#check-the-notice) use the frozen
core and a temporary C++11 executable. The compiler flags were
`-std=c++11 -Wall -Wextra -Werror -pedantic`. The check exited 0.
D01 to D14 and K01 to K12 passed. The panel showed the notice for both
`A00002` and `123456` with matching fields. In K06, `A00002` with application
bytes `08 00` had no notice. No payload, text checksum or audio stage ran.
The number of frames sent to an audio decoder was zero.

## Accidental exposures

None in these reads. No excluded decoder code, host patch or oracle was used.
