import unittest

from rollcall.booth.examples import batch, query, sample, scale_cases
from rollcall.crossings.service import compare, diagnose, evidence
from rollcall.trials.service import assess


def rehearsals():
    return assess(sample(), {})[0]


class TestCrossings(unittest.TestCase):
    def test_completed_summary_cannot_distinguish_window_times(self):
        rows = rehearsals()
        blue, yellow = [diagnose(query(track), rows) for track in ('blue', 'yellow')]
        self.assertEqual(blue['completed'], yellow['completed'])
        self.assertEqual(blue['requested_ticks'], yellow['requested_ticks'])
        self.assertEqual(blue['completed']['mean'], 5.6)
        self.assertEqual(blue['completed']['p50'], 5)
        self.assertEqual(blue['completed']['p90'], 8)
        self.assertEqual(blue['completed']['absolute_deviation'], 2)
        self.assertNotEqual(blue['folio'], yellow['folio'])
        self.assertEqual(blue['completed']['times'], [{'tick': 3, 'count': 1}, {'tick': 4, 'count': 1},
                                                      {'tick': 5, 'count': 1}, {'tick': 8, 'count': 2}])

    def test_zero_gate_observation_has_null_histogram_statistics(self):
        row = scale_cases(1)[0]
        for origin in (0, 3000):
            rows, _ = assess(batch([row | {'began': origin, 'ended': origin + 4}], 1), {})
            frame = diagnose(query(), rows)
            self.assertEqual(frame['started'], 1)
            self.assertEqual(frame['completed']['state'], 'no-crossings')
            self.assertIsNone(frame['completed']['mean'])
            self.assertIsNone(frame['completed']['absolute_deviation'])
            self.assertTrue(all(item['of_finished'] is None for item in frame['requested_ticks']))
            self.assertEqual(frame['graph_notes']['gate_records'], 0)

    def test_translated_clock_keeps_finished_distribution_and_duration(self):
        rows = rehearsals()
        shifted = [row | {'began': row['began'] + 900, 'ended': row['ended'] + 900} for row in rows]
        before, after = diagnose(query(), rows), diagnose(query(), shifted)
        self.assertEqual(before['completed'], after['completed'])
        self.assertEqual(before['requested_ticks'], after['requested_ticks'])
        self.assertEqual(after['clock_starts'], [{'origin': 900, 'count': 8}])
        self.assertNotEqual(before['folio'], after['folio'])

    def test_finished_clock_bins_do_not_double_count_events_on_boundaries(self):
        read = diagnose(query() | {'ticks': [0, 8, 3, 3, 4, 5, 8]}, rehearsals())
        bins = read['completed_clock_windows']
        self.assertEqual([row['through'] for row in bins], [0, 3, 4, 5, 8])
        self.assertEqual([row['finished_crossings'] for row in bins], [0, 1, 1, 1, 2])
        self.assertEqual(sum(row['finished_crossings'] for row in bins), 5)
        self.assertEqual(read['requested_ticks'][-1]['of_finished'], {'covered': 5, 'recorded': 5})

    def test_raw_windows_retained_with_inclusive_bounds_and_limits(self):
        info = evidence(query() | {'outcome': 'window', 'limit': 2}, rehearsals())
        self.assertEqual(info['matches'], 3)
        self.assertTrue(info['limited'])
        self.assertEqual({entry['outcome'] for entry in info['intervals']}, {'window'})
        self.assertEqual([entry['ended'] for entry in info['intervals']], [2, 2])
        self.assertEqual(info['outcomes'], {'gate': 5, 'window': 3})
        with self.assertRaises(ValueError):
            evidence(query() | {'limit': True}, rehearsals())

    def test_comparison_reports_shared_duration_but_keeps_each_book(self):
        rows = rehearsals()
        read = compare({'books': [query(), query('yellow')]}, rows)
        self.assertTrue(read['comparison']['same_finished_distribution'])
        self.assertEqual(read['comparison']['matched_completed'], 5)
        self.assertEqual(read['comparison']['observed_crossings'], 10)
        self.assertEqual(read['comparison']['started'], 16)
        changed = [row | {'ended': 12} if row['attempt'] == 'yellow-0' else row for row in rows]
        updated = compare({'books': [query(), query('yellow')]}, changed)
        self.assertFalse(updated['comparison']['same_finished_distribution'])
        self.assertEqual(updated['comparison']['matched_completed'], 4)

    def test_rejects_duplicate_books_and_invalid_ticks(self):
        rows = rehearsals()
        for trip in ([query(), query()], [query()], [None, query()]):
            with self.subTest(trip=trip), self.assertRaises(ValueError):
                compare({'books': trip}, rows)
        for marks in ([True], [3601], list(range(65)), '8'):
            with self.subTest(marks=marks), self.assertRaises(ValueError):
                diagnose(query() | {'ticks': marks}, rows)

    def test_setting_masks_other_tracks_and_cancelled_attempts(self):
        source = rehearsals()
        extra = source[0] | {'attempt': 'blue-removed', 'began': None, 'ended': None, 'outcome': 'cancelled'}
        more = source[2] | {'attempt': 'blue-high-speed', 'setting': 'fast', 'ended': 1}
        evidence_rows = [*source, extra, more]
        read = diagnose(query(), evidence_rows)
        self.assertEqual(read['recorded'], 9)
        self.assertEqual(read['started'], 8)
        self.assertEqual(read['unstarted'], 1)
        self.assertEqual(read['completed']['reported'], 5)
        self.assertEqual(diagnose(query() | {'setting': 'fast'}, evidence_rows)['completed']['first'], 1)

    def test_nonzero_dispersion_is_stable_when_many_trials_share_an_origin(self):
        durations = [1, 1, 1, 4, 16, 16, 50, 50, 50, 50]
        rows = [{'attempt': f'shift-{index}', 'track': 'blue', 'setting': 'tour', 'outcome': 'gate',
                 'began': 3400, 'ended': 3400 + elapsed} for index, elapsed in enumerate(durations)]
        result = diagnose(query() | {'ticks': [1, 15, 16, 50]}, rows)
        report = result['completed']
        self.assertEqual(report['mean'], 23.9)
        self.assertEqual(report['absolute_deviation'], 15)
        self.assertEqual(report['first'], 1)
        self.assertEqual(report['last'], 50)
        self.assertEqual(report['p90'], 50)
        self.assertEqual([row['gate_seen_by_tick'] for row in result['requested_ticks']], [3, 4, 6, 10])
        self.assertEqual([row['finished_crossings'] for row in result['completed_clock_windows']], [3, 1, 2, 4])

    def test_zero_deviation_and_no_runs_are_separate_states(self):
        rows = [{'attempt': f'equal-{idx}', 'track': 'blue', 'setting': 'tour', 'outcome': 'gate',
                 'began': idx, 'ended': idx + 8} for idx in range(5)]
        regular = diagnose(query(), rows)
        self.assertEqual(regular['completed']['absolute_deviation'], 0)
        self.assertEqual(regular['completed']['p90'], 8)
        self.assertEqual(regular['completed']['p50'], 8)
        absent = diagnose(query('yellow'), rows)
        self.assertIsNone(absent['completed']['absolute_deviation'])
        self.assertEqual(absent['started'], 0)
        self.assertEqual(absent['clock_starts'], [])
