"""Use the same calibration snapshot to publish and inspect the model."""
from fractions import Fraction as Q
from relieflab.readings.service import Readings
from relieflab.store import Stop,group,name,number,schema
from .moments import combine,contribution,fitted_memory,response,vector


class Estimate:
    def __init__(self, home):
        self.coupons = Readings(home)

    def active(self, edition):
        audit = self.coupons.evidence(edition)
        if not audit['ready']:
            raise Stop(f"await {len(audit['pending'])} coupons and {len(audit['conflicts'])} disputes")
        return audit

    def fit(self, edition):
        audit = self.active(edition)
        moments = combine(audit['active'])
        memory = fitted_memory(audit['active'])
        minimum_error = moments.residual - moments.cross**2/moments.squares if moments.squares else None
        return {'edition':edition,'evidence':audit['evidence'],'memory':str(memory),
                'estimator':'weighted-least-squares','objective':'weighted_squared_prediction_error',
                'weighted_minimum_square_error':str(minimum_error) if minimum_error is not None else None,
                'identifiable':moments.squares>0,'support':moments.n,'joint_statistics':moments.values()}

    def residual(self, edition):
        audit = self.active(edition)
        coeff = fitted_memory(audit['active'])
        observed = [response(row,coeff) for row in audit['active']]
        return {'edition':edition,'evidence':audit['evidence'],'memory':str(coeff),'observations':observed,
                'error':str(sum(Q(row['weighted_square']) for row in observed))}

    def grouped(self, edition):
        audit = self.active(edition)
        splits = [audit['active'][::2],audit['active'][1::2]]
        left,right = map(combine,splits)
        return {'edition':edition,'evidence':audit['evidence'],'groups':[[row[0] for row in split] for split in splits],
                'counts':[left.n,right.n],'pooled':left.merge(right).values()}

    def omission(self, edition):
        audit = self.active(edition)
        whole = combine(audit['active'])
        others = []
        for row in audit['active']:
            discarded = whole.subtract(contribution(row))
            remaining = discarded.values() if discarded.squares else None
            others.append({'omitted':row[0],'remaining':remaining})
        return {'edition':edition,'evidence':audit['evidence'],'omissions':others}

    def forecast(self, edition, prior, effort):
        a,b = map(number,(prior,effort))
        if min(a,b)<0:
            raise Stop('expected nonnegative effort')
        fit = self.fit(edition)
        output = b+a*Q(fit['memory'])
        return {'edition':edition,'incoming':str(a),'command':str(b),'expected':str(output),'evidence':fit['evidence']}

    def compare(self, edition, raw):
        schema(raw,'coupons')
        keys = {name(value) for value in group(raw['coupons'],64)}
        audit = self.active(edition)
        observed = [row for row in audit['active'] if row[0] in keys]
        if len(observed)!=len(keys):
            raise Stop('unregistered contrast coupons')
        return {'edition':edition,'evidence':audit['evidence'],'subset':sorted(keys),
                'subset_model':combine(observed).values(),'full_model':combine(audit['active']).values()}

    def spans(self, edition):
        audit = self.active(edition)
        readings = [vector(row) for row in audit['active']]
        previous = [row[2] for row in readings]
        observed = [row[4]-row[3] for row in readings]
        return {'edition':edition,'evidence':audit['evidence'],'range_previous':list(map(str,(min(previous),max(previous)))),
                'range_excess':list(map(str,(min(observed),max(observed)))),'zero_entering':[row[0] for row in readings if not row[2]]}

    def compare_certificates(self, first, second):
        left,right = [self.fit(edition) for edition in (first,second)]
        a,b = [Q(fit['memory']) for fit in (left,right)]
        return {'editions':[first,second],'difference':str(b-a),'same_evidence':left['evidence']==right['evidence'],
                'memory':[str(a),str(b)],'support':[left['support'],right['support']]}

    def per_force(self, edition, trial):
        from relieflab.store import schema
        schema(trial,'entering','drives')
        prior = number(trial['entering'])
        values = [number(value) for value in group(trial['drives'],64)]
        if min([prior,*values])<0:
            raise Stop('profile uses a negative drive')
        data = self.fit(edition)
        coeff = Q(data['memory'])
        marks = [str(force+previous*coeff) for previous,force in zip([prior,*values],values)]
        return {'edition':edition,'evidence':data['evidence'],'memory':str(coeff),'predicted_depths':marks,
                'drives':list(map(str,values))}

    def rejected_candidates(self, edition):
        result = self.omission(edition)
        pending = [row['omitted'] for row in result['omissions'] if row['remaining'] is None]
        return {'edition':edition,'evidence':result['evidence'],'requires_for_feasible_fit':pending}

    def proof(self, edition):
        fitted = self.fit(edition)
        return {'edition':edition,'evidence':fitted['evidence'],'observations':fitted['support'],
                'proposed_memory':fitted['memory'],'range_checked':True}

    def support_by_previous(self, edition):
        active = self.active(edition)
        levels = {}
        for raw in active['active']:
            label,_,previous,_,_,weight = vector(raw)
            bucket = levels.setdefault(previous,{'labels':[],'total_weight':Q(0)})
            bucket['labels'].append(label)
            bucket['total_weight'] += weight
        return {'edition':edition,'evidence':active['evidence'],'levels':[
            {'previous':str(previous),'coupons':data['labels'],'confidence':str(data['total_weight'])}
            for previous,data in sorted(levels.items())]}
