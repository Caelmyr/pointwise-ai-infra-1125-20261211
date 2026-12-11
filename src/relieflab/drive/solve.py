"""Reconstruct candidate product drive from the frozen pattern and entry point."""
from fractions import Fraction as Q
from .contracts import contact_map
__all__ = ["inverse", "public", "report", "strategy"]


def inverse(targets, entry, coefficient, bound):
    previous = entry
    efforts = []
    clips = []
    for j,depth in enumerate(targets):
        exact = depth-coefficient*previous
        effort = min(bound,max(Q(0),exact))
        if effort!=exact:
            clips.append({'offset':j,'required':str(exact),'effort':str(effort)})
        efforts.append(effort)
        previous = effort
    return {'state':'ready','efforts':efforts,'clips':clips}


def strategy(tape, state, targets):
    coefficient = Q(tape['memory'])
    maximum = Q(tape['design']['limit'])
    first = state['pos']==0
    entry = state['product_last']
    direct = inverse(targets,entry,coefficient,maximum)
    if not first or tape['mode']!='lower-peak' or not state['blanks']:
        return {**direct,'prime':False,'assumed':entry}
    cleared = inverse(targets,Q(0),coefficient,maximum)
    if cleared['state']=='ready' and (direct['state']!='ready' or max(cleared['efforts']) < max(direct['efforts'])):
        return {**cleared,'prime':True,'assumed':Q(0)}
    return {**direct,'prime':False,'assumed':entry}


def public(candidate):
    return {**candidate,'efforts':list(map(str,candidate['efforts'])),'assumed':str(candidate['assumed']),
            'peak':str(max(candidate['efforts'])) if candidate['efforts'] else None}


def report(targets, previous, efforts, coefficient):
    actual = contact_map(previous,efforts,coefficient)
    gaps = [observed-aim for observed,aim in zip(actual,targets)]
    return {'target':list(map(str,targets)),'actual':list(map(str,actual)), 'error':list(map(str,gaps)),
            'max_error':str(max(map(abs,gaps),default=0)),'meets_design':not any(gaps)}
