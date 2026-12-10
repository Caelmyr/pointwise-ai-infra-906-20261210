from collections import Counter


def custodian(seat, marks):
    witnesses = Counter(mark['source'] for mark in marks)
    return {'clock_controller': seat.file.stage, 'optical_attendant': seat.file.attendant,
            'activity': [{'source': source, 'count': count} for source, count in sorted(witnesses.items())],
            'handoff_clock': {'deadline': seat.file.deadline, 'elapsed': seat.elapsed, 'stopped': not seat.open}}


def display(agenda):
    counters = {}
    for item in agenda:
        room = item['show']['stage']
        cues = counters.setdefault(room, {'stage': room, 'active': [], 'stopped': [], 'gates_seen': 0})
        clock = item['clock']
        section = 'stopped' if clock['halt_tick'] is not None else 'active'
        cues[section].append(item['show']['run'])
        cues['gates_seen'] += clock['gate_tick'] is not None
    return [counters[name] for name in sorted(counters)]


def marks_after(rows, beat):
    return [{'note': entry['note'], 'beat': entry['beat'], 'kind': entry['kind']}
            for entry in sorted(rows, key=lambda row: (row['beat'], row['note'])) if entry['beat'] >= beat]


def shift_board(agenda):
    attendants = {}
    for item in agenda:
        card = item['show']
        state = item['clock']['state']
        operator = attendants.setdefault(card['attendant'], {'active': [], 'stopped': [], 'observed': []})
        if state == 'stopped':
            operator['stopped'].append(card['run'])
        else:
            operator['active'].append(card['run'])
        if item['clock']['gate_tick'] is not None:
            operator['observed'].append(card['run'])
    return [{'attendant': key, **operator} for key, operator in sorted(attendants.items())]


def marks_for_stage(seat):
    tags = ['clock', 'halt'] if seat.open else []
    observer = ['gate'] if seat.open and seat.gate is None else []
    return {'stage_types': tags, 'observer_types': observer, 'show_attendant': seat.file.attendant}
