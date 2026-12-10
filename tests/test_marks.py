import unittest

from rollcall.booth.examples import opening, signal
from rollcall.marks.service import collect, cue_details, replay, witness
from rollcall.show.service import current


class TestMarks(unittest.TestCase):
    def setUp(self):
        self.started = {'main-run': opening('main-run')}
        self.raw = [signal('main-run', 'clock', 1), signal('main-run', 'clock', 4),
                    signal('main-run', 'gate', 4), signal('main-run', 'halt', 9)]
        seat = current('main-run', self.started, {})
        self.index = {}
        for mark in self.raw:
            read, fresh = collect(mark, seat, self.index)
            self.assertTrue(fresh)
            self.index[mark['note']] = read
            seat = current('main-run', self.started, {'main-run': self.index})
        self.seat = seat

    def test_marks_are_idempotent_even_after_reopen_and_stop(self):
        for cue in self.raw:
            past, fresh = collect(cue, self.seat, self.index)
            self.assertFalse(fresh)
            self.assertEqual(past['note'], cue['note'])
        with self.assertRaisesRegex(ValueError, 'different evidence'):
            collect(self.raw[-1] | {'reason': 'switch-room'}, self.seat, self.index)

    def test_actual_source_and_showing_are_both_validated(self):
        start = current('main-run', self.started, {})
        cases = [(signal('another', 'gate', 4), 'another showing'),
                 (self.raw[2] | {'source': 'main'}, 'does not control'),
                 (self.raw[1] | {'source': 'optical'}, 'does not control'),
                 (self.raw[1] | {'reason': 'optional'}, 'only stop'),
                 (self.raw[-1] | {'reason': None}, 'halt reason')]
        for packet, reason in cases:
            with self.subTest(packet=packet), self.assertRaisesRegex(ValueError, reason):
                collect(packet, start, {})

    def test_replay_groups_same_tick_without_displacing_the_other_source(self):
        workbook = replay({'since': 4, 'until': 4}, self.seat, self.index)
        self.assertEqual(workbook['matching'], 2)
        self.assertEqual(workbook['ticks'], [{'tick': 4, 'delta_from_prior': None,
                                               'notes': ['clock-4', 'gate-4'], 'kinds': ['clock', 'gate']}])
        self.assertEqual(workbook['gate_witnesses'], [{'beat': 4, 'note': 'gate-4', 'from_booth': 'optical'}])
        self.assertEqual(workbook['counts'], {'clock': 2, 'gate': 1, 'halt': 1})
        self.assertEqual(workbook['halt_reason'], 'guide-stop')

    def test_source_filter_preserves_clock_context(self):
        workbook = replay({'source': 'optical', 'since': 1, 'until': 8}, self.seat, self.index)
        self.assertEqual(workbook['excluded_sources'], ['clock-1', 'clock-4'])
        self.assertEqual(workbook['observing_booths'], [{'source': 'optical', 'first': 4, 'last': 4,
                                                        'marks': 1, 'notes': ['gate-4']}])
        self.assertEqual(workbook['chronology']['elapsed_between_marks'], 0)
        self.assertEqual(workbook['coverage']['evidence_types'], ['gate'])

    def test_empty_replay_does_not_derive_a_fake_zero_tick(self):
        report = replay({'since': 15}, self.seat, self.index)
        self.assertEqual(report['coverage']['coverage'], 'none')
        self.assertIsNone(report['chronology']['opening_mark'])
        self.assertIsNone(report['coverage']['between'])
        self.assertEqual(report['ticks'], [])
        with self.assertRaises(ValueError):
            replay({'since': 4, 'until': 3}, self.seat, self.index)

    def test_foreign_showing_marks_cannot_be_used_as_local_witness(self):
        ledger = {'main-run': self.index, 'foreign': {'prev': signal('foreign', 'gate', 7, 'prev')}}
        self.assertEqual(witness('main-run', 'gate-4', ledger)['beat'], 4)
        with self.assertRaisesRegex(ValueError, 'another showing'):
            witness('main-run', 'prev', ledger)
        with self.assertRaisesRegex(ValueError, 'not on file'):
            witness('main-run', 'none', ledger)
        detail = cue_details({'run': 'main-run', 'note': 'gate-4'}, ledger)
        self.assertEqual(detail['same_tick'], ['clock-4'])
        self.assertEqual(detail['adjacent_ticks'], {'last_prior': 'clock-1', 'first_following': 'halt-9'})
        self.assertEqual(detail['accepts_notice_mode'], 'observed')
