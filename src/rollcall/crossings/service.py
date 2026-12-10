from collections import Counter

from .compare import align, omissions
from .contracts import query_ticks
from .summary import completion_windows, profile, spans, tabulate, timed
from ..trials.contracts import record
from ..trials.service import selection, stamp


def diagnose(body, rows):
    body = record(body)
    working = list(rows)
    group, trials = selection(body, working)
    marks = query_ticks(body)
    hist, outcomes, starts = tabulate(trials)
    selected = [entry for entry in working if (entry['track'], entry['setting']) == group]
    return {'track': group[0], 'setting': group[1], 'folio': stamp(selected), 'completed': profile(hist),
            'recorded': len(trials), 'window_ends': outcomes['window'], 'unstarted': outcomes['cancelled'],
            'started': sum(starts.values()), 'clock_starts': [{'origin': at, 'count': n} for at, n in sorted(starts.items())],
            'completed_clock_windows': completion_windows(hist, marks), 'requested_ticks': timed(hist, marks), 'graph_notes': omissions(selected)}


def evidence(body, rows):
    raw = record(body)
    group, trials = selection(raw, rows)
    limit = raw.get('limit', 100)
    if type(limit) is not int or not 1 <= limit <= 240:
        raise ValueError('rehearsal list limit must be 1..240')
    goal = raw.get('outcome')
    if goal not in (None, 'gate', 'window', 'cancelled'):
        raise ValueError('unknown rehearsal list filter')
    subset = [trial for trial in trials if goal is None or trial.outcome == goal]
    tally = Counter(trial.outcome for trial in trials)
    return {'track': group[0], 'setting': group[1], 'folio_count': len(trials), 'matches': len(subset),
            'limited': len(subset) > limit, 'outcomes': dict(sorted(tally.items())), 'intervals': list(spans(subset, limit))}


def compare(body, rows):
    books = record(body).get('books')
    if not isinstance(books, list) or not 2 <= len(books) <= 12:
        raise ValueError('comparison needs 2..12 rehearsal books')
    archive = list(rows)
    reviews = [diagnose(item, archive) for item in books]
    pairings = {(item['track'], item['setting']) for item in reviews}
    if len(pairings) != len(reviews):
        raise ValueError('comparison must select distinct rehearsal books')
    return {'comparison': align(reviews), 'reviewed': reviews}
