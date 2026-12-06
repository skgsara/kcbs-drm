"""Constants of the LISTEN generator that the spec fixes in tables (LISTEN-SESSION-SPEC.md 2.2 item 3 and the table at the head
of section 6), the file layout of Appendix D and the exit codes of the entry point.

The tables are compiled in, printed at the start of every run (2.2 item 3) and compared with the text of the spec by test UT19
(later unit; this module only provides the text form). Later phases register their own sections (9.3, 11.2) in SECTIONS by
adding to it; nothing here is read from the spec file at run time.

Importing this module has no side effects.
"""
from fractions import Fraction

from . import contract

SPEC_NAME = 'LISTEN-SESSION-SPEC.md'
ANALYSIS_SPEC_NAME = 'ANALYSIS-SPEC.md'

# --- the table at the head of section 6 (name, value) in the order of the spec's table, left column then right column ---
SECTION_6 = (
    ('WG', 8),                 # groups per excerpt
    ('MIN_SEP', 25),           # groups between window starts
    ('MIN_S1', 4),             # S1 groups per excerpt
    ('TR_MIN', 0.80),          # transform share
    ('GAP_MIN', 60),           # words
    ('FILL_MIN', 12),          # slots
    ('SILENCE_DBFS', -50),
    ('E_TARGET', 10),
    ('N_C_MIN', 20),           # = N_EX (6.8, 11.6)
    ('MIN_PER', 3),            # excerpts per programme, minimum
    ('MAX_PER', 8),            # excerpts per programme, maximum
    ('P_MAX', 6),              # programmes
    ('MIN_C_INFO', 3),
    ('N_EX', 20),
    ('N_BUILD_MIN', 10),
    ('POOL_MAX', 4),           # replacement windows per programme
    ('ACTIVE_DBFS', -60),
    ('RE_MIN', 2),
)

# the values by name, for the code
WG = 8
MIN_PER, MAX_PER = 3, 8
MIN_SEP = 25
P_MAX = 6
MIN_S1 = 4
MIN_C_INFO = 3
TR_MIN = 0.80
N_EX = 20
GAP_MIN = 60
N_BUILD_MIN = 10
FILL_MIN = 12
POOL_MAX = 4
SILENCE_DBFS = -50
ACTIVE_DBFS = -60
E_TARGET = 10
RE_MIN = 2
N_C_MIN = 20

# TR_MIN as an exact rational: the share test is made on integers (5 * transform >= 4 * words), never on a float quotient
TR_MIN_FRACTION = Fraction(str(TR_MIN))

# the group geometry the selection counts (ANALYSIS-SPEC 4.3, LISTEN-SESSION-SPEC 4)
WORDS_PER_UNIT = 20
UNITS_PER_GROUP = 3
SLOTS_PER_GROUP = 60
SLOTS_PER_EXCERPT = WG * SLOTS_PER_GROUP          # 480
SAMPLES_PER_SLOT = 640
SAMPLES_PER_GROUP = SLOTS_PER_GROUP * SAMPLES_PER_SLOT    # 38,400
SAMPLES_PER_EXCERPT = WG * SAMPLES_PER_GROUP       # 307,200

# the span of 7.1 step 2: c_start = max(c_lo - SPAN_LEAD, first counter of the block); c_stop = min(c_hi + SPAN_TAIL, ...)
SPAN_LEAD = 25
SPAN_TAIL = 5

# label families in the order of 6.5 step 2
FAMILY_ORDER = ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')

# seeds of the render phase that the span-origin helpers use (4.2 arms table, FLOOR(S))
SEED = 20261205
FLOOR_S_TAG = 41
Q_S = 0.80

# unused reasons of 6.5 step 7
UNUSED_NO_WINDOW = 'no_selectable_window'
UNUSED_BEYOND = 'beyond_P_MAX'
UNUSED_INVALID = 'frequency_invalid'

# replacement reasons of 6.6
REPL_SILENCE = 'near_silence'
REPL_RAIL = 'rail'

# exit codes of `listen_session.py select` (the spec names none: spec issue)
EXIT_OK = 0
EXIT_REFUSAL = 2            # a run-level refusal of 2.2 (or a build check B6/B15 that stops the build)
EXIT_INTERNAL = 3
EXIT_NOT_MEASURED = 4       # total below N_BUILD_MIN, in pass 1 or after the last replacement (B18): no session
EXIT_NO_RENDER = 5          # pass 1 done, the render phase (6.9 step 3) is not available in this build

# file layout (Appendix D), relative to the repository root
M1_REL = 'examples/dec05/m1-capture'
SESSION_MANIFEST_REL = M1_REL + '/results/session/session-manifest.json'
LISTEN_MANIFEST_REL = M1_REL + '/results/listen/listen-manifest.json'
CUSTODY_REL = M1_REL + '/results/listen/custody.json'
BLOCKS_REL = M1_REL + '/blocks'
SPEC_REL = M1_REL + '/' + SPEC_NAME

# constants of 2.2 item 3 (the replay's own): the source is contract.CONSTANTS
REPLAY_CONSTANTS = dict(contract.CONSTANTS)

# the sections of the table printed at the start of every run (2.2 item 3); later units add '9.3' and '11.2'
SECTIONS = {
    '2.2 item 3 (report.json constants)': tuple(contract.CONSTANTS.items()),
    '6': SECTION_6,
}


def fmt_value(v):
    """The text form of a table value: floats with repr, ints plain."""
    if isinstance(v, float):
        return repr(v)
    return str(v)


def constants_lines(sections=None):
    """The lines of the printed constants table: one 'section <id>: NAME = value' line per constant, in table order."""
    out = []
    for sec, rows in (SECTIONS if sections is None else sections).items():
        for name, value in rows:
            out.append('constant [%s] %s = %s' % (sec, name, fmt_value(value)))
    return out


def constants_text(sections=None):
    return '\n'.join(constants_lines(sections)) + '\n'


def section6_dict():
    return dict(SECTION_6)


def check_n_c_min():
    """B15, end of phase select: N_C_MIN equals the table of section 6 (and N_EX, the excerpt count of protocol section 6)."""
    table = section6_dict()
    return table['N_C_MIN'] == N_C_MIN == table['N_EX'] == N_EX
