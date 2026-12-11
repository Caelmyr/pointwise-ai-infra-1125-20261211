#!/usr/bin/env python3
"""Drive the live HTTP press interface for the GSB walkthrough and print a report."""
import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def call(base, path, body=None, method=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
        method = method or 'POST'
    request = Request(base + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def wait_health(base, attempts=50):
    for _ in range(attempts):
        try:
            status, body = call(base, '/healthz')
            if status == 200 and body == {'status': 'ok'}:
                return True
        except URLError:
            pass
        time.sleep(0.1)
    return False


def main(argv):
    base = argv[1].rstrip('/')
    press_file, witness_file = argv[2], argv[3]
    if not wait_health(base):
        print('server did not become healthy', file=sys.stderr)
        return 1
    press_body = json.load(open(press_file, encoding='utf-8'))
    witness_body = json.load(open(witness_file, encoding='utf-8'))
    edition = press_body['edition']
    press_ticket = press_body['ticket']
    witness_ticket = witness_body['ticket']
    report = {'health': call(base, '/healthz')[1], 'routes': call(base, '/routes')[1]['routes']}
    status, press = call(base, '/press', press_body)
    report['press_http_status'] = status
    report['press'] = press
    status, witness = call(base, '/witness', witness_body)
    report['witness_http_status'] = status
    report['witness'] = witness
    status, receipt = call(base, f'/receipt/{edition}/{press_ticket}')
    report['press_receipt_http_status'] = status
    report['press_receipt_readback'] = receipt
    status, bench = call(base, f'/bed/{edition}')
    report['bed_http_status'] = status
    report['bed'] = bench
    status, witness_receipt = call(base, f'/receipt/{edition}/{witness_ticket}')
    report['witness_receipt_readback_equal'] = witness_receipt == witness
    # Idempotent replay over HTTP must return the stored press receipt.
    _, replay = call(base, '/press', press_body)
    report['press_replay_equal'] = replay == press
    print(json.dumps(report, sort_keys=True, ensure_ascii=False))
    # Press drives are [2,3] from entry 2, so the head last beat is 3; the
    # drive-4 witness then reads 4 + (1/2)*3 = 11/2 and moves the beat to 4.
    ok = (report['press_http_status'] == 200 and press['state'] == 'pressed'
          and press['actual'] == ['3', '4'] and witness['state'] == 'witnessed'
          and witness['actual'] == '11/2' and report['press_receipt_readback'] == press
          and report['press_replay_equal']
          and report['bed']['pos'] == 2 and report['bed']['pulse'] == 3
          and report['bed']['blanks'] == 0 and report['bed']['last'] == '4')
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
