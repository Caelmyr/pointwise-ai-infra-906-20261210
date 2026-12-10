from collections import defaultdict
from dataclasses import asdict

from .contracts import decode, label, record


def sheets(body):
    pages = record(body).get('sheets')
    if not isinstance(pages, list) or not 1 <= len(pages) <= 150:
        raise ValueError('expected 1..150 rehearsal sheets')
    count = 0
    indices = defaultdict(set)
    captured = {}
    for page in pages:
        page = record(page)
        board = label(page.get('board'), 'rehearsal board')
        rows = page.get('entries')
        if not isinstance(rows, list):
            raise ValueError('sheet needs an entries array')
        count += len(rows)
        if count > 2400:
            raise ValueError('too many marks in one upload')
        for raw in rows:
            trial = decode(raw)
            earlier = captured.setdefault(trial.attempt, trial)
            if trial != earlier:
                raise ValueError(f'inconsistent rehearsal {trial.attempt}')
            indices[board].add(trial.attempt)
    if not captured:
        raise ValueError('no rehearsal observations to file')
    ordered = sorted(captured.values(), key=lambda trial: trial.attempt)
    return [asdict(trial) for trial in ordered], {'sheets': len(pages), 'read': count,
           'distinct': len(ordered), 'duplicate': count - len(ordered),
           'boards': {name: sorted(ids) for name, ids in sorted(indices.items())}}


def amend(on_file, submitted):
    changed = []
    for trial in submitted:
        earlier = on_file.get(trial['attempt'])
        if earlier is None:
            changed.append(trial)
        elif earlier != trial:
            raise ValueError(f'approved rehearsal already differs for {trial["attempt"]}')
    return changed
