from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from rollcall.booth.examples import claim, notice, opening, signal
from rollcall.booth.service import Booth
from rollcall.cabinet.service import Cabinet, cabinet_status, transcript


class TestCabinet(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'cabinet.json'
        self.booth = Booth(self.path)

    def test_fresh_read_is_empty_and_does_not_write_cabinet(self):
        self.assertFalse(self.path.exists())
        result = self.booth.inventory({})
        self.assertEqual(result['edition'], 0)
        self.assertTrue(result['complete_filing'])
        self.assertEqual(result['orphaned_records'], [])
        self.assertFalse(self.path.exists())

    def test_transaction_error_leaves_previous_edition_unmodified(self):
        self.booth.open_show(opening('written'))
        previous = self.path.read_bytes()
        shelf = Cabinet(self.path)
        with self.assertRaises(RuntimeError):
            with shelf.edit() as working:
                working.shows['unwritten'] = opening('unwritten')
                raise RuntimeError('interrupted adviser')
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(Booth(self.path).inventory({})['edition'], 1)
        self.assertEqual(list(self.path.parent.glob('.edition-*')), [])

    def test_concurrent_independent_showings_survive_the_same_latch(self):
        gate = Barrier(5)

        def place(index):
            gate.wait(timeout=1)
            opened = Booth(self.path).open_show(opening(f'separate-{index}'))
            return opened['show']['run']

        with ThreadPoolExecutor(max_workers=5) as pool:
            all_runs = sorted(pool.map(place, range(5)))
        persisted = Booth(self.path).schedule({})
        self.assertEqual([row['show']['run'] for row in persisted['showings']], all_runs)
        self.assertEqual(self.booth.inventory({})['edition'], 5)
        self.assertEqual(self.booth.inventory({})['showing_records']['without_marks'], 5)

    def test_transcript_hash_only_changes_with_its_own_filing(self):
        self.booth.open_show(opening('lead'))
        first = self.booth.transcript({'run': 'lead'})
        self.booth.open_show(opening('other'))
        unrelated = self.booth.transcript({'run': 'lead'})
        self.assertEqual(first['cabinet_hash'], unrelated['cabinet_hash'])
        self.assertEqual(unrelated['edition'], first['edition'] + 1)
        self.booth.log_mark(signal('lead', 'gate', 4))
        changed = Booth(self.path).transcript({'run': 'lead'})
        self.assertNotEqual(first['cabinet_hash'], changed['cabinet_hash'])
        self.assertEqual(changed['filing']['marks']['gate-4']['beat'], 4)
        with Cabinet(self.path).read() as ledger, self.assertRaisesRegex(ValueError, 'no showing'):
            transcript(ledger, 'nowhere')

    def test_inventory_surveys_durable_links_and_source_counts(self):
        self.booth.open_show(opening('fit'))
        ticket = self.booth.write_notice(notice('fit', 'observed'))
        self.booth.log_mark(signal('fit', 'gate', 4))
        self.booth.release(claim('fit', ticket, 'gate-4'))
        finished = Booth(self.path).inventory({})
        self.assertEqual(finished['sourcing'], {'mark_sources': {'optical': 1}, 'released_from': {'gate': 1}})
        self.assertTrue(finished['complete_filing'])
        with Cabinet(self.path).read() as ledger:
            del ledger.marks['fit']['gate-4']
            changed = cabinet_status(ledger)
        self.assertEqual(changed['orphaned_records'], [{'order': 'fit', 'state': 'receipt-missing-witness'}])
        self.assertTrue(Booth(self.path).inventory({})['complete_filing'])

    def test_malformed_cabinet_fails_closed_instead_of_blank_overwrite(self):
        damaged = {'edition': -2, 'trials': {}, 'shows': {}, 'notices': {}, 'marks': {}, 'receipts': {}}
        self.path.write_text(json.dumps(damaged), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'edition is invalid'):
            self.booth.open_show(opening('rewrite'))
        self.assertEqual(json.loads(self.path.read_bytes()), damaged)

    def test_duplicate_input_does_not_create_an_edition(self):
        self.booth.open_show(opening('same'))
        self.booth.log_mark(signal('same', 'clock', 8))
        expected = self.booth.inventory({})['edition']
        again = Booth(self.path)
        again.open_show(opening('same'))
        again.log_mark(signal('same', 'clock', 8))
        self.assertEqual(again.inventory({})['edition'], expected)
