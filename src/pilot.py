"""Single deterministic ticket, including a physical computation and receipt."""
from pathlib import Path
import sys
from .dispatch import now, read, write, digest, ticket, identifier, uuid4
from . import beam


def execute(case, root):
    spec = read(case)
    if spec.get('domain') != 'benchmark':
        raise ValueError('requires the static beam benchmark')
    run = 'pilot-' + uuid4().hex[:10]
    base = Path(root)/identifier(spec['paper'])/run
    base.mkdir(parents=True, exist_ok=False)
    snapshot = base/'inputs'/'protocol.json'
    write(snapshot, spec)
    folder = base/'tasks'/'calculate'/'1'
    t = ticket(spec['paper'], run, spec['claim'], 'calculate', 1, '求固支梁静力响应',
               [{'path': 'inputs/protocol.json', 'sha256': digest(snapshot), 'version': spec['version']}],
               [], 'tasks/calculate/1', '一次本地求解', '四量均在协议阈值内', '异常或求解完成即止')
    write(base/'ticket.json', t)
    given = read(snapshot)
    sol = beam.solve(given['params'], given['n'])
    raw = folder/'raw.json'
    write(raw, sol)
    ref = beam.reference(given['params'])
    actual = read(raw)
    errs = {k: abs(actual[k]-ref[k]) for k in ref['units']}
    ok = all(v <= spec['atol'] + spec['rtol']*abs(ref[k]) for k,v in errs.items())
    write(folder/'delivery.json', dict(instance=t['instance'], method='Hermite + LDLT',
          artifacts=['raw.json'], evidence=digest(raw), values={k:actual[k] for k in errs},
          units=ref['units'], gaps=[], anomalies=[] if ok else ['超差'], assumptions=['线弹性小挠度'],
          hypothesis='中点场有离散误差', next='网格加密',
          commands=[{'argv':['python','-m','src.pilot',str(case)],'exit':0 if ok else 1}]))
    write(base/'receipt.json', dict(status='done' if ok else 'failed', executor='deterministic',
          task=t['task'], attempt=t['attempt'], job='j-'+uuid4().hex, instance=t['instance'],
          source=digest(beam.__file__), reference=ref, error=errs, collected=now(),
          delivery=digest(folder/'delivery.json'), field=beam.compare_field(given['params'], actual)))
    print(base,read(base/'receipt.json')['status'],read(folder/'delivery.json')['values'])
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(execute(sys.argv[1], 'runs'))
