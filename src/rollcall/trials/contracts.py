from dataclasses import dataclass
import re


TOKEN = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,39}\Z')
OUTCOMES = ('gate', 'window', 'cancelled')
LAST_TICK = 3600


def label(value, name):
    if not isinstance(value, str) or TOKEN.fullmatch(value) is None:
        raise ValueError(f'{name} needs a clock-safe label')
    return value


def tick(value, name='tick', minimum=0):
    if type(value) is not int or not minimum <= value <= LAST_TICK:
        raise ValueError(f'{name} must be an integer in {minimum}..{LAST_TICK}')
    return value


def record(raw):
    if not isinstance(raw, dict):
        raise ValueError('expected an object')
    return raw


@dataclass(frozen=True, slots=True)
class Trial:
    attempt: str
    track: str
    setting: str
    outcome: str
    began: int | None
    ended: int | None

    @property
    def elapsed(self):
        return self.ended - self.began if self.began is not None else None

    @property
    def group(self):
        return self.track, self.setting


def decode(raw):
    row = record(raw)
    name = label(row.get('attempt'), 'attempt')
    track = label(row.get('track'), 'track')
    setting = label(row.get('setting'), 'running setting')
    outcome = row.get('outcome')
    if outcome not in OUTCOMES:
        raise ValueError('unknown rehearsal outcome')
    begin, end = row.get('began'), row.get('ended')
    if outcome == 'cancelled':
        if begin is not None or end is not None:
            raise ValueError('an unstarted rehearsal has no ticks')
    else:
        begin = tick(begin, 'first observed tick')
        end = tick(end, 'last observed tick', begin + (outcome == 'gate'))
    return Trial(name, track, setting, outcome, begin, end)
