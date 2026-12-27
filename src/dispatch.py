"""Host-bridged dispatch. A ticket is data, never an executable command."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import re


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='milliseconds')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def read_numeric(path):
    """Operator-supplied JSON must survive our decimal → float → decimal representation.

    Whitespace, trailing zeros and exponent spelling are not significant. Never use
    this to rewrite a historic delivery, whose original bytes are evidence.
    """
    return parse_numeric(Path(path).read_text(encoding='utf-8-sig'))


def parse_numeric(text):
    from decimal import Decimal
    from math import isfinite
    def number(token):
        parsed=float(token)
        if not isfinite(parsed) or Decimal(token)!=Decimal(str(parsed)):
            raise ValueError('would lose decimal precision in '+token+'; supply a representable decimal value')
        return parsed
    def obj(pairs):
        record={}
        for key,value in pairs:
            if key in record:
                raise ValueError('duplicate JSON key: '+key)
            record[key]=value
        return record
    return json.loads(text,parse_float=number,parse_constant=number,object_pairs_hook=obj)


def identifier(name):
    if not isinstance(name, str) or not re.fullmatch('[A-Za-z0-9][a-zA-Z0-9_-]{0,59}', name):
        raise ValueError('invalid id')
    if Path(name).is_reserved():
        raise ValueError('reserved id')
    return name


def ticket(paper, run, claim, task, attempt, objective, inputs, depends, folder, budget, accept, stop):
    return dict(paper=identifier(paper), run=identifier(run), claim=identifier(claim),
                task=identifier(task), attempt=attempt, instance='z-'+uuid4().hex,
                created=now(), objective=objective, inputs=inputs, depends=depends,
                write_scope=Path(folder).as_posix(), budget=budget, accept=accept,
                stop=stop, role='Zergling', delegation=False)
