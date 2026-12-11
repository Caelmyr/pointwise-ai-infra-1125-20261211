# GSB 班次修正报告：制版拟合、挂起续印与抹载取舍

本报告由 `scripts/shift_rehearsal.sh` 的真实 CLI/HTTP 复跑产出（末次运行：**109 项 shell 断言全部通过，`unittest` 72 项全部通过**）。原始回执在 `work/gsb/out/*.json`，签发版带在 `work/gsb/bands/`。所有数值为精确分数。

## 1. 根因与修改

| 问题 | 旧行为 | 修正 |
|---|---|---|
| 系数拟合 | `fitted_memory` 对各券 `(depth-effort)/previous` 做**等权平均**，忽略 `weight`；任务校样会得到 `5/8` | 改为重量加权最小二乘 `cross/squares = Σw·p·(d-e) / Σw·p²`（`src/relieflab/estimate/moments.py`），并在 `fit` 回执给出 `estimator`、最小加权平方误差、可辨别性 |
| 越界驱动 | `inverse` 把越界反解驱动静默裁剪到 `[0,limit]` 且永远返回 `ready`，导致整段压成不合格还推进纸带 | 精确反解 + 逐位 `violations`，越界即 `state:"suspended"`；`bed` 落挂起回执且不提交任何状态变化（`drive/solve.py`、`bed/service.py`） |
| 见证插队 | 续印规划入口用 `product_last`（上次成品尾拍），而实际回读用机器 `last`；中途见证后两者分叉，目标与压痕不一致 | `strategy` 以物理上一拍 `state['last']` 为入口；`product_last` 保留为审计字段 |
| 签发闸门 | 拟合值越界/不可辨别时语义不够明确 | 全零上一拍 → `Stop … 待补`；WLS 超出 `[0,1]` → `Stop … refuse to issue … no default`；`issue` 在写带前失败，`tape-due` 仍列 pending |
| 复跑与回归 | 仅有正常样例 | 新增 `scripts/shift_rehearsal.sh`、`scripts/gsb_view.py`、`scripts/http_walk.py`、`src/relieflab/shift_rehearsal.py`（CLI `./run shift` / `shift-proofs`）、`tests/test_shift.py`（11 个新测试） |

接口保持不变：命令集只增不改；版带格式仍为 `relief/edition-1` 与内容指纹 `tape`；回执信封字段（`state/plan/target/actual/before/after/…`）与票号幂等、SQLite 账本、CLI 退出码/HTTP 状态码约定全部保留（挂起是业务回执，CLI 0、HTTP 200）。

## 2. 制版：两个不同页的校样与 WLS 系数

校样（各占一页 `scenarios/gsb/page-pa.json`、`page-pb.json`）：

| coupon | previous | effort | depth | weight | 残差 `d-e` | `w·p²` | `w·p·(d-e)` |
|---|---:|---:|---:|---:|---:|---:|---:|
| pa | 2 | 1 | 3 | 2 | 2 | 8 | 8 |
| pb | 4 | 1 | 2 | 1 | 1 | 16 | 4 |
| 合计 | | | | | | **24** | **12** |

`memory = 12/24 = 1/2`，最小加权平方误差 `9 - 12²/24 = 3`。旧等权比值平均为 `((3-1)/2 + (2-1)/4)/2 = (1 + 1/4)/2 = 5/8` —— 这正是“工单目标与实物压痕不一致”的来源：若按 `5/8` 签发，Part 1 首段驱动会是 `7/4` 而非 `2`，在设备真实系数 `1/2` 下首压深度为 `11/4 ≠ 3`。

证据摘要 `8462711217914e2e46b2d6c466a3af658e7f7aabe339b54b3a261307e9f5c243` 在以下对照下**完全相同**（`./run shift-proofs`）：

- 两页顺序对调（先 pb 后 pa）；
- 两个校样合并到同一页（分片大小变化）；
- 追加两条 `visible:false` 遮挡行（含一条冒用 pa 标签的 99 占位行，`masked=2`）；
- 同页同名重送（`state=replayed`）与异名碎片镜像重送（新页 accepted，但归并去重后证据不变）。

最高有效修订机制沿用 `readings/shards.py`：同券取最大 `revision`；同修订同读数集合去重，同修订不同读数判争议。

## 3. Part 1 — 版房签发 → 另一账室冷装 → 实压回读

