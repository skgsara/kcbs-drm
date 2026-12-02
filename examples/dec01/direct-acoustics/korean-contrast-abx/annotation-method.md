# Seoul phone contrast inventory

The primary set has **241 distinct query phones from eight held-out interview speakers**. Every query X has two exemplars from a single different speaker. X shares its central phone with A and has a different central phone from B. All three have the same immediate left and right phone labels. The primary panel contains 136 different written query-word types, 136 vowel nuclei, 99 onsets and six syllable codas. The eight query counts in ascending speaker order are 16, 25, 25, 36, 37, 38, 30 and 34. All sixteen donor speakers contribute exemplars. [Trial inventory](annotations.json)

The eight source recordings are s05, s10, s15, s20, s25, s30, s35 and s40, each recording 1, source seconds [0, 60). Their 2,643 labeled speech phones yield 1,057 word-internal centers with two complete native frames before exemplar matching. Primary exemplars come from [0, 120) of recording 2 for each of sixteen other speakers. The transcript-only extension to [0, 240) is listed separately. Each word, including both flanking phones, must lie inside the applicable excerpt. The source is OpenSLR 113, the Seoul Corpus of Spontaneous Speech (Yun et al., 2015), licensed CC BY-NC 2.0. [Corpus](https://www.openslr.org/113/) · [Annotation reader](annotations.py)

The literal `phoneme` tier supplies the three adjacent sounds. The Hangul versions of `pWord.ortho.` and `pWord.prono.` supply written and spoken word identities. The corpus also uses those tier names for romanizations. The reader verifies word boundaries across the written, spoken and romanized spoken tiers. It skips interviewer turns, privacy markers, noise, silence, unrecognized text and triphones crossing a word boundary. Vowels compete against other vowels and consonants against other consonants. In the strong pools the three uttered words must have three different written strings and three different spoken strings. The occurrence-only comparison permits repeated word types while still requiring distinct word tokens.

Each center contains at least two complete 20 ms frames. Across X, A and B, the longest central phone duration is at most 1.25 times the shortest. The ratio for the whole triphone is at most 1.5. Each eligible X gets one exemplar pair using the smallest central-duration range, then the smallest triphone-duration range, then a fixed hash of the three token IDs. The inventory includes the original decimal source timestamps and their nearest 32 kHz sample coordinates. Repeated exemplar tokens and shared speakers create dependencies across trials.

| Pool | Eligible combinations | Selected X | Query speakers |
| --- | ---: | ---: | ---: |
| Primary, first 120 s of donor recordings | 880 | 241 | 8 |
| Other held-out speaker supplies both exemplars | 84 | 49 | 8 |
| All three tokens from the same held-out speaker | 14 | 11 | 4 |
| Primary with repeated word types permitted | 1,056 | 271 | 8 |
| First 240 s of donor recordings, strong lexical rule | 4,429 | 434 | 8 |
| Primary with all three phones confirmed as surface codas | 12 | 5 | 4 |

For syllable position, the romanized spoken syllables must expand to precisely the recorded phone sequence and have the same syllable count as their Hangul pronunciation. Each assigned syllable has one vowel, and the presence of a following phone must agree with the Hangul final-jamo field. The coda-only subset additionally requires the observed phone to agree with the conventional neutralized final on all three tokens. It covers five queries and four speakers. Because both flanks must belong to the same word as the center, word-final centers are ineligible. These annotations establish panel coverage. Their acoustic scores come from the separately registered comparison. [Protocol](protocol.md)
