"""Does an alternate reporting step, coordinate or common tolerance explain Table 2?

Work with the registered positive-root enclosures, never with midpoints. A row
is eligible for first stop at p iff this block is small and every preceding
block was too large. The uncertain threshold strips are retained in the upper
bound even if two strips overlap.
"""
from collections import defaultdict
from fractions import Fraction as Q
from .isolation import distance
from .ledger import require

EPS=Q(1,10**6)


def difference(cur,prev,field,relative):
    if cur['unchanged']:
        return Q(0),Q(0)
    a,b=cur[field],prev[field]
    lo,hi=distance(a,b)
    if relative:
        require(b[0]>0,'nonpositive denominator')
        lo,hi=lo/b[1],hi/b[0]
    return lo,hi


def bands(data,field,relative,changed,streak):
    """First stop at each p is possible only for epsilon in [lo,min previous hi)."""
    deltas={p:difference(e,data[p-1],field,relative) for p,e in data.items()
            if p-1 in data and not (changed and e['unchanged'])}
    previous=None
    for p in sorted(deltas):
        if previous==0:
            break
        block=range(p-streak+1,p+1)
        if any(i not in deltas for i in block):
            continue
        low=max(deltas[i][0] for i in block)
        high=max(deltas[i][1] for i in block)
        if previous is None or low<previous:
            yield p,low,previous
        previous=high if previous is None else min(high,previous)
    if previous!=0:
        # May have no stopping decision within the scan horizon.
        yield None,Q(0),previous


def sweep(cases,field,relative,changed,streak):
    """Epsilon cells are left closed, right open. Width-zero bands are omitted."""
    events=defaultdict(list)
    active=[set() for _ in cases]
    for j,case in enumerate(cases):
        for p,a,b in bands(case['data'],field,relative,changed,streak):
            events[a].append((j,p,True))
            if b is not None:
                events[b].append((j,p,False))
    cuts=sorted(events)
    require(cuts and cuts[0]==0,'incomplete threshold partition')
    for low,high in zip(cuts,cuts[1:]+[None],strict=True):
        for j,p,add in events[low]:
            if add:
                active[j].add(p)
            else:
                active[j].remove(p)
        require(all(active),'empty event interval')
        yield low,high,[frozenset(x) for x in active]


def label_hits(sets,labels,offset):
    """Is the max of the five decision steps plus offset equal to the column label?"""
    result=0
    for j,n in enumerate(labels):
        target=n-offset
        parts=sets[j*5:(j+1)*5]
        result+=int(any(target in row for row in parts) and all(min(row)<=target for row in parts))
    return result


def score(cases,choices,delay,labels):
    # For each row with at least one compatible stop, restrict to those stops.
    # Thus any combination attaining the primary maximum is still covered.
    possible=[]
    count=0
    for c,options in zip(cases,choices,strict=True):
        values={p for p in options if p is not None}
        if not values:
            return None
        good={p for p in values if c['hits'][p-delay]}
        count+=bool(good)
        possible.append(good or values)
    offsets=[0,1,-delay,1-delay]
    nhits=[label_hits(possible,labels,x) for x in offsets]
    return (count,max(nhits)),nhits


def detail(cases,choices,delay):
    rows=[]
    for item,opt in zip(cases,choices,strict=True):
        require(len(opt)==1,'unresolved stopping order')
        p=next(iter(opt))
        k=None if p is None else p-delay
        val=item['data'][k]['value'] if k is not None else None
        rows.append(dict(group=item['group'],mode=item['mode'],decision_p=p,output_p=k,
                    printed=item['target'],enclosure=list(map(str,val)) if val else None,
                    match=item['hits'].get(k)))
    return rows


def band(a,b):
    return [str(a),str(b) if b is not None else None]


def examine(cases,labels,variant,field,relative,changed,streak):
    records=[dict(variant=variant,coordinate='lambda' if field=='value' else 'Omega',
               relative=relative,changed_only=changed,consecutive=streak,return_steps_before_stop=j,
               fixed=None,upper=None,witness=None) for j in range(streak+1)]
    counts=[0,0]
    for a,b,options in sweep(cases,field,relative,changed,streak):
        fixed=a<=EPS and (b is None or EPS<b)
        unambiguous=all(len(x)==1 for x in options)
        counts[int(unambiguous)]+=1
        for j,item in enumerate(records):
            result=score(cases,options,j,labels)
            if fixed:
                require(unambiguous,'uncertain verdict at nominal tolerance')
                rows=detail(cases,options,j)
                item['fixed']=dict(band=band(a,b),score=list(result[0]) if result else None,
                                   labels=result[1] if result else None,rows=rows,
                                   matches=sum(r['match'] is True for r in rows),
                                   missing=sum(r['match'] is None for r in rows))
            if result is None:
                continue
            key,marks=result
            if item['upper'] is None or key>tuple(item['upper']['score']):
                item['upper']=dict(score=list(key),band=band(a,b),labels=marks,unambiguous=unambiguous)
            if unambiguous and (item['witness'] is None or key>tuple(item['witness']['score'])):
                item['witness']=dict(score=list(key),band=band(a,b),labels=marks,rows=detail(cases,options,j))
    for item in records:
        require(item['fixed'] is not None,'missing fixed tolerance')
        item['threshold_intervals']=dict(uncertain=counts[0],certain=counts[1])
    return records
