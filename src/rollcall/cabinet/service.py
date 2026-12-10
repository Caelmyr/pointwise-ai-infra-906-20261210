from contextlib import contextmanager
from pathlib import Path

from .paper import lock, readout, rewrite
from .survey import accounting, filed_sources, fingerprint, verify_links
from ..trials.contracts import label


class Cabinet:
    def __init__(self, filename):
        self.paper = Path(filename).resolve()
        self.latch = self.paper.with_name(self.paper.name + '.latch')

    @contextmanager
    def read(self):
        with lock(self.latch, False):
            yield readout(self.paper)

    @contextmanager
    def edit(self):
        with lock(self.latch, True):
            sheet = readout(self.paper)
            # A show log only acquires an edition when a document is added.
            opening = folios(sheet)
            yield sheet
            if opening != folios(sheet):
                sheet.serial += 1
                rewrite(self.paper, sheet)


def folios(sheet):
    return len(sheet.trials), len(sheet.shows), sum(map(len, sheet.marks.values())), len(sheet.notices), len(sheet.receipts)


def index(sheet):
    attempts, shows, signals, written, receipts = folios(sheet)
    return {'edition': sheet.serial, 'rehearsals': attempts, 'showings': shows,
            'witness_records': signals, 'notices': written, 'releases': receipts}


def transcript(sheet, run):
    name = label(run, 'showing')
    if name not in sheet.shows:
        raise ValueError(f'no showing {name}')
    hash_value, file = fingerprint(sheet, name)
    return {'run': name, 'cabinet_hash': hash_value, 'edition': sheet.serial, 'filing': file}


def cabinet_status(sheet):
    complaints = verify_links(sheet)
    return index(sheet) | {'showing_records': accounting(sheet), 'orphaned_records': complaints,
                           'complete_filing': not complaints, 'sourcing': filed_sources(sheet)}
