"""Read-only drive previews; press operations consume the same gate contract."""
from fractions import Fraction as Q
from relieflab.edition.service import Editions
from relieflab.pattern.contracts import window
from relieflab.store import Stop,number
from .contracts import contact_map
from .solve import inverse,public,report,strategy


class Drive:
    def __init__(self, home):
        self.tapes = Editions(home)

    def dry_run(self, edition, start, span, raw_entry):
        tape = self.tapes.open(edition)
        entry = number(raw_entry)
        bound = Q(tape['design']['limit'])
        if not 0<=entry<=bound:
            raise Stop('expected an incoming force inside the driver range')
        depths = window(tape['design'],start,span)
        result = inverse(depths,entry,Q(tape['memory']),bound)
        return {'edition':edition,'tape':tape['tape'],'start':start,'span':span,
                **public({**result,'assumed':entry,'prime':False}), 'target':list(map(str,depths))}

    def compare(self, edition, start, span, raw_entry):
        a,b = [self.dry_run(edition,start,span,i) for i in (raw_entry,0)]
        reduction = str(Q(a['peak'])-Q(b['peak'])) if a['peak'] is not None and b['peak'] is not None else None
        return {'edition':edition,'preserved':a,'after_zero_witness':b,'peak_reduction':reduction}

    def contact(self, edition, start, span, raw_entry, raw_witness):
        tape = self.tapes.open(edition)
        gain = number(raw_witness)
        if not 0<=gain<=1:
            raise Stop('witness coefficient is outside the scale')
        solved = self.dry_run(edition,start,span,raw_entry)
        efforts = list(map(Q,solved['efforts']))
        if solved['state']!='ready':
            return {'edition':edition,'released':False,'command':solved}
        result = report(window(tape['design'],start,span),Q(solved['assumed']),efforts,gain)
        return {'edition':edition,'released':True,'command':solved,'witness':str(gain),'report':result}

    def shape(self, edition, raw_entry, raw_test):
        spec = self.tapes.open(edition)['design']
        prior,test = map(number,(raw_entry,raw_test))
        if min(prior,test)<0 or max(prior,test)>Q(spec['limit']):
            raise Stop('test drive is outside the limit')
        nominal = self.tapes.open(edition)['memory']
        series = contact_map(prior,[test,test,Q(0)],nominal)
        return {'edition':edition,'entry':str(prior),'test_drive':str(test),'readings':list(map(str,series))}

    def simulate(self, edition, raw):
        from .operations import expected_contacts
        tape = self.tapes.open(edition)
        return {'edition':edition,'tape':tape['tape'],**expected_contacts(raw,Q(tape['design']['limit']))}

    def clearance(self, edition, start, span, incoming):
        from .operations import excursion
        predicted = self.dry_run(edition,start,span,incoming)
        top = Q(self.tapes.open(edition)['design']['limit'])
        support = [excursion(a,Q(effort),top) for a,effort in zip(predicted['target'],predicted['efforts'])]
        return {'edition':edition,'start':start,'feasibility':predicted['state'],'drives':support,
                'saturated':[start+i for i,row in enumerate(support) if row['on_limit']]}

    def length_check(self, edition, raw_entry, width):
        if width<1:
            raise Stop('positive inspection span required')
        band = self.tapes.open(edition)['design']
        longest = min(len(band['depths']),width)
        once = self.dry_run(edition,0,longest,raw_entry)
        incomplete = len(once['efforts'])<longest
        return {'edition':edition,'tested':longest,'proposal':once,'incomplete':incomplete}

    def compare_contacts(self, edition, start, span, raw_entry, first, second):
        from .operations import compare_reports
        reports = [self.contact(edition,start,span,raw_entry,gain) for gain in (first,second)]
        return {'edition':edition,'witness_coefficients':[first,second],**compare_reports(
            *(row.get('report',{}) for row in reports))}
