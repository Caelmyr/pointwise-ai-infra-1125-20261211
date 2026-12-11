"""Reconstruct candidate product drive from the frozen pattern and entry point."""
from fractions import Fraction as Q
from .contracts import contact_map
__all__ = ["inverse", "public", "report", "strategy"]


def inverse(targets, entry, coefficient, bound):
    """Invert the physical mark equation over one continuous segment.

    ``depth_j = effort_j + coefficient * previous_j`` with ``previous_0`` equal
    to the station's actual last beat and later previous values equal to the
    preceding required effort.  The inversion is exact and unique.  A segment
    is ready only when every required effort lies in the inclusive driver
    range ``[0, bound]``; out-of-range requirements are reported as
    violations.  They are never clipped into a bogus "ready" plan, because a
    clipped drive cannot reproduce the issued target and the press would have
    to print an off-spec mark while advancing the band.
    """
    previous = Q(entry)
    gain = Q(coefficient)
    ceiling = Q(bound)
    efforts = []
    violations = []
    clips = []
    for offset, depth in enumerate(targets):
        required = Q(depth) - gain * previous
        efforts.append(required)
        if required < 0 or required > ceiling:
            clipped = min(ceiling, max(Q(0), required))
            violation = {'offset': offset, 'required': str(required),
                         'allowed_low': '0', 'allowed_high': str(ceiling),
                         'clipped_effort': str(clipped),
                         'side': 'below-zero' if required < 0 else 'over-limit'}
            violations.append(violation)
            clips.append({'offset': offset, 'required': str(required), 'effort': str(clipped)})
        previous = required
    return {'state': 'ready' if not violations else 'suspended',
            'efforts': efforts, 'violations': violations, 'clips': clips}


def strategy(tape, state, targets):
    """Choose the compliant drive plan for the current physical machine state.

    Planning starts from ``state['last']`` — the head's actual previous beat.
    A legal witness impression is a real press on the same head, so after a
    witness the entering carry is the witness drive, not merely the tail of
    the last product segment (kept separately as ``product_last`` for audit).

    In ``lower-peak`` mode a zero-drive wipe on one blank sheet is permitted
    only at the first product segment and only when the wipe either makes an
    otherwise undeliverable segment deliverable or strictly lowers the
    segment's peak product drive.  With no sheet or a tied peak the ordinary
    feasible plan is used and the blank is kept.
    """
    coefficient = Q(tape['memory'])
    maximum = Q(tape['design']['limit'])
    first_segment = state['pos'] == 0
    entry = state['last']
    direct = inverse(targets, entry, coefficient, maximum)
    may_wipe = first_segment and tape['mode'] == 'lower-peak' and state['blanks'] > 0
    if not may_wipe:
        return {**direct, 'prime': False, 'assumed': entry,
                'prime_reason': 'preserve-mode-or-not-opening-or-no-blank'}
    cleared = inverse(targets, Q(0), coefficient, maximum)
    direct_peak = max(direct['efforts'], default=Q(0))
    cleared_peak = max(cleared['efforts'], default=Q(0))
    if cleared['state'] == 'ready' and (
            direct['state'] != 'ready' or cleared_peak < direct_peak):
        reason = ('wipe-makes-segment-deliverable' if direct['state'] != 'ready'
                  else 'strict-peak-reduction')
        return {**cleared, 'prime': True, 'assumed': Q(0), 'prime_reason': reason,
                'direct_peak': str(direct_peak), 'cleared_peak': str(cleared_peak)}
    return {**direct, 'prime': False, 'assumed': entry,
            'prime_reason': ('no-strict-peak-benefit' if direct['state'] == 'ready'
                             else 'wipe-cannot-make-segment-deliverable')}


def public(candidate):
    return {**candidate,
            'efforts': list(map(str, candidate['efforts'])),
            'assumed': str(candidate['assumed']),
            'peak': str(max(candidate['efforts'])) if candidate['efforts'] else None}


def report(targets, previous, efforts, coefficient):
    actual = contact_map(previous, efforts, coefficient)
    gaps = [observed-aim for observed,aim in zip(actual,targets)]
    return {'target':list(map(str,targets)),'actual':list(map(str,actual)), 'error':list(map(str,gaps)),
            'max_error':str(max(map(abs,gaps),default=0)),'meets_design':not any(gaps)}
