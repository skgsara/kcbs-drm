"""Normative constants of ANALYSIS-SPEC 0.2 (the constants table) and the few numbers 1.x to 3.x fix in running text.

Time unit: every timestamp is an integer count of nanoseconds since the Unix epoch (ANALYSIS-SPEC 0.3). A name ending _NS
is in nanoseconds, _MS in milliseconds, _S in seconds. No value here is ever re-estimated from data."""

# counter clock: T(c) = T_REF_MS + GROUP_MS * (c - C_REF) ms (integer)
T_REF_MS = 1795934381232
C_REF = 44000000
GROUP_MS = 1200                 # one group (three phases) is 1200 ms on air
PHASE_MS = 400                  # one data unit (one DRM frame) is 400 ms on air
W_MS = 300000                   # analysis window
COUNTERS_PER_WINDOW = W_MS // GROUP_MS      # 250 exactly

D_MS = 4000                     # frozen playout deadline after phase-2 arrival at the first-arriving receiver
LAMBDA_MS = 0                   # the literal cutoff has no safety margin (pending decision A1)
LAMBDA_SENS_MS = (0, 500, 1000)  # OUTPUT ONLY (latency sensitivity table); never used to admit a unit or decide a status
S1_MS = 150                     # pass-1 budget for the previous-group context (3.5)
KD_PRIOR_S = 3.72               # last-resort receiver-to-counter-clock offset
KD_MIN_UNITS = 20
KD_BAND_S = 0.40
SPREAD_MAX_S = 0.10
OUTLIER_S = 0.25                # a unit whose E-based arrival is further than this from the counter-clock model is re-placed
BREAK_NS = 1000000              # clock-map break threshold (1 ms)
ANCHOR_SAMPLES = 192000         # clock-map anchor spacing (4 s at 48 kHz)
MEDIAN_HALF_SAMPLES = 96000     # half-width of the anchor median window (2 s)
COVER_LEAD_S = 0.8
COVER_TAIL_S = 0.8
CELL_WALL_LIMIT_S = 900
BLOCK_WALL_LIMIT_S = 10800
GUARD_S = 10                    # used ONLY in statements about the last window and the interior gaps, never in a computation
IMPLAUSIBLE_SLACK_S = 120       # 2.5: a unit whose model time lies this far outside the hull of the cell span is implausible

SAMPLE_RATE_HZ = 48000
WAV_HEADER_BYTES = 44
DU_BYTES = 716
RECORD_BYTES = 732              # u32 length + 728 bytes: one Dream dump record per 400 ms DRM frame
READ_QUANTUM_PAIRS = 640        # Dream reads the wav in 2560-byte reads = 640 sample pairs

# integer-ns forms of the constants above (exact: every factor is a whole number of ns)
D_NS = D_MS * 1000000
S1_NS = S1_MS * 1000000
OUTLIER_NS = 250000000
KD_PRIOR_NS = 3720000000
COVER_LEAD_NS = 800000000
COVER_TAIL_NS = 800000000
IMPLAUSIBLE_SLACK_NS = IMPLAUSIBLE_SLACK_S * 1000000000

# receivers: tie order jl1edu before edo (3.2)
RX_ORDER = {'jl1edu': 0, 'edo': 1}

# arrival tiers (2.5), the numeric codes of the tier arrays
TIER_NAMES = {1: 'A1', 2: 'A2', 3: 'A3'}
