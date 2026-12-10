from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from rollcall.__main__ import main
from rollcall.booth.examples import bench, claim, demo, fuzz, notice, opening, query, sample, signal
from rollcall.booth.service import Booth
from rollcall.booth.web import StageDoor


class TestBooth(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'book.json'
        self.booth = Booth(self.path)

    def command(self, action, body):
        request = self.path.parent / 'document.json'
        request.write_text(json.dumps(body), encoding='utf-8')
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(['--db', str(self.path), action, str(request)])
        return status, json.loads(out.getvalue() if status == 0 else err.getvalue())

    def test_cli_handles_halted_run_and_keeps_previous_completed_relay(self):
        prior = demo(self.path)['receipt']
        self.assertEqual(self.command('open-show', opening('stall'))[0], 0)
        self.assertEqual(self.command('write-notice', notice('stall', 'fixed'))[0], 0)
        _, taken = self.command('pickup', {'order': 'stall'})
        self.assertEqual(taken['state'], 'awaiting-mark')
        self.command('log-mark', signal('stall', 'halt', 3))
        self.assertEqual(self.command('log-mark', signal('stall', 'clock', 8))[0], 1)
        rejected, error = self.command('release', claim('stall', taken, 'clock-8'))
        self.assertEqual(rejected, 2)
        self.assertEqual(error['reason'], 'show-stopped')
        self.assertEqual(self.command('pickup', {'order': 'stall'})[1]['state'], 'withdrawn')
        self.assertEqual(self.command('pickup', {'order': 'drop-1'})[1]['receipt'], prior)

    def test_cli_and_http_operate_on_the_same_filing(self):
        server = StageDoor(('127.0.0.1', 0), self.booth)
        worker = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01})
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}'

        def http(route, body=None):
            payload = None if body is None else json.dumps(body).encode()
            req = Request(url + route, data=payload, headers={'Content-Type': 'application/json'})
            with urlopen(req, timeout=1) as response:
                return json.load(response)

        self.assertEqual(http('/healthz')['status'], 'ok')
        self.assertIn('/api/release', http('/routes')['post'])
        self.assertEqual(self.command('file-trials', sample())[1]['distinct'], 16)
        self.assertEqual(http('/api/review', query()), self.command('review', query())[1])
        http('/api/open-show', opening('tour'))
        ticket = http('/api/write-notice', notice('tour', 'observed'))
        http('/api/log-mark', signal('tour', 'clock', 4))
        with self.assertRaises(HTTPError) as blocked:
            http('/api/release', claim('tour', ticket, 'clock-4'))
        self.assertEqual(blocked.exception.code, 409)
        http('/api/log-mark', signal('tour', 'gate', 4))
        handoff = http('/api/release', claim('tour', ticket, 'gate-4'))
        self.assertEqual(handoff['commence_tick'], 4)
        self.assertEqual(self.command('pickup', {'order': 'tour'})[1]['receipt'], handoff)
        with self.assertRaises(HTTPError) as bad:
            http('/api/open-show', [])
        self.assertEqual(bad.exception.code, 400)

    def test_release_needs_the_witness_from_that_exact_show(self):
        for run in ('source', 'consumer'):
            self.booth.open_show(opening(run))
        self.booth.log_mark(signal('source', 'gate', 4, 'previous-edge'))
        new = self.booth.write_notice(notice('consumer', 'observed'))
        code, error = self.command('release', claim('consumer', new, 'previous-edge'))
        self.assertEqual(code, 1)
        self.assertIn('another showing', error['error'])
        self.assertEqual(self.booth.inventory({})['releases'], 0)
        self.assertEqual(self.booth.pickup({'order': 'consumer'})['state'], 'awaiting-mark')

    def test_live_replay_can_export_showing_with_its_receipt_evidence(self):
        demo(self.path)
        replay = self.booth.timeline({'run': 'drop-1'})
        self.assertEqual(replay['clock']['gate_tick'], 4)
        self.assertEqual(replay['last_clock_mark'], 8)
        info = self.booth.transcript({'run': 'drop-1'})
        self.assertEqual(len(info['cabinet_hash']), 64)
        receipt = info['filing']['receipts']['drop-1']
        self.assertEqual(receipt['evidence'], 'clock-8')
        self.assertEqual(info['filing']['marks'][receipt['evidence']]['beat'], 8)
        self.assertEqual(self.booth.cue({'run': 'drop-1', 'note': 'clock-8'})['accepts_notice_mode'], 'fixed')

    def test_benchmark_and_fuzz_exercise_reports(self):
        result = bench(120)
        self.assertEqual(result['items_per_run'], 120)
        self.assertEqual(result['loops'], 11)
        self.assertGreater(result['p95_ms'], 0)
        self.assertGreater(result['peak_bytes'], 0)
        self.assertEqual(fuzz(40, 8), fuzz(40, 8))
        self.assertEqual(fuzz(40, 8)['passed'], 8)
        with self.assertRaises(ValueError):
            fuzz(7, 0)
        with self.assertRaises(ValueError):
            bench(2401)

    def test_file_then_report_rehearsal_folio_and_schedule(self):
        self.booth.file_trials(sample())
        completed = self.booth.compare({'books': [query(), query('yellow')]})
        self.assertTrue(completed['comparison']['same_finished_distribution'])
        self.assertEqual(self.booth.inventory({})['rehearsals'], 16)
        folio = self.booth.folio({'attempt': 'blue-7'})
        self.assertEqual(folio['annotation']['capture']['duration'], 6)
        self.assertEqual(self.booth.evidence(query() | {'outcome': 'window'})['matches'], 3)
        self.booth.open_show(opening('first'))
        self.assertEqual(self.booth.attendant({'run': 'first'})['clock_controller'], 'main')
        self.assertEqual(self.booth.schedule({})['stage_board'][0]['active'], ['first'])

    def test_earlier_gate_and_same_clock_produce_distinct_actual_handoff_receipts(self):
        for mode, exchange_at in (('observed', 4), ('fixed', 8)):
            lane = opening(mode)
            self.booth.open_show(lane)
            docket = self.booth.write_notice(notice(mode, mode))
            self.assertEqual(self.booth.pickup({'order': mode})['digest'], docket['digest'])
            self.booth.log_mark(signal(mode, 'gate', 4))
            if mode == 'fixed':
                rejected, record = self.command('release', claim(mode, docket, 'gate-4'))
                self.assertEqual(rejected, 2)
                self.assertEqual(record['reason'], 'needs-clock')
                self.booth.log_mark(signal(mode, 'clock', 8))
            evidence = 'clock-8' if mode == 'fixed' else 'gate-4'
            status, result = self.command('release', claim(mode, docket, evidence))
            self.assertEqual(status, 0)
            self.assertEqual(result['commence_tick'], exchange_at)
            self.assertEqual(result['run'], mode)
            self.assertEqual(result['notice_digest'], docket['digest'])
        self.assertEqual(self.booth.inventory({})['sourcing']['released_from'], {'clock': 1, 'gate': 1})

    def test_mixed_valid_and_conflicting_upload_is_never_partially_filed(self):
        self.booth.file_trials(sample())
        old = self.booth.inventory({})
        anchor = sample()['sheets'][0]['entries'][0]
        new = anchor | {'attempt': 'ahead-0'}
        collision = anchor | {'ended': 10}
        code, error = self.command('file-trials', {'sheets': [{'board': 'blue', 'entries': [new, collision]}]})
        self.assertEqual(code, 1)
        self.assertIn('already differs', error['error'])
        self.assertEqual(self.booth.inventory({}), old)
        with self.assertRaisesRegex(ValueError, 'not filed'):
            self.booth.folio({'attempt': 'ahead-0'})
