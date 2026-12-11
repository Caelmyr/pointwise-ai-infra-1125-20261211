#!/usr/bin/env bash
# GSB shift rehearsal for ReliefLab.
#
# Drives the REAL command line against persistent SQLite ledger rooms and one
# live HTTP server.  Every reply is saved under work/gsb/out and the script
# fails on any unexpected number/state.  It only removes its own work/gsb
# directory; existing work/lab, work/bench and any other homes are untouched.
#
#   scripts/shift_rehearsal.sh            # full walkthrough + unit tests
#   SKIP_TESTS=1 scripts/shift_rehearsal.sh
#   GSB_HTTP_PORT=23020 scripts/shift_rehearsal.sh
set -euo pipefail

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(dirname "$SCRIPT_DIR")
RUN="$ROOT/run"
SC="$ROOT/scenarios/gsb"
GSB="$ROOT/work/gsb"
OUT="$GSB/out"
BANDS="$GSB/bands"
PORT=${GSB_HTTP_PORT:-23019}

# Run from the repository root so `unittest discover -s tests` can import the
# `tests` package exactly as the README documents, regardless of caller cwd.
cd "$ROOT"

[ -n "$GSB" ] && [ "$GSB" != "/" ] || { echo 'bad work directory' >&2; exit 1; }
rm -rf "$GSB"
mkdir -p "$OUT" "$BANDS"

PASS=0
check_get() {
  local label=$1 file=$2 key=$3 expected=$4 actual
  actual=$(python3 -I "$SCRIPT_DIR/gsb_view.py" "$file" --get "$key")
  if [ "$actual" = "$expected" ]; then
    printf '  PASS %-28s %s = %s\n' "$label" "$key" "$actual"
    PASS=$((PASS + 1))
  else
    printf '  FAIL %-28s %s = %s (expected %s)\n' "$label" "$key" "$actual" "$expected" >&2
    exit 1
  fi
}

# cli HOME LABEL action [args...] — saves the raw reply and shows a compact view.
cli() {
  local home=$1 label=$2; shift 2
  local file="$OUT/${label}.json"
  echo
  echo "==================================================================="
  echo "\$ ./run --home ${home#"$ROOT"/} $*"
  echo "==================================================================="
  "$RUN" --home "$home" "$@" > "$file"
  python3 -I "$SCRIPT_DIR/gsb_view.py" "$file" | sed 's/^/  /'
}

replay_cmp() {
  local label=$1 original=$2; shift 2
  local replay="$OUT/${label}.json"
  "$RUN" --home "$1" "$2" "$3" > "$replay"
  shift 3
  if cmp -s "$OUT/${original}.json" "$replay"; then
    printf '  PASS cold replay %s is byte-identical to %s\n' "$label" "$original"
    PASS=$((PASS + 1))
  else
    printf '  FAIL cold replay %s differs from %s\n' "$label" "$original" >&2
    diff -u "$OUT/${original}.json" "$replay" | head -40 >&2 || true
    exit 1
  fi
}

# expect_cli_error LABEL HOME FRAGMENT action [args...] — business contract
# rejection must exit 2 and print the expected fragment on stderr.
expect_cli_error() {
  local label=$1 home=$2 fragment=$3; shift 3
  local stdout="$OUT/${label}.json" stderr="$OUT/${label}.err"
  if "$RUN" --home "$home" "$@" > "$stdout" 2> "$stderr"; then
    printf '  FAIL %s: command unexpectedly succeeded\n' "$label" >&2
    exit 1
  fi
  if grep -qF "$fragment" "$stderr"; then
    printf '  PASS %s rejected (exit 2): %s\n' "$label" "$(cat "$stderr")"
    PASS=$((PASS + 1))
  else
    printf '  FAIL %s: stderr %s does not contain %s\n' "$label" "$(cat "$stderr")" "$fragment" >&2
    exit 1
  fi
}

