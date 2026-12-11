#!/usr/bin/env python3
"""Compact views / dotted-key extraction for ReliefLab CLI JSON replies."""
import json
import sys


def dig(value, path):
    for part in path.split('.'):
        if isinstance(value, list):
            value = value[int(part)]
        else:
            value = value[part]
    return value


def main(argv):
    path = argv[1]
    with open(path, encoding='utf-8') as handle:
        reply = json.load(handle)
    if '--get' in argv:
        key = argv[argv.index('--get') + 1]
        value = dig(reply, key)
        if isinstance(value, (dict, list)):
            print(json.dumps(value, sort_keys=True, ensure_ascii=False))
        else:
            print(value)
        return 0
    lines = []
    if 'state' in reply:
        lines.append(f"state={reply['state']}")
    if 'memory' in reply and 'estimator' in reply:
        lines.append(f"fit memory={reply['memory']} ({reply['estimator']}) "
                     f"squares={reply['joint_statistics']['incoming_squared']} "
                     f"cross={reply['joint_statistics']['cross']} "
                     f"min_sse={reply.get('weighted_minimum_square_error')}")
        lines.append(f"evidence={reply['evidence'][:16]}…")
    if 'plan' in reply and isinstance(reply['plan'], dict):
        plan = reply['plan']
        lines.append(f"plan efforts={plan.get('efforts')} peak={plan.get('peak')} "
                     f"assumed={plan.get('assumed')} prime={plan.get('prime')} "
                     f"reason={plan.get('prime_reason')}")
    if 'target' in reply:
        lines.append(f"target={reply['target']}")
    if 'actual' in reply:
        lines.append(f"actual_readback={reply['actual']} meets={reply.get('meets_design')}")
    if 'violations' in reply and reply['violations']:
        for violation in reply['violations']:
            lines.append(f"violation@offset {violation['offset']}: required={violation['required']} "
                         f"outside [{violation['allowed_low']},{violation['allowed_high']}] "
                         f"({violation['side']})")
    if 'witness_depth' in reply and reply['witness_depth'] is not None:
        lines.append(f"automatic_wipe_sheet_depth={reply['witness_depth']}")
    if 'before' in reply:
        lines.append(f"before={json.dumps(reply['before'], sort_keys=True, ensure_ascii=False)}")
    if 'after' in reply:
        lines.append(f"after={json.dumps(reply['after'], sort_keys=True, ensure_ascii=False)}")
    if 'actual' in reply and reply.get('state') == 'witnessed':
        lines.append(f"witness_depth={reply['actual']}")
    for key in ('pos', 'last', 'product_last', 'blanks', 'pulse'):
        if key in reply and 'after' not in reply:
            lines.append(f"{key}={reply[key]}")
    if 'evidence_digest' in reply:
        lines.append(f"wls={reply['wls_coefficient']} naive_unweighted_mean={reply['naive_unweighted_ratio_mean']} "
                     f"invariant={reply['invariant_evidence_and_coefficient']}")
    print('\n'.join(lines) if lines else json.dumps(reply, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
