"""Assertive end-to-end rehearsal for the corrected GSB shift scenarios.

Every stage drives the same service/ledger code paths as the real CLI and HTTP
interfaces (separate persistent homes act as the plate room and each press
ledger room).  Numeric expectations are exact rational values from the task
sheet; any mismatch raises :class:`Stop` so ``./run shift`` fails loudly.
"""
from fractions import Fraction as Q
from pathlib import Path
from relieflab.bed.service import Bed
from relieflab.drill.fixtures import EDITION as WILLOW
from relieflab.drill.fixtures import fragments as willow_fragments
from relieflab.drill.fixtures import pattern as willow_pattern
from relieflab.edition.service import Editions
from relieflab.estimate.service import Estimate
from relieflab.readings.service import Readings
from relieflab.store import Stop, document

STOCK = 'cotton'
COUPONS = ['pa', 'pb']


def expect(condition, message):
    if not condition:
        raise Stop('shift rehearsal failed: ' + message)


def proof_row(coupon, previous, effort, depth, weight, revision=1, visible=True):
    return {'coupon': coupon, 'revision': revision, 'previous': previous,
            'effort': effort, 'depth': depth, 'weight': weight, 'visible': visible}


# The two task proofs, each delivered on its own page:
# (previous, effort, depth, weight) = (2,1,3,2) and (4,1,2,1).
PAGE_A = {'fragment': 'page-a', 'stock': STOCK,
          'samples': [proof_row('pa', 2, 1, 3, 2)]}
PAGE_B = {'fragment': 'page-b', 'stock': STOCK,
          'samples': [proof_row('pb', 4, 1, 2, 1)]}
PAGE_MASK = {'fragment': 'page-mask', 'stock': STOCK, 'samples': [
    {'coupon': None, 'revision': None, 'previous': None, 'effort': None,
     'depth': None, 'weight': None, 'visible': False},
    proof_row('pa', 99, 99, 99, 99, visible=False)]}
PAGE_COMBINED = {'fragment': 'page-combined', 'stock': STOCK,
                 'samples': [PAGE_A['samples'][0], PAGE_B['samples'][0]]}


def design(edition, depths, limit=4):
    return {'edition': edition, 'stock': STOCK, 'depths': list(depths),
            'coupons': list(COUPONS), 'limit': limit}


def certificate(edition, initial, blanks, measured='1/2'):
    return {'edition': edition, 'stock': STOCK, 'initial': initial,
            'blank_count': blanks, 'measured_memory': measured}


def product_request(edition, ticket, start, span):
    return {'edition': edition, 'ticket': ticket, 'start': start, 'span': span}


def witness_request(edition, ticket, effort):
    return {'edition': edition, 'ticket': ticket, 'effort': effort}


def provision_lab(root, edition, depths, pages, mode='preserve', limit=4):
    root = Path(root)
    readings = Readings(root)
    readings.patterns.create(design(edition, depths, limit))
    arrival = [readings.accept(edition, page)['state'] for page in pages]
    fit = Estimate(root).fit(edition)
    issuer = Editions(root)
    issued = issuer.issue(edition, mode)
    band = root / 'band.json'
    issuer.export(edition, band)
    return {'fit': fit, 'issued': issued, 'band': str(band), 'arrival': arrival}


def provision_bench(root, band_path, setup):
    root = Path(root)
    installed = Editions(root).install(document(band_path))
    bed = Bed(root)
    mount = bed.mount(setup)
    return bed, installed, mount


