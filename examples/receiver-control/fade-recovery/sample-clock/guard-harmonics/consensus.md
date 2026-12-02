# Handling a single outlying harmonic in the authored two-path control

Before reading broadcast samples with this method, the first simulator run measured the fast, slow and zero clocks within 2 ppm. On the varying two-path control the first three harmonics gave −445.0, −455.7 and −448.5 ppm. The fourth had a separate maximum at +803.7 ppm. The initial code required agreement of every line that passed the power cut, so it rejected the control. The procedure requires at least three agreeing harmonics.

Take all four if they fit within the registered 100 ppm span. Otherwise accept a single unique triplet within that span. Reject two competing triplets and a split into pairs. Both cases and a single outlier are tested before the repeat. Keep the initial controls for comparison. Apply the same rule and power thresholds to all four controls and the real input. [Initial results and original implementation hash](initial-controls.json)
