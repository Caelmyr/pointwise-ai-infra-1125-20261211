"""Calculate exact sufficient statistics and per-coupon instrument residuals."""
from dataclasses import dataclass
from fractions import Fraction as Q
from relieflab.store import Stop


@dataclass(frozen=True)
class Moments:
    squares: Q = Q(0)
    cross: Q = Q(0)
    residual: Q = Q(0)
    mass: Q = Q(0)
    n: int = 0

    def merge(self, other):
        return Moments(self.squares+other.squares,self.cross+other.cross,
                       self.residual+other.residual,self.mass+other.mass,self.n+other.n)

    def subtract(self, other):
        return Moments(self.squares-other.squares,self.cross-other.cross,
                       self.residual-other.residual,self.mass-other.mass,self.n-other.n)

    def values(self):
        return {'observations':self.n,'incoming_squared':str(self.squares),'cross':str(self.cross),
                'offset_squared':str(self.residual),'mass':str(self.mass)}


def vector(row):
    label,rev,previous,effort,depth,weight = row
    carry,effort,depth,weight = map(Q,(previous,effort,depth,weight))
    return label,rev,carry,effort,depth,weight


def contribution(row):
    _,_,previous,effort,depth,weight = vector(row)
    residual = depth-effort
    return Moments(weight*previous**2,weight*previous*residual,weight*residual**2,weight,1)


def combine(rows):
    accumulator = Moments()
    for row in rows:
        accumulator = accumulator.merge(contribution(row))
    return accumulator


def fitted_memory(rows):
    per_coupon = [(depth-effort)/prior for _,_,prior,effort,depth,_ in map(vector,rows) if prior]
    if not per_coupon:
        raise Stop('no witnessed previous drive in active coupons')
    result = sum(per_coupon)/len(per_coupon)
    if not 0<=result<=1:
        raise Stop('fitted memory exceeds equipment scale')
    return result


def response(row, coefficient):
    label,rev,prior,dose,measured,weight = vector(row)
    expected = dose+prior*coefficient
    gap = measured-expected
    return {'coupon':label,'revision':rev,'previous':str(prior),'effort':str(dose),'expected':str(expected),
            'measured':str(measured),'signed_error':str(gap),'weighted_square':str(weight*gap**2)}
