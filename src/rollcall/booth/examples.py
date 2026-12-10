import random
from time import perf_counter_ns
import tracemalloc

from ..crossings.service import diagnose
from ..trials.service import assess
from .service import Booth


def sample():
    tracks = []
    gates = [3, 4, 5, 8, 8]
    for track, windows in [('blue', [2, 2, 6]), ('yellow', [9, 9, 9])]:
        scores = [*zip(gates, ['gate'] * len(gates)), *zip(windows, ['window'] * len(windows))]
        rows = [{'attempt': f'{track}-{i}', 'track': track, 'setting': 'tour', 'outcome': kind,
                 'began': 0, 'ended': duration} for i, (duration, kind) in enumerate(scores)]
        tracks.append({'board': track, 'entries': rows})
    return {'sheets': tracks}


def query(track='blue'):
    return {'track': track, 'setting': 'tour', 'ticks': [2, 3, 4, 5, 6, 8, 9]}


def opening(run='drop-1', track='blue'):
    return {'run': run, 'track': track, 'setting': 'tour', 'attendant': 'optical',
            'stage': 'main', 'deadline': 20}


def signal(run, kind, beat, name=None):
    cue = {'run': run, 'kind': kind, 'beat': beat, 'note': name or f'{kind}-{beat}',
           'source': 'optical' if kind == 'gate' else 'main'}
    if kind == 'halt':
        cue['reason'] = 'guide-stop'
    return cue


def notice(run, mode, order=None):
    return {'run': run, 'order': order or run, 'tour': 'next-group', 'mode': mode,
            'due': 8 if mode == 'fixed' else None, 'observer': 'optical' if mode == 'observed' else None}


def claim(order, entry, note):
    return {'order': order, 'digest': entry['digest'], 'evidence': note}


def demo(path):
    booth = Booth(path)
    prepared = booth.file_trials(sample())
    blue, yellow = (booth.review(query(track)) for track in ('blue', 'yellow'))
    shown = opening()
    booth.open_show(shown)
    proposed = notice(shown['run'], 'fixed')
    pickup = booth.write_notice(proposed)
    booth.log_mark(signal(shown['run'], 'gate', 4))
    booth.log_mark(signal(shown['run'], 'clock', 8))
    request = claim(proposed['order'], pickup, 'clock-8')
    receipt = booth.release(request)
    return {'prepared': prepared, 'blue': blue, 'yellow': yellow, 'receipt': receipt,
            'reopened': Booth(path).pickup({'order': proposed['order']}), 'release_body': request}


def scale_cases(size):
    return [{'attempt': f'q{i}', 'track': 'blue', 'setting': 'tour', 'outcome': 'gate' if i % 3 else 'window',
             'began': i % 5, 'ended': i % 5 + 1 + i % 29} for i in range(size)]


def batch(rows, width):
    return {'sheets': [{'board': 'blue', 'entries': rows[i:i + width]} for i in range(0, len(rows), width)]}


def bench(size):
    if not 1 <= size <= 2400:
        raise ValueError('bench needs 1..2400 readings')
    ledger = batch(scale_cases(size), 20)
    readings = []
    tracemalloc.start()
    try:
        for _ in range(11):
            start = perf_counter_ns()
            rows, _ = assess(ledger, {})
            result = diagnose(query(), rows)
            readings.append((perf_counter_ns() - start) / 1_000_000)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {'items_per_run': result['recorded'], 'p95_ms': sorted(readings)[-1], 'peak_bytes': peak, 'loops': len(readings)}


def fuzz(seed, rounds):
    if not 1 <= rounds <= 1000:
        raise ValueError('fuzz needs 1..1000 batches')
    rng = random.Random(seed)
    for sample_no in range(rounds):
        rows = scale_cases(rng.randrange(8, 70))
        expected, profile = assess(batch(rows, 20), {})
        augmented = [*rows, *rng.sample(rows, 3)]
        rng.shuffle(augmented)
        actual, changes = assess(batch(augmented, rng.randrange(2, 10)), {})
        if changes['duplicate'] != 3 or changes['folio'] != profile['folio']:
            raise AssertionError(f'folio changed in sample {sample_no}')
        if diagnose(query(), expected) != diagnose(query(), actual):
            raise AssertionError(f'crossing report changed in sample {sample_no}')
    return {'seed': seed, 'rounds': rounds, 'passed': rounds, 'ok': True}