命令链（脚本第 1 节，家目录 `work/gsb/lab` 与 `work/gsb/bench-delivery` 是两个独立 SQLite 账室）：

```sh
./run --home work/gsb/lab pattern scenarios/gsb/pattern-delivery.json
./run --home work/gsb/lab receive gsb-delivery scenarios/gsb/page-pa.json
./run --home work/gsb/lab receive gsb-delivery scenarios/gsb/page-pb.json
./run --home work/gsb/lab fit gsb-delivery          # memory=1/2 cross=12 squares=24
./run --home work/gsb/lab issue gsb-delivery preserve
./run --home work/gsb/lab export gsb-delivery work/gsb/bands/gsb-delivery.json
./run --home work/gsb/bench-delivery install work/gsb/bands/gsb-delivery.json
./run --home work/gsb/bench-delivery mount scenarios/gsb/setup-delivery.json  # initial=2 blanks=0 measured=1/2
./run --home work/gsb/bench-delivery press scenarios/gsb/req-delivery.json
```

签发版带指纹 `tape=c4df5d87…93f2db`（`memory="1/2", mode="preserve", evidence=84627112…`）。台架证书：设备独立计量系数 `measured_memory=1/2`、初始上一拍 `initial=2`、驱动上限 `limit=4`。

实际回执 `out/13-press-delivery.json`（票号 `delivery-main`）关键内容：

```json
{"state":"pressed","ticket":"delivery-main","start":0,"span":2,
 "target":["3","4"],"actual":["3","4"],"error":["0","0"],"max_error":"0","meets_design":true,
 "plan":{"state":"ready","efforts":["2","3"],"peak":"3","assumed":"2","prime":false,"violations":[]},
 "before":{"pos":0,"last":"2","product_last":"2","blanks":0,"pulse":0,"entered":false},
 "after": {"pos":2,"last":"3","product_last":"3","blanks":0,"pulse":2,"entered":true}}
```

推导：位 0 驱动 `3 - (1/2)·2 = 2`，设备回读 `2 + (1/2)·2 = 3`；位 1 以上一拍 `2` 反解 `4 - (1/2)·2 = 3`，回读 `3 + 1 = 4`。`received-file` 把压室回执带回版房比对，`bound=true`。同票重放得到字节一致回执（`out/30…` 同类 cmp 校验）。

## 4. Part 2 — 整段不可行的挂起与可交首位置对照

新台 `work/gsb/bench-hold-full`，证书 `initial=0, blank_count=0, measured_memory=1/2`，版带 `gsb-hold` 目标 `[3,1]`。请求 `hold-full`（start=0, span=2）：

```json
{"state":"suspended","reason":"segment-has-no-compliant-drive","ticket":"hold-full",
 "target":["3","1"],
 "plan":{"state":"suspended","efforts":["3","-1/2"],"peak":"3","assumed":"0",
         "violations":[{"offset":1,"required":"-1/2","allowed_low":"0","allowed_high":"4",
                        "clipped_effort":"0","side":"below-zero"}]},
 "violations":[{"offset":1,"required":"-1/2", … }],
 "before":{"pos":0,"last":"0","product_last":"0","blanks":0,"pulse":0,"entered":false},
 "after": {"pos":0,"last":"0","product_last":"0","blanks":0,"pulse":0,"entered":false}}
```

机理：首位驱动 `3` 合规；它造成的余载是 `(1/2)·3 = 3/2`，第二位要压到目标 `1`，反解驱动 `1 - 3/2 = -1/2 < 0`，闭区间 `[0,4]` 内不存在合规序列。旧实现会裁剪成 `0` 并实压出 `3/2`（假合格/不合格还推进纸带）；现在挂起回执入账可回读（`receipt gsb-hold hold-full`），同票重放字节一致且不压印，机器五项状态全部原值。新票号 `hold-retry` 在同一状态下再次得到挂起（单测）。

同规格对照账室 `work/gsb/bench-hold-first`（同一版带、同一证书）只请求首个位置 `hold-first`（span=1，目标 `[3]`）：

```json
{"state":"pressed","target":["3"],"actual":["3"],"max_error":"0",
 "plan":{"efforts":["3"],"peak":"3","assumed":"0"},
 "after":{"pos":1,"last":"3","product_last":"3","blanks":0,"pulse":1}}
```

