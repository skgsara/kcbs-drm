"""Measure actual signed partial, displaced, rounded and matched-shelf playback pitches."""
import partial as a
import access
import score_pitch as metrics


if __name__=="__main__":
    metrics.evaluate(access.cases(),a.HERE,a.ARMS)
