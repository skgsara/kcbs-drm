# Signed speech scores at the candidate original 3205 kHz clock

Twelve of the 24 complete eight-second tiles had at least 90% native receive coverage. All twelve fell below 0.60 eSTOI. The first six eligible tiles reached a median of **0.105** against the proposed archive clock, and the second six reached **0.018**. These values are conditional on the archive recording carrying the same programme at that time. Its identity over the full 196.8 s is unconfirmed. [All tiles, receive counts and displaced scores](results.json) · [Preset comparison](protocol.md)

| IQ region | Eligible listening time | Candidate median eSTOI | −5 s median | +5 s median | Other clock median | Candidate range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 96 s | 0.028 | -0.018 | 0.003 | 0.006 | -0.030 to 0.233 |
| First | 48 s | 0.105 | -0.033 | -0.006 | 0.001 | -0.030 to 0.233 |
| Second | 48 s | 0.018 | 0.021 | 0.013 | 0.025 | -0.002 to 0.034 |

The twelve remaining complete tiles had too many missing words. The final 4.8 s did not make a complete tile. The mono archive was scored at the previously selected +84.75 s offset with no alignment adjustment. The signed waveform was the previously sealed default speech delivery, including the receiver's digital silence during native gaps. Extended STOI is a speech metric, and the content of these tiles has no independent utterance labels. The standard stock self-comparison exceeded 0.99999 and all real scores were computed without numerical warnings. [Reproduction script](score.py)