**独立计量偏差保留不合格回执**：账室 `work/gsb/bench-drift` 装同一系数 `1/2` 的 `gsb-delivery` 带，但证书 `measured_memory="1/4"`、`initial=2`。计划仍为 `[2,3]`（按签发系数），设备独立读回：

```json
{"state":"off-spec","ticket":"drift-readback","target":["3","4"],
 "actual":["5/2","7/2"],"error":["-1/2","-1/2"],"max_error":"1/2","meets_design":false,
 "after":{"pos":2,"last":"3","pulse":2}}
```

`marks` 保留两条不合格印记（`off_spec_count=2`），`receipt gsb-drift drift-readback` 可随时取回。证书系数自始至终只出现在 `actual`/见证读回路径。

## 5. Part 3 — 保留开头余载 vs 一张抹载片的取舍

同一目标 `[3,4,2]`、`limit=4`、`initial=4`、签发系数 `1/2`、每台装 **1 张**空白片；两种签发方式各用独立版房+压室（`work/gsb/lab-keep`+`bench-keep` 签 `preserve`；`lab-wipe`+`bench-wipe` 签 `lower-peak`；两条版带指纹不同）。

| 记录项 | `preserve`（票 `trade-keep`） | `lower-peak`（票 `trade-wipe`） |
|---|---|---|
| 成品深度（实物回读） | `['3','4','2']`，误差全 0 | `['3','4','2']`，误差全 0 |
| 产品驱动序列 | `[1, 7/2, 1/4]` | 抹载后 `[3, 5/2, 3/4]` |
| **产品峰值驱动** | **`7/2`（3.5）** | **`3`**（严格降低 `1/2`） |
| 空白片余额 | **1**（不增加任何动作，pulse=3） | **0**（消耗首张片，pulse=4） |
| 抹载片实测深度 | 无（`witness_depth=null`，strip `automatic=[]`） | **`2`** = `0 + (1/2)·4`（零驱动抹载把开头余载 4 清掉的实测读数） |
| 回执状态 | `pressed` | `pressed`，`plan.prime=true, prime_reason="strict-peak-reduction", direct_peak="7/2", cleared_peak="3"` |

何时值得消耗首张空白片：当首段产品峰值受驱动/工装应力约束、且抹载能把峰值严格压低（本例 `3.5 → 3`，降幅约 14%），或保留余载导致整段无合规驱动而抹载后可交付时。若峰值持平（如单测 `test_same_peak_keeps_spare_blank` 的 `[2,3]、initial=0` 两种入口同为峰值 2）或没有空白片，规则强制走原可行计划、保留片源（`tests/test_delivery.py::test_no_blanks_needs_no_synthetic_reset_for_feasible_product` 与 `tests/test_shift.py` 覆盖）。抹载只允许在 `pos==0` 的首个成品段；首段之后不会自动补见证片或倒带（`test_automatic_entry_sheet_can_only_be_used_at_opening`）。工坊可任选一种作为本班实际开工方式，两条链路都已用真实 CLI 完成实压与回读。

## 6. Part 4 — 中途见证、停进程重开、挂起、校验见证与新票续印

版带 `gsb-resume`（目标 `[3,1,2]`，指纹 `ab76ff83…80e7`），账室 `work/gsb/bench-resume`，证书 `initial=4, blank_count=2, measured_memory=1/2`。每个 `./run` 都是新进程，账本在 SQLite 中持久。

| 序 | 票号 / 操作 | 实际处置与回执要点 | 状态变化（pos, last, product_last, blanks, pulse） |
|---|---|---|---|
| 1 | `resume-p0` 产品 `start=0,span=1` | `pressed`，驱动 `[1]`，实读 `['3']` | `(0,4,4,2,0)` → `(1,1,1,2,1)` |
| 2 | `resume-w1` 见证 `effort=4` | `witnessed`，同一压头实压，读回 `4+(1/2)·1 = 9/2` | → `(1,**4**,1,1,2)`；纸带不动，`product_last` 仍为 1 |
| 3 | （新进程）`resume-rest-a` 产品 `start=1,span=2`（余段 `[1,2]`，用原版带） | **`suspended`**：以物理上一拍 `last=4` 求解，首位反解 `1-(1/2)·4 = -1` 越界；计划 `['-1','5/2']`，violation offset 0 required `-1` | 前后完全相同 `(1,4,1,1,2)`，挂起票入账 |
| 4 | `resume-w2` 另一张空白片见证 `effort=1` | `witnessed`，读回 `1+(1/2)·4 = 3`（对系数 `1/2` 的独立校验），压头节拍归 1 | → `(1,**1**,1,**0**,3)` |
| 5 | `resume-rest-b` **新票号** 同一余段 `start=1,span=2` | `pressed`，驱动 `['1/2','7/4']`，实读 `['1','2']` 零误差 | → `(3,7/4,7/4,0,5)` |

