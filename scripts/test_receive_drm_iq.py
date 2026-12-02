"""Regression checks for same-IQ diversity and service identity."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import receive_drm_iq as receiver
from test_salvage_msc_packets import row


KCBS = dict(service_id="A00002", short_id=0, service="data", audio_ca=0, data_ca=0, count=4)
CLEAR = dict(KCBS, service_id="EF0201")


class DiversityTests(unittest.TestCase):
    def test_acquisition_windows_cover_eof_and_short_offsets_on_sample_boundaries(self):
        rate = 12_001
        offsets = [1.25, 3.5, 6, 18, 30, 42, 54]
        for samples, expected in ((20 * rate - 1, []), (20 * rate, offsets[:3]),
                                  (30 * rate - 1, offsets[:3]), (30 * rate, offsets[:4]),
                                  (64 * rate, offsets[:6]), (64 * rate + 1, [0, 56] + offsets[:6]),
                                  (72 * rate, [0, 56] + offsets), (72 * rate + 1, [0, 56]),
                                  (120 * rate, [0, 56]), (120 * rate + 1, [0, 56, 112])):
            with self.subTest(samples=samples):
                self.assertEqual(list(receiver.acquisition_windows(samples, rate)), expected)

    def test_short_reacquisition_ranges_stay_on_original_sample_clock(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            (out / 'diversity').mkdir()
            rate = 22_050
            frames = 20 * rate + 1
            with patch.object(receiver, 'native_pass', return_value=(None, dict(services=[KCBS]))) as native:
                windows = receiver.reacquire_windows(None, out, None, frames, rate)
            expected = [1.25, 3.5, 6] * 2
            self.assertEqual([c.kwargs['window_start'] for c in native.call_args_list], expected)
            self.assertEqual([w['source_sample_range'] for w in windows],
                             [[round(start * rate), frames] for start in expected])
            self.assertEqual(len({w['directory'] for w in windows}), len(windows))
            self.assertTrue(all(w['identity_accepted'] for w in windows))

    def test_reacquisition_only_uses_windows_with_matching_fac_identity(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            iq = out / 'recording.wav'
            iq.touch()
            counts = dict(services=[KCBS], native_rows=1)

            def observe(source, dest, dream, profile, iterations, *, window_start=None):
                self.assertEqual(source, iq)
                # An acquisition can observe a different service, or no MSC, in a particular window.
                if profile == 'wiener' and window_start == 0:
                    return None, dict(counts, services=[CLEAR])
                if profile == 'linear-time' and window_start == 56:
                    return None, dict(counts, native_rows=0)
                return None, counts

            with patch.object(receiver, 'native_pass', side_effect=observe), \
                 patch.object(receiver, 'assemble', return_value={}) as assemble, \
                 patch.object(receiver, 'add_broadcast_outputs'):
                result = receiver.combine_profiles(iq, out, None, counts, iq.stat(),
                                                   reacquire_extent=(100 * 22_050, 22_050))
            self.assertEqual(result['status'], 'combined')
            windows = result['reacquisition_windows']
            self.assertEqual([w['source_sample_range'] for w in windows],
                             [[0, 64 * 22_050], [56 * 22_050, 100 * 22_050]] * 2)
            retained = [p.parent.parent.name for p in assemble.call_args.args[0]]
            self.assertEqual(len(retained), 5)
            self.assertIn('window-wiener-000056', retained)
            self.assertIn('window-linear-time-000000', retained)
            self.assertNotIn('window-wiener-000000', retained)
            self.assertNotIn('window-linear-time-000056', retained)

    def test_conflicting_line_packet_keeps_already_accepted_pilot_groups(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            iq = out / "recording.wav"
            iq.touch()
            counts = dict(services=[KCBS], native_rows=1)

            def trace(dest, data):
                path = dest / "rf/msc.bin"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                return path

            def group(counter):
                return b"".join(row(phase, counter) for phase in range(3))

            def normal(source, dest, dream, profile, iterations):
                trace(dest, group(100))
                return None, counts

            def corrected(source, directory, dream, *, recover_narrow_lines):
                self.assertTrue(recover_narrow_lines)
                fade = trace(out / "diversity/fade-wiener", group(101))
                narrow = trace(out / "diversity/line-wiener", row(0, 101, variant=1) + group(102))
                detection = dict(passes=[dict(directory="diversity/line-wiener")])
                return dict(passes=[], narrow_lines=detection), {fade: [KCBS], narrow: [KCBS]}

            trace(out, group(100))
            with patch.object(receiver, "native_pass", side_effect=normal), \
                 patch.object(receiver, "fade_passes", side_effect=corrected), \
                 patch.object(receiver, "add_broadcast_outputs"):
                result = receiver.combine_profiles(iq, out, None, counts, iq.stat(), recover_narrow_lines=True)
            recovery = result["fade_recovery"]
            self.assertEqual(recovery["status"], "combined")
            self.assertEqual(recovery["narrow_lines"]["status"], "quarantined")
            self.assertEqual(result["unique_complete_counters"], 2)
            origins = json.loads((out / "diversity/transport/provenance.json").read_bytes())
            wires = {Path(path).parent.parent.name for rows in origins.values() for path, _ in rows}
            self.assertIn("fade-wiener", wires)
            self.assertNotIn("line-wiener", wires)

    def test_default_dream_selects_finite_build_but_respects_explicit_override(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            old = root / "work/dream-build/dream"
            finite = root / "work/dream-clear-control/dream"
            for path in (old, finite):
                path.parent.mkdir(parents=True)
            old.write_bytes(b"KCBS_DUMP_MSC")
            finite.write_bytes(b" ".join(receiver._DREAM_MARKERS))
            with patch.object(receiver, "ROOT", root):
                self.assertEqual(receiver.offline_dream(None), finite)
                with self.assertRaisesRegex(ValueError, "finite IQ"):
                    receiver.offline_dream(old)
                primary = root / "build/dream-src/dream"
                primary.parent.mkdir(parents=True)
                primary.write_bytes(finite.read_bytes())
                self.assertEqual(receiver.offline_dream(None), primary)
                self.assertEqual(receiver.offline_dream(finite), finite)

    def test_kcbs_identity(self):
        self.assertTrue(receiver.kcbs_identity([KCBS, dict(KCBS, count=2)]))
        for fac in ([], [CLEAR], [KCBS, CLEAR], [dict(KCBS, short_id=1)],
                    [dict(KCBS, service="audio")], [dict(KCBS, data_ca=1)], [dict(KCBS, audio_ca=1)]):
            with self.subTest(services=fac):
                self.assertFalse(receiver.kcbs_identity(fac))

    def receive(self, services, diversity=True, extra_rows=b"", dumps=None, **options):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "iq.wav"
            with wave.open(str(source), "wb") as wav:
                wav.setparams((2, 2, 12000, 0, "NONE", "not compressed"))
                wav.writeframes(bytes(4 * 120))
            dream = root / "dream"
            dream.write_bytes(b"KCBS_SIGNALLING_BITS KCBS_DUMP_MSC Reached end of input in offline mode.")
            passes = []

            def demodulate(command, **kwargs):
                runner = next(i for i, part in enumerate(command) if Path(part).name == "demod_iq_window.py")
                self.assertEqual(Path(command[runner + 1]), source)
                self.assertIn("--whole-file", command)
                rf = Path(command[runner + 2])
                rf.mkdir(parents=True)
                profile = command[command.index("--reception-profile") + 1]
                passes.append(profile)
                count = len(passes)
                payload = dumps[count - 1] if dumps is not None else b"".join(row(phase, count) for phase in range(3)) + extra_rows
                (rf / "msc.bin").write_bytes(payload)
                (rf / "manifest.json").write_text(json.dumps(dict(returncode=0, start_sample=0, sample_count=120,
                                                                  source_frames=120, dream_input_frames_48k=480)))
                (rf / "dream.log").write_text("Reached end of input in offline mode.")
                Path(kwargs["env"]["KCBS_SIGNALLING_BITS"]).touch()

            signals = [dict(fac_services=states, sdc_entities=[]) for states in services]
            with patch.object(receiver.subprocess, "run", side_effect=demodulate), \
                 patch.object(receiver, "inspect_file", side_effect=signals), \
                 patch.object(receiver, "salvage", wraps=receiver.salvage) as salvage:
                report = receiver.receive(source, root / "run", dream, root / "evs", diversity=diversity, **options)
            group_sizes = [len(call.args[0]) for call in salvage.call_args_list]
            return report, passes, group_sizes

    def test_clear_service_and_unknown_service_skip_extra_passes(self):
        # The authored ID alone cannot establish its clear format without SDC.
        for states in ([CLEAR], [], [KCBS, CLEAR]):
            with self.subTest(services=states):
                report, passes, assemblies = self.receive([states])
                self.assertEqual(passes, ["wiener"])
                self.assertEqual(assemblies, [1])
                self.assertNotIn("coverage", report)
                self.assertNotIn("direct_slots", report)
                self.assertNotIn("direct_acoustics", report)
                self.assertEqual(report["unique_complete_counters"], 1)

    def test_music_repeat_rate_requires_identified_kcbs_and_a_projection(self):
        for services, dumps in (([CLEAR], None), ([KCBS], [b""]), ([], [b""])):
            with self.subTest(services=services):
                report, passes, _ = self.receive([services], diversity=False, dumps=dumps, music_repeat_rate=True)
                self.assertEqual(passes, ["wiener"])
                self.assertEqual(report["estimated_repeat_rate"],
                                 {"status": "no_kcbs_projection", "estimated_samples": 0, "files": []})
                self.assertNotIn("estimated_music", report)

    def test_extra_pass_with_conflicting_identity_cannot_join_primary(self):
        report, _, assemblies = self.receive([[KCBS], [KCBS], [CLEAR]])
        self.assertEqual(report["diversity"]["status"], "skipped")
        self.assertNotIn("unique_complete_counters", report["diversity"])
        self.assertNotIn("coverage", report["diversity"])
        self.assertNotIn("direct_slots", report["diversity"])
        self.assertNotIn("direct_acoustics", report["diversity"])
        self.assertNotIn(3, assemblies)
        self.assertNotIn(2, assemblies)
        self.assertEqual(report["unique_complete_counters"], 1)

    def test_matching_passes_combine_without_replacing_primary_counts(self):
        report, passes, assemblies = self.receive([[KCBS], [KCBS], [KCBS]])
        self.assertEqual(passes, ["wiener", "linear-time", "linear-time-modmetric"])
        self.assertIn(3, assemblies)
        self.assertEqual(report["diversity"]["unique_complete_counters"], 3)
        self.assertEqual(report["diversity"]["crc_valid_assigned_units"], 9)
        self.assertEqual(report["direct_slots"]["confirmed_direct_bits"], 10560)
        combined = report["diversity"]["direct_slots"]
        self.assertEqual(combined["confirmed_direct_bits"], 3 * 10560)
        self.assertEqual(combined["file"], "diversity/transport/direct-slots.npz")
        self.assertEqual(combined["full_clear_words"], 0)
        for result, prefix in ((report, ""), (report["diversity"], "diversity/")):
            fields = result["direct_acoustics"]
            self.assertEqual(fields["file"], prefix + "transport/acoustic-fields.csv")
            self.assertEqual(sum(fields["by_branch"].values()), fields["slots_with_fields"])
            self.assertLessEqual(fields["slots_with_fields"], fields["slots_with_observed_mode"])
            residual = result["direct_lsf_residual"]
            self.assertEqual(residual["file"], prefix + "transport/direct-lsf-residual.npz")
            self.assertLessEqual(residual["slots_with_fields"], residual["slots_with_observed_mode"])
        self.assertEqual(report["unique_complete_counters"], 1)
        self.assertEqual(report["crc_valid_assigned_units"], 3)

    def test_coverage_counts_only_accepted_phases_and_deduplicates_passes(self):
        # All three passes hear the same distant phase-0 counter. The intervening
        # counter span has no bearing on coverage and its duplicate counts once.
        report, _, _ = self.receive([[KCBS], [KCBS], [KCBS]], extra_rows=row(0, 10000))
        for assembly, full in ((report, 60), (report["diversity"], 180)):
            coverage = assembly["coverage"]
            self.assertEqual(coverage["complete_group_slots"], full)
            self.assertEqual(coverage["other_accepted_units"], 1)
            self.assertEqual(coverage["other_accepted_unit_slots"], 20)
            self.assertEqual(coverage["accepted_transport_slots"], full + 20)
            self.assertEqual(coverage["unresolved_audio_slots"], full + 20)
            self.assertEqual(coverage["supplied_audio_words"], 0)

    def test_default_uses_one_native_pass(self):
        report, passes, assemblies = self.receive([[KCBS]], diversity=False)
        self.assertEqual(passes, ["wiener"])
        self.assertEqual(assemblies, [1])
        self.assertEqual(report["status"], "transport_only")

    def test_literal_record_recovered_only_in_diversity_sets_text_status(self):
        from test_direct_kcbs_text import make_control

        with TemporaryDirectory() as temp:
            _, paths = make_control(Path(temp))
            a, b = (path.read_bytes() for path in paths)
            report, _, _ = self.receive([[KCBS]] * 3, dumps=[a, b, b])
            empty, _, _ = self.receive([[KCBS]] * 3, dumps=[b"", a, b])
        self.assertEqual(report["status"], "received_text")
        self.assertEqual(report["text"]["records"], 0)
        self.assertEqual(report["assembled_text"]["records"], 0)
        self.assertEqual(report["diversity"]["assembled_text"]["records"], 1)
        self.assertEqual(empty["native_rows"], 0)
        self.assertEqual(empty["status"], "received_text")
        self.assertEqual(empty["diversity"]["assembled_text"]["records"], 1)


if __name__ == "__main__":
    unittest.main()
