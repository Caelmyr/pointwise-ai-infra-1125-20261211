"""Domain validation and a local transactional workshop journal."""
from contextlib import contextmanager
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3


class Stop(ValueError):
    """The operation was rejected by a workshop contract."""


def name(value):
    if not isinstance(value,str) or re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}',value) is None:
        raise Stop('expected a workshop label')
    return value


def schema(row,*keys):
    if not isinstance(row,dict) or set(row)!=set(keys):
        raise Stop('record requires ' + ', '.join(keys))
    return row


def count(value, first=0, last=4096):
    if type(value) is not int or not first<=value<=last:
        raise Stop(f'expected an integer in {first}..{last}')
    return value


def group(raw, limit=4096):
    if not isinstance(raw,list) or len(raw)>limit:
        raise Stop('expected a bounded array')
    return raw


def number(value, *, derived=False):
    if type(value) is int and -10**6<=value<=10**6:
        return Fraction(value)
    n = 4000 if derived else 16
    if not isinstance(value,str) or re.fullmatch(rf'-?[0-9]{{1,{n}}}(?:/[0-9]{{1,{n}}})?',value) is None:
        raise Stop('expected an exact rational value')
    try:
        exact = Fraction(value)
    except ZeroDivisionError as problem:
        raise Stop('denominator may not be zero') from problem
    if not derived and (abs(exact)>10**6 or exact.denominator>1000):
        raise Stop('value exceeds instrument precision')
    return exact


def encode(raw):
    return json.dumps(raw,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def seal(raw):
    return sha256(encode(raw).encode()).hexdigest()


def document(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (ValueError,OSError) as problem:
        raise Stop('unable to read input document') from problem


DDL = '''
CREATE TABLE IF NOT EXISTS cabinet(folder TEXT, edition TEXT, label TEXT, body TEXT,
 PRIMARY KEY(folder,edition,label));
CREATE TABLE IF NOT EXISTS machines(edition TEXT PRIMARY KEY, pos INTEGER NOT NULL, last TEXT NOT NULL,
   product_last TEXT NOT NULL, blanks INTEGER NOT NULL, entered INTEGER NOT NULL, pulse INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS actions(ordinal INTEGER PRIMARY KEY, edition TEXT, ticket TEXT, binding TEXT,
   receipt TEXT NOT NULL, UNIQUE(edition,ticket));
PRAGMA user_version=1;
'''


class Store:
    def __init__(self, location):
        self.path = Path(location)/'relief.sqlite'

    @contextmanager
    def connect(self, writing=False):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db = sqlite3.connect(self.path,timeout=5)
        try:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0:
                db.executescript(DDL)
            elif version!=1:
                raise Stop('unknown workshop journal version')
            if writing:
                db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def lookup(db, folder, edition, label):
        row = db.execute('SELECT body FROM cabinet WHERE folder=? AND edition=? AND label=?',
                         (folder,edition,label)).fetchone()
        return json.loads(row[0]) if row else None

    @classmethod
    def read(cls, db, folder, edition, label):
        item = cls.lookup(db,folder,edition,label)
        if item is None:
            raise Stop(f'{folder} record not found for {label}')
        return item

    @classmethod
    def put(cls, db, folder, edition, label, value):
        prior = cls.lookup(db,folder,edition,label)
        if prior is not None:
            if prior != value:
                raise Stop('document identity has different content')
            return False
        db.execute('INSERT INTO cabinet VALUES (?,?,?,?)',(folder,edition,label,encode(value)))
        return True

    @staticmethod
    def folder(db, folder, edition):
        return [json.loads(row[0]) for row in db.execute(
            'SELECT body FROM cabinet WHERE folder=? AND edition=? ORDER BY label',(folder,edition))]
