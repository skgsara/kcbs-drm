<!-- SPDX-License-Identifier: MIT -->
# Enhanced Voice Services plug-in

The [owner confirmed step 6](../../docs/owner-decisions-step6-2026-12-14.md) on 2026-12-14 UTC.
See the [independent checks](PARITY-PROVENANCE.md) for results and limits.

This C99 wrapper implements version 1 of the [Enhanced Voice Services (EVS)
application binary interface (ABI)](../spec/EVS-PLUGIN.md). The Massachusetts
Institute of Technology (MIT) licence permits reuse of the wrapper with its
licence notice and gives no warranty. The decoder has its own terms.

Owner decision D7 keeps this directory in this repository. Never propose it
upstream. Obtain your own 3rd Generation Partnership Project (3GPP) decoder
and build the shared library locally. Keep the decoder sources and binaries
outside this repository. Do not distribute the resulting plug-in.

## Build on Linux

Use GNU make, the GNU Compiler Collection (GCC) or Clang, and GNU binutils.
From this directory, point `EVS_ROOT` at the root of your floating-point
decoder source tree. Use paths without spaces.

```sh
make CC=gcc EVS_ROOT=/path/to/your/evs
```

The playback library is `/tmp/kcbs-evs-plugin-build/local-0/kcbs-evs.so`.
It supports 8, 16, 32 and 48 kHz. Give the host the absolute library path.
The build checks that the library exports only the four required names.
It compiles the decoder and wrapper with `-ffp-contract=off` and
`-fvisibility=hidden` and links both into the same library.

The defaults select `lib_com/*.c` and `lib_dec/*.c` except the command-line
driver `decoder.c`. The header search path covers `lib_com`, `lib_dec` and
`lib_enc`. Use `EVS_SOURCES` for a space-separated list of library C files
when your tree differs. Override `EVS_INCLUDES` with the required include
options and `EVS_HEADER` with the local header that declares the decoder.

## Check decoder compatibility

The adapter targets the floating-point packet reader. Only `src/decoder.c`
is compiled with the external declarations in scope through
`-include prot.h` by default. The compiler uses the actual `Decoder_State`
type. It checks the adapter's five direct declarations against the local
header. A missing declaration or a conflicting prototype stops the build.
If the check fails, verify the selected header, release and source set.
A different decoder interface needs a local change to the adapter.

Confirm these assumptions for your release before using the library.

- Initialisation takes the requested rate from `output_Fs`. The decoder
  supports 20 millisecond primary frames at 13.2 kilobits per second.
- `read_indices_from_djb` takes 264 packed bits in Multipurpose Internet
  Mail Extensions (MIME) storage order, most significant bit first. A
  zero bit count requests concealment. The last two arguments are zero.
- `evs_dec` synthesises one frame. `syn_output` converts it to signed
  16-bit samples. The caller advances `ini_frame` to `MAX_FRAME_COUNTER`.
- These five decoder functions return void. The wrapper detects its own
  allocation failure and a changed output rate. It cannot recover from
  silent internal failures or a decoder that exits the process.
- The decoder must work synchronously without file, clock or network access.

Only the mock has been tested here. Check decoded samples, loss handling and
flags against your own decoder before relying on the output.

## Enable audit

Enable audit only after confirming that your decoder supports independent
instances. Check that no mutable decoder state is shared between instances.
Compare playback with and without interleaved audits. Repeating the same
audit must give the same result. Leave audit off if isolation is uncertain.

```sh
make CC=gcc EVS_ROOT=/path/to/your/evs AUDIT=1
```

The resulting `/tmp/kcbs-evs-plugin-build/local-1/kcbs-evs.so` also exports
`kcbs_evs_audit`. The ABI version stays at 1. Every audit starts a fresh
16 kHz decoder, processes erased slots, then discards the audio. Only
present slots can be flagged. A nonzero bad frame indicator (`bfi`) or bit
error indication (`BER_detect`) sets the flag. The wrapper publishes flags
after the decoder closes successfully.

## Test with the mock

Run `make check` for GCC and Clang, or `make CC=clang CXX=clang++ test`
for one compiler pair. The tests use a synthetic decoder. They check
standalone C99 and C++11 header compilation, exported names, dynamic
loading, frame order, argument errors, allocation failure and isolation.
They also run with AddressSanitizer and UndefinedBehaviorSanitizer.
Mock builds stay under `/tmp/kcbs-evs-plugin-build/mock-*`.
