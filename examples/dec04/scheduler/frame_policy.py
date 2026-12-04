"""Per-frame treatment policy of the scheduled KCBS-2 receiver (development, integration only).

Every 20 ms slot of the received timeline gets one of four treatments, chosen from the slot's role
(0-3, the group's word index mod 4), the class of its clear mode byte, and the evidence available:

  exact     the word is decoded as received with its known key bytes, and every keyed byte is known
            (role 0 of a keyed group: ks[0..10] cover all eleven masked bytes)
  solved    a hidden role (2 or 3) whose LSF key pair (j0, j1) a solver found and the chosen gate
            accepted; j2 from the pitch solver, gain bits from the gain solver; the other masked bytes
            come from a template word (examples/dec03/syn/syn_listen.py:stream, frozen): role 2 starts
            from the role-1 fill word before it, role 3 from the role-0 word after it, except at slot
            59, which starts from itself and so keeps its own ciphertext in those bytes
  fill      role 1 of a keyed group: j0-j4 exact (ks[11..15]), j5-j10 copied from the role-0 word
            before it (A1's best no-hidden-byte policy); optionally with role 1's solved gain bits
  conceal   erased; the EVS decoder conceals the frame

The rules and the measured reason for each default are in DESIGN.md. This module is pure (no I/O),
so the policy can be unit-tested apart from the solvers and the decoder.
"""
from dataclasses import dataclass

EXACT, SOLVED, FILL, CONCEAL = 'exact', 'solved', 'fill', 'conceal'
TREATMENTS = (EXACT, SOLVED, FILL, CONCEAL)

ACELP, INACTIVE, TCX20, HQ, OTHER = 'acelp', 'inactive', 'tcx20', 'hq', 'other'
MODE_CLASSES = (ACELP, INACTIVE, TCX20, HQ, OTHER)

GATES = ('none', 'v1', 'v3', 'all')
DEFAULT_GATE = 'v3'


def mode_class(mode):
    """Class of a 13.2 kb/s EVS mode byte; the top five bits index the coder mode table.

    acelp     0x50-0x9f except 0x70-0x77: SWB GEN/VOI TBE, TRA, AUD(GSC), the NB/WB *0 modes, SWB BWE
    inactive  0x70-0x77: SWB INA(GSC), still ACELP-coded (keyed_listen.is_acelp counts it as ACELP)
    tcx20     MDCT modes (index >= 29) with bit 2 set (on KCBS mostly 0xfc-0xff; 0xf7 also seen on DEV)
    hq        MDCT modes with bit 2 clear (on KCBS mostly 0xf8-0xfb; 0xf0, 0xf2 also seen on DEV)
    other     everything else; on DEV 12:46 the WB ACELP modes 0x28-0x4f (bandwidth switching). Role 0
              of a keyed group is exact whatever its class; no measurement of their hidden bytes exists,
              so roles 1-3 conceal them: 5.9% and 7.3% of received slots on s2 Edogawa 22:00 and
              s2 JL1EDU (examples/dec04/scheduler/results.md)
    """
    m = int(mode)
    index = m >> 3
    if index >= 29:
        return TCX20 if m & 4 else HQ
    if 0x50 <= m < 0xa0:
        return INACTIVE if index == 14 else ACELP
    return OTHER


def is_acelp_class(cls):
    """ACELP-coded classes, the set keyed_listen.is_acelp (0x50 <= mode < 0xa0) accepts."""
    return cls in (ACELP, INACTIVE)


@dataclass(frozen=True)
class Evidence:
    """What the receiver knows about one slot.

    received      the slot's data unit arrived (its phase of the group was received)
    keyed         the group's ks[0..15] passed the frozen acceptance rule (group_text_keys.py)
    prev_received role 1 only: the role-0 word just before it arrived (the late-byte donor)
    live          the group is keyed and complete, so the hidden-role solvers ran on it
    lsf_solved    roles 2-3: the LSF key search returned a key for this (group, role)
    v1_pass       roles 2-3: the v1 accept rule passed on the v1 pick (score above the random-mask null
                  maximum and both split halves agreeing)
    v3_pass       roles 2-3: the v3 re-ranker's confidence is at least 0.7 on the v3 pick
    gain_solved   roles 1-3: gain_solve.py returned a 13-bit gain key for this (group, role)
    """
    received: bool = True
    keyed: bool = True
    prev_received: bool = True
    live: bool = False
    lsf_solved: bool = False
    v1_pass: bool = False
    v3_pass: bool = False
    gain_solved: bool = False


@dataclass(frozen=True)
class Config:
    """Receiver switches. gate: which accept rule admits a solved hidden role (none, v1, v3, all).
    role1_gain: write role 1's solved gain bits into its fill words (None: on unless gate is none)."""
    gate: str = DEFAULT_GATE
    role1_gain: bool = None

    def __post_init__(self):
        if self.gate not in GATES:
            raise ValueError(f'gate must be one of {GATES}')

    @property
    def use_role1_gain(self):
        return (self.gate != 'none') if self.role1_gain is None else bool(self.role1_gain)


def gate_pass(gate, ev):
    """Does the gate admit this hidden role's solved key?"""
    if gate == 'none' or not ev.lsf_solved:
        return False
    if gate == 'v1':
        return ev.v1_pass
    if gate == 'v3':
        return ev.v3_pass
    return True        # 'all': every solved role (exploratory; no accept rule)


def decide(role, cls, ev, cfg=Config()):
    """Treatment and reason for one slot. role in 0..3, cls from mode_class(), ev an Evidence."""
    if not ev.received:
        return CONCEAL, 'missing'
    if not ev.keyed:
        return CONCEAL, 'unkeyed_group'
    if role == 0:
        return EXACT, 'role0_keyed'
    if role == 1:
        if not is_acelp_class(cls):
            return CONCEAL, f'role1_{cls}_conceal'
        if not ev.prev_received:
            return CONCEAL, 'role1_no_donor'
        if cfg.use_role1_gain and ev.live and ev.gain_solved:
            return FILL, 'role1_fill_gain'
        return FILL, 'role1_fill'
    if role in (2, 3):
        if not is_acelp_class(cls):
            return CONCEAL, f'hidden_{cls}_conceal'
        if cfg.gate == 'none':
            return CONCEAL, 'hidden_gate_none'
        if not ev.live:
            return CONCEAL, 'hidden_group_incomplete'
        if not ev.lsf_solved:
            return CONCEAL, 'hidden_unsolved'
        if gate_pass(cfg.gate, ev):
            return SOLVED, f'hidden_{cfg.gate}_accept'
        return CONCEAL, f'hidden_{cfg.gate}_reject'
    raise ValueError(f'role must be 0..3, not {role}')
