"""Read-only audits for a physically applied drive sequence."""
from fractions import Fraction as Q
from relieflab.store import Stop,group,number,schema
from .contracts import contact_map


def expected_contacts(raw, bound):
    schema(raw,'previous','memory','drives')
    prior,gain = [number(raw[k]) for k in ('previous','memory')]
    vector = [number(value) for value in group(raw['drives'])]
    if not 0<=gain<=1 or not 0<=prior<=bound or not vector or not all(0<=v<=bound for v in vector):
        raise Stop('invalid physical drive inspection values')
    depths = contact_map(prior,vector,gain)
    return {'incoming':str(prior),'memory':str(gain),'steps':list(map(str,vector)),'depths':list(map(str,depths)),
            'peak':str(max(vector)),'depth_sum':str(sum(depths)),'unload_depth':str(gain*vector[-1])}


def excursion(target, effort, bound):
    return {'target':str(target),'effort':str(effort),'spare_low':str(effort),
            'spare_high':str(bound-effort),'on_limit':effort in (0,bound)}


def compare_reports(left, right):
    same_depth = left.get('actual')==right.get('actual')
    if left.get('actual') is None or right.get('actual') is None:
        same_depth = None
    a,b = [Q(row['max_error']) if 'max_error' in row else None for row in (left,right)]
    return {'same_depth':same_depth,'max_error_difference':str(b-a) if a is not None and b is not None else None}
