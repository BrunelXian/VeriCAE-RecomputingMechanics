"""P01, pp. 106–107. Invert a projective plot from its frame, without using beam results."""
import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from .dispatch import digest,read,write,now

ZRANGE={2:(.5,1.3),3:(.5,2),4:(1.4,3),5:(.2,1.4),6:(3,4.2),7:(1.8,4.2)}
HALF_PT=.75


def linear(a,b):
    """Solve a small square system by Gaussian elimination with partial pivoting."""
    n=len(b)
    t=[list(x)+[y] for x,y in zip(a,b,strict=True)]
    for i in range(n):
        r=max(range(i,n),key=lambda j:abs(t[j][i]))
        if abs(t[r][i])<1e-13:
            raise ValueError('ill-conditioned plot frame')
        t[i],t[r]=t[r],t[i]
        t[i]=[x/t[i][i] for x in t[i]]
        for j in range(n):
            if i!=j:
                t[j]=[x-t[j][i]*y for x,y in zip(t[j],t[i])]
    return [row[n] for row in t]


def fit(calibration):
    (u0,v0)=calibration[0][1]
    a=[]
    b=[]
    for (x,y,z),(u,v) in calibration:
        for i,p in enumerate(((u-u0)/100,(v-v0)/100)):
            a.append(([0]*4*i+[x,y,z,1]+[0]*4*(1-i))+[-p*x,-p*y,-p*z])
            b.append(p)
    at=list(zip(*a))
    sol=linear([[math.sumprod(r,s) for s in at] for r in at],[math.sumprod(r,b) for r in at])
    return [*[u0,v0],*sol]


def project(coef,x,y,z):
    u0,v0,a,b,c,d,e,f,g,h,p,q,r=coef
    t=1+p*x+q*y+r*z
    if t<=0:
        raise ValueError('camera behind plot')
    return u0+100*(a*x+b*y+c*z+d)/t,v0+100*(e*x+f*y+g*z+h)/t


def invert(coef,x,y,v):
    u0,v0,a,b,c,d,e,f,g,h,p,q,r=coef
    l=(v-v0)/100
    return (l*(1+p*x+q*y)-e*x-f*y-h)/(g-l*r)


def reconstruct(key,drawing):
    f,g,h=drawing['frames']
    calibration=list(zip([(0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,0,1),(1,0,1),(0,1,1)],
                         [f[2],f[1],f[3],f[4],g[3],g[4],h[4]]))
    coef=fit(calibration)
    residual=max(math.dist(project(coef,*xyz),uv) for xyz,uv in calibration)
    n=11 if key==6 else 10
    z0,z1=ZRANGE[key]
    shared=defaultdict(list)
    for k,quad in enumerate(drawing['quads']):
        i,j=divmod(k,n)
        for (di,dj),uv in zip([(0,1),(0,0),(1,0),(1,1)],quad[:4],strict=True):
            shared[i+di,j+dj].append(uv)
    records=[]
    for (i,j),pts in sorted(shared.items()):
        u,v=[sum(z)/len(pts) for z in zip(*pts)]
        x,y=i/n,j/n
        z=invert(coef,x,y,v)
        du=project(coef,x,y,z)[0]-u
        expected=(1 if i in (0,n) else 2)*(1 if j in (0,n) else 2)
        if len(pts)!=expected:
            raise ValueError('non-rectangular mesh')
        jitter=max(math.dist((u,v),uv) for uv in pts)
        lo,val,hi=[z0+(z1-z0)*invert(coef,x,y,v+offset) for offset in [HALF_PT,0,-HALF_PT]]
        if not lo<val<hi:
            raise ValueError('non-increasing vertical scale')
        records.append(dict(figure=key,i=i*10,j=j*10,x_pt=u,y_pt=v,copies=len(pts),jitter_pt=jitter,
                       dx_pt=du,lo_plot=lo,lambda_plot=val,hi_plot=hi))
    dx=max(abs(r['dx_pt']) for r in records)
    spread=max(r['jitter_pt'] for r in records)
    stats=dict(figure=key,count=len(records),zrange=[z0,z1],calibration=calibration,
        coefficients=coef,widths_pt=drawing['widths_pt'],frame_residual_pt=residual,
        max_x_residual_pt=dx,max_vertex_jitter_pt=spread,
        half_reading_range=[min(r['lambda_plot']-r['lo_plot'] for r in records),
                            max(r['hi_plot']-r['lambda_plot'] for r in records)],
        frame_check=max(dx,spread,residual)<=HALF_PT)
    return stats,records


def export_csv(dest,rows):
    with Path(dest).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def digitize(input_path,folder):
    data=read(input_path)
    if data['pdf_sha256']!=read('inputs/P01.json')['sha256']:
        raise ValueError('PDF origin mismatch')
    stats=[]
    records=[]
    for key in ZRANGE:
        row,rec=reconstruct(key,data['figures'][str(key)])
        stats.append(row)
        records.extend(rec)
    folder.mkdir(parents=True,exist_ok=False)
    out=folder/'grid.csv'
    export_csv(out,records)
    write(folder/'calibration.json',dict(source=digest(input_path),at=now(),points=digest(out),
          script=digest(__file__),half_width_pt=HALF_PT,stats=stats))
    return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--path',type=Path,default='inputs/plot_points.json')
    parser.add_argument('--save',type=Path,required=True)
    args=parser.parse_args()
    for row in digitize(args.path,args.save):
        print({k:v for k,v in row.items() if k not in ('calibration','coefficients')})