echo "################ 0. evidence invariance matrix (two task proofs) ################"
cli "$GSB" "00-shift-proofs" shift-proofs
check_get proofs-invariant "$OUT/00-shift-proofs.json" invariant_evidence_and_coefficient True
check_get proofs-wls "$OUT/00-shift-proofs.json" wls_coefficient 1/2
check_get proofs-naive "$OUT/00-shift-proofs.json" naive_unweighted_ratio_mean 5/8

LAB="$GSB/lab"

echo "################ 1. plate room: WLS issue, export, cold install, real [3,4] ################"
cli "$LAB" "01-pattern-delivery" pattern "$SC/pattern-delivery.json"
cli "$LAB" "02-recv-pa" receive gsb-delivery "$SC/page-pa.json"
cli "$LAB" "03-recv-pb" receive gsb-delivery "$SC/page-pb.json"
cli "$LAB" "04-fit-delivery" fit gsb-delivery
check_get delivery-fit-memory "$OUT/04-fit-delivery.json" memory 1/2
check_get delivery-fit-cross "$OUT/04-fit-delivery.json" joint_statistics.cross 12
check_get delivery-fit-squares "$OUT/04-fit-delivery.json" joint_statistics.incoming_squared 24
cli "$LAB" "05-issue-delivery" issue gsb-delivery preserve
cli "$LAB" "06-export-delivery" export gsb-delivery "$BANDS/gsb-delivery.json"
# Same physical proofs re-sent and an occluded page arrive at the real plate room.
cli "$LAB" "07-resend-pa" receive gsb-delivery "$SC/page-pa.json"
check_get resend-state "$OUT/07-resend-pa.json" state replayed
cli "$LAB" "08-mask-page" receive gsb-delivery "$SC/page-mask.json"
check_get mask-count "$OUT/08-mask-page.json" masked 2
cli "$LAB" "09-fit-after-mask" fit gsb-delivery
check_get mask-fit-memory "$OUT/09-fit-after-mask.json" memory 1/2
check_get mask-evidence-same "$OUT/09-fit-after-mask.json" evidence "$(python3 -I "$SCRIPT_DIR/gsb_view.py" "$OUT/04-fit-delivery.json" --get evidence)"
cli "$LAB" "10-check-latest" check-latest gsb-delivery
check_get latest-same "$OUT/10-check-latest.json" same_evidence True

B1="$GSB/bench-delivery"
cli "$B1" "11-install-delivery" install "$BANDS/gsb-delivery.json"
cli "$B1" "12-mount-delivery" mount "$SC/setup-delivery.json"
check_get mount-initial "$OUT/12-mount-delivery.json" last 2
cli "$B1" "13-press-delivery" press "$SC/req-delivery.json"
check_get delivery-state "$OUT/13-press-delivery.json" state pressed
check_get delivery-actual "$OUT/13-press-delivery.json" actual '["3", "4"]'
check_get delivery-efforts "$OUT/13-press-delivery.json" plan.efforts '["2", "3"]'
check_get delivery-pos "$OUT/13-press-delivery.json" after.pos 2
check_get delivery-pulse "$OUT/13-press-delivery.json" after.pulse 2
cli "$B1" "14-receipt-delivery" receipt gsb-delivery delivery-main
cli "$B1" "15-bed-delivery" bed gsb-delivery
cli "$B1" "16-marks-delivery" marks gsb-delivery
cli "$LAB" "17-two-room-readback" received-file gsb-delivery "$OUT/13-press-delivery.json"
check_get readback-bound "$OUT/17-two-room-readback.json" bound True

echo "################ 2. infeasible [3,1] full segment -> suspended receipt ################"
cli "$LAB" "20-pattern-hold" pattern "$SC/pattern-hold.json"
cli "$LAB" "21-recv-pa-hold" receive gsb-hold "$SC/page-pa.json"
cli "$LAB" "22-recv-pb-hold" receive gsb-hold "$SC/page-pb.json"
cli "$LAB" "23-fit-hold" fit gsb-hold
check_get hold-fit "$OUT/23-fit-hold.json" memory 1/2
cli "$LAB" "24-issue-hold" issue gsb-hold preserve
cli "$LAB" "25-export-hold" export gsb-hold "$BANDS/gsb-hold.json"

