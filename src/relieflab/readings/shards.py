"""Merge masks and physical revisions before any numerical fitting."""
from relieflab.store import Stop,count,group,name,number,schema,seal


def read_fragment(raw, spec):
    schema(raw,'fragment','stock','samples')
    if raw['stock']!=spec['stock']:
        raise Stop('calibration fragment is from a different stock')
    valid = set(spec['coupons'])
    kept,masked = set(),0
    for sample in group(raw['samples']):
        schema(sample,'coupon','revision','previous','effort','depth','weight','visible')
        if type(sample['visible']) is not bool:
            raise Stop('visibility must be boolean')
        if not sample['visible']:
            masked += 1
            continue
        label = name(sample['coupon'])
        if label not in valid:
            raise Stop('unknown physical sample')
        rev = count(sample['revision'],1,999999)
        prior,current,depth,weight = [number(sample[key]) for key in ('previous','effort','depth','weight')]
        if min(prior,current,depth)<0 or weight<=0:
            raise Stop('sample requires a positive weight and nonnegative instrument values')
        kept.add((label,rev,*map(str,(prior,current,depth,weight))))
    return {'fragment':name(raw['fragment']),'stock':raw['stock'],'samples':sorted(map(list,kept)),'masked':masked}


def reduce(spec, pages):
    slots = {}
    for page in pages:
        for label,revision,*values in page['samples']:
            entry = slots.get(label)
            if entry is None or revision>entry[0]:
                slots[label] = (revision,{tuple(values)})
            elif revision==entry[0]:
                entry[1].add(tuple(values))
    used,missing,conflict = [],[],[]
    for label in spec['coupons']:
        if label not in slots:
            missing.append(label)
            continue
        revision,values = slots[label]
        if len(values)==1:
            used.append([label,revision,*next(iter(values))])
        else:
            conflict.append({'coupon':label,'revision':revision,'readings':sorted(map(list,values))})
    raw = {'active':used,'pending':missing,'conflicts':conflict}
    return {**raw,'evidence':seal(raw),'ready':not missing and not conflict}


def provenance(pages,label):
    entries = [{'fragment':p['fragment'],'revision':rev,'previous':v,'effort':x,'depth':y,'weight':w}
               for p in pages for key,rev,v,x,y,w in p['samples'] if key==label]
    top = max((row['revision'] for row in entries),default=0)
    return [{**row,'latest':row['revision']==top} for row in sorted(entries,key=lambda row:(-row['revision'],row['fragment']))]


def inventory(pages):
    return [{'fragment':page['fragment'],'samples':len(page['samples']),'masked':page['masked'],
             'coupons':sorted({row[0] for row in page['samples']})} for page in pages]