def proof_robustness(root):
    """Same coefficient/evidence under order, resend, mask and page-width changes."""
    root = Path(root)

    def variant(name, home, pages):
        info = provision_lab(home, 'gsb-proof', [3, 4], pages)
        evidence = Readings(home).evidence('gsb-proof')
        return {'evidence': info['fit']['evidence'], 'memory': info['fit']['memory'],
                'joint_statistics': info['fit']['joint_statistics'],
                'active': evidence['active'], 'ready': evidence['ready']}

    canonical = variant('two-pages', root / 'canonical', [PAGE_A, PAGE_B])
    reordered = variant('page-order-reversed', root / 'order', [PAGE_B, PAGE_A])
    combined = variant('one-page-both-proofs', root / 'combined', [PAGE_COMBINED])
    masked = variant('extra-occluded-rows', root / 'mask', [PAGE_A, PAGE_B, PAGE_MASK])

    repeat_home = root / 'resend'
    repeat = variant('resend-then-identical-redelivery', repeat_home, [PAGE_A, PAGE_B])
    readings = Readings(repeat_home)
    same_page = readings.accept('gsb-proof', PAGE_A)['state']
    same_page_b = readings.accept('gsb-proof', PAGE_B)['state']
    mirror_a = dict(PAGE_A, fragment='page-a-resend')
    mirror_b = dict(PAGE_B, fragment='page-b-resend')
    mirror_states = [readings.accept('gsb-proof', mirror_a)['state'],
                     readings.accept('gsb-proof', mirror_b)['state']]
    after_resend = Estimate(repeat_home).fit('gsb-proof')

    base = canonical['evidence']
    variants = {'two-pages': canonical, 'page-order-reversed': reordered,
                'one-page-both-proofs': combined, 'extra-occluded-rows': masked,
                'resend': repeat}
    invariant = all(item['evidence'] == base and item['memory'] == '1/2'
                    for item in variants.values())
    expect(invariant, 'fragment order/size/mask/resend changed the evidence or coefficient')
    expect([same_page, same_page_b] == ['replayed', 'replayed'], 'identical page resend must replay')
    expect(after_resend['evidence'] == base and after_resend['memory'] == '1/2',
           'resend with new fragment names must not add evidence')
    return {
        'task_proofs': [{'previous': '2', 'effort': '1', 'depth': '3', 'weight': '2'},
                        {'previous': '4', 'effort': '1', 'depth': '2', 'weight': '1'}],
        'estimator': 'weighted-least-squares cross/squares',
        'wls_coefficient': '1/2',
        'naive_unweighted_ratio_mean': '5/8',
        'joint_statistics': canonical['joint_statistics'],
        'evidence_digest': base,
        'variants': variants,
        'identical_page_resend_states': [same_page, same_page_b],
        'renamed_resend_states': mirror_states,
        'invariant_evidence_and_coefficient': invariant,
        'masked_page': {'fragment': PAGE_MASK['fragment'], 'masked_rows': 2},
    }