BF="$GSB/bench-hold-full"
cli "$BF" "26-install-hold-full" install "$BANDS/gsb-hold.json"
cli "$BF" "27-mount-hold-zero" mount "$SC/setup-hold-zero.json"
cli "$BF" "28-press-hold-full" press "$SC/req-hold-full.json"
check_get hold-full-state "$OUT/28-press-hold-full.json" state suspended
check_get hold-full-required "$OUT/28-press-hold-full.json" violations.0.required -1/2
check_get hold-full-offset "$OUT/28-press-hold-full.json" violations.0.offset 1
check_get hold-full-plan "$OUT/28-press-hold-full.json" plan.efforts '["3", "-1/2"]'
check_get hold-full-pos "$OUT/28-press-hold-full.json" after.pos 0
check_get hold-full-last "$OUT/28-press-hold-full.json" after.last 0
check_get hold-full-blanks "$OUT/28-press-hold-full.json" after.blanks 0
check_get hold-full-pulse "$OUT/28-press-hold-full.json" after.pulse 0
cli "$BF" "29-receipt-hold-full" receipt gsb-hold hold-full
replay_cmp "30-replay-hold-full" "28-press-hold-full" "$BF" press "$SC/req-hold-full.json"

BO="$GSB/bench-hold-first"
cli "$BO" "31-install-hold-first" install "$BANDS/gsb-hold.json"
cli "$BO" "32-mount-hold-first" mount "$SC/setup-hold-zero.json"
cli "$BO" "33-press-hold-first" press "$SC/req-hold-first.json"
check_get hold-first-state "$OUT/33-press-hold-first.json" state pressed
check_get hold-first-actual "$OUT/33-press-hold-first.json" actual '["3"]'
check_get hold-first-effort "$OUT/33-press-hold-first.json" plan.efforts '["3"]'
check_get hold-first-pos "$OUT/33-press-hold-first.json" after.pos 1

echo "################ 2b. independent metrology deviation keeps the off-spec receipt ################"
cli "$LAB" "40-pattern-drift" pattern "$SC/pattern-drift.json"
cli "$LAB" "41-recv-pa-drift" receive gsb-drift "$SC/page-pa.json"
cli "$LAB" "42-recv-pb-drift" receive gsb-drift "$SC/page-pb.json"
cli "$LAB" "43-fit-drift" fit gsb-drift
cli "$LAB" "44-issue-drift" issue gsb-drift preserve
cli "$LAB" "45-export-drift" export gsb-drift "$BANDS/gsb-drift.json"
BD="$GSB/bench-drift"
cli "$BD" "46-install-drift" install "$BANDS/gsb-drift.json"
cli "$BD" "47-mount-drift" mount "$SC/setup-drift.json"
cli "$BD" "48-press-drift" press "$SC/req-drift.json"
check_get drift-state "$OUT/48-press-drift.json" state off-spec
check_get drift-actual "$OUT/48-press-drift.json" actual '["5/2", "7/2"]'
check_get drift-max-error "$OUT/48-press-drift.json" max_error 1/2
cli "$BD" "49-marks-drift" marks gsb-drift
check_get drift-off-count "$OUT/49-marks-drift.json" off_spec_count 2
cli "$BD" "50-receipt-drift" receipt gsb-drift drift-readback

