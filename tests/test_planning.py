import unittest

from rollcall.booth.examples import batch, claim, opening, sample, scale_cases, signal
from rollcall.booth.service import Booth
from rollcall.handoff.contracts import CannotRelease
from rollcall.handoff.planning import GATE_DENOMINATOR, GATE_NUMERATOR, MIN_OBSERVABLE, readiness
from rollcall.trials.contracts import decode
from rollcall.trials.service import assess
from pathlib import Path
from tempfile import TemporaryDirectory


def swapped_sample():
    gates = [3, 4, 5, 8, 8]
    sheets = []
    for track, windows in [('blue', [9, 9, 9]), ('yellow', [2, 2, 6])]:
        rows = [{'attempt': f'{track}-{i}', 'track': track, 'setting': 'tour', 'outcome': kind,
                 'began': 0, 'ended': duration}
                for i, (duration, kind) in enumerate(
                    [*zip(gates, ['gate'] * 5), *zip(windows, ['window'] * 3)])]
        sheets.append({'board': track, 'entries': rows})
    return {'sheets': sheets}


class TestPlanning(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.booth = Booth(Path(tmp.name) / 'plan.json')
        self.booth.file_trials(sample())

    def frame(self, track, tick):
        plan = self.booth.plan_handoff({'track': track, 'setting': 'tour', 'ticks': [tick]})
        return next(frame for frame in plan['frames'] if frame['tick'] == tick)

    def test_same_gate_report_but_window_records_split_the_tick_eight_promise(self):
        blue = self.frame('blue', 8)
        yellow = self.frame('yellow', 8)
        # Both tracks still have two observable retests at tick 8.
        self.assertEqual(len(blue['observable_now']), MIN_OBSERVABLE)
        self.assertEqual(len(yellow['observable_now']), 5)
        # Blue's three early stopwatches are decided failures: 5/8 under three quarters.
        self.assertEqual(blue['gate_share'], {'numerator': 5, 'denominator': 8})
        self.assertFalse(blue['meets_three_quarters'])
        self.assertFalse(blue['fixed_ready'])
        # Yellow's stopwatches close at 9: unobserved at 8, so 5/5 decided are gates.
        self.assertEqual(yellow['gate_share'], {'numerator': 5, 'denominator': 5})
        self.assertTrue(yellow['meets_three_quarters'])
        self.assertTrue(yellow['fixed_ready'])
        self.assertEqual(yellow['still_unobserved'], 3)
        self.assertEqual(
            self.booth.plan_handoff({'track': 'blue', 'setting': 'tour'})['fixed_ready_ticks'], [])
        self.assertEqual(
            self.booth.plan_handoff({'track': 'yellow', 'setting': 'tour'})['fixed_ready_ticks'], [3, 4, 5, 8])

    def test_three_quarters_threshold_uses_whole_fractions(self):
        # Six decided, five gates: 20 >= 18 passes; four of six: 16 < 18 fails.
        rows = [{'attempt': f'g{i}', 'track': 'z', 'setting': 's', 'outcome': 'gate',
                 'began': 0, 'ended': 4} for i in range(5)]
        rows += [{'attempt': f'w{i}', 'track': 'z', 'setting': 's', 'outcome': 'window',
                  'began': 0, 'ended': 4} for i in range(1)]
        trials = [decode(row) for row in rows]
        self.assertTrue(readiness(trials, 4)['meets_three_quarters'])
        trials += [decode({'attempt': 'w1', 'track': 'z', 'setting': 's', 'outcome': 'window',
                           'began': 0, 'ended': 4}),
                   decode({'attempt': 'w2', 'track': 'z', 'setting': 's', 'outcome': 'window',
                           'began': 0, 'ended': 4})]
        frame = readiness(trials, 4)
        self.assertFalse(frame['meets_three_quarters'])
        self.assertEqual(GATE_NUMERATOR, 3)
        self.assertEqual(GATE_DENOMINATOR, 4)

    def test_two_observable_retests_are_required_even_when_share_passes(self):
        rows = [{'attempt': f'g{i}', 'track': 'z', 'setting': 's', 'outcome': 'gate',
                 'began': 0, 'ended': 2} for i in range(3)]
        frame = readiness([decode(row) for row in rows], 5)
        self.assertTrue(frame['meets_three_quarters'])
        self.assertFalse(frame['two_observable'])
        self.assertFalse(frame['fixed_ready'])

    def test_same_beat_gate_and_stopwatch_both_remain_observable_on_that_beat(self):
        rows = [{'attempt': 'g', 'track': 'z', 'setting': 's', 'outcome': 'gate',
                 'began': 0, 'ended': 6},
                {'attempt': 'w', 'track': 'z', 'setting': 's', 'outcome': 'window',
                 'began': 0, 'ended': 6}]
        frame = readiness([decode(row) for row in rows], 6)
        self.assertEqual(frame['observable_now'], ['g', 'w'])
        self.assertEqual(frame['gate_basis'], ['g'])
        self.assertEqual(frame['stopped_basis'], ['w'])

    def test_swapped_stopwatch_records_reverse_the_decision(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        desk = Booth(Path(other.name) / 'swapped.json')
        desk.file_trials(swapped_sample())
        blue = next(frame for frame in desk.plan_handoff(
            {'track': 'blue', 'setting': 'tour', 'ticks': [8]})['frames'] if frame['tick'] == 8)
        yellow = next(frame for frame in desk.plan_handoff(
            {'track': 'yellow', 'setting': 'tour', 'ticks': [8]})['frames'] if frame['tick'] == 8)
        self.assertTrue(blue['fixed_ready'])
        self.assertFalse(yellow['fixed_ready'])
        self.assertEqual(blue['gate_share'], {'numerator': 5, 'denominator': 5})
        self.assertEqual(yellow['gate_share'], {'numerator': 5, 'denominator': 8})

    def test_rebatch_shuffle_and_duplicates_keep_the_same_evidence(self):
        import random
        rng = random.Random(11)
        rows = assess(sample(), {})[0]
        reordered = rows + rng.sample(rows, 3)
        rng.shuffle(reordered)
        again, note = assess(batch(reordered, 3), {})
        self.assertEqual(note['duplicate'], 3)
        query = {'track': 'blue', 'setting': 'tour', 'ticks': [2, 6, 8, 9]}
        from rollcall.handoff.planning import plan_report
        self.assertEqual(plan_report(query, rows), plan_report(query, again))

    def test_unstarted_cancels_never_consume_observation_time(self):
        rows = scale_cases(2)
        rows = [row | {'track': 'c', 'setting': 'tour'} for row in rows]
        rows.append({'attempt': 'off', 'track': 'c', 'setting': 'tour', 'outcome': 'cancelled',
                     'began': None, 'ended': None})
        self.booth.file_trials({'sheets': [{'board': 'c', 'entries': rows}]})
        plan = self.booth.plan_handoff({'track': 'c', 'setting': 'tour'})
        self.assertEqual(plan['unstarted'], 1)
        self.assertEqual(plan['started'], 2)
        self.assertTrue(all('off' not in frame['observable_now'] for frame in plan['frames']))


class TestAutoNotice(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'auto.json'
        self.booth = Booth(self.path)
        self.booth.file_trials(sample())

    def issue(self, run, track, **extra):
        self.booth.open_show(opening(run, track))
        return self.booth.auto_notice({'order': run, 'run': run, 'tour': 'next-group', **extra})

    def test_blue_falls_back_to_observed_with_seated_observer(self):
        result = self.issue('blue-live', 'blue')
        notice = result['notice']['notice']
        self.assertEqual(notice['mode'], 'observed')
        self.assertIsNone(notice['due'])
        self.assertEqual(notice['observer'], 'optical')
        self.assertEqual(result['plan_basis']['source'], 'retest-plan')
        # The manual entrance stays available and its commitment stays valid.
        manual = self.booth.write_notice(
            {'order': 'manual-blue', 'run': 'blue-live', 'tour': 'next-group',
             'mode': 'fixed', 'due': 8, 'observer': None})
        self.assertEqual(manual['dispatch']['accepts'], 'clock')

    def test_yellow_takes_earliest_ready_fixed_tick_and_honours_requested_due(self):
        earliest = self.issue('yellow-live', 'yellow')
        self.assertEqual(earliest['notice']['notice']['mode'], 'fixed')
        self.assertEqual(earliest['notice']['notice']['due'], 3)
        explicit = self.issue('yellow-eight', 'yellow', due=8)
        self.assertEqual(explicit['notice']['notice']['due'], 8)
        # Asking for tick 8 on blue cannot make a fixed promise: observed instead.
        asked = self.issue('blue-ask', 'blue', due=8)
        self.assertEqual(asked['notice']['notice']['mode'], 'observed')
        self.assertIsNone(asked['notice']['notice']['due'])

    def test_swapped_blue_can_be_promised_tick_eight(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        desk = Booth(Path(other.name) / 'swap-auto.json')
        desk.file_trials(swapped_sample())
        desk.open_show(opening('swap-blue', 'blue'))
        result = desk.auto_notice({'order': 'swap-blue', 'run': 'swap-blue',
                                   'tour': 'next-group', 'due': 8})
        self.assertEqual(result['notice']['notice']['mode'], 'fixed')
        self.assertEqual(result['notice']['notice']['due'], 8)

    def test_auto_notice_is_idempotent_and_manual_orders_still_bind(self):
        first = self.issue('steady', 'yellow', due=8)
        second = self.booth.auto_notice({'order': 'steady', 'run': 'steady', 'tour': 'next-group', 'due': 8})
        self.assertEqual(second['notice']['notice'], first['notice']['notice'])
        self.assertEqual(second['plan_basis']['source'], 'reused')
        before = self.booth.inventory({})['edition']
        self.booth.auto_notice({'order': 'steady', 'run': 'steady', 'tour': 'next-group'})
        self.assertEqual(self.booth.inventory({})['edition'], before)

    def test_observed_auto_notice_releases_on_real_gate_not_clock(self):
        docket = self.issue('watch', 'blue')
        self.booth.log_mark(signal('watch', 'clock', 4))
        with self.assertRaisesRegex(CannotRelease, 'assigned observer'):
            self.booth.release(claim('watch', docket['notice'], 'clock-4'))
        self.booth.log_mark(signal('watch', 'gate', 4))
        receipt = self.booth.release(claim('watch', docket['notice'], 'gate-4'))
        self.assertEqual(receipt['commence_tick'], 4)
        self.assertEqual(receipt['evidence_type'], 'gate')

    def test_fixed_auto_notice_waits_for_the_due_clock_not_an_early_gate(self):
        docket = self.issue('prompt', 'yellow', due=8)
        self.booth.log_mark(signal('prompt', 'gate', 4))
        with self.assertRaisesRegex(CannotRelease, 'clock mark'):
            self.booth.release(claim('prompt', docket['notice'], 'gate-4'))
        self.booth.log_mark(signal('prompt', 'clock', 8))
        receipt = self.booth.release(claim('prompt', docket['notice'], 'clock-8'))
        self.assertEqual(receipt['commence_tick'], 8)

    def test_early_halt_after_pickup_withdraws_auto_notice_and_blocks_late_release(self):
        docket = self.issue('halted', 'yellow', due=8)
        self.assertEqual(self.booth.pickup({'order': 'halted'})['state'], 'awaiting-mark')
        self.booth.log_mark(signal('halted', 'halt', 3))
        pickup = self.booth.pickup({'order': 'halted'})
        self.assertEqual(pickup['state'], 'withdrawn')
        self.assertEqual(pickup['halt_tick'], 3)
        with self.assertRaisesRegex(CannotRelease, 'showing stopped'):
            self.booth.release(claim('halted', docket['notice'], 'clock-8'))
        self.assertIsNone(self.booth.pickup({'order': 'halted'})['receipt'])

    def test_preferred_tick_outside_live_clock_is_rejected(self):
        self.booth.open_show(opening('late', 'yellow'))
        self.booth.log_mark(signal('late', 'clock', 10))
        with self.assertRaisesRegex(ValueError, 'remaining|outside'):
            self.booth.auto_notice({'order': 'late', 'run': 'late', 'tour': 'next-group', 'due': 8})


if __name__ == '__main__':
    unittest.main()
