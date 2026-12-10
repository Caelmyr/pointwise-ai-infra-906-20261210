from collections import Counter, defaultdict


def inspect(trials):
    outcome_tables = defaultdict(Counter)
    baseline_offsets = defaultdict(set)
    run_length = Counter()
    earliest = None
    latest = None
    for trial in trials:
        envelope = outcome_tables[trial.group]
        envelope[trial.outcome] += 1
        if trial.began is None:
            continue
        baseline_offsets[trial.group].add(trial.began)
        run_length[trial.elapsed] += 1
        earliest = trial.began if earliest is None else min(earliest, trial.began)
        latest = trial.ended if latest is None else max(latest, trial.ended)
    return {'first_recorded_origin': earliest, 'last_recorded_exit': latest,
            'distinct_lengths': len(run_length), 'groups': [
                {'track': track, 'setting': setting, 'tally': dict(sorted(table.items())),
                 'observed_origins': sorted(baseline_offsets[(track, setting)])}
                for (track, setting), table in sorted(outcome_tables.items())]}


def locate_row(rows, attempt):
    for item in rows:
        if item['attempt'] == attempt:
            return item
    raise ValueError(f'rehearsal {attempt} is not filed')


def annotations(trial):
    began = trial.began is not None
    has_gate = trial.outcome == 'gate'
    return {'capture': {'origin': trial.began, 'exit': trial.ended, 'duration': trial.elapsed} if began else None,
            'operator_mark': 'optical-edge' if has_gate else 'window-closed' if began else 'no-run',
            'group': '/'.join(trial.group)}