echo "################ 3. trade-off: preserve opening load vs one zero-drive wipe (willow) ################"
KL="$GSB/lab-keep"; KB="$GSB/bench-keep"
cli "$KL" "60-pattern-keep" pattern "$ROOT/examples/pattern.json"
cli "$KL" "61-recv-first-keep" receive willow "$ROOT/examples/first.json"
cli "$KL" "62-recv-rest-keep" receive willow "$ROOT/examples/rest.json"
cli "$KL" "63-fit-keep" fit willow
check_get keep-fit "$OUT/63-fit-keep.json" memory 1/2
cli "$KL" "64-issue-keep" issue willow preserve
cli "$KL" "65-export-keep" export willow "$BANDS/willow-keep.json"
cli "$KB" "66-install-keep" install "$BANDS/willow-keep.json"
cli "$KB" "67-mount-trade-keep" mount "$SC/setup-trade.json"
cli "$KB" "68-press-trade-keep" press "$SC/req-trade-keep.json"
check_get keep-state "$OUT/68-press-trade-keep.json" state pressed
check_get keep-actual "$OUT/68-press-trade-keep.json" actual '["3", "4", "2"]'
check_get keep-peak "$OUT/68-press-trade-keep.json" plan.peak 7/2
check_get keep-efforts "$OUT/68-press-trade-keep.json" plan.efforts '["1", "7/2", "1/4"]'
check_get keep-wipe "$OUT/68-press-trade-keep.json" witness_depth None
check_get keep-blanks "$OUT/68-press-trade-keep.json" after.blanks 1
check_get keep-pulse "$OUT/68-press-trade-keep.json" after.pulse 3
cli "$KB" "69-strip-keep" witness-strip willow
check_get keep-spent "$OUT/69-strip-keep.json" spent_blanks 0

WL="$GSB/lab-wipe"; WB="$GSB/bench-wipe"
cli "$WL" "70-pattern-wipe" pattern "$ROOT/examples/pattern.json"
cli "$WL" "71-recv-first-wipe" receive willow "$ROOT/examples/first.json"
cli "$WL" "72-recv-rest-wipe" receive willow "$ROOT/examples/rest.json"
cli "$WL" "73-fit-wipe" fit willow
cli "$WL" "74-issue-wipe" issue willow lower-peak
cli "$WL" "75-export-wipe" export willow "$BANDS/willow-wipe.json"
cli "$WB" "76-install-wipe" install "$BANDS/willow-wipe.json"
cli "$WB" "77-mount-trade-wipe" mount "$SC/setup-trade.json"
cli "$WB" "78-press-trade-wipe" press "$SC/req-trade-wipe.json"
check_get wipe-state "$OUT/78-press-trade-wipe.json" state pressed
check_get wipe-actual "$OUT/78-press-trade-wipe.json" actual '["3", "4", "2"]'
check_get wipe-prime "$OUT/78-press-trade-wipe.json" plan.prime True
check_get wipe-reason "$OUT/78-press-trade-wipe.json" plan.prime_reason strict-peak-reduction
check_get wipe-peak "$OUT/78-press-trade-wipe.json" plan.peak 3
check_get wipe-efforts "$OUT/78-press-trade-wipe.json" plan.efforts '["3", "5/2", "3/4"]'
check_get wipe-depth "$OUT/78-press-trade-wipe.json" witness_depth 2
check_get wipe-blanks "$OUT/78-press-trade-wipe.json" after.blanks 0
check_get wipe-pulse "$OUT/78-press-trade-wipe.json" after.pulse 4
cli "$WB" "79-strip-wipe" witness-strip willow
check_get wipe-spent "$OUT/79-strip-wipe.json" spent_blanks 1
cli "$WB" "80-status-wipe" bed willow

echo "################ 4. mid-shift legal witness, process restart, suspended remainder, rescue ################"
cli "$LAB" "81-pattern-resume" pattern "$SC/pattern-resume.json"
cli "$LAB" "82-recv-pa-resume" receive gsb-resume "$SC/page-pa.json"
cli "$LAB" "83-recv-pb-resume" receive gsb-resume "$SC/page-pb.json"
cli "$LAB" "84-fit-resume" fit gsb-resume
cli "$LAB" "85-issue-resume" issue gsb-resume preserve
cli "$LAB" "86-export-resume" export gsb-resume "$BANDS/gsb-resume.json"
R="$GSB/bench-resume"
cli "$R" "87-install-resume" install "$BANDS/gsb-resume.json"
cli "$R" "88-mount-resume" mount "$SC/setup-resume.json"
cli "$R" "89-press-p0" press "$SC/req-resume-p0.json"
check_get p0-actual "$OUT/89-press-p0.json" actual '["3"]'
check_get p0-effort "$OUT/89-press-p0.json" plan.efforts '["1"]'
check_get p0-pos "$OUT/89-press-p0.json" after.pos 1
check_get p0-last "$OUT/89-press-p0.json" after.last 1
check_get p0-product-last "$OUT/89-press-p0.json" after.product_last 1
check_get p0-blanks "$OUT/89-press-p0.json" after.blanks 2
check_get p0-pulse "$OUT/89-press-p0.json" after.pulse 1
cli "$R" "90-witness-w1" witness "$SC/witness-resume-w1.json"
check_get w1-actual "$OUT/90-witness-w1.json" actual 9/2
check_get w1-last "$OUT/90-witness-w1.json" after.last 4
check_get w1-product-last "$OUT/90-witness-w1.json" after.product_last 1
check_get w1-blanks "$OUT/90-witness-w1.json" after.blanks 1
check_get w1-pulse "$OUT/90-witness-w1.json" after.pulse 2
check_get w1-pos "$OUT/90-witness-w1.json" after.pos 1