def run_shift(root):
    root = Path(root)
    report = {'proof_robustness': proof_robustness(root / 'proofs'), 'stages': {}}

    # ---- Part 1: plate-room WLS issue, cold install, real [3,4] delivery ----
    part1 = provision_lab(root / 'part1-lab', 'gsb-delivery', [3, 4], [PAGE_A, PAGE_B])
    expect(part1['fit']['memory'] == '1/2', 'task pair must fit coefficient 1/2')
    expect(part1['fit']['joint_statistics']['cross'] == '12'
           and part1['fit']['joint_statistics']['incoming_squared'] == '24',
           'WLS sufficient statistics must be cross=12 squares=24')
    bed1, _, mount1 = provision_bench(
        root / 'part1-bench', part1['band'], certificate('gsb-delivery', 2, 0, '1/2'))
    req1 = product_request('gsb-delivery', 'delivery-main', 0, 2)
    delivered1 = bed1.press(req1)
    expect(delivered1['state'] == 'pressed', 'Part 1 [3,4] must press')
    expect(delivered1['plan']['efforts'] == ['2', '3'], 'Part 1 drives must be [2,3]')
    expect(delivered1['actual'] == ['3', '4'], 'Part 1 independent readback must be [3,4]')
    expect(delivered1['after']['pos'] == 2 and delivered1['after']['pulse'] == 2,
           'Part 1 cursor and pulses')
    replay1 = Bed(root / 'part1-bench').press(dict(req1))
    expect(replay1 == delivered1, 'Part 1 ticket must cold-replay the same receipt')
    report['stages']['part1_delivery'] = {
        'fit': part1['fit'], 'mount': mount1, 'receipt': delivered1,
        'cold_replay_identical': replay1 == delivered1}

    # ---- Part 2: infeasible [3,1] full segment suspends without mutation ----
    part2 = provision_lab(root / 'part2-lab', 'gsb-hold', [3, 1], [PAGE_A, PAGE_B])
    full_home = root / 'part2-hold-full'
    bed_full, _, _ = provision_bench(
        full_home, part2['band'], certificate('gsb-hold', 0, 0, '1/2'))
    req_full = product_request('gsb-hold', 'hold-full', 0, 2)
    held = bed_full.press(req_full)
    expect(held['state'] == 'suspended', 'the [3,1] full segment must be suspended')
    expect(held['violations'] == [{'offset': 1, 'required': '-1/2',
                                   'allowed_low': '0', 'allowed_high': '4',
                                   'clipped_effort': '0', 'side': 'below-zero'}],
           'suspension must name the exact out-of-range drive at the failing position')
    expect(held['plan']['efforts'] == ['3', '-1/2'], 'plan keeps exact unclipped drives')
    before_state = bed_full.status('gsb-hold')
    expect(before_state == {'edition': 'gsb-hold', 'pos': 0, 'last': '0',
                            'product_last': '0', 'blanks': 0, 'entered': False, 'pulse': 0},
           'suspension must leave every physical counter unchanged')
    held_replay = Bed(full_home).press(dict(req_full))
    expect(held_replay == held, 'suspended ticket must replay its original receipt')
    expect(Bed(full_home).receipt('gsb-hold', 'hold-full') == held,
           'suspended receipt must be readable by ticket')

    # Same-spec control: only the deliverable first position.
    one_home = root / 'part2-hold-first'
    bed_one, _, _ = provision_bench(
        one_home, part2['band'], certificate('gsb-hold', 0, 0, '1/2'))
    first = bed_one.press(product_request('gsb-hold', 'hold-first', 0, 1))
    expect(first['state'] == 'pressed' and first['actual'] == ['3']
           and first['plan']['efforts'] == ['3'], 'control first position must deliver [3]')
    expect(first['after']['pos'] == 1 and first['after']['pulse'] == 1, 'control counters')

    # Independent metrology deviation: feasible plan, off-spec physical readback kept.
    drift = provision_lab(root / 'part2-drift-lab', 'gsb-drift', [3, 4], [PAGE_A, PAGE_B])
    drift_home = root / 'part2-drift-bench'
    bed_drift, _, _ = provision_bench(
        drift_home, drift['band'], certificate('gsb-drift', 2, 0, '1/4'))
    off = bed_drift.press(product_request('gsb-drift', 'drift-readback', 0, 2))
    expect(off['state'] == 'off-spec', 'device coefficient 1/4 must produce an off-spec receipt')
    expect(off['actual'] == ['5/2', '7/2'], 'deviating device readback must be preserved exactly')
    expect(bed_drift.marks('gsb-drift')['off_spec_count'] == 2, 'two off-spec marks retained')
    expect(Bed(drift_home).receipt('gsb-drift', 'drift-readback') == off,
           'off-spec receipt stays readable')
    report['stages']['part2_suspension'] = {
        'suspended': held, 'state_after': before_state, 'suspended_replay_identical': held_replay == held,
        'control_first': first, 'metrology_deviation': off}

    # ---- Part 3: preserve opening load vs one zero-drive wipe (willow) ----
    def willow_room(mode, home_lab, home_bench, ticket):
        lab = Readings(home_lab)
        lab.patterns.create(willow_pattern())
        for page in willow_fragments():
            lab.accept(WILLOW, page)
        fit = Estimate(home_lab).fit(WILLOW)
        expect(fit['memory'] == '1/2', 'willow calibration still fits 1/2')
        issuer = Editions(home_lab)
        issued = issuer.issue(WILLOW, mode)
        band = Path(home_lab) / 'band.json'
        issuer.export(WILLOW, band)
        bed, _, mount = provision_bench(
            home_bench, band, certificate(WILLOW, 4, 1, '1/2'))
        receipt = bed.press(product_request(WILLOW, ticket, 0, 3))
        return bed, mount, issued, receipt

    keep_bed, keep_mount, keep_tape, keep = willow_room(
        'preserve', root / 'part3-keep-lab', root / 'part3-keep-bench', 'trade-keep')
    expect(keep['state'] == 'pressed' and keep['actual'] == ['3', '4', '2'],
           'preserve mode must deliver [3,4,2]')
    expect(keep['plan']['efforts'] == ['1', '7/2', '1/4'] and keep['plan']['peak'] == '7/2',
           'preserve product peak must be 7/2')
    expect(keep['witness_depth'] is None and keep['after']['blanks'] == 1
           and keep['after']['pulse'] == 3, 'preserve adds no wipe action and keeps the blank')
    expect(keep_bed.witness_strip(WILLOW)['spent_blanks'] == 0, 'preserve spends no sheet')

    wipe_bed, wipe_mount, wipe_tape, wipe = willow_room(
        'lower-peak', root / 'part3-wipe-lab', root / 'part3-wipe-bench', 'trade-wipe')
    expect(wipe['state'] == 'pressed' and wipe['actual'] == ['3', '4', '2'],
           'wipe mode must still deliver [3,4,2]')
    expect(wipe['plan']['prime'] is True and wipe['plan']['prime_reason'] == 'strict-peak-reduction',
           'wipe must be selected only for a strict opening peak reduction')
    expect(wipe['plan']['efforts'] == ['3', '5/2', '3/4'] and wipe['plan']['peak'] == '3',
           'wiped product peak must be 3 with drives [3,5/2,3/4]')
    expect(wipe['plan']['direct_peak'] == '7/2' and wipe['plan']['cleared_peak'] == '3',
           'plan must record the peak comparison')
    expect(wipe['witness_depth'] == '2', 'the zero-drive wipe sheet must measure the 2 residual load')
    expect(wipe['after']['blanks'] == 0 and wipe['after']['pulse'] == 4,
           'wipe consumes exactly the first blank and adds one pulse')
    strip = wipe_bed.witness_strip(WILLOW)
    expect(strip['automatic'] == [{'source': 'entry-reset', 'ticket': 'trade-wipe', 'depth': '2'}]
           and strip['spent_blanks'] == 1, 'wipe strip ledger records the measured wipe depth')
    expect(keep_tape['tape'] != wipe_tape['tape'] and keep_tape['mode'] == 'preserve'
           and wipe_tape['mode'] == 'lower-peak', 'the two issuance modes keep distinct tape identities')
    report['stages']['part3_tradeoff'] = {
        'preserve': {'mount': keep_mount, 'receipt': keep, 'strip': keep_bed.witness_strip(WILLOW),
                     'blank_balance': keep['after']['blanks'], 'product_peak': keep['plan']['peak'],
                     'wipe_depth': None},
        'lower_peak': {'mount': wipe_mount, 'receipt': wipe, 'strip': strip,
                       'blank_balance': wipe['after']['blanks'], 'product_peak': wipe['plan']['peak'],
                       'wipe_depth': wipe['witness_depth']}}

    # ---- Part 4: mid-shift witness, restart, suspended remainder, rescue witness ----
    part4 = provision_lab(root / 'part4-lab', 'gsb-resume', [3, 1, 2], [PAGE_A, PAGE_B])
    resume_home = root / 'part4-bench'
    bed_r, _, mount_r = provision_bench(
        resume_home, part4['band'], certificate('gsb-resume', 4, 2, '1/2'))
    p0_req = product_request('gsb-resume', 'resume-p0', 0, 1)
    p0 = bed_r.press(p0_req)
    expect(p0['state'] == 'pressed' and p0['actual'] == ['3'] and p0['plan']['efforts'] == ['1'],
           'resume first position must deliver depth 3 with drive 1')
    expect(p0['after']['pos'] == 1 and p0['after']['last'] == '1'
           and p0['after']['product_last'] == '1' and p0['after']['blanks'] == 2
           and p0['after']['pulse'] == 1, 'resume p0 state')

    w1 = bed_r.witness(witness_request('gsb-resume', 'resume-w1', 4))
    expect(w1['state'] == 'witnessed' and w1['actual'] == '9/2',
           'drive-4 witness on last beat 1 must read 9/2')
    expect(w1['after']['last'] == '4' and w1['after']['product_last'] == '1'
           and w1['after']['blanks'] == 1 and w1['after']['pulse'] == 2
           and w1['after']['pos'] == 1, 'witness moves the head last beat but not product cursor')

    # A brand-new process (cold Bed on the same SQLite ledger) continues the tape.
    cold = Bed(resume_home)
    rest_a_req = product_request('gsb-resume', 'resume-rest-a', 1, 2)
    rest_a = cold.press(rest_a_req)
    expect(rest_a['state'] == 'suspended',
           'remainder [1,2] entering on witness drive 4 must be suspended (target 1 below carry 2)')
    expect(rest_a['violations'][0]['offset'] == 0 and rest_a['violations'][0]['required'] == '-1',
           'remainder suspension must name required drive -1 at position 1')
    expect(cold.status('gsb-resume') == {'edition': 'gsb-resume', 'pos': 1, 'last': '4',
                                         'product_last': '1', 'blanks': 1, 'entered': True, 'pulse': 2},
           'suspended remainder keeps cursor/last/blanks/pulse exactly')

    w2 = Bed(resume_home).witness(witness_request('gsb-resume', 'resume-w2', 1))
    expect(w2['state'] == 'witnessed' and w2['actual'] == '3',
           'drive-1 verification witness on last beat 4 must read 3 and reset the beat')
    expect(w2['after']['last'] == '1' and w2['after']['blanks'] == 0 and w2['after']['pulse'] == 3,
           'second witness consumes the last blank and leaves last beat 1')

    rest_b_req = product_request('gsb-resume', 'resume-rest-b', 1, 2)
    rest_b = Bed(resume_home).press(rest_b_req)
    expect(rest_b['state'] == 'pressed' and rest_b['actual'] == ['1', '2'],
           'new ticket same remainder after the drive-1 witness must deliver [1,2]')
    expect(rest_b['plan']['efforts'] == ['1/2', '7/4'], 'rescued remainder drives')
    expect(rest_b['after']['pos'] == 3 and rest_b['after']['last'] == '7/4'
           and rest_b['after']['product_last'] == '7/4' and rest_b['after']['blanks'] == 0
           and rest_b['after']['pulse'] == 5, 'final resume counters')

    # Cold replay of every finished product, witness and suspended ticket.
    replay_room = Bed(resume_home)
    originals = {'resume-p0': p0, 'resume-w1': w1, 'resume-rest-a': rest_a,
                 'resume-w2': w2, 'resume-rest-b': rest_b}
    for ticket, original in originals.items():
        expect(replay_room.receipt('gsb-resume', ticket) == original,
               f'cold receipt readback for {ticket} must return the original')
    expect(replay_room.press(dict(p0_req)) == p0,
           'replayed p0 press must not print again')
    expect(replay_room.witness(witness_request('gsb-resume', 'resume-w1', 4)) == w1,
           'replayed w1 witness must not press again')
    expect(replay_room.press(dict(rest_a_req)) == rest_a,
           'replayed suspended ticket must return the suspension, not recompute')
    expect(replay_room.witness(witness_request('gsb-resume', 'resume-w2', 1)) == w2,
           'replayed w2 witness must not press again')
    expect(replay_room.press(dict(rest_b_req)) == rest_b,
           'replayed rest-b press must not print again')
    final_status = replay_room.status('gsb-resume')
    expect(final_status['pos'] == 3 and final_status['pulse'] == 5 and final_status['blanks'] == 0,
           'all cold replays must leave physical counters unchanged')
    marks = replay_room.marks('gsb-resume')
    expect([m['position'] for m in marks['marks']] == [0, 1, 2]
           and marks['off_spec_count'] == 0, 'resume marks are exactly positions 0,1,2 on target')
    strip_resume = replay_room.witness_strip('gsb-resume')
    expect([row['depth'] for row in strip_resume['manual']] == ['9/2', '3']
           and strip_resume['spent_blanks'] == 2, 'both legal witnesses are on the strip')
    expect(len(replay_room.history('gsb-resume')['actions']) == 5,
           'five journal actions include the suspended ticket')
    report['stages']['part4_resume'] = {
        'mount': mount_r, 'p0': p0, 'witness_w1': w1, 'suspended_rest_a': rest_a,
        'witness_w2': w2, 'delivered_rest_b': rest_b,
        'cold_replay_all_identical': True, 'final_status': final_status,
        'marks': marks, 'witness_strip': strip_resume, 'action_count': 5}

    report['ok'] = True
    return report
