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
    """Single common carry coefficient by weight-weighted least squares.

    The physical model is ``depth = effort + coefficient * previous`` for every
    valid physical coupon in the batch.  Minimising
    ``sum(weight * (depth - effort - c*previous)^2)`` gives the exact ratio of
    the pooled cross moment to the pooled incoming-drive square moment
    (``cross / squares``).  The former unweighted mean of per-coupon ratios is
    only correct when every coupon shares one ratio; it ignores the mandated
    sample weights and must not be used for issuance.
    """
    stats = combine(rows)
    if stats.squares == 0:
        raise Stop('no witnessed previous drive: the common coefficient is not '
                   'identifiable from this evidence; collect a discriminating remeasure (待补)')
    coefficient = stats.cross / stats.squares
    if not 0 <= coefficient <= 1:
        raise Stop(f'weighted least-squares coefficient {coefficient} is outside the '
                   'instrument certification range [0,1]; refuse to issue a tape and '
                   'do not substitute a default coefficient')
    return coefficient


def response(row, coefficient):
    label,rev,prior,dose,measured,weight = vector(row)
    expected = dose+prior*coefficient
    gap = measured-expected
    return {'coupon':label,'revision':rev,'previous':str(prior),'effort':str(dose),'expected':str(expected),
            'measured':str(measured),'signed_error':str(gap),'weighted_square':str(weight*gap**2)}
