"""Route unresolved positive-root clusters by measured evidence in a real local queue."""
import argparse
from pathlib import Path
from fractions import Fraction as Q
from uuid import uuid4
import sys
from .dispatch import digest,read
from .tabledata import ROOT
from .cases import model
from .hatchery import Hatchery
from .taylor import Expansion
from .isolation import isolate
from .study import record,response,step
from .ledger import require
from . import replay_inputs

SCAN='finite_cluster_scan'
RESOLVE='refine_cluster'
CLUSTER='unresolved cluster or multiple positive root'
REFINABLE={CLUSTER,'root enclosures not disjoint','root cluster finer than declared grid'}
CFG='inputs/C2_refine.json'


def setup(label,parent=None):
    cfg=replay_inputs.load(ROOT,'cluster',CFG)[CFG]
    with Hatchery.create(parent or ROOT/'runs','P01',label,cfg['claim']) as h:
        h.put('method',dict(protocol=digest(ROOT/CFG),limits=cfg['limits'],p=7,rank=5,horizon=20,
            model='均匀理想左固支，端体无偏心。先截位移级数再代入端条件。多项式升幂，z=Ω²=λ⁴，均无量纲。'))
        tasks=[]
        for k in ('low','high','control'):
            h.put(k,dict(mu=cfg['params'][k],gamma=cfg['params']['gamma']))
            tasks.append(step('scan_'+k,SCAN,'用默认精度核对前五个不同正根或给出明确失败依据。',[k,'method']))
        h.plan(tasks,cfg['question'],cost='每个工况各求一个截断行列式及正根。单进程。',
               evidence=dict(protocol=digest(ROOT/CFG),replay=replay_inputs.MANIFESTS['cluster']))
        return h.base


def coefficients(data,p):
    m=Expansion(model(left=('fixed','fixed'),bodyR=(data['mu'],data['gamma'],0)))
    j,poly,_=list(m.determinants(m.columns(p)))[-1]
    require(j==p,'wrong truncation')
    return poly


def isolate_once(params,method,bits,depth):
    poly=coefficients(params,method['p'])
    trial=dict(parameters=params,method=method,coefficients=list(map(str,poly)),
               bits=bits,depth=depth,roots=None,unresolved=None)
    try:
        pairs=isolate(poly,method['rank'],bits=bits,depth=depth,horizon=method['horizon'])
        if any(q[1]>=r[0] for q,r in zip(pairs,pairs[1:])):
            raise ArithmeticError('root enclosures not disjoint')
        if any((v*(1<<bits)).denominator!=1 for pair in pairs for v in pair):
            raise ArithmeticError('root cluster finer than declared grid')
        trial['roots']=[[str(x),str(y)] for x,y in pairs]
    except ArithmeticError as exc:
        trial['unresolved']=str(exc)
    return trial


def deliver(h,t,res):
    record(h,t,res,[sys.executable,*sys.orig_argv[1:]],int(res['status']=='failed'),
           source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in
            ['cluster','replay_inputs','cases','taylor','isolation','study','hatchery','dispatch','ledger']})


def schedule(h):
    """Register new work only for a signed inconclusive result with a resolution-related cause."""
    added=0
    state=h.snapshot()
    for key,spec in state['tasks'].items():
        if state['status'][key]!='failed' or spec['kind']!=SCAN:
            continue
        unit='resolve_'+key
        if unit in state['tasks']:
            continue
        row=h.result(key)
        old=row['values']
        why=old.get('unresolved')
        if why not in REFINABLE or old.get('roots') is not None:
            continue
        item=h._load_attempt(key)
        evidence=dict(task=key,attempt=item['seq'],sha256=item['digest'],cause=why)
        job=step(unit,RESOLVE,'只细分原来未决的有理多项式，逐档保存失败并报告可分辨根区间。',depends=[key],failed=[key])
        job.update(only_on_failure=[key],observed_field='unresolved')
        def guard(_):
            current=h._load_attempt(key)
            require(current is not None and current['digest']==evidence['sha256'] and
                    current['status']=='failed' and current['seq']==evidence['attempt'] and not current['obsolete'],
                    'scan changed before assignment')
            require(h.result(key)['values']==old,'different original observations')
        h.plan([job],'常规隔离报告 '+why+'。无法从错误推定重数，改用更深的分离和更细的网格。',
               cost='每个未决截断至多增加四档，最多 512 位。',evidence=evidence,validate=guard)
        print('Follow-up',unit,'after',key)
        added+=1
    return added


