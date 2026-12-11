"""Physical coordinates and the fixed job scope used at both desks."""
from fractions import Fraction as Q
from relieflab.store import Stop,count,group,name,number,schema


def order(raw):
    schema(raw,'edition','stock','coupons','depths','limit')
    coupons = [name(item) for item in group(raw['coupons'],64)]
    depths = [number(item) for item in group(raw['depths'])]
    bound = number(raw['limit'])
    if len(set(coupons))!=len(coupons) or len(coupons)<2:
        raise Stop('specify two or more distinct sample identities')
    if not depths or any(value<0 for value in depths) or bound<=0:
        raise Stop('positive drive limit and nonnegative design depths required')
    return {'edition':name(raw['edition']),'stock':name(raw['stock']),'coupons':sorted(coupons),
            'depths':list(map(str,depths)),'limit':str(bound)}


def window(work, start, length):
    full = len(work['depths'])
    first = count(start,0,full-1)
    stop = first+count(length,1,full)
    if stop>full:
        raise Stop('segment exceeds physical design band')
    return [Q(value) for value in work['depths'][first:stop]]


def material(raw, work):
    schema(raw,'edition','stock','initial','blank_count','measured_memory')
    if raw['edition']!=work['edition'] or raw['stock']!=work['stock']:
        raise Stop('bench certificate has a different band or material')
    initial = number(raw['initial'])
    witness = number(raw['measured_memory'])
    if not 0<=initial<=Q(work['limit']) or not 0<=witness<=1:
        raise Stop('invalid range for bench witness')
    return {'edition':work['edition'],'stock':work['stock'],'initial':str(initial),
            'blank_count':count(raw['blank_count'],0,100000),'measured_memory':str(witness)}


def summary(work):
    depths = list(map(Q,work['depths']))
    return {'edition':work['edition'],'stock':work['stock'],'positions':len(depths),'limit':work['limit'],
            'depth_span':[str(min(depths)),str(max(depths))], 'sample_count':len(work['coupons'])}


def profile(values):
    steps = [j-i for i,j in zip(values,values[1:])]
    return {'depths':list(map(str,values)),'depth_sum':str(sum(values)),
            'largest_rise':str(max([Q(0),*steps])), 'lowest_delta':str(min([Q(0),*steps]))}


def contour(work, threshold):
    values = list(map(Q,work['depths']))
    threshold = number(threshold)
    ranges = []
    start = None
    for index,depth in enumerate(values):
        if depth>=threshold and start is None:
            start = index
        elif depth<threshold and start is not None:
            ranges.append([start,index])
            start = None
    if start is not None:
        ranges.append([start,len(values)])
    return {'threshold':str(threshold),'runs':ranges,'marks':sum(stop-start for start,stop in ranges)}


def difference_map(left, right):
    a,b = [list(map(Q,work['depths'])) for work in (left,right)]
    overlap = [old-new for old,new in zip(a,b)]
    return {'overlap':len(overlap),'same_depths':sum(d==0 for d in overlap),
            'max_absolute_shift':str(max(map(abs,overlap),default=0)),
            'mean_signed_shift':str(sum(overlap)/len(overlap)), 'length_change':len(b)-len(a)}
