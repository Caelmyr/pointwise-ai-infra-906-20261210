from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rollcall.booth.examples import claim, notice, opening, signal
from rollcall.booth.service import Booth
from rollcall.handoff.contracts import CannotRelease


class TestHandoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'shows.json'
        self.desk = Booth(self.path)
        self.desk.open_show(opening('main-run'))

    def write(self, mode, order=None):
        body = notice('main-run', mode, order)
        return self.desk.write_notice(body)

    def test_fixed_notice_waits_for_clock_even_after_gate(self):
        sheet = self.write('fixed')
        self.assertEqual(sheet['dispatch'], {'calendar_tick': 8, 'standby_observer': None, 'accepts': 'clock'})
        self.desk.log_mark(signal('main-run', 'gate', 4))
        with self.assertRaisesRegex(CannotRelease, 'clock mark'):
            self.desk.release(claim('main-run', sheet, 'gate-4'))
        self.desk.log_mark(signal('main-run', 'clock', 7))
        with self.assertRaisesRegex(CannotRelease, 'clock mark'):
            self.desk.release(claim('main-run', sheet, 'clock-7'))
        self.desk.log_mark(signal('main-run', 'clock', 8))
        actual = self.desk.release(claim('main-run', sheet, 'clock-8'))
        self.assertEqual(actual['commence_tick'], 8)
        self.assertEqual(actual['evidence_type'], 'clock')

    def test_observed_notice_cannot_release_from_clock_and_can_start_at_gate(self):
        sheet = self.write('observed')
        self.assertEqual(sheet['dispatch'], {'calendar_tick': None, 'standby_observer': 'optical', 'accepts': 'gate'})
        self.desk.log_mark(signal('main-run', 'clock', 4))
        with self.assertRaisesRegex(CannotRelease, 'assigned observer'):
            self.desk.release(claim('main-run', sheet, 'clock-4'))
        self.desk.log_mark(signal('main-run', 'gate', 4))
        actual = self.desk.release(claim('main-run', sheet, 'gate-4'))
        self.assertEqual(actual['commence_tick'], 4)
        self.assertEqual(actual['evidence_type'], 'gate')
        viewed = self.desk.pickup({'order': 'main-run'})['relay']
        self.assertEqual(viewed['actual_start'], 4)
        self.assertIsNone(viewed['fixed_commitment'])

    def test_stopped_show_withdraws_both_types_after_restart(self):
        one = self.write('fixed', 'stop-fixed')
        two = self.write('observed', 'stop-observed')
        self.desk.log_mark(signal('main-run', 'halt', 3))
        reopened = Booth(self.path)
        for entry, note in ((one, 'clock-8'), (two, 'gate-4')):
            identifier = entry['notice']['order']
            with self.subTest(order=identifier), self.assertRaisesRegex(CannotRelease, 'showing stopped'):
                reopened.release(claim(identifier, entry, note))
            self.assertIsNone(reopened.pickup({'order': identifier})['receipt'])
        live = reopened.pickup({'order': 'stop-observed'})
        self.assertEqual(live['state'], 'withdrawn')
        self.assertEqual(live['halt_tick'], 3)
        self.assertEqual(live['digest'], two['digest'])
        self.assertEqual(reopened.inventory({})['releases'], 0)

    def test_receipt_replay_preserves_original_when_show_later_stops(self):
        sheet = self.write('fixed')
        self.desk.log_mark(signal('main-run', 'clock', 8))
        received = self.desk.release(claim('main-run', sheet, 'clock-8'))
        before = self.desk.inventory({})['edition']
        self.desk.log_mark(signal('main-run', 'halt', 9))
        elsewhere = Booth(self.path)
        self.assertEqual(elsewhere.release(claim('main-run', sheet, 'clock-8')), received)
        self.assertEqual(elsewhere.inventory({})['edition'], before + 1)
        self.assertEqual(elsewhere.pickup({'order': 'main-run'})['state'], 'released')
        with self.assertRaisesRegex(CannotRelease, 'another witness'):
            elsewhere.release(claim('main-run', sheet, 'halt-9'))

    def test_written_commitment_cannot_change_or_move_to_other_observer(self):
        item = self.write('observed')
        with self.assertRaisesRegex(ValueError, 'different commitment'):
            self.write('fixed')
        with self.assertRaisesRegex(ValueError, 'away from the gate'):
            self.desk.write_notice(notice('main-run', 'observed', 'new') | {'observer': 'away'})
        with self.assertRaisesRegex(ValueError, 'match the collected'):
            self.desk.release({'order': 'main-run', 'digest': 'unverified', 'evidence': 'gate-4'})
        self.assertEqual(self.desk.pickup({'order': 'main-run'}), item)

    def test_staffing_and_calendar_queue_reflect_actual_pickup_modes(self):
        self.write('fixed', 'fixed')
        self.write('observed', 'observer')
        listed = self.desk.queue({'tour': 'next-group'})
        self.assertEqual(listed['selected_notices'], 2)
        self.assertEqual(listed['board']['standby'], {'optical': 1})
        duty = listed['board']['escort_plan'][0]
        self.assertEqual(duty['scheduled_ticks'], [8])
        self.assertEqual(duty['observer_runs'], ['main-run'])
        self.assertEqual(duty['open_orders'], ['fixed', 'observer'])
        self.desk.log_mark(signal('main-run', 'halt', 3))
        self.assertEqual(self.desk.queue({})['board']['status_counts'], {'withdrawn': 2})
        self.assertEqual(self.desk.queue({})['board']['escort_plan'], [])

    def test_notice_validation_uses_show_deadline_even_after_clock_advances(self):
        self.desk.log_mark(signal('main-run', 'clock', 9))
        for request, failure in ((notice('main-run', 'fixed'), 'remaining ticks'),
                                 (notice('main-run', 'fixed') | {'due': 21}, 'remaining ticks'),
                                 (notice('main-run', 'fixed') | {'observer': 'optical'}, 'no observer'),
                                 (notice('main-run', 'observed') | {'due': 10}, 'no fixed time')):
            with self.subTest(request=request), self.assertRaisesRegex(ValueError, failure):
                self.desk.write_notice(request)
            self.assertEqual(self.desk.inventory({})['notices'], 0)
        posted = self.desk.write_notice(notice('main-run', 'fixed') | {'due': 9})
        self.assertEqual(posted['dispatch']['calendar_tick'], 9)
        self.assertEqual(self.desk.release(claim('main-run', posted, 'clock-9'))['commence_tick'], 9)
