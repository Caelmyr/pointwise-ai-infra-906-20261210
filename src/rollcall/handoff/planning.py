from collections import Counter

from ..crossings.contracts import query_ticks
from ..trials.contracts import decode, label, record, tick
from ..trials.service import stamp

# A fixed handoff needs at least three quarters of the evidence decided by the
# tick to be actual gate crossings, and at least two retests still observable.
GATE_NUMERATOR = 3
GATE_DENOMINATOR = 4
MIN_OBSERVABLE = 2


def group_trials(rows, track, setting):
    wanted = [row for row in rows if (row['track'], row['setting']) == (track, setting)]
    started = sorted((decode(row) for row in wanted if row['began'] is not None),
                     key=lambda trial: trial.attempt)
    return wanted, started


def readiness(trials, at):
    """Evidence actually observable by relative tick ``at`` for one track/setting.

    Gate and window records ending exactly on the tick stay observable on that
    tick: a stopwatch closing on the beat still leaves the same-beat gate visible.
    Retests that have not ended by the tick have no observed result yet and are
    reported as unobserved instead of being guessed.
    """
    gate_basis, stopped_basis, observable = [], [], []
    for trial in trials:
        length = trial.elapsed
        if length >= at:
            observable.append(trial.attempt)
        if length <= at:
            if trial.outcome == 'gate':
                gate_basis.append(trial.attempt)
            elif trial.outcome == 'window':
                stopped_basis.append(trial.attempt)
    decided = len(gate_basis) + len(stopped_basis)
    enough_gates = decided > 0 and GATE_DENOMINATOR * len(gate_basis) >= GATE_NUMERATOR * decided
    two_observable = len(observable) >= MIN_OBSERVABLE
    return {'tick': at, 'observable_now': sorted(observable),
            'gate_basis': sorted(gate_basis), 'stopped_basis': sorted(stopped_basis),
            'still_unobserved': len(trials) - decided, 'decided_evidence': decided,
            'gate_share': {'numerator': len(gate_basis), 'denominator': decided},
            'meets_three_quarters': enough_gates, 'two_observable': two_observable,
            'fixed_ready': enough_gates and two_observable}


def plan_report(body, rows):
    raw = record(body)
    track = label(raw.get('track'), 'track')
    setting = label(raw.get('setting'), 'running setting')
    wanted, started = group_trials(rows, track, setting)
    requested = query_ticks(raw)
    endpoints = sorted({trial.elapsed for trial in started})
    frames = [readiness(started, at) for at in sorted(set(requested) | set(endpoints))]
    tally = Counter(trial.outcome for trial in started)
    return {'track': track, 'setting': setting, 'folio': stamp(wanted),
            'filed': len(wanted), 'started': len(started), 'unstarted': len(wanted) - len(started),
            'outcomes': dict(sorted(tally.items())), 'frames': frames,
            'fixed_ready_ticks': [frame['tick'] for frame in frames if frame['fixed_ready']]}


def choose(trials, earliest, deadline, preferred):
    """Pick the applicable commitment from retest evidence and the live clock."""
    if preferred is not None:
        tick(preferred, 'preferred fixed tick', 1)
        if not earliest <= preferred <= deadline:
            raise ValueError('preferred tick falls outside the remaining showing clock')
        frame = readiness(trials, preferred)
        if frame['fixed_ready']:
            return 'fixed', preferred, frame
        return 'observed', None, frame
    for at in sorted({trial.elapsed for trial in trials}):
        if at < earliest or at > deadline:
            continue
        frame = readiness(trials, at)
        if frame['fixed_ready']:
            return 'fixed', at, frame
    return 'observed', None, None
