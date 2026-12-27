"""Check benchmark measurements against their own ticket, independent of the comparison target.

These are internal consistency checks for the documented element and output
formats. They neither certify a worker's implementation nor add an experimental
tolerance to the frozen comparison. The units are fixed by src.units.
"""
from math import ulp, fsum, isfinite
from . import units
from .ledger import require
from .hatchery import canonical


SOLVES={'beam','correct','heat'}
REFERENCES={'formula','heat_formula'}


def finite(value,label):
    require(units.finite(value),label+' must be a finite number')
    return value


def check(actual,expected,label,scale=0,steps=64):
    """Machine round-off allowance at a stated physical scale, never a fit parameter."""
    finite(actual,label)
    finite(expected,label)
    finite(scale,label)
    tol=steps*ulp(max(abs(expected),abs(scale)))
    require(isfinite(tol) and abs(actual-expected)<=tol,
            f'{label}: supplied {actual}, recomputed {expected}, roundoff {tol}')


def array(values,size,label):
    require(isinstance(values,list) and len(values)==size,label+' length must be '+str(size))
    return values


def fields(record,keys,label):
    require(isinstance(record,dict) and record.keys()==set(keys.split()),label+' field set mismatch')


def grid(mesh,n,length,field):
    require(type(mesh['n'])==int and mesh['n']==n,'mesh element count differs from assigned model')
    coords=array(mesh[field],n+1,field)
    for i,x in enumerate(coords):
        expected=length if i==n else i*(length/n)
        check(x,expected,f'{field}[{i}]',steps=4)
        require(x==0 if not i else x>coords[i-1],'invalid mesh nodes')


def beam(d,model):
    # For uniform loads the exact solution is quartic. On each element
    # the difference from its Hermite interpolant and its first derivative
    # vanish at both nodes. Two integrations by parts show the error is
    # orthogonal to every piecewise-cubic test in the bending energy.
    from .beam import _parameters
    L,b,h,E,q=_parameters(model['params'])
    n=model['n']
    fields(d,'I tip force moment units mesh stiffness loads displacements field residuals','beam')
    mesh=d['mesh']
    fields(mesh,'n x_mm elements clamped_dofs','beam mesh')
    grid(mesh,n,L,'x_mm')
    require(canonical(mesh['clamped_dofs'])==canonical([0,1]),'clamped dofs')
    require(canonical(mesh['elements'])==canonical([[j,j+1] for j in range(n)]),'mesh connectivity')
    inertia=b*(h*h)*h/12
    step=L/n
    force=q*L
    moment=force*L/2
    tip=moment*(L*L)/(4*(E*inertia))
    for k,value in [('I',inertia),('force',force),('moment',moment),('tip',tip)]:
        check(d[k],value,k)
    k=d['stiffness']
    fields(k,'basis scale_N_per_mm element_matrix_scaled','beam stiffness')
    require(k['basis']==['w_i','ell*theta_i','w_j','ell*theta_j'],'stiffness coordinates')
    check(k['scale_N_per_mm'],E*inertia/(step*step*step),'stiffness scale')
    # Derive the scaled matrix by integrating the four linear curvatures.
    coefficients=[(-6,12),(-4,6),(6,-12),(-2,6)]
    matrix=array(k['element_matrix_scaled'],4,'stiffness rows')
    for i,(a,b0) in enumerate(coefficients):
        for j,(c,d0) in enumerate(coefficients):
            row=array(matrix[i],4,'stiffness row')
            check(row[j],a*c+(a*d0+b0*c)/2+b0*d0/3,'stiffness entry',steps=0)
    loads=array(d['loads'],n+1,'beam loads')
    nodes=array(d['displacements'],n+1,'beam displacements')
    midpoints=array(d['field'],n,'beam midpoints')
    for i,(load,node) in enumerate(zip(loads,nodes,strict=True)):
        fields(load,'node force_N moment_Nmm','load')
        fields(node,'node w_mm theta_rad','displacement')
        for item in (load,node):
            require(type(item['node'])==int and item['node']==i,'node index')
        check(load['force_N'],q*step/(2 if i in (0,n) else 1),f'load force {i}')
        check(load['moment_Nmm'],q*step*step*(int(i==0)-int(i==n))/12,f'load moment {i}')
        z=i/n
        check(node['w_mm'],tip*z*z*(6-4*z+z*z)/3,f'nodal w {i}')
        check(node['theta_rad'],(tip/L)*(4*z/3)*(3-3*z+z*z),f'nodal theta {i}')
    check(d['tip'],nodes[-1]['w_mm'],'tip displacement')
    for i,item in enumerate(midpoints):
        fields(item,'element x_mm w_mm','beam midpoint')
        require(type(item['element'])==int and item['element']==i,'element index')
        check(item['x_mm'],(i+0.5)*step,f'sample x {i}',steps=4)
        a,b0=nodes[i:i+2]
        point=(a['w_mm']+b0['w_mm'])/2+step*(a['theta_rad']-b0['theta_rad'])/8
        check(item['w_mm'],point,f'Hermite sample {i}',scale=b0['w_mm'])
    r=d['residuals']
    fields(r,'signed_root_force_N signed_root_moment_Nmm force_N moment_Nmm '
             'max_free_force_N max_free_moment_Nmm free_exact_zero','residuals')
    require(type(r['free_exact_zero'])==bool,'exact balance flag must be boolean')
    for name,scale in [('force_N',force),('moment_Nmm',moment)]:
        root=r['signed_root_'+name]
        check(root,-d[name.split('_')[0]],'signed '+name)
        check(r[name],root+scale,'residual '+name,scale)
        m=r['max_free_'+name]
        check(m,0,'free maximum '+name,scale)
        require(m>=0 and (not r['free_exact_zero'] or m==0),'inconsistent free residue flag')
    return dict(elements=n,nodes=n+1,samples=n,scheme='uniform cubic Hermite',
                predicted_midpoint_error_mm=tip/(48*n**4))


