<!-- SPDX-License-Identifier: AGPL-3.0-only -->
# Original OpenWebRX draft record

The owner chose `AGPL-3.0-only` for this separate port.
This is the Software Package Data Exchange identifier for the GNU Affero
General Public License version 3 only.

## Sources

I used GitHub branch search and
`git ls-remote --heads https://github.com/jketterl/openwebrx.git develop` to
identify [the original host](https://github.com/jketterl/openwebrx/tree/640c5b0b3e19b10d823a7ee703f2a683ec848eac)
at `640c5b0b3e19b10d823a7ee703f2a683ec848eac`. I used GitHub's
`fetch_file` at that commit and `base64 -d` under a fresh `/tmp` directory.
After `git init -q` and `git add --` on explicit scratch paths,
`git grep -ilE` screened the selected files for KCBS, DPRK, KCBX, PWxDev,
KoryoFront and EVS. No path matched. Searches used explicit path lists
with exclusions for scripts, tests, research and third-party directories.
I used `git grep -n`, `sed -n`, `nl -ba` and `cat` to inspect these files
and `sha256sum` to pin the five test inputs.

| Files | Purpose |
|---|---|
| `LICENSE.txt` lines 1–2, `README.md` lines 56–59, `setup.py` line 29 | The licence and project notice name version 3. Packaging gives no version. The README mentions a separate commercial option. These notices gave no later-version grant. A request for `debian/copyright` yielded no file. |
| `owrx/modes.py`, `owrx/feature.py` | Mode registration, visibility and Dream checks. The test loads both patched modules. |
| `owrx/dsp.py` | Primary factory and mono client routing. The test compiles the patched file and runs only `DspManager._getDemodulator`. |
| `csdr/module/drm.py`, `csdr/chain/drm.py` | Process format and mono downmix interface. Both files stay untouched. |
| `csdr/chain/clientaudio.py` | Client format and conversion path. |
| `csdr/chain/demodulator.py`, `csdr/chain/__init__.py` | Fixed rates, `HdAudio` marker, worker connections and shutdown. The test uses both files. |

I used the [same project inputs](../openwebrx-plus/PROVENANCE.md#local-inputs)
at `8b19399ed76e4c09a815aac91b0676a48bf04556` and compared the
[OpenWebRX+ interfaces](../openwebrx-plus/PROVENANCE.md#host-evidence)
at `9bfc9212f51c2f6088052a2f114c8e34da4dc908`. I reused my new
`kcbs_probe.py` and adapted my `overlay.py` and `check.py` from the
OpenWebRX+ draft in this same session. Both drafts use the same licence.
The original host requires a separate chain and distinct input digests.

## Checks

I filtered command output and errors through
`grep -vE 'kcbsdrm/(reference|keys)/'` and preserved exit codes. The
redacted `ps aux` check found no recorder. With the [test inputs](README.md#check-offline)
I ran this command on Python 3.12.14. It exited 0.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -I -B upstream/adapters/openwebrx/check.py "$host" "$receiver"
```

| Case | Result |
|---|---|
| O01 | Removing the insertions restored all three original files byte for byte. DRM selected the existing Dream requirement and factory branch. |
| O02 | The real keys-disabled receiver reported `demod: no`. The host feature check and factory refused the new mode. |
| O03–O04 | Malformed output, missing program, timeout and nonzero exit kept the mode unavailable. |
| O05–O08 | The simulated positive probe selected the 48 kHz chain. The host connected the worker doubles, requested no status socket and stopped all workers. |

## Limits

The client accepts mono audio. I inferred the `SHORT` to `Downmix` pairing
from the pinned DRM interfaces. Python's `importlib.util.find_spec` found
no installed `pycsdr`. The test substitutes the workers, configuration
and stock Dream constructor. It verifies the connections and arguments
without executing a conversion. There was no live host, status sender,
broadcast input, structural detector, export or audio. The service
identifier was unavailable, text checksums did not run and zero frames
reached an audio decoder.

## Accidental exposures

None. I read no excluded source, oracle or third-party codec.
