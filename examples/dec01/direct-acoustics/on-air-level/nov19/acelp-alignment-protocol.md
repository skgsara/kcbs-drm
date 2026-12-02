# Feasibility of an independent ACELP timing confirmation

The prior TCX period-range search nominated native coordinate 2,597,316,839 for frame zero of the historical 103.2 s MP3 but failed its registered rejection checks. Freeze that single nomination. Test whether directly transmitted **exact** ACELP adaptive-codebook lags can independently verify it. Count usable native observations before opening the MP3. No received signal level, predicted level, candidate waveform or TCX range enters this measurement.

Use the published subframe reader on only the direct 22 octets of the same complete original CS8 projection. Select GENERIC or VOICED words with at least one finite, exactly determined subframe pitch period; exclude uncertain lags and every TCX word. Count distinct 20 ms words once, even where multiple subframes supply pitch. The existing historical-only join puts the short WAV at 58.8–67.2 s within the MP3.

## Independent sections and minimum evidence

- A uses the first chronological half of the historical MP3 (0–51.6 s), and B uses the second half (51.6–103.2 s), excluding 56.8–69.2 s from both. Test the different codec family with subframe-centred acoustic measurements.
- V uses only 56.8–58.6 s and 67.4–69.2 s, inside the preceding TCX study's two-second guard and never measured by that study. Keep an additional 0.2 s guard between all validation windows and the 8.4 s scoring target. All windows must fit wholly in their assigned section. The short WAV is never opened.
- The proposed MP3 measurement uses a 40 ms rectangular window centred at the signalled subframe midpoint (2.5, 7.5, 12.5 or 17.5 ms from word start). Retain only exact subframe lags whose entire window lies inside the assigned region. Distinct qualifying frame counts are upper bounds on paired observations before any test of periodicity or reference coverage.

Require **at least 100 distinct eligible words in each of A, B and V at the pre-existing nomination**. This is the previous study's minimum number of matched frames. Do not count four correlated subframes as four independent words. If any section falls short, stop after counting native evidence, record the shortfall, and perform no acoustic matching or alternate offset search.

## Confirmatory test if feasible

On the fixed MP3 grid use FFmpeg 16 kHz mono PCM, then 4/5 polyphase resampling to 12.8 kHz. At each eligible 40 ms window compute mean-removed, lag-normalized autocorrelation. Require the peak across integer sample delays 17–232 to be at least 0.50; linearly interpolate the correlation at the exact received fractional lag. Evaluate that correlation minus the window peak, centered by the section-specific acoustic marginal for the same subframe position and lag. Give each paired 20 ms word equal weight after averaging its available subframe scores. Require at least 100 paired words and 10% acoustic-window coverage per section and candidate.

The sole confirmation candidate is the frozen nomination. For falsification, compare it with every other integer origin in the preceding study’s published 11,181-candidate range. In **each** section require a unique maximum at the nomination, a mean centered correlation above 0.02, both immediate neighbors poorer by at least 0.0001, and the best candidate at least ten slots away poorer by 0.01. Use 127 null shuffles with PCG64 seeds [20261220, draw]. Within identical mode and exact-subframe availability, permute blocks of 25 native eligible words in reception order, retaining correlations within each word and block. Require the nomination to beat each shuffled search-wide maximum separately in A, B and untouched V. An eligible confirmation would concern the 20 ms timing grid only.
