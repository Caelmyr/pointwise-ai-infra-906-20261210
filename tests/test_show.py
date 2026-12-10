import unittest

from rollcall.booth.examples import opening, signal
from rollcall.show.service import backstage, current, mark_now, opening as prepare, program, stage_card


class TestShow(unittest.TestCase):
    def setUp(self):
        self.starts = {'blue-live': opening('blue-live'), 'yellow-live': opening('yellow-live', 'yellow') |
                       {'stage': 'small', 'attendant': 'spare'}}

    def show(self, marks=()):
        return current('blue-live', self.starts, {'blue-live': {row['note']: row for row in marks}})

    def test_opening_reuses_the_same_clock_and_ownership(self):
        body = self.starts['blue-live']
        self.assertEqual(prepare(body, body), body)
        seat = self.show()
        self.assertEqual(backstage(seat)['clock']['last_tick'], 0)
        self.assertIsNone(backstage(seat)['clock']['gate_tick'])
        self.assertEqual(backstage(seat)['clock']['remaining_ticks'], 20)
        with self.assertRaisesRegex(ValueError, 'different showing'):
            prepare(body | {'track': 'yellow'}, body)

    def test_early_stop_is_terminal_even_when_later_time_would_fit(self):
        stop = signal('blue-live', 'halt', 3)
        seat = self.show([stop])
        for event in (signal('blue-live', 'clock', 8), signal('blue-live', 'gate', 4)):
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, 'stopped'):
                mark_now(seat, event)
        self.assertEqual(backstage(seat)['clock'], {'state': 'stopped', 'last_tick': 3, 'gate_tick': None,
                                                   'halt_tick': 3, 'remaining_ticks': 0, 'recorded_marks': 1})

    def test_late_gate_and_clock_marks_use_same_running_clock(self):
        clock = signal('blue-live', 'clock', 4)
        seat = self.show([clock])
        gate = signal('blue-live', 'gate', 4)
        self.assertEqual(mark_now(seat, gate), gate)
        with self.assertRaisesRegex(ValueError, 'outside'):
            mark_now(seat, signal('blue-live', 'clock', 3))
        with self.assertRaisesRegex(ValueError, 'outside'):
            mark_now(seat, signal('blue-live', 'gate', 21))
        another = self.show([clock, gate])
        with self.assertRaisesRegex(ValueError, 'already'):
            mark_now(another, signal('blue-live', 'gate', 5))
        self.assertEqual(backstage(another)['clock']['gate_tick'], 4)

    def test_schedule_shows_scope_and_attendants(self):
        evidence = signal('blue-live', 'gate', 4)
        stopped = signal('yellow-live', 'halt', 3)
        marks = {'blue-live': {evidence['note']: evidence}, 'yellow-live': {stopped['note']: stopped}}
        slots = program({}, self.starts, marks)
        self.assertEqual(slots['counts'], {'gate-seen': 1, 'stopped': 1})
        self.assertEqual(slots['stage_board'][1]['stopped'], ['yellow-live'])
        self.assertEqual(slots['shift_board'][0]['observed'], ['blue-live'])
        self.assertEqual(program({'stage': 'small'}, self.starts, marks)['counts'], {'stopped': 1})

    def test_attendant_card_names_notice_sources_on_the_current_beat(self):
        gate = signal('blue-live', 'gate', 4)
        clock = signal('blue-live', 'clock', 4)
        marks = {'blue-live': {row['note']: row for row in (gate, clock)}}
        desk = stage_card({'run': 'blue-live'}, self.starts, marks)
        self.assertEqual(desk['clock_controller'], 'main')
        self.assertEqual(desk['optical_attendant'], 'optical')
        self.assertEqual(desk['ticks_to_deadline'], 16)
        self.assertEqual([row['kind'] for row in desk['on_current_tick']], ['clock', 'gate'])
        self.assertEqual(desk['marking_roles']['observer_types'], [])

    def test_invalid_time_and_unknown_show_do_not_invent_room_state(self):
        for overrides in ({'deadline': 0}, {'deadline': 20.0}, {'stage': 'room one'}, {'attendant': None}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                prepare(opening() | overrides, None)
        with self.assertRaisesRegex(ValueError, 'no showing'):
            current('missing', self.starts, {})
        with self.assertRaisesRegex(ValueError, 'not moved'):
            mark_now(self.show(), signal('blue-live', 'gate', 0))
