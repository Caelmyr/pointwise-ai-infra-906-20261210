# 滚球台接棒接口

## 复测

`file-trials` 接收 `sheets`。每张表有 `board` 与 `entries`，记录包含 `attempt`、`track`、`setting`、`outcome`、`began` 和 `ended`。`gate` 确认过门，`window` 未见过门即停表，`cancelled` 是未启动取消。前两种记录用 0–3600 范围内的整数记录开始和结束，过门要在启动之后。零拍停表可以登记。取消的两个时刻为空。重复场次一致时归并，冲突会拒收。对单次上传，最多 150 张表与 2400 条观测。

`review` 用 `track`、`setting` 和可选 `ticks` 读取已记录过门的分布及原始场次计数。横轴按复测启动后的相对拍数。`evidence` 输出原始观测区间，可用 `outcome` 筛选、`limit` 限制。`compare` 接收 `books` 列表，比较互不重复的复测班组。`folio` 输入 `attempt` 查看单条登记或留空查所有轨档的质检信息。

## 展台

`open-show` 接收 `run`、`track`、`setting`、`attendant`、`stage` 和 `deadline`。每个展台场次有独立时钟，开始于第 0 拍。相同 `run` 可按原内容重读。`log-mark` 用 `run`、`note`、`kind`、`beat`、`source` 提交现场标记，`halt` 还需要 `reason`。光门标记须来自该场的光门观察员。时钟和停场由展台工位记录。合法记录可同拍，已录光门保留首次事件。停场后仍可查询原标记。`timeline` 支持 `run` 及可选 `source`、`since`、`until`。`cue` 用 `run`、`note` 读取具体标记。`schedule` 查看展台的场次和人员，可按 `stage` 查询。`attendant` 展示具体场次时钟与信号来源。

## 接棒工作单

`write-notice` 用 `order`、`run`、`tour` 及 `mode` 签发提示。`fixed` 填 `due`，`observed` 填 `observer`，观察员须与场次一致。从 `pickup` 取 `order` 对应的 `digest`、状态、时间承诺和观察职责。导览组对同一张单输入 `order`、`digest` 和 `evidence` 标记 id 执行 `release`。固定单需要足够晚的时钟标记，观察单认实际过门证据。成功后回执指出接棒时间与来源。正常重试返回已签收的同一份回执。已取单遇提前停场时，未签收工作变为 `withdrawn`。

`queue` 查看待接棒的时刻表及观察员在岗情况。`transcript` 用 `run` 查看包含回执依据的实际场次存档。`inventory` 总览写入版本及记录引用。非法请求使用 HTTP 400、CLI 退出码 1。因停场、证据类型或已经签收导致无法接棒使用 HTTP 409、CLI 退出码 2。