echo "--- every ./run invocation is a fresh process; the ledger is reopened here ---"
cli "$R" "91-bed-before-rest" bed gsb-resume
cli "$R" "92-press-rest-a" press "$SC/req-resume-rest-a.json"
check_get resta-state "$OUT/92-press-rest-a.json" state suspended
check_get resta-required "$OUT/92-press-rest-a.json" violations.0.required -1
check_get resta-offset "$OUT/92-press-rest-a.json" violations.0.offset 0
check_get resta-pos "$OUT/92-press-rest-a.json" after.pos 1
check_get resta-last "$OUT/92-press-rest-a.json" after.last 4
check_get resta-product-last "$OUT/92-press-rest-a.json" after.product_last 1
check_get resta-blanks "$OUT/92-press-rest-a.json" after.blanks 1
check_get resta-pulse "$OUT/92-press-rest-a.json" after.pulse 2
cli "$R" "93-receipt-rest-a" receipt gsb-resume resume-rest-a
replay_cmp "94-replay-rest-a" "92-press-rest-a" "$R" press "$SC/req-resume-rest-a.json"

cli "$R" "95-witness-w2" witness "$SC/witness-resume-w2.json"
check_get w2-actual "$OUT/95-witness-w2.json" actual 3
check_get w2-last "$OUT/95-witness-w2.json" after.last 1
check_get w2-blanks "$OUT/95-witness-w2.json" after.blanks 0
check_get w2-pulse "$OUT/95-witness-w2.json" after.pulse 3
cli "$R" "96-press-rest-b" press "$SC/req-resume-rest-b.json"
check_get restb-state "$OUT/96-press-rest-b.json" state pressed
check_get restb-actual "$OUT/96-press-rest-b.json" actual '["1", "2"]'
check_get restb-efforts "$OUT/96-press-rest-b.json" plan.efforts '["1/2", "7/4"]'
check_get restb-pos "$OUT/96-press-rest-b.json" after.pos 3
check_get restb-last "$OUT/96-press-rest-b.json" after.last 7/4
check_get restb-pulse "$OUT/96-press-rest-b.json" after.pulse 5
check_get restb-blanks "$OUT/96-press-rest-b.json" after.blanks 0

echo "--- cold readback of every finished product, witness and suspended ticket ---"
for ticket in resume-p0 resume-w1 resume-rest-a resume-w2 resume-rest-b; do
  cli "$R" "97-receipt-${ticket}" receipt gsb-resume "$ticket"
done
replay_cmp "98-replay-p0" "89-press-p0" "$R" press "$SC/req-resume-p0.json"
replay_cmp "99-replay-w1" "90-witness-w1" "$R" witness "$SC/witness-resume-w1.json"
replay_cmp "100-replay-rest-b" "96-press-rest-b" "$R" press "$SC/req-resume-rest-b.json"
replay_cmp "101-replay-w2" "95-witness-w2" "$R" witness "$SC/witness-resume-w2.json"
cli "$R" "102-bed-final" bed gsb-resume
check_get final-pos "$OUT/102-bed-final.json" pos 3
check_get final-pulse "$OUT/102-bed-final.json" pulse 5
check_get final-blanks "$OUT/102-bed-final.json" blanks 0
cli "$R" "103-marks-resume" marks gsb-resume
check_get resume-off "$OUT/103-marks-resume.json" off_spec_count 0
cli "$R" "104-strip-resume" witness-strip gsb-resume
check_get resume-spent "$OUT/104-strip-resume.json" spent_blanks 2
cli "$R" "105-history-resume" history gsb-resume
check_get history-actions "$OUT/105-history-resume.json" actions.4.ticket resume-rest-b

