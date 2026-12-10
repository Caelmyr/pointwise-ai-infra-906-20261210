from dataclasses import dataclass, field


SECTIONS = ('trials', 'shows', 'marks', 'notices', 'receipts')


@dataclass(slots=True)
class Ledger:
    serial: int = 0
    trials: dict = field(default_factory=dict)
    shows: dict = field(default_factory=dict)
    marks: dict = field(default_factory=dict)
    notices: dict = field(default_factory=dict)
    receipts: dict = field(default_factory=dict)

    def document(self):
        return {'edition': self.serial, **{part: getattr(self, part) for part in SECTIONS}}


def decode(raw):
    if not isinstance(raw, dict) or set(raw) != {*SECTIONS, 'edition'}:
        raise ValueError('show cabinet has unexpected sections')
    if type(raw['edition']) is not int or raw['edition'] < 0:
        raise ValueError('show cabinet edition is invalid')
    if any(not isinstance(raw[section], dict) for section in SECTIONS):
        raise ValueError('show cabinet sections must be keyed')
    return Ledger(raw['edition'], **{part: raw[part] for part in SECTIONS})
