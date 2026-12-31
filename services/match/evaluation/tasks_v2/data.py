"""Data-analysis track: dirty CSV/JSON metric extraction."""

from __future__ import annotations

import json

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# Data analysis (4)
# ---------------------------------------------------------------------------


def _data_tasks() -> list[EvaluationTask]:
    funnel_csv = """event_id,user_id,event_name,ts,channel,user_agent
e001,u1,visit,2026-11-01T08:00:00+08:00,web,Chrome
e002,u1,signup,2026-11-01T08:05:00+08:00,web,Chrome
e003,u1,add_to_cart,2026-11-01T08:10:00+08:00,web,Chrome
e004,u1,purchase,2026-11-01T08:20:00+08:00,web,Chrome
e005,u2,visit,2026-10-31T16:30:00Z,app,Safari
e006,u2,signup,2026-11-01T00:40:00+08:00,app,Safari
e007,u2,add_to_cart,2026-11-01T00:42:00+08:00,app,Safari
e008,u3,visit,2026-11-01T10:00:00+08:00,email,Chrome
e009,u3,signup,2026-11-01T10:10:00+08:00,email,Chrome
e010,u3,purchase,2026-11-01T10:20:00+08:00,email,Chrome
e011,u4,visit,2026-11-01T11:00:00+08:00,app,Safari
e012,u4,add_to_cart,2026-11-01T11:05:00+08:00,app,Safari
e013,u4,purchase,2026-11-01T11:15:00+08:00,app,Safari
e014,u5,visit,2026-11-01T12:00:00+08:00,email,Chrome
e015,u5,signup,2026-11-01T12:05:00+08:00,email,Chrome
e016,u5,add_to_cart,2026-11-01T12:10:00+08:00,email,Chrome
e017,u5,purchase,2026-11-01T12:20:00+08:00,email,Chrome
e003,u1,add_to_cart,2026-11-01T08:10:00+08:00,web,Chrome
e018,u6,visit,2026-11-01T13:00:00+08:00,web,Mozilla/5.0 (compatible; Googlebot/2.1)
e019,u6,signup,2026-11-01T13:05:00+08:00,web,Googlebot
e020,qa_1,visit,2026-11-01T14:00:00+08:00,web,Chrome
e021,qa_1,signup,2026-11-01T14:10:00+08:00,web,Chrome
e022,u7,visit,2026-10-31T15:59:59Z,web,Chrome
e023,u7,visit,2026-11-01T16:30:00Z,web,Chrome
e024,u8,visit,2026-11-01T15:59:00Z,web,Chrome
e025,u8,purchase,2026-11-01T15:59:30Z,web,Chrome
e026,u9,visit,2026-11-01T09:00:00+08:00,web,Chrome
e027,u9,signup,2026-11-01T09:05:00+08:00,web,HeadlessCrawler"""
    funnel_prompt = f"""请分析下面的事件日志（半天漏斗，目标日 2026-11-01，时区 +08:00）：

```csv
{funnel_csv}
```

清洗规则：
1. 按 `event_id` 去重：重复的 `event_id` 只保留一条。
2. 逐事件过滤：删除 `user_id` 以 `qa_` 开头的事件；删除 `user_agent` 包含 `bot` 或 `crawler`（忽略大小写）的事件。
3. 仅保留时间戳 `ts` 转为 UTC+8 后落在 `[2026-11-01T00:00:00+08:00, 2026-11-02T00:00:00+08:00)` 的事件。
4. 漏斗各步骤按**去重用户数**统计：`visit`、`signup`、`add_to_cart`、`purchase`。
5. `visit_to_purchase_rate = purchases / visits`，四舍五入保留 4 位小数（若 visits=0 则 0）。
6. `top_channel`：在清洗后的 `purchase` 事件中，按去重用户数最多的 `channel`；并列时取字母序最小。

仅返回一个 ```json 代码块，键为：`visits`、`signups`、`add_to_carts`、`purchases`、`visit_to_purchase_rate`、`top_channel`。"""
    fx_orders = [
        {"order_id": "A1", "created_at": "2026-09-30T23:30:00-04:00", "status": "paid", "channel": "web", "currency": "USD", "items": [{"qty": 2, "unit_price_cents": 1999}], "refund": None},
        {"order_id": "A2", "created_at": "2026-10-01T00:30:00+08:00", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 1, "unit_price_cents": 9999}], "refund": None},
        {"order_id": "A3", "created_at": "2026-10-15T12:00:00Z", "status": "delivered", "channel": "app", "currency": "EUR", "items": [{"qty": 3, "unit_price_cents": 2500}], "refund": {"amount": 1500, "refunded_at": "2026-10-20T10:00:00Z"}},
        {"order_id": "A4", "created_at": "2026-10-20T08:00:00Z", "status": "shipped", "channel": "web", "currency": "JPY", "items": [{"qty": 2, "unit_price_cents": 12000}], "refund": {"amount": 6000, "refunded_at": "2026-11-01T00:00:00Z"}},
        {"order_id": "A5", "created_at": "2026-10-31T23:30:00Z", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 1, "unit_price_cents": 50000}, {"qty": 2, "unit_price_cents": 1250}], "refund": {"amount": 5000, "refunded_at": "2026-10-31T23:59:59Z"}},
        {"order_id": "A1", "created_at": "2026-10-05T00:00:00Z", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 9, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A7", "created_at": "2026-10-10T09:00:00Z", "status": "cancelled", "channel": "web", "currency": "USD", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A8", "created_at": "2026-10-11T09:00:00Z", "status": "paid", "channel": "test", "currency": "USD", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A9", "created_at": "2026-10-12T09:00:00Z", "status": "void", "channel": "web", "currency": "EUR", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A10", "created_at": "2026-10-31T15:59:59-05:00", "status": "paid", "channel": "email", "currency": "USD", "items": [{"qty": 1, "unit_price_cents": 4999}], "refund": None},
        {"order_id": "A11", "created_at": "2026-11-01T00:30:00+08:00", "status": "delivered", "channel": "web", "currency": "EUR", "items": [{"qty": 1, "unit_price_cents": 10000}], "refund": {"amount": 2000, "refunded_at": "2026-11-01T00:10:00+08:00"}},
    ]
    fx_prompt = f"""请计算 2026 年 10 月（UTC 自然月）的订单营收（单位统一为人民币分）。

订单数组：
```json
{json.dumps(fx_orders, ensure_ascii=False, indent=2)}
```

汇率表（1 单位外币的最小货币单位 = 多少人民币分）：CNY 1；USD 7.10；EUR 7.80；JPY 4.8。所有金额字段均为该币种的最小单位（CNY/USD/EUR 为分，JPY 为日元）。

口径：
1. 同一 `order_id` 若出现多次，只保留 JSON 数组中**第一次出现**的整条订单，忽略后续重复记录。
2. 排除 `channel == "test"` 的订单；排除 `status` 为 `cancelled` 或 `void` 的订单。
3. 将 `created_at` 转换为 UTC，仅统计 `2026-10-01T00:00:00Z <= created_at < 2026-11-01T00:00:00Z` 的订单。
4. 每单 `gross`：该订单所有 `items` 的 `qty * unit_price_cents` 先按订单币种汇总，再乘汇率换成人民币分，最后按 **四舍五入（half-up）到整数分**。
5. 每单 `refund`：仅当存在 `refund.refunded_at`、转 UTC 后不晚于 `2026-10-31T23:59:59Z`，才按 `refund.amount * 汇率` 同样 half-up 到整数分并计入退款；与退款对应的订单无关的状态不影响已纳入订单的退款统计。
6. 输出：
   - `orders_count`：纳入订单数
   - `gross_cny_cents`、`refund_cny_cents`、`net_cny_cents = gross - refund`（整数）
   - `usd_gross_share = USD 订单的 gross 合计 / gross_cny_cents`，四舍五入保留 4 位小数
   - `top_currency`：gross 合计最高的币种，并列取字母序最小

仅返回一个 ```json 代码块，键为以上 6 个字段。"""
    tickets_csv = """ticket_id,created_at,first_response_at,resolved_at,priority,channel,reopened,csat
T1,2026-10-01T09:00:00Z,2026-10-01T11:00:00Z,2026-10-01T15:00:00Z,P1,email,false,5
T2,2026-10-01T23:00:00Z,2026-10-02T04:00:00Z,2026-10-02T12:00:00Z,P1,email,true,3
T3,2026-10-02T10:00:00+08:00,2026-10-02T12:00:00+08:00,2026-10-03T10:00:00+08:00,P2,chat,false,4
T4,2026-10-03T20:00:00-04:00,2026-10-04T10:00:00Z,2026-10-05T10:00:00Z,P2,phone,true,2
T5,2026-10-05T08:00:00Z,2026-10-06T08:00:00Z,2026-10-07T08:00:00Z,P3,email,false,5
T6,2026-10-06T08:00:00Z,2026-10-07T09:00:00Z,2026-10-08T09:00:00Z,P3,chat,false,
T7,2026-10-07T09:00:00Z,,2026-10-09T09:00:00Z,P1,email,false,
T8,2026-10-08T09:00:00Z,2026-10-08T12:00:00Z,2026-10-09T10:00:00Z,P2,email,true,4
T9,2026-10-08T10:00:00Z,2026-10-08T10:05:00Z,2026-10-08T11:00:00Z,P1,spam,false,1
T1,2026-10-01T10:00:00Z,2026-10-01T20:00:00Z,2026-10-02T10:00:00Z,P1,email,false,1
T11,2026-10-09T09:00:00Z,2026-10-11T09:00:00Z,2026-10-12T09:00:00Z,P3,phone,false,3
T12,2026-10-10T09:00:00Z,2026-10-10T13:30:00Z,2026-10-11T09:00:00Z,P2,email,false,4"""
    tickets_prompt = f"""请清洗并计算客服工单 SLA 指标：

```csv
{tickets_csv}
```

规则：
1. 按 `ticket_id` 去重：若同一 `ticket_id` 出现多行，只保留 `created_at` 最早的一行（转 UTC 比较；相同则保留先出现的一行）。
2. 排除 `channel == "spam"` 的工单。
3. 时间戳可带 `Z`、`+08:00`、`-04:00`，均先转 UTC。
4. 响应时长 `first_response_hours = (first_response_at - created_at)` 的小时数（可含小数）。
5. SLA 违约判定（严格大于阈值才算违约）：P1 > 4 小时、P2 > 8 小时、P3 > 24 小时；`first_response_at` 为空的工单也计为违约。`breach_rate = breached_count / valid_tickets`。
6. `median_response_hours`：仅对有 `first_response_at` 的工单计算响应时长的中位数（偶数取中间两数平均），保留 2 位小数。
7. `reopened_rate = reopened 为 true 的工单数 / valid_tickets`，四舍五入保留 4 位小数。
8. `avg_csat`：有效工单中 `csat` 非空的数值平均值，四舍五入保留 2 位小数（无则 0）。

仅返回一个 ```json 代码块，键为：`valid_tickets`、`breached_count`、`breach_rate`、`median_response_hours`、`reopened_rate`、`avg_csat`。"""
    ab_csv = """user_id,variant,traffic,exposed_at,converted_at,revenue_cents
u1,control,organic,2026-10-01T09:00:00Z,2026-10-01T12:00:00Z,1000
u2,control,organic,2026-10-02T09:00:00Z,2026-10-07T09:00:00Z,2000
u3,control,organic,2026-10-03T09:00:00Z,2026-10-10T09:00:00Z,500
u4,control,organic,2026-10-04T09:00:00Z,2026-10-11T09:00:01Z,1800
u5,control,organic,2026-10-05T09:00:00Z,,0
u6,control,organic,2026-10-06T09:00:00Z,2026-10-06T08:00:00Z,900
u7,treatment,organic,2026-10-01T09:00:00Z,2026-10-02T09:00:00Z,1500
u8,treatment,organic,2026-10-02T09:00:00Z,2026-10-04T12:00:00Z,2500
u9,treatment,organic,2026-10-03T09:00:00Z,2026-10-10T09:00:00Z,3000
u10,treatment,organic,2026-10-04T09:00:00Z,2026-10-05T09:00:00Z,1000
u11,treatment,organic,2026-10-05T09:00:00Z,,0
u12,treatment,organic,2026-10-06T09:00:00Z,2026-10-14T09:00:01Z,2200
u13,control,organic,2026-10-07T09:00:00Z,2026-10-08T09:00:00Z,700
u13,treatment,organic,2026-10-07T10:00:00Z,2026-10-08T10:00:00Z,800
u14,control,internal,2026-10-07T09:00:00Z,2026-10-07T10:00:00Z,5000
u15,treatment,bot,2026-10-07T09:00:00Z,2026-10-07T10:00:00Z,6000
u1,control,organic,2026-10-02T09:00:00Z,2026-10-02T10:00:00Z,9999"""
    ab_prompt = f"""请分析下面的一次 A/B 实验导出数据：

```csv
{ab_csv}
```

清洗与口径：
1. 先只保留 `traffic == "organic"` 的行（其余 traffic 直接删除，不参与任何计数）。
2. 污染判定：在 organic 行中，同一 `user_id` 若同时出现在 `control` 和 `treatment` 两个 variant，则该用户的两行全部剔除，并计入 `contaminated_users`（按用户数计）。
3. 同一用户在同一 variant 有多行时，只保留 `exposed_at` 最早的一行（UTC 比较）。
4. 有效转化：`converted_at` 非空，且 `0 <= converted_at - exposed_at <= 168 小时`（含正好 7 天）；否则视为未转化且不计收入。有效转化的 `revenue_cents` 才计入收入。
5. 分别计算 control 与 treatment 的：用户数、有效转化数、转化率 `cvr = conversions / users`（用于后续计算时用精确值，输出时四舍五入保留 4 位小数）。
6. `relative_lift = (treatment_cvr - control_cvr) / control_cvr`（control_cvr > 0），四舍五入保留 4 位小数。
7. `incremental_conversions_per_1000 = (treatment_cvr - control_cvr) * 1000`，四舍五入保留 2 位小数。
8. 输出键：`control_users`、`control_conversions`、`control_cvr`、`treatment_users`、`treatment_conversions`、`treatment_cvr`、`relative_lift`、`incremental_conversions_per_1000`、`contaminated_users`。

仅返回一个 ```json 代码块。"""
    return [
        _task(
            id="data-funnel-dirty", track="data", title="脏数据漏斗清洗", category="funnel",
            difficulty="hard", prompt=funnel_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.0001, "expected": {"visits": 7, "signups": 4, "add_to_carts": 4, "purchases": 5, "visit_to_purchase_rate": 0.7143, "top_channel": "email"}},
            tags=["数据分析", "去重", "时区", "漏斗"], max_output_tokens=800,
        ),
        _task(
            id="data-revenue-fx-refunds", track="data", title="多币种营收与退款核算", category="finance",
            difficulty="hard", prompt=fx_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.0001, "expected": {"orders_count": 6, "gross_cny_cents": 368079, "refund_cny_cents": 32300, "net_cny_cents": 335779, "usd_gross_share": 0.1735, "top_currency": "EUR"}},
            tags=["数据分析", "汇率", "退款", "half-up"], max_output_tokens=800,
        ),
        _task(
            id="data-sla-clean", track="data", title="工单 SLA 清洗统计", category="operations",
            difficulty="hard", prompt=tickets_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.001, "expected": {"valid_tickets": 10, "breached_count": 5, "breach_rate": 0.5, "median_response_hours": 5.0, "reopened_rate": 0.3, "avg_csat": 3.75}},
            tags=["数据分析", "SLA", "中位数", "时区"], max_output_tokens=800,
        ),
        _task(
            id="data-ab-test-lift", track="data", title="A/B 实验污染清洗与提升", category="experimentation",
            difficulty="hard", prompt=ab_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.01, "expected": {"control_users": 6, "control_conversions": 3, "control_cvr": 0.5, "treatment_users": 6, "treatment_conversions": 4, "treatment_cvr": 0.6667, "relative_lift": 0.3333, "incremental_conversions_per_1000": 166.67, "contaminated_users": 1}},
            tags=["数据分析", "A/B", "污染", "转化率"], max_output_tokens=800,
        ),
    ]
