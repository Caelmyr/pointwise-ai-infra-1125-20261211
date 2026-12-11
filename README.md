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

[数据记录](docs/SPEC.md)与[账室设计](docs/DESIGN.md)说明装置状态、回执和班次版本。

## 可选 Docker Compose

```sh
docker compose up -d --build
docker compose logs app
docker compose down
```

默认只绑定本机 TCP 23010。制版和检验都可直接用本机命令运行。
