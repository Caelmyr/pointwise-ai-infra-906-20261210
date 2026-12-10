from .contracts import CannotRelease, read
from .planning import choose, group_trials
from .promise import material, qualify, transfer
from .queue import divide, relay_card
from ..marks.service import witness
from ..trials.contracts import label, record


def inspect(raw, seat, receipts):
    promise = read(raw)
    found = receipts.get(promise.order)
    if found is not None:
        state = 'released'
    elif seat.open:
        state = 'awaiting-mark'
    else:
        state = 'withdrawn'
    return {'notice': promise.exposure(), 'digest': promise.digest, 'dispatch': material(promise),
            'state': state, 'receipt': found, 'halt_tick': seat.halted, 'relay': relay_card(promise, found)}


def draft(body, seat, written):
    promise = read(body)
    value = promise.exposure()
    old = written.get(promise.order)
    if old is None:
        qualify(promise, seat)
    elif old != value:
        raise ValueError('notice number already binds a different commitment')
    return value


def find(order, written):
    key = label(order, 'notice number')
    if key not in written:
        raise ValueError(f'no notice numbered {key}')
    return written[key]


def claim(body, raw, seat, marks, receipts):
    request = record(body)
    promise = read(raw)
    ref = label(request.get('evidence'), 'witness')
    if request.get('digest') != promise.digest:
        raise ValueError('claim does not match the collected notice')
    previous = receipts.get(promise.order)
    if previous is not None:
        if ref != previous['evidence']:
            raise CannotRelease('order already released with another witness', 'released')
        return previous
    if not seat.open:
        raise CannotRelease('this showing stopped', 'show-stopped')
    return transfer(promise, seat, witness(promise.run, ref, marks))


def queue(body, written, receipts, read_show):
    query = record(body)
    tour = query.get('tour')
    if tour is not None:
        label(tour, 'next tour group')
    reviews = [inspect(item, read_show(item['run']), receipts) for item in written.values()
               if tour is None or item['tour'] == tour]
    return {'tour': tour, 'selected_notices': len(reviews), 'board': divide(reviews)}


def auto_notice(body, seat, written, on_file):
    """Issue the commitment supported by retest evidence, keeping the manual door."""
    request = record(body)
    order = label(request.get('order'), 'notice number')
    tour = label(request.get('tour'), 'next tour group')
    old = written.get(order)
    if old is not None:
        return old, {'source': 'reused', 'mode': old['mode'], 'fixed_ready': old['mode'] == 'fixed'}
    _, trials = group_trials(on_file, seat.file.track, seat.file.setting)
    preferred = request.get('due')
    mode, due, basis = choose(trials, seat.clock, seat.file.deadline, preferred)
    proposal = {'order': order, 'run': seat.file.run, 'tour': tour, 'mode': mode,
                'due': due, 'observer': seat.file.attendant if mode == 'observed' else None}
    promise = read(proposal)
    qualify(promise, seat)
    return proposal, {'source': 'retest-plan', 'mode': mode,
                      'preferred_due': preferred, 'fixed_ready': basis is not None and basis['fixed_ready']}
