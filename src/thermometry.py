"""Exact parameter and prediction envelopes for B02 H2, independent of host estimates.

The variables x,y,z are three *readings*, not unknown material parameters.
The Cartesian product is proved sufficient as well as necessary. Monotone
rational functions on that box attain their extrema at certified corners.
"""
from .enclosure import Interval,box
from fractions import Fraction as F
from itertools import product
from .ledger import require

FIELDS=('k','h','T_inf','T_right','flux_left','flux_right')


def values(x,y,z):
    """Eliminate two mixed boundary conditions; coordinates and results are SI."""
    b=z/y
    h=1500/(y-x)-b
    ambient=310+x-(3000-b*x)/h
    right=310+x+(8*b-300)*(y-x)/1500
    outward=2700+b*(318-right)
    return dict(k=b/5,h=h,T_inf=ambient,T_right=right,flux_left=5400-outward,flux_right=outward)


def partials(x,y,z):
    """Derivative bounds over the full box, using exact interval arithmetic."""
    d=y-x
    b=z/y
    h=1500/d-b
    f=3000-b*x
    b_y=-b/y
    b_z=1/y
    h_x=1500/(d*d)
    h_y=-h_x-b_y
    h_z=-b_z
    t_x=1+b/h+f*h_x/(h*h)
    t_y=b_y*x/h+f*h_y/(h*h)
    t_z=b_z*x/h+f*h_z/(h*h)
    r=310+x+(8*b-300)*d/1500
    r_x=1-(8*b-300)/1500
    r_y=(8*b_y*d+8*b-300)/1500
    r_z=8*b_z*d/1500
    right=(-b*r_x,b_y*(318-r)-b*r_y,b_z*(318-r)-b*r_z)
    return dict(k=(box(0),b_y/5,b_z/5),h=(h_x,h_y,h_z),T_inf=(t_x,t_y,t_z),
                T_right=(r_x,r_y,r_z),flux_left=tuple(-v for v in right),flux_right=right)


def direct(data,left,source):
    """Compute the two boundary fluxes by direct thermal resistance elimination."""
    b=5*data['k']
    h=data['h']
    s=F(source,10)
    temperature=(h*data['T_inf']+b*left+s)/(b+h)
    right=h*(temperature-data['T_inf'])
    return dict(T_right=temperature,flux_left=2*s-right,flux_right=right)


def corners():
    e=F(1,10**7)
    w=F(1,200)+e
    v=F(1,2)+e
    xyz=Interval(-w,w),Interval(15-w,15+w),Interval(750-v,750+v)
    x,y,z=xyz
    # Every box point is admissible: the first flux bin is redundant and
    # (k,h,ambient) stay in their prior ranges. Other bins follow by definition.
    require((z*x/y).lo>=-v and (z*x/y).hi<=v,'first flux constraint active')
    ranges=values(*xyz)
    for k,(low,high) in {'k':(1,50),'h':(30,300),'T_inf':(150,310)}.items():
        require(low<=ranges[k].lo<=ranges[k].hi<=high,'prior clips '+k)
    dr=partials(*xyz)
    signs={}
    for k,row in dr.items():
        signs[k]=[a.sign() for a in row]
        require(all(der.sign() or (k=='k' and i==0 and der==box(0))
                    for i,der in enumerate(row)),'unverified gradient '+k)
    points={}
    for bits in product([0,1],repeat=3):
        point=tuple(axis.ends()[bit] for axis,bit in zip(xyz,bits))
        result=values(*point)
        for left,source,target in [(310,30000,(310,3000,3000)),(310,45000,(325,5250,3750))]:
            obs=direct(result,left,source)
            require(all(abs(obs[key]-number)<=width for key,number,width in
                        zip(FIELDS[3:],target,(w,v,v))),'inadmissible extremizer')
        require(all(result[k]==q for k,q in direct(result,318,27000).items()),'prediction identity')
        points[''.join(map(str,bits))]=result
    bounds={}
    for k in FIELDS:
        low=min(points,key=lambda tag:points[tag][k])
        high=max(points,key=lambda tag:points[tag][k])
        interval=Interval(points[low][k],points[high][k])
        bounds[k]=dict(exact=interval.strings(),approx=list(map(float,interval.ends())),vertices=[low,high],
                       width=float(interval.hi-interval.lo),signs=signs[k],partials=[v.strings() for v in dr[k]])
    return dict(domain=[i.strings() for i in xyz],corners={k:{n:str(v) for n,v in p.items()} for k,p in points.items()},
                bounds=bounds)


def compare(prediction,certificate,actual,limits):
    require(set(prediction)==set(FIELDS),'forecast fields')
    checks={}
    for k in FIELDS:
        a,b=(F(str(v)) for v in prediction[k])
        require(a<=b,'backwards interval')
        lo,hi=map(F,certificate['bounds'][k]['exact'])
        truth=F(str(actual[k]))
        require(lo<=truth<=hi,'truth outside Cartesian envelope')
        checks[k]=dict(contains_truth=a<=truth<=b,encloses_box=a<=lo and b>=hi,
                       width_ok=b-a<=F(limits[k]) if k in limits else None,width=float(b-a),
                       excess=[float(lo-a),float(b-hi)],actual=str(truth),forecast=[str(a),str(b)])
    return checks
