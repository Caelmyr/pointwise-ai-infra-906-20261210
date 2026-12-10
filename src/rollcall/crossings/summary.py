from collections import Counter

from .contracts import Hist


def tabulate(trials):
    passed = Hist({})
    outcomes = Counter()
    starts = Counter()
    for reading in trials:
        outcomes[reading.outcome] += 1
        if reading.began is not None:
            starts[reading.began] += 1
        if reading.outcome == 'gate':
            passed.include(reading.elapsed)
    return passed, outcomes, starts


def timed(hist, marks):
    frames = []
    for beat in marks:
        reached = hist.count_at(beat)
        frames.append({'tick': beat, 'gate_seen_by_tick': reached,
                       'of_finished': {'covered': reached, 'recorded': hist.total} if hist.total else None})
    return frames


def profile(hist):
    times = [{'tick': duration, 'count': amount} for duration, amount in sorted(hist.frequencies.items())]
    if hist.total == 0:
        return {'state': 'no-crossings', 'reported': 0, 'mean': None, 'p50': None, 'p90': None,
                'first': None, 'last': None, 'times': times, 'absolute_deviation': None}
    center = hist.quantile(1, 2)
    dispersion = Hist({})
    for duration, count in hist.frequencies.items():
        for _ in range(count):
            dispersion.include(abs(duration - center))
    return {'state': 'finished-crossings', 'reported': hist.total, 'mean': hist.ticks / hist.total,
            'p50': center, 'p90': hist.quantile(9, 10), 'first': hist.low, 'last': hist.high,
            'times': times, 'absolute_deviation': dispersion.quantile(1, 2)}


def spans(trials, limit):
    # The original bench ledger lists exact capture intervals for the technician.
    for case in trials[:limit]:
        yield {'attempt': case.attempt, 'outcome': case.outcome, 'began': case.began, 'ended': case.ended}


def completion_windows(hist, marks):
    windows = []
    previous_beat = 0
    previous_count = 0
    for beat in marks:
        seen = hist.count_at(beat)
        windows.append({'after': previous_beat, 'through': beat,
                        'finished_crossings': seen - previous_count})
        previous_beat, previous_count = beat, seen
    return windows