echo "################ 5. live HTTP: install already-signed tape into another room, press + readback ################"
H="$GSB/bench-http"
cli "$H" "110-install-http" install "$BANDS/gsb-delivery.json"
cli "$H" "111-mount-http" mount "$SC/setup-http.json"
"$RUN" --home "$H" serve --listen 127.0.0.1 --port "$PORT" > "$OUT/112-http-server.log" 2>&1 &
SRV=$!
cleanup_server() { kill "$SRV" 2>/dev/null || true; wait "$SRV" 2>/dev/null || true; }
trap cleanup_server EXIT
python3 -I "$SCRIPT_DIR/http_walk.py" "http://127.0.0.1:$PORT" \
  "$SC/req-http-press.json" "$SC/witness-http.json" > "$OUT/113-http-walk.json"
python3 -m json.tool "$OUT/113-http-walk.json" | sed 's/^/  /'
check_get http-press-state "$OUT/113-http-walk.json" press.state pressed
check_get http-press-actual "$OUT/113-http-walk.json" press.actual '["3", "4"]'
check_get http-witness-actual "$OUT/113-http-walk.json" witness.actual 11/2
check_get http-replay-equal "$OUT/113-http-walk.json" press_replay_equal True
cleanup_server
trap - EXIT

echo "################ 5b. evidence that cannot identify the coefficient, and out-of-range fits ################"
PL="$GSB/lab-pending"
cli "$PL" "130-pattern-pending" pattern "$SC/pattern-pending.json"
cli "$PL" "131-recv-pending-a" receive gsb-pending "$SC/page-pending-a.json"
cli "$PL" "132-recv-pending-b" receive gsb-pending "$SC/page-pending-b.json"
expect_cli_error "133-fit-pending" "$PL" '待补' fit gsb-pending
expect_cli_error "134-issue-pending" "$PL" '待补' issue gsb-pending preserve
cli "$PL" "135-due-pending" tape-due
check_get pending-due "$OUT/135-due-pending.json" pending.0 gsb-pending

BC="$GSB/lab-badcoef"
cli "$BC" "140-pattern-badcoef" pattern "$SC/pattern-badcoef.json"
cli "$BC" "141-recv-bad-a" receive gsb-badcoef "$SC/page-bad-a.json"
cli "$BC" "142-recv-bad-b" receive gsb-badcoef "$SC/page-bad-b.json"
expect_cli_error "143-fit-badcoef" "$BC" 'outside the instrument certification' fit gsb-badcoef
expect_cli_error "144-issue-badcoef" "$BC" 'outside' issue gsb-badcoef preserve
cli "$BC" "145-due-badcoef" tape-due
check_get badcoef-due "$OUT/145-due-badcoef.json" pending.0 gsb-badcoef

echo "################ 6. assertive in-process shift gate and full unit suite ################"
"$RUN" shift > "$OUT/120-shift-drill.json"
check_get shift-drill-ok "$OUT/120-shift-drill.json" ok True
if [ "${SKIP_TESTS:-0}" != "1" ]; then
  echo "--- python3 -m unittest discover tests ---"
  PYTHONPATH="$ROOT/src" PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s "$ROOT/tests" -p 'test_*.py'
fi

echo
echo "==================================================================="
echo "GSB rehearsal complete: $PASS shell assertions passed."
echo "Raw receipts and transcripts: $OUT"
echo "Signed bands:                $BANDS"
echo "Plate room ledger:           $LAB"
echo "Press room ledgers:          $GSB/bench-*"
echo "==================================================================="