冷回放（再次开新进程，`receipt` 回读 + 用原请求文件重放）：

- 五张票 `resume-p0 / resume-w1 / resume-rest-a / resume-w2 / resume-rest-b` 的 `GET receipt` 与首次回执完全相等；
- 用原请求体再次 `press/witness` 得到的回执与原文件 **字节级 `cmp` 一致**（脚本 `98–101` 步），不产生新压印；
- 终态 `bed`：`pos=3, last=7/4, product_last=7/4, blanks=0, pulse=5`；
- `marks` 恰为位置 `0,1,2`，深度 `3,1,2` 全部命中，`off_spec_count=0`；
- `witness-strip`  manual 读数 `['9/2','3']`，`spent_blanks=2`；`history` 共 5 条动作，第 3 条即挂起票。

这解释了任务中“有见证操作的班次”为何旧工程会工单/实物不一致：驱动 4 的见证是同一压头的真实节拍，必须成为下一段的进入余载；挂起机制把不可行请求冻结为可回读票据，而一张低驱动校验见证把装置上一拍校正到与产品链尾拍一致后，新票号即可交付同一余段。

## 7. HTTP 展示

脚本第 5 节在 `work/gsb/bench-http`（冷装同一条 `gsb-delivery` 带、证书 `initial=2,blank_count=1,measured=1/2`）启动 `./run serve --port 23019`，`scripts/http_walk.py` 经真实 HTTP：

- `POST /press`（票 `http-main`，0–2）→ 200 `pressed`，`actual=['3','4']`；
- `POST /witness`（票 `http-w1`，effort 4；此时产品尾拍为 3）→ 200 `witnessed`，`actual='11/2'`，终态 `pos=2,pulse=3,blanks=0,last='4'`；
- `GET /receipt/gsb-delivery/http-main` 取回同一回执；同票再 `POST /press` 返回原回执（`press_replay_equal=true`）；
- 未知路由 404、契约错误 422 的既有约定不变（`tests/test_drill.py` 与新增 `tests/test_shift.py::test_http_suspension_and_receipt_readback` 覆盖 HTTP 挂起+回读）。

## 8. 拒绝路径（真实 CLI 退出码 2）

- `gsb-pending`：两枚校样 `previous=0`（证据齐全但系数不可辨别）→ `fit`/`issue` 均退出 2：
  `{"error":"no witnessed previous drive: the common coefficient is not identifiable from this evidence; collect a discriminating remeasure (待补)"}`；`tape-due` 中 `pending=["gsb-pending"]`，无版带签发。
- `gsb-badcoef`：校样 `(p,e,d,w)=(1,0,2,1)`、`(2,0,4,1)` → WLS `=10/5=2` → `fit`/`issue` 退出 2：
  `{"error":"weighted least-squares coefficient 2 is outside the instrument certification range [0,1]; refuse to issue a tape and do not substitute a default coefficient"}`；`tape-due` 中 `pending=["gsb-badcoef"]`。

## 9. 复跑与测试

```sh
# 一键真实 CLI/HTTP 展示（清理并重建 work/gsb；不影响 work/lab、work/bench、work/band.json）
scripts/shift_rehearsal.sh
# 仅证据矩阵 / 全流程断言
./run shift-proofs
./run shift
# 全部单测（原 61 个 + 新增 11 个 = 72）
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
```

末次结果：`Ran 72 tests … OK`；脚本末尾 `GSB rehearsal complete: 109 shell assertions passed.`。既有 README 命令链（`work/lab`→`work/bench`，票 `proof`）复跑仍得 `actual=['3','4','2']`；`demo/fault-replay/reorder-demo/witness-demo/segment-demo/witness-replay/parcel-demo/total-demo/workstation-demo/bench` 全部演练命令冒烟通过。既有作品与签发版带（如 `work/band.json`、`work/lab`、`work/bench`）在新脚本运行后原样保留。
