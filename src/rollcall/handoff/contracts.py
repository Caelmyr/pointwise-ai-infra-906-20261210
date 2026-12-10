from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from ..trials.contracts import label, record, tick


class CannotRelease(ValueError):
    def __init__(self, explanation, code):
        self.code = code
        super().__init__(explanation)


@dataclass(frozen=True, slots=True)
class Notice:
    order: str
    run: str
    tour: str
    mode: str
    due: int | None
    observer: str | None

    def exposure(self):
        return asdict(self)

    @property
    def digest(self):
        data = json.dumps(self.exposure(), separators=(',', ':'), sort_keys=True).encode('ascii')
        return sha256(data).hexdigest()


def read(raw):
    raw = record(raw)
    run = label(raw.get('run'), 'showing')
    order = label(raw.get('order'), 'notice number')
    group = label(raw.get('tour'), 'next tour group')
    mode = raw.get('mode')
    due = raw.get('due')
    observer = raw.get('observer')
    if mode == 'fixed':
        due = tick(due, 'fixed tick', 1)
        if observer is not None:
            raise ValueError('fixed notice needs no observer')
    elif mode == 'observed':
        if due is not None:
            raise ValueError('observation notice has no fixed time')
        observer = label(observer, 'optical observer')
    else:
        raise ValueError('notice mode must be fixed or observed')
    return Notice(order, run, group, mode, due, observer)
