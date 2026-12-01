# 公交失物站点查询理解 · 业务规格

客运站失物登记员提交乘客失物检索留言。解析线路与方向、站名异写和夜班跨日时间，按设备枢纽消歧并生成站点联查范围。

最终输出为分站可执行的失物查询工单。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `rider_note`

记录字符规范化后的时间线索与原文区间，控制中文标点和全半角差异。

输入字段 `message`（str）。

可复算核对项 `clock_spans.0.minute`、`clock_spans.0.span`。

### `line_direction`

识别线路与明确方向，方向命中需位于往、向或开往的语义前缀后。

输入字段 `rider_text`（str）、`bus_lines`（obj）。

可复算核对项 `service_route.line`、`service_route.direction`。

### `station_alias`

按线路和方向裁剪站点，再在该范围取最长别名并保留等长冲突。

输入字段 `rider_text`（str）、`service_route`（obj）、`stops`（rows）。

可复算核对项 `station_candidates.0.code`。

### `trip_boundary`

解析服务日为运营班次切日；时间或昨天/今天互相冲突时不给出确切班次。

输入字段 `rider_text`（str）、`clock_spans`（rows）、`service_day`（int）、`cutover`（int）。

可复算核对项 `trip_time.operating_day`、`trip_time.minute`。

### `lost_ticket`

站点、车场和运营日形成联查工单。缺线路、时间或站点时保留候选与待补条目。

输入字段 `service_route`（obj）、`station_candidates`（rows）、`trip_time`（obj）、`max_stations`（int）。

可复算核对项 `decision`、`stations`、`dispatch_date`。

### `platform_reassignment`（独立对账，不进入主流水线）

登记员复核已发工单并出具改派单。旧单指令先与原留言逐条对账，不符则整张改派单冻结；再按更新后的站口索引分流：仍在册的原站口照旧派查、不另派，确认停用的旧站口指令失效；停用站口仅在替代站口核准时改派，部分核准则整单冻结等齐，避免叫错车场。

输入字段 `original_note`（str）、`original_dispatches`（rows）、`platform_index`（rows）、`approved_replacements`（rows）。

裁决取值 `ISSUE_REASSIGNMENT`（签发）或 `HOLD_REASSIGNMENT`（冻结，`reasons` 取 `RECONCILIATION_MISMATCH`、`REPLACEMENT_PENDING_APPROVAL`）。结果中 `query_platforms` 为可继续查询站口，`suspended_instructions` 为停用失效指令，`radio_dispatches` 以 `KEEP_QUERYING`/`REASSIGN` 区分照旧派查与改派，`pending_approvals` 为待核准旧站口。

可复算核对项 `decision`、`query_platforms`、`suspended_instructions`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
