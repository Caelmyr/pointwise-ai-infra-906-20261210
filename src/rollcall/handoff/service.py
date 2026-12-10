from .contracts import CannotRelease, read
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
