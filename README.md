# ReliefLab 浮雕压痕工坊

## 本机运行（Python 3.11 标准库）

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python3 -m relieflab demo
./run fault-replay
./run bench --count 20
```

日常演练将版带在两个账室交接，装台后读取实压深度。故障回放保留错位件的原回执，新增正确请求继续压版。`bench` 统计完成的实压数量、吞吐量、分段耗时分位数和 Python 峰值内存。装置和纸带由本地程序模拟。

## 实际命令链

```sh
./run --home work/lab pattern examples/pattern.json
./run --home work/lab receive willow examples/first.json
./run --home work/lab receive willow examples/rest.json
./run --home work/lab fit willow
./run --home work/lab issue willow preserve
./run --home work/lab export willow work/band.json
./run --home work/bench install work/band.json
./run --home work/bench mount examples/setup.json
./run --home work/bench press examples/product.json
./run --home work/bench serve --port 23010
```

`GET /routes` 列全接口。`POST /press` 采用 `examples/product.json` 的字段。`POST /witness` 接受 `examples/witness.json`。`GET /receipt/willow/proof` 回读回执。`./run --help` 可查看其他 CLI 动作。

## GSB 班次复跑（加权拟合 / 挂起 / 抹载取舍 / 见证续印）

```sh
scripts/shift_rehearsal.sh                 # 真实 CLI 全链路 + 真实 HTTP + 全部单测
SKIP_TESTS=1 scripts/shift_rehearsal.sh    # 只跑 CLI/HTTP 展示
./run shift-proofs                         # 两个任务校样在重排/重送/遮挡/分片下的证据矩阵
./run shift                                # 带精确数值断言的全流程自检（临时账室）
PYTHONPATH=src python3 -m unittest tests.test_shift -v
```

脚本使用独立账室 `work/gsb/lab`（版房）与 `work/gsb/bench-*`（各压印室），只清理自己的 `work/gsb/`，不触碰上面的 `work/lab`、`work/bench` 和 `work/band.json`。每步原始回执保存在 `work/gsb/out/`，签发版带在 `work/gsb/bands/`。固定数值结论：

- 任务校样 `(2,1,3,2)`、`(4,1,2,1)` 的重量加权最小二乘系数为 `1/2`（旧的等权比值平均会错成 `5/8`）；证据摘要 `84627112…f5c243` 在重排、重送、遮挡、分片合并下不变。
- 签发带 `memory=1/2`，冷装到证书 `measured_memory=1/2、initial=2、limit=4` 的台架，交付 `[3,4]`，驱动 `[2,3]`，实物回读 `['3','4']`。
- 初始上一拍 `0` 的新台请求 `[3,1]` 全段：第二位反解驱动 `-1/2` 越界，回执 `state=suspended`，位置/上一拍/片/脉冲全不变；同规格首位置 `[3]` 用驱动 `3` 正确交付。
- 独立计量系数偏差（证书 `1/4`）时可行计划仍产出 `off-spec` 回执，实际读数 `['5/2','7/2']` 与不合格标记保留可回读。
- `[3,4,2]、initial=4、c=1/2、一片空白`：`preserve` 驱动 `[1,7/2,1/4]`、产品峰值 `7/2`、余片 1、无抹载；`lower-peak` 首段零驱动抹载（抹载片实测深度 `2`）后驱动 `[3,5/2,3/4]`、峰值 `3`、余片 0，成品均为 `[3,4,2]`。
- `[3,1,2]、initial=4、两片空白`：首位置驱动 `1` 交付 `[3]`；驱动 `4` 见证实读 `9/2` 并把装置上一拍移到 `4`；重开后余段 `[1,2]` 反解首位需 `-1` → 挂起；再用驱动 `1` 见证（实读 `3`，上一拍归 `1`），新票号 `resume-rest-b` 以驱动 `[1/2,7/4]` 交付 `[1,2]`；五张票（成品/见证/挂起/见证/成品）冷回放全部字节一致且不再压印，终态 `pos=3,pulse=5,blanks=0`。

完整实际回执与状态变化见 [班次报告](docs/SHIFT-REPORT.md)。

[数据记录](docs/SPEC.md)与[账室设计](docs/DESIGN.md)说明装置状态、回执和班次版本。

## 可选 Docker Compose

```sh
docker compose up -d --build
docker compose logs app
docker compose down
```

默认只绑定本机 TCP 23010。制版和检验都可直接用本机命令运行。