def retry(old):
    """Escalate both exponent limits. An exact detected multiple root is not silently resolved."""
    require(old['unresolved'] in REFINABLE and old['roots'] is None,'no unresolved cluster')
    method=old['method']
    caps=method['limits']
    require(caps==read(ROOT/CFG)['limits'] and method['protocol']==digest(ROOT/CFG),'precision limits changed')
    bits,depth=old['bits'],old['depth']
    result=[]
    for _ in range(4):
        b=min(bits*2,caps['max_bits'])
        d=min(depth*2,caps['max_depth'])
        if (b,d)==(bits,depth):
            break
        trial=isolate_once(old['parameters'],method,b,d)
        require(trial['coefficients']==old['coefficients'],'new polynomial during precision test')
        result.append(trial)
        if trial['roots'] is not None or trial['unresolved'] not in REFINABLE:
            break
        bits,depth=b,d
    return result


def explain(h,key,specs,refs):
    """Tie every dispatch to the current failed observation, including after revisions."""
    spec=specs[key]
    parent,=spec['depends']
    ref,=refs
    old=h.result(parent)
    values=old['values']
    require(old['status']=='failed' and values['unresolved'] in REFINABLE and values['roots'] is None,
            'no longer a refinable failure')
    require(parent==ref['task'] and old['attempt']==ref['version'],'changed measurement reference')
    return dict(basis='observed_failure',reason=f"{parent} 第 {ref['version']} 次仍未分离，按本次证据加密。",
                cost='最多四档有理区间细分，不重算正常工况。',evidence=refs,
                observation=values['unresolved'],field='unresolved')


def refine(h):
    schedule(h)
    while t:=h.claim(executor='deterministic',seconds=180,kinds={RESOLVE},describe=explain):
        old,=h.resolve(t).values()
        delivery=old['delivery']
        require(delivery['status']=='failed' and t['depends']==[delivery['task']],'wrong parent')
        trial=retry(delivery['values'])
        answer=(trial[-1] if trial else delivery['values'])
        warnings=[row['unresolved'] for row in trial if row['unresolved']]
        data=dict(original=delivery['task'],trials=trial,roots=answer['roots'],unresolved=answer['unresolved'])
        r=response(data,'增大隔离深度与二进制网格精度，核对初始有理系数。','z=Ω²，无量纲',
                   failed=data['roots'] is None,anomalies=warnings,
                   assumptions=['仅对已知类型的隔离失败加密，达到上限仍未决时报告失败。'],
                   gaps=['不能推出任意输入所需的统一深度。'],hypothesis='不同的正根有机会通过细分得到可分区间。',
                   next_action='将区间与独立整数计数对照。')
        deliver(h,t,r)
        print(t['task'],r['status'],[(v['bits'],v['depth'],v['unresolved']) for v in trial],
              len(answer['roots']) if answer['roots'] is not None else 'unresolved')
    require(not h.verify(),'unverified refinement')


def run(h):
    require(h.meta['paper']=='P01' and h.meta['claim']=='C2refine' and not h.verify(),'invalid cluster queue')
    while t:=h.claim(executor='deterministic',seconds=180,kinds={SCAN}):
        items=h.resolve(t)
        method=items.pop('method')
        params,=items.values()
        require(method['protocol']==digest(ROOT/CFG),'different protocol')
        result=isolate_once(params,method,*method['limits']['start'])
        fail=result['unresolved']
        r=response(result,'有理系数行列式与正区间二分','z=Ω²，无量纲',failed=bool(fail),
              anomalies=[fail] if fail else [],assumptions=['固定精度，不将未决当作无根'],
              gaps=['未检查连续体，不声称全域终止'],hypothesis='深度或分辨率不足会使极近的不同根无法分开。',
              next_action='按实际失败增派独立计数或高精度核算。' if fail else '回收')
        deliver(h,t,r)
        print(t['task'],r['status'],fail or str(len(result['roots']))+' positive roots')
    require(not h.verify(),'unverified scan')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--init')
    g.add_argument('--resume',type=Path)
    args=p.parse_args()
    base=args.resume or setup(args.init or 'cluster-'+uuid4().hex[:10])
    print(base,flush=True)
    with Hatchery(base) as h:
        run(h)
        if not args.init:
            refine(h)


if __name__=='__main__':
    main()
