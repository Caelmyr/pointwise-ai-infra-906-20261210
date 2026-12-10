from .contracts import Showing, card


OPERATIONS = ('clock', 'gate', 'halt')


def chronology(seat, marks):
    latest = max(marks, key=lambda item: item['beat'], default=None)
    clock = latest['beat'] if latest else 0
    gates = [item['beat'] for item in marks if item['kind'] == 'gate']
    stops = [item['beat'] for item in marks if item['kind'] == 'halt']
    return Showing(card(seat), clock=clock, gate=min(gates, default=None), halted=min(stops, default=None), notes=len(marks))


def advance(seat, evidence):
    if not seat.open:
        raise ValueError('showing stopped and cannot accept fresh marks')
    if evidence['kind'] not in OPERATIONS:
        raise ValueError('unknown showing mark')
    clock = evidence['beat']
    if not seat.clock <= clock <= seat.file.deadline:
        raise ValueError('mark falls outside the showing clock')
    if evidence['kind'] == 'gate' and (seat.gate is not None or clock == 0):
        raise ValueError('gate has already been observed or showing has not moved')
    return evidence


def clock_sheet(seat):
    if seat.halted is not None:
        status = 'stopped'
    elif seat.gate is not None:
        status = 'gate-seen'
    elif seat.clock == seat.file.deadline:
        status = 'at-deadline'
    else:
        status = 'running'
    remaining = max(0, seat.file.deadline - seat.clock)
    return {'state': status, 'last_tick': seat.clock, 'gate_tick': seat.gate, 'halt_tick': seat.halted,
            'remaining_ticks': remaining if seat.open else 0, 'recorded_marks': seat.notes}
