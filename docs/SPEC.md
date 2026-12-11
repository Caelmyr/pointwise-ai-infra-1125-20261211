# 目标带、实压和见证记录

- 图版 `edition` 固定纸料标识 `stock`、必需的物理校样 `coupons`、按绝对位置排的 `depths` 和 `limit`。图版位置从 0 开始。
- 校样页包含 `fragment, stock, samples`。行字段为 `coupon, revision, previous, effort, depth, weight, visible`。有效行必须对应登记的实物。`visible=false` 可带空载荷。最高有效修订采用，内容相同的重送不会增加证据；同最高修订不同内容则显示待补。
- 装台证书记录 `edition, stock, initial, blank_count, measured_memory`。`initial` 为装台后的前一次实际驱动。`measured_memory` 来自压台计量，独立于车间拟合值。装台证书仅能按同一内容重送。
- 版带 `relief/edition-1` 用内容指纹绑定图版、拟合系数、证据摘要和采用方式。两种方式可在签发时选择。同一版装台后不得覆盖已有带。
- `press` 请求字段是 `edition, ticket, start, span`。`start` 必须等于下一处物理纸带位置，`span` 是连续位置数。见证 `witness` 请求只含 `edition, ticket, effort`，消耗一张空白见证片，不推进产品带。设备脉冲计量覆盖见证与产品两类动作。
- 输入用整数或约简化存储的 `p/q` 字符串。实际值、推导量和差异输出为分数字符串。合法范围由版带与证书决定。记录中 `last` 是装置上一拍，`product_last` 是上次成品段尾拍。
- 相同工单票号的规范化输入可幂等重送，已有结果保持固定。不同操作类型共享票号空间。同号内容不同拒绝。已录挂起不会自动重算，可用新号再试。
- CLI 对业务回执返回 0，对无效请求返回 2。HTTP 对业务回执返回 200，对无效请求返回 422，未知路由为 404。
