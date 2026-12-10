from ..cabinet.service import Cabinet, cabinet_status, transcript
from ..crossings.service import compare, diagnose, evidence
from ..handoff.planning import plan_report
from ..handoff.service import auto_notice, claim, draft, find, inspect, queue
from ..marks.service import collect, cue_details, replay
from ..show.service import backstage, current, opening, program, stage_card
from ..trials.service import assess, folio_check
from ..trials.contracts import label, record


class Booth:
    def __init__(self, filename):
        self.cabinet = Cabinet(filename)
        self.access = {
            'file-trials': self.file_trials, 'review': self.review, 'evidence': self.evidence,
            'open-show': self.open_show, 'log-mark': self.log_mark, 'timeline': self.timeline,
            'write-notice': self.write_notice, 'pickup': self.pickup, 'release': self.release,
            'schedule': self.schedule, 'inventory': self.inventory, 'compare': self.compare,
            'folio': self.folio, 'attendant': self.attendant, 'cue': self.cue,
            'queue': self.queue, 'transcript': self.transcript,
            'plan-handoff': self.plan_handoff, 'auto-notice': self.auto_notice,
        }

    def execute(self, action, body):
        return self.access[action](record(body))

    def file_trials(self, body):
        with self.cabinet.edit() as sheet:
            additions, intake = assess(body, sheet.trials)
            sheet.trials.update((trial['attempt'], trial) for trial in additions)
        return intake

    def review(self, body):
        with self.cabinet.read() as sheet:
            return diagnose(body, sheet.trials.values())

    def evidence(self, body):
        with self.cabinet.read() as sheet:
            return evidence(body, sheet.trials.values())

    def open_show(self, body):
        run = label(body.get('run'), 'showing')
        with self.cabinet.edit() as sheet:
            raw = opening(body, sheet.shows.get(run))
            sheet.shows[raw['run']] = raw
            return backstage(showing(raw['run'], sheet))

    def log_mark(self, body):
        run = body.get('run')
        with self.cabinet.edit() as sheet:
            seat = showing(run, sheet)
            entry, fresh = collect(body, seat, sheet.marks.get(run, {}))
            if fresh:
                sheet.marks.setdefault(run, {})[entry['note']] = entry
            return {'mark': entry, 'fresh': fresh, **backstage(showing(run, sheet))}

    def timeline(self, body):
        with self.cabinet.read() as sheet:
            seat = showing(body.get('run'), sheet)
            return replay(body, seat, sheet.marks.get(seat.file.run, {})) | backstage(seat)

    def write_notice(self, body):
        with self.cabinet.edit() as sheet:
            seat = showing(body.get('run'), sheet)
            raw = draft(body, seat, sheet.notices)
            sheet.notices[raw['order']] = raw
            return inspect(raw, seat, sheet.receipts)

    def pickup(self, body):
        with self.cabinet.read() as sheet:
            raw = find(body.get('order'), sheet.notices)
            return inspect(raw, showing(raw['run'], sheet), sheet.receipts)

    def release(self, body):
        with self.cabinet.edit() as sheet:
            raw = find(body.get('order'), sheet.notices)
            result = claim(body, raw, showing(raw['run'], sheet), sheet.marks, sheet.receipts)
            sheet.receipts[raw['order']] = result
            return result

    def schedule(self, body):
        with self.cabinet.read() as sheet:
            return program(body, sheet.shows, sheet.marks)

    def inventory(self, body):
        with self.cabinet.read() as sheet:
            return cabinet_status(sheet)

    def compare(self, body):
        with self.cabinet.read() as sheet:
            return compare(body, sheet.trials.values())

    def folio(self, body):
        with self.cabinet.read() as sheet:
            return folio_check(body, sheet.trials)

    def attendant(self, body):
        with self.cabinet.read() as sheet:
            return stage_card(body, sheet.shows, sheet.marks)

    def cue(self, body):
        with self.cabinet.read() as sheet:
            return cue_details(body, sheet.marks)

    def queue(self, body):
        with self.cabinet.read() as sheet:
            return queue(body, sheet.notices, sheet.receipts, lambda run: showing(run, sheet))

    def transcript(self, body):
        with self.cabinet.read() as sheet:
            return transcript(sheet, body.get('run'))

    def plan_handoff(self, body):
        with self.cabinet.read() as sheet:
            return plan_report(body, sheet.trials.values())

    def auto_notice(self, body):
        with self.cabinet.edit() as sheet:
            seat = showing(body.get('run'), sheet)
            value, basis = auto_notice(body, seat, sheet.notices, sheet.trials.values())
            if basis['source'] == 'retest-plan':
                sheet.notices[value['order']] = value
            return {'notice': inspect(value, seat, sheet.receipts), 'plan_basis': basis}


def showing(run, sheet):
    return current(run, sheet.shows, sheet.marks)
