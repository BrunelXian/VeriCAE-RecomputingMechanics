"""Value comparison used by the local long-run controller."""
import hashlib
from pathlib import Path
from .hatchery import canonical

ROOT=Path(__file__).resolve().parents[1]


def stable(d):
    if isinstance(d,dict):
        d={k:v for k,v in d.items() if k not in ('cpu_s','cpu')}
    return hashlib.sha256(canonical(d).encode('utf8')).hexdigest()
