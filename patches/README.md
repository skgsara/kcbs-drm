# patches/

This folder holds source files from the project's earlier receiver and DRM AAC investigation. `dream/` has seven modified files of the Dream DRM receiver. `faad2/` has six files of the FAAD2 2.8.8 AAC decoder. One of the six is an unmodified copy and one is a diff. The Dream and FAAD2 files here are licensed GPL-2.0-or-later. Their authors, licences and the notices to keep are in [docs/NOTICE.md](../docs/NOTICE.md). The current Dream build does not use these files. [build/build.sh](../build/build.sh) fetches MMJEE's Dream fork, applies the patch scripts and the offline-input patch in `build/`, and then applies [signalling-observer.patch.gz](../examples/nov28/yokohama-1300/signalling-observer.patch.gz) ([build/README.md](../build/README.md)). The project now decodes the audio with the 3GPP EVS reference decoder ([docs/NOTICE.md](../docs/NOTICE.md#3gpp-enhanced-voice-services-reference-codec)).

## Status

This folder holds records of earlier development work. Its 13 Dream and FAAD2 files are not edited. No commit has changed them since the first commit of the repository on 2026-11-27.

- No child folder is frozen, registered or hash-pinned. No other file records the sha256 of a file here.
- Two write-ups of 2026-11-28 link to files here. [member-3205-20min/README.md](../examples/nov28/member-3205-20min/README.md) links `dream/FAC.cpp` for Dream's FAC field mapping. [standard-service-audit/packets.md](../examples/nov28/standard-service-audit/packets.md) links `dream/DataDecoder.cpp` as the receiver dump hook.
- Anyone who redistributes these files must keep their copyright, licence and warranty notices. The FAAD2 headers also ask for this attribution: "Code from FAAD2 is copyright (c) Nero AG, www.nero.com". See [docs/NOTICE.md](../docs/NOTICE.md#faad2-aac-decoder) and the FAAD2 licence in [docs/COPYING.FAAD2](../docs/COPYING.FAAD2).

## Contents

| Folder | Date | What it holds |
|---|---|---|
| [dream/](dream/) | not given | Has 7 modified Dream receiver source files (4,412 to 63,674 bytes). Six of them have added code or comments that mention KCBS. Five of these six write MSC, data-unit or audio dumps to files. `AudioSourceDecoder.cpp` and `DrmReceiver.cpp` also route the stream that the SDC declares as a data service to the AAC audio decoder. |
| [faad2/](faad2/) | 2026-08-26 (date in the diff header) | Has 6 FAAD2 2.8.8 files: the pristine and modified `syntax.c`, the 166-line diff between them, and modified `decoder.c`, `drm_dec.c` and `lt_predict.c`. The diff turns off CRC checks and several bitstream-error exits. |
