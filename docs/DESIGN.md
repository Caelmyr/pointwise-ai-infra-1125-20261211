# 制版、见证和实际续印

`pattern` 为产品位置与材料建清册，`readings` 收不同采集台送来的物理校样及修订。一个逻辑采集批的证据摘要不受页宽、遮挡和重送影响。

`estimate` 汇报余载系数及分片成对诊断，`edition` 将目标深度和校准证据并入唯一版带。可物理移交 JSON 文件，在第二个 SQLite 账室冷装。读端无需看到上游采集表。

`drive` 按选定长度和进入负载预演指令，给实际压印提供候选。`bed` 记录实际压合后的深度和纸带位置、余载和见证片余额。见证在同一个事务账本中登记，独立于产品位置。重复票号恢复原操作结果，按新号处理的新操作再检查当时的状态。

`drill` 构造分别持久化的工作台和压台。CLI 与 HTTP 共享一套模拟装置和账本。程序只依赖 Python 标准库，本地用 SQLite 默认持久化配置。

## 班次修正（GSB）

- `estimate/moments.py` 的 `fitted_memory` 改为重量加权最小二乘 `cross/squares`，与 `contribution` 的充分统计量一致；旧的比值算术平均不再用于签发。
- `drive/solve.py` 的 `inverse` 给出唯一的精确反解和逐位越界 `violations`，不再把越界驱动裁剪成“ready”。`strategy` 以机器物理 `last`（含中途见证节拍）为进入余载；`lower-peak` 抹载只在首段且满足“可交付性挽救或严格降峰”时启用。
- `bed/service.py` 对整段无合规驱动的请求落 `state:"suspended"` 回执：回执入 `actions` 可回读、可冷回放，但 `machines` 一行完全不变。设备证书 `measured_memory` 只出现在实际读回路径。
- `shift_rehearsal.py` 与 `scripts/shift_rehearsal.sh`、`tests/test_shift.py` 是同一套数值预期的三种入口：断言自检、真实 CLI/HTTP 复跑、单元回归。