def heat(d,model):
    from .heat import _params
    L,k,h,q,left,ambient=_params(model['params'])
    n=model['n']
    fields(d,'units mesh temperature_K element_flux_W_m2 free_residual_W_m2 T_right '
             'flux_left flux_right balance max_free_residual','heat')
    fields(d['mesh'],'n x_m','heat mesh')
    grid(d['mesh'],n,L,'x_m')
    T=array(d['temperature_K'],n+1,'temperatures')
    F=array(d['element_flux_W_m2'],n,'element fluxes')
    errors=array(d['free_residual_W_m2'],n,'free residuals')
    for item in T:
        finite(item,'temperature')
    check(T[0],left,'prescribed temperature')
    check(T[-1],d['T_right'],'right temperature')
    dx=L/n
    G=k/dx
    source=q*dx
    # A solver can work with temperature differences before adding T_left
    # to write its report. Re-differencing reported temperatures loses bits.
    max_shift=max(abs(t-left) for t in T)
    for i,f in enumerate(F):
        scale=G*max(abs(T[i]),abs(T[i+1]),abs(left),max_shift)
        check(f,G*(T[i]-T[i+1]),f'conductive flux {i}',scale,12)
    check(d['flux_left'],source/2-F[0],'left boundary heat',max(abs(F[0]),source))
    check(d['flux_right'],h*(T[-1]-ambient),'convection',
          h*max(abs(ambient),abs(T[-1]),abs(left),max_shift),12)
    for i,err in enumerate(errors):
        a=F[i]
        b=F[i+1] if i+1<n else d['flux_right']
        load=source if i+1<n else source/2
        check(err,fsum([b,-a,-load]),f'free heat residual {i+1}',max(abs(a),abs(b),load),8)
    check(d['max_free_residual'],max(map(abs,errors)),'peak heat residual')
    scale=max(abs(d['flux_left']),abs(d['flux_right']),q*L)
    check(d['balance'],fsum([d['flux_left'],d['flux_right'],-q*L]),'heat balance',scale,8)
    return dict(elements=n,nodes=n+1,fluxes=n,residuals=n,scheme='linear conduction',
                reconstructed_peak_W_m2=max(map(abs,errors)))


def verify(kind,inputs,delivery):
    """Check a solve or reference against its assigned input, not another task's model."""
    family='heat' if kind.startswith('heat') else 'beam'
    require(kind in SOLVES | REFERENCES,'unsupported measurement')
    key='model' if kind in ('beam','heat') else 'protocol'
    model=inputs[key]
    units.validate(family,model,model=key=='model')
    data=delivery['values']
    for item in (delivery,data):
        units.validate_units(family,item['units'],outputs=True)
    if kind in SOLVES:
        return (heat if family=='heat' else beam)(data,model)
    from . import beam as flexure,heat as thermal
    expected=(thermal if family=='heat' else flexure).reference(model['params'])
    require(data.keys()==expected.keys(),'unexpected analytical columns')
    for k,ref in expected.items():
        if k=='units':
            continue
        if k=='params':
            require(canonical(data[k])==canonical(ref),'wrong analytic inputs')
        elif k=='profile_K':
            for a,b in zip(array(data[k],3,'profile coefficients'),ref,strict=True):
                check(a,b,k)
        else:
            check(data[k],ref,'analytic '+k)
    return dict(scheme='analytic reference',observables=len(expected)-1)
