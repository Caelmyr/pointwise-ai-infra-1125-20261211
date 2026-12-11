# 目标带、实压和见证记录

- 图版 `edition` 固定纸料标识 `stock`、必需的物理校样 `coupons`、按绝对位置排的 `depths` 和 `limit`。图版位置从 0 开始。
- 校样页包含 `fragment, stock, samples`。行字段为 `coupon, revision, previous, effort, depth, weight, visible`。有效行必须对应登记的实物。`visible=false` 可带空载荷或任意占位载荷，一律不计证据。最高有效修订采用，内容相同的重送（同修订同读数）不会增加证据；同最高修订不同内容则显示待补/争议。分片顺序、页顺序、单页/多页分片大小、同名页重送与异名镜像重送都不改变归并后的证据摘要和系数。
- 制版拟合是全批唯一共同系数的**重量加权最小二乘**：模型 `depth = effort + memory * previous`，最小化 `Σ weight*(depth-effort-memory*previous)^2`，闭式解 `memory = Σ weight*previous*(depth-effort) / Σ weight*previous^2`（即记录中的 `cross/incoming_squared`），不是各券比值的简单平均。分母为 0（没有非零上一拍证据）时系数不可辨别，明确报“待补”（CLI 退出 2）。拟合值落在装置认证区间 `[0,1]` 外时拒绝签发、不发默认值；`issue` 在写入版带前失败，`tape-due` 仍把该版列为 pending。
- 装台证书记录 `edition, stock, initial, blank_count, measured_memory`。`initial` 为装台后的前一次实际驱动（机器 `last` 与 `product_last` 的初值）。`measured_memory` 来自压台计量，独立于车间拟合值；它只用于设备实际压痕（产品回读与见证片读数），不参与版带驱动求解。装台证书仅能按同一内容重送。
- 版带 `relief/edition-1` 用内容指纹绑定图版、拟合系数、证据摘要和采用方式。两种方式 `preserve` 与 `lower-peak` 可在签发时选择；同一版房同一 edition 的 adopted 带只允许同一内容，换模式需另起账室或新 edition。同一版装台后不得覆盖已有带；JSON 版带可导出、硬链接交付并在第二个 SQLite 账室冷装，读端无需上游采集表。
- `press` 请求字段是 `edition, ticket, start, span`。`start` 必须等于下一处物理纸带位置（绝对位置，含续印段），`span` 是连续位置数；目标深度始终取自版带窗口，请求不携带目标。见证 `witness` 请求只含 `edition, ticket, effort`，消耗一张空白见证片，不推进产品带。设备脉冲计量覆盖见证与产品两类动作（抹载零驱动另计一个脉冲并消耗一张片）。
- 驱动允许范围为 `0` 到版带上限 `limit`，含端点。求解按签发系数与压台**当前物理上一拍 `last`**（见证也是同一压头的真实节拍，会移动 `last`；`product_last` 只记录上次成品段尾拍供审计）逐位反解唯一驱动序列；每个反解驱动都必须落在闭区间内，不做静默裁剪。若整段找不到合规驱动，返回业务回执 `state:"suspended"`（含 `reason:"segment-has-no-compliant-drive"`、逐位 `violations` 与未裁剪 `plan.efforts`），回执照常入账、可按票号回读、可冷回放；纸带位置、`last`、`product_last`、空白片余额和脉冲数全部保持原值。已录挂起同票号规范化重送返回原回执且不再压印；可用新票号在当时状态下再试。
- `lower-peak` 只允许在首个成品段（`pos==0`）使用一张空白片做零驱动抹载，且仅当：抹载后整段可交付而保留余载不可交付，或抹载严格降低该段产品峰值。无片、峰值持平时仍走原本可行的 `preserve` 计划并保留空白片。首段之后不得自动补见证片或倒带。抹载片实测深度按设备独立系数回读（零驱动压合的余载读数），登记在回执 `witness_depth` 与 `witness-strip.automatic`。
- 输入用整数或约简化存储的 `p/q` 字符串。实际值、推导量和差异输出为分数字符串。合法范围由版带与证书决定。记录中 `last` 是装置上一拍，`product_last` 是上次成品段尾拍。
- 相同工单票号的规范化输入可幂等重送，已有结果保持固定（字节级一致）。不同操作类型共享票号空间。同号内容不同拒绝。已录挂起不会自动重算，可用新号再试。
- CLI 对业务回执（含 `pressed/off-spec/witnessed/suspended/*-hold`）返回 0，对无效请求/契约拒绝返回 2。HTTP 对业务回执返回 200，对无效请求返回 422，未知路由为 404。
- 复跑入口：`scripts/shift_rehearsal.sh` 用真实 CLI（每步独立进程）与一个真实 HTTP 服务走完全部班次场景并保存回执到 `work/gsb/out`；`./run shift-proofs` 输出校样不变性矩阵，`./run shift` 是带数值断言的全流程自检；`tests/test_shift.py` 覆盖加权拟合、挂起、见证插队续印、取舍与偏差回执。
