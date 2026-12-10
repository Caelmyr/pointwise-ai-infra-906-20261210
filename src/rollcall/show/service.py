from collections import Counter

from .contracts import card
from .cue_sheet import advance, chronology, clock_sheet
from .timetable import custodian, display, marks_after, marks_for_stage, shift_board
from ..trials.contracts import label, record


def opening(body, existing):
    show = card(body)
    wanted = show.document()
    if existing is not None and existing != wanted:
        raise ValueError('run label already opened for a different showing')
    return wanted


def current(run, register, journal):
    label(run, 'showing')
    if run not in register:
        raise ValueError(f'no showing {run}')
    return chronology(register[run], journal.get(run, {}).values())


def mark_now(seat, evidence):
    return advance(seat, evidence)


def backstage(seat):
    return {'show': seat.file.document(), 'clock': clock_sheet(seat)}


def program(body, starts, marks):
    args = record(body)
    stage = args.get('stage')
    if stage is not None:
        label(stage, 'stage')
    listing = []
    totals = Counter()
    for identifier, show in sorted(starts.items()):
        if stage is not None and show['stage'] != stage:
            continue
        entry = backstage(current(identifier, starts, marks))
        totals[entry['clock']['state']] += 1
        listing.append(entry)
    return {'stage': stage, 'counts': dict(sorted(totals.items())), 'showings': listing, 'stage_board': display(listing), 'shift_board': shift_board(listing)}


def stage_card(body, timetable, journal):
    query = record(body)
    seat = current(query.get('run'), timetable, journal)
    raw_marks = list(journal.get(seat.file.run, {}).values())
    checklist = custodian(seat, raw_marks)
    countdown = seat.file.deadline - seat.clock
    return backstage(seat) | checklist | {'ticks_to_deadline': countdown if seat.open else 0,
                                         'on_current_tick': marks_after(raw_marks, seat.clock), 'marking_roles': marks_for_stage(seat)}
