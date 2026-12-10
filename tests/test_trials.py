import unittest

from rollcall.booth.examples import batch, query, sample, scale_cases
from rollcall.trials.contracts import decode
from rollcall.trials.service import assess, folio_check, selection


class TestTrials(unittest.TestCase):
    def test_sheets_and_duplicate_reports_produce_same_canonical_attempts(self):
        rows = scale_cases(11)
        original, base = assess(batch(rows, 11), {})
        refiled, other = assess(batch(list(reversed(rows)) + rows[2:3], 3), {})
        self.assertEqual(original, refiled)
        self.assertEqual(base['folio'], other['folio'])
        self.assertEqual(other['read'], 12)
        self.assertEqual(other['duplicate'], 1)
        self.assertEqual(other['boards']['blue'], sorted(row['attempt'] for row in rows))

    def test_distinct_short_tail_is_processed(self):
        rows = scale_cases(13)
        written, profile = assess(batch(rows, 5), {})
        self.assertEqual(len(written), 13)
        self.assertIn('q12', profile['boards']['blue'])
        self.assertEqual(profile['sheets'], 3)
        self.assertEqual(profile['added'], 13)

    def test_conflicting_row_fails_before_approved_list_changes(self):
        raw = scale_cases(2)
        with self.assertRaisesRegex(ValueError, 'inconsistent rehearsal q0'):
            assess(batch(raw + [raw[0] | {'ended': 7}], 2), {})
        row = decode(raw[0])
        self.assertEqual(row.attempt, 'q0')
        state = {item['attempt']: item for item in assess(batch(raw, 2), {})[0]}
        with self.assertRaisesRegex(ValueError, 'approved rehearsal already differs'):
            assess(batch([raw[0] | {'ended': 7}], 2), state)
        appended, note = assess(batch(raw[::-1], 1), state)
        self.assertEqual(appended, [])
        self.assertEqual(note['already_filed'], 2)

    def test_capture_starts_and_window_stops_are_distinct(self):
        trial = scale_cases(1)[0]
        for bad in ({'began': -1}, {'began': True}, {'ended': 3601}, {'outcome': 'failed'},
                    {'outcome': 'cancelled'}, {'ended': None}, {'track': '=blue'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decode(trial | bad)
        cancelled = decode(trial | {'outcome': 'cancelled', 'began': None, 'ended': None})
        self.assertIsNone(cancelled.elapsed)
        self.assertEqual(decode(trial | {'ended': 0}).elapsed, 0)
        with self.assertRaises(ValueError):
            decode(trial | {'outcome': 'gate', 'ended': 0})

    def test_folio_describes_the_original_clock_and_null_cancel(self):
        source = scale_cases(4)
        last = source[-1] | {'outcome': 'cancelled', 'began': None, 'ended': None}
        inserted, _ = assess(batch(source[:3] + [last], 3), {})
        state = {row['attempt']: row for row in inserted}
        measured = folio_check({'attempt': 'q1'}, state)
        self.assertEqual(measured['annotation']['capture'], {'origin': 1, 'exit': 3, 'duration': 2})
        self.assertEqual(measured['annotation']['operator_mark'], 'optical-edge')
        self.assertIsNone(folio_check({'attempt': 'q3'}, state)['annotation']['capture'])
        whole = folio_check({}, state)
        self.assertEqual(whole['books'][0]['started'], 3)
        self.assertEqual(whole['capture_quality']['groups'][0]['observed_origins'], [0, 1, 2])

    def test_unknown_selection_stays_empty_and_settings_do_not_bleed(self):
        rows, _ = assess(sample(), {})
        isolated, result = selection(query('blue') | {'setting': 'different'}, rows)
        self.assertEqual(isolated, ('blue', 'different'))
        self.assertEqual(result, [])
        self.assertEqual(len(selection(query('yellow'), rows)[1]), 8)
        with self.assertRaisesRegex(ValueError, 'not filed'):
            folio_check({'attempt': 'lost'}, {})

    def test_bounds_prevent_empty_or_unbounded_envelopes(self):
        row = scale_cases(1)[0]
        none = [None, {'sheets': None}, {'sheets': []}, {'sheets': [{'board': 'a', 'entries': []}]},
                {'sheets': [{'board': 'a', 'entries': [row] * 2401}]},
                {'sheets': [{'board': 'a', 'entries': []}] * 151}]
        for raw in none:
            with self.subTest(raw_type=type(raw).__name__), self.assertRaises(ValueError):
                assess(raw, {})

    def test_split_replay_folio_does_not_merge_two_running_settings(self):
        source = scale_cases(4)
        reclassified = source[0] | {'attempt': 'different-run', 'setting': 'fast'}
        fine = batch([*source, reclassified], 1)
        gathered, outcome = assess(fine, {})
        by_id = {row['attempt']: row for row in gathered}
        fast = folio_check({'attempt': 'different-run'}, by_id)
        self.assertEqual(fast['annotation']['group'], 'blue/fast')
        audit = folio_check({}, by_id)
        self.assertEqual([book['setting'] for book in audit['books']], ['fast', 'tour'])
        self.assertEqual([book['started'] for book in audit['books']], [1, 4])
        self.assertEqual(outcome['distinct'], 5)
