"""Fixed local numerical validators. A ticket can name a rule, never provide code."""
from .ledger import require

ADAPTIVE='adaptive_v1'
ORIGIN='origin_v1'
RULES=frozenset({ADAPTIVE,ORIGIN,'field_v1'})


def verify(h,t,delivery):
    name=t['receipt_check']
    if name=='field_v1':
        from . import field_intake
        return field_intake.verify(h,t,delivery)
    require(name in RULES and t['paper']=='P01','unknown numerical receipt rule')
    items=list(h.resolve(t).values())
    if name==ADAPTIVE:
        from . import adaptive
        from .dispatch import read
        require(t['claim']=='adaptive' and t['kind'] in {adaptive.INITIAL,adaptive.RETRY},
                'incompatible adaptive rule')
        expected=adaptive.source()
        require(delivery['evidence'].get('source')==expected==read(h.base/'order.json')['source'],
                'adaptive submission requires the current registered numerical source')
        adaptive.check(t['kind'],items,delivery)
    elif name==ORIGIN:
        from . import origin
        require(t['claim']=='origin','incompatible directional rule')
        require(delivery['evidence'].get('source')==origin.versions(),'different direction solver')
        origin.validate_values(t['kind'],items,delivery,rebuild=True)
    return name
