"""Audit a previously displayed midpoint against its rational enclosure."""
from decimal import Decimal
from fractions import Fraction as Q
from .ledger import require
from .display import estimate


def csv_record(row):
    return {k:str(v) if v is not None else '' for k,v in row.items()}


def describe(pair,legacy):
    d=estimate(pair)
    mid=sum(pair)/2
    require(legacy==f'{float(mid):.16g}','old midpoint formatting differs')
    return dict(lo=str(pair[0]),hi=str(pair[1]),midpoint=str(mid),binary=str(Decimal.from_float(float(mid))),
                original=legacy,nearest=d['nearest'],mid_changed=Q(legacy)!=Q(d['nearest']),
                known_16=d['certain'],corrected=d['text'],places=d['places'])
