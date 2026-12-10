from .board import board, mark_witness, qualified
from .contracts import read
from .sequence import during, lap_desk, prior_marks, segments, source_register
from ..show.service import mark_now
from ..trials.contracts import label, record, tick


def collect(body, seat, marks):
    cue = read(body)
    qualified(seat.file, cue)
    raw = cue.describe()
    already = marks.get(cue.note)
    if already is not None:
        if already != raw:
            raise ValueError('mark label already names different evidence')
        return already, False
    return mark_now(seat, raw), True


def witness(run, reference, messages):
    return mark_witness(run, label(reference, 'witness'), messages)


def replay(body, seat, marks):
    filters = record(body)
    start = tick(filters.get('since', 0), 'first mark tick')
    finish = tick(filters.get('until', 3600), 'last mark tick', start)
    covers = board(seat.file.run, marks.values())
    source = filters.get('source')
    if source is not None:
        label(source, 'mark source')
    keep, omitted = during(covers['marks'], start, finish, source)
    notices = [{'beat': entry['beat'], 'note': entry['note'], 'from_booth': entry['source']}
               for entry in keep if entry['kind'] == 'gate']
    return covers | {'marks': keep, 'matching': len(keep), 'gate_witnesses': notices,
                     'segment': {'start': start, 'finish': finish, 'source': source}, 'chronology': envelope(keep),
                     'excluded_sources': omitted, 'ticks': segments(keep), 'coverage': lap_desk(keep), 'observing_booths': source_register(keep)}


def envelope(marks):
    if not marks:
        return {'opening_mark': None, 'closing_mark': None, 'elapsed_between_marks': None}
    first, last = marks[0], marks[-1]
    return {'opening_mark': first['note'], 'closing_mark': last['note'],
            'elapsed_between_marks': last['beat'] - first['beat']}


def cue_details(body, marks):
    raw = record(body)
    run = label(raw.get('run'), 'showing')
    payload = witness(run, raw.get('note'), marks)
    siblings = {key: item for key, item in marks.get(run, {}).items() if item['beat'] == payload['beat']}
    return {'cue': payload, 'same_tick': sorted(set(siblings) - {payload['note']}),
            'adjacent_ticks': prior_marks(marks.get(run, {}).values(), payload),
            'accepts_notice_mode': 'observed' if payload['kind'] == 'gate' else
            'fixed' if payload['kind'] == 'clock' else None}
