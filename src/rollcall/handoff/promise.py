from .contracts import CannotRelease


def qualify(promise, seat):
    if not seat.open:
        raise CannotRelease('this showing stopped', 'show-stopped')
    if promise.mode == 'fixed' and not seat.clock <= promise.due <= seat.file.deadline:
        raise ValueError('fixed handoff falls outside remaining ticks')
    if promise.mode == 'observed' and promise.observer != seat.file.attendant:
        raise ValueError('notice names an observer away from the gate')


def material(notice):
    if notice.mode == 'fixed':
        return {'calendar_tick': notice.due, 'standby_observer': None, 'accepts': 'clock'}
    return {'calendar_tick': None, 'standby_observer': notice.observer, 'accepts': 'gate'}


def transfer(promise, seat, evidence):
    if not seat.open:
        raise CannotRelease('this showing stopped', 'show-stopped')
    if evidence['run'] != promise.run:
        raise CannotRelease('this witness is for another showing', 'foreign-witness')
    if promise.mode == 'fixed':
        if evidence['kind'] != 'clock' or evidence['beat'] < promise.due:
            raise CannotRelease('fixed notice is waiting for its clock mark', 'needs-clock')
    elif evidence['kind'] != 'gate' or evidence['source'] != promise.observer:
        raise CannotRelease('notice is waiting for the assigned observer', 'needs-gate')
    return {'order': promise.order, 'run': promise.run, 'tour': promise.tour,
            'commence_tick': evidence['beat'], 'mode': promise.mode, 'evidence': evidence['note'],
            'evidence_type': evidence['kind'], 'notice_digest': promise.digest}
