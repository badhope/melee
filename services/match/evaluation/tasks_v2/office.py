"""Office-document track: spreadsheet, contract and presentation reasoning."""

from __future__ import annotations

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# Office documents (4)
# ---------------------------------------------------------------------------

_CONTRACT_TEXT = """《数据平台运维服务合同》

甲方（委托方）：星澜科技有限公司
乙方（服务方）：北辰数据服务有限公司

第一条 生效与期限
1.1 本合同自 2026 年 11 月 1 日起生效（双方于 2026 年 10 月 20 日签署，签署日不视为生效日）。
1.2 初始服务期限为自生效日起 24 个月。
1.3 期限届满前，除非任一方在届满前至少 60 日向对方发出书面不续展通知，否则本合同自动续展 12 个月（自动续展）；续展次数不限。
第二条 费用与支付
2.1 年度服务费为人民币伍万元整（¥50,000.00），按季度均分支付。
2.2 甲方应在收到乙方合规发票后 45 日内完成付款；逾期付款按未付金额每日万分之五计违约金。
2.3 若甲方在生效日起 6 个月内无正当理由提前解除合同，应支付一次性提前解约补偿金人民币叁万贰仟元整（¥32,000.00）；该金额为固定金额，不受已付服务费影响。
第三条 责任限制
3.1 除故意或重大过失外，任一方就本合同承担的累计赔偿责任总额不超过人民币壹拾万元整（¥100,000.00）。该上限独立于第 2.3 条补偿金。
第四条 争议解决与法律适用
4.1 本合同适用中华人民共和国法律（不含港澳台地区法律）。
4.2 因本合同产生的争议，提交被告住所地有管辖权的人民法院诉讼解决。"""


def _office_tasks() -> list[EvaluationTask]:
    budget_prompt = """请按以下规则计算 2026 年 Q4 各部门预算分配结果。

原始预算申请（金额为原始币种；汇率：1 USD = 7.2 CNY，1 EUR = 7.8 CNY，1 CNY = 1 CNY）：

| 部门 | 类别 | 申请金额 | 币种 |
| --- | --- | ---: | --- |
| Engineering | cloud | 1600 | USD |
| Engineering | travel | 600 | USD |
| Engineering | equipment | 7000 | CNY |
| Marketing | events | 16000 | CNY |
| Marketing | ads | 1000 | USD |
| Marketing | travel | 3000 | CNY |
| Research | equipment | 6500 | CNY |
| Research | cloud | 5000 | CNY |
| Research | training | 3500 | CNY |
| Sales | travel | 500 | USD |
| Sales | events | 9000 | CNY |
| Sales | ads | 8000 | CNY |

类别上限（CNY）：cloud 10000；travel 4000；equipment 7000；events 12000；ads 8000；training 3000。

规则：
1. 先将每行申请金额换算为 CNY（整数）。
2. 基础额度 `base = min(换算后金额, 类别上限)`；超出上限的部分 `over = max(0, 换算后金额 - 类别上限)`。
3. 设有一个共享调节池 5500 CNY，按以下优先顺序依次覆盖各行的 `over` 部分：① Engineering/cloud；② Marketing/events；③ Engineering/travel；④ Research/training。每行最多补足其 over，池子用尽即停（最后一行可部分补足）。
4. 最终分配 = 基础额度 + 池子补充额。所有金额均为整数 CNY。

请计算并只返回一个 ```json 代码块，结构为：
- `departments`：对象，键为四个部门，值为 `{"allocated_cny": int, "pool_used_cny": int}`
- `total_allocated_cny`：四个部门最终分配总额
- `pool_used_cny`：池子实际使用总额
- `unfunded_overage_cny`：所有行 over 总额减去池子实际使用额
- `fully_funded_departments`：所有 over 都获得全额补足的部门名称数组（按字母序）"""
    reconcile_prompt = """请对 2026 年 10 月的银行流水与总账进行对账。

期初总账余额（opening ledger balance）= 125000 分。

总账明细（ledger，按行序编号）：
| 行号 | 日期 | 参考号 | 金额（分） |
| --- | --- | --- | ---: |
| L1 | 2026-10-01 | REF-100 | 50000 |
| L2 | 2026-10-02 | REF-101 | -12000 |
| L3 | 2026-10-03 | REF-102 | 8000 |
| L4 | 2026-10-03 | REF-102 | 8000 |
| L5 | 2026-10-05 | ref-103 | -6500 |
| L6 | 2026-10-06 | REF-104 | 3000 |
| L7 | 2026-10-07 | REF-105 | -9000 |
| L8 | 2026-10-08 | REF-106 | 22000 |
| L9 | 2026-10-09 | REF-107 | -1500 |
| L10 | 2026-10-12 | REF-108 | 4000 |
| L11 | 2026-10-14 | REF-109 | -2000 |
| L12 | 2026-10-15 | REF-110 | 7500 |

银行流水（bank）：
| 流水号 | 日期 | 参考号 | 金额（分） |
| --- | --- | --- | ---: |
| B1 | 2026-10-02 | REF-100 | 50000 |
| B2 | 2026-10-03 |  ref-101  | -12000 |
| B3 | 2026-10-05 | REF-102 | 8000 |
| B4 | 2026-10-07 | REF-103 | -6500 |
| B5 | 2026-10-08 | REF-104 | 3000 |
| B6 | 2026-10-09 | REF-105 | -9000 |
| B7 | 2026-10-10 | REF-106 | 22000 |
| B8 | 2026-10-13 | REF-777 | -4200 |
| B9 | 2026-10-16 | REF-110 | 7500 |

规则：
1. 参考号统一去除首尾空格并转大写。
2. 总账重复项：在总账中，若多行具有相同的 `(日期, 规范化参考号, 金额)`，只保留行号最小的一行作为主记录，其余行计为 `duplicate_ledger_count` 并从匹配中排除。
3. 匹配：按日期升序、再按流水号升序逐条处理银行流水；对每条银行流水，在尚未匹配的主记录中寻找参考号与金额完全相同、且日期差（绝对值）≤ 2 天的候选；选择日期差最小者，若并列取总账日期更早者，再并列取行号更小者。每条主记录和每条流水最多匹配一次。
4. `matched_count` = 匹配对数；`unmatched_ledger_count` = 未匹配的主记录数；`unmatched_bank_count` = 未匹配的银行流水数。
5. `cleared_net_cents` = 所有已匹配主记录金额之和（带正负号）；`reconciled_balance_cents = opening + cleared_net_cents`。
6. `largest_unmatched_cents` = 所有未匹配主记录与未匹配银行流水中金额绝对值的最大值（若没有则 0）。

仅返回一个 ```json 代码块，键为：`matched_count`、`unmatched_ledger_count`、`unmatched_bank_count`、`duplicate_ledger_count`、`cleared_net_cents`、`reconciled_balance_cents`、`largest_unmatched_cents`。"""
    contract_prompt = f"""请从下面的合同文本中抽取结构化信息。

合同全文：
```text
{_CONTRACT_TEXT}
```

请只返回一个 ```json 代码块，恰好包含以下键：
- `party_a`：甲方公司名称（不要带“甲方（委托方）：”前缀）
- `party_b`：乙方公司名称（不要带“乙方（服务方）：”前缀）
- `effective_date`：生效日期，格式 `YYYY-MM-DD`
- `initial_term_months`：初始服务期限月数（整数）
- `auto_renewal`：是否自动续展（布尔值）
- `notice_days`：不续展通知最少提前天数（整数）
- `termination_fee_cny_cents`：提前解约补偿金，单位人民币分（整数，¥32,000.00 → 3200000）
- `governing_law`：第 4.1 条主句适用的法律名称（只填主句名称，不要带括号说明）
- `payment_terms_days`：收到合规发票后的付款天数（整数）
- `liability_cap_cny_cents`：累计赔偿责任上限，单位人民币分（整数）"""
    sales_csv = """row_id,invoice_id,date,region,rep,product,quarter,units,unit_price_cents,discount_pct,row_type
R1,INV-1,2026-01-10,North,Alice,Widget,Q1,10,5000,10,sale
R2,INV-2,2026-02-15,North,Alice,Gadget,Q1,4,12000,0,sale
R3,INV-3,2026-04-10,North,Bob,Widget,Q2,6,5000,0,sale
R4,INV-4,2026-07-20,South,Carol,Widget,Q3,8,5000,10,sale
R5,INV-5,2026-08-05,South,Carol,Gadget,Q3,5,12000,0,sale
R6,INV-6,2026-08-10,South,Dan,Widget,Q3,2,5000,0,sale
R7,INV-7,2026-10-01,East,Erin,Gadget,Q4,7,12000,10,sale
R8,INV-8,2026-10-05,East,Erin,Widget,Q4,3,5000,0,sale
R9,INV-1R,2026-01-20,North,Alice,Widget,Q1,2,5000,0,return
R4,INV-4,2026-08-01,South,Carol,Widget,Q3,99,5000,0,sale
R11,INV-9,2026-11-11,Test,Zoe,Gadget,Q4,50,12000,0,sale
R12,INV-10,2026-11-20,North,Alice,Widget,Q4,5,5000,20,sale"""
    sales_prompt = f"""请把下面的销售明细透视成区域汇总 JSON：

```csv
{sales_csv}
```

清洗与口径：
1. 按 `row_id` 去重：同一 `row_id` 只保留 CSV 中**第一次出现**的行，后续重复行整行忽略。
2. 排除 `region == "Test"` 的行。
3. 每行净数量 `net_units = units`（`sale`）或 `-units`（`return`）。
4. 每行净额（分）：`round_half_up(net_units * unit_price_cents * (100 - discount_pct) / 100)` 到整数。正负号跟随 net_units。
5. 按区域聚合：`net_cents` = 区域内所有净额之和；`top_rep` = 区域内净额总和最高的销售代表（并列取字母序最小）。
6. 全局：`total_net_cents` = 所有非 Test 区域净额之和；`total_net_units` = 所有非 Test 行净数量之和；`best_quarter` = 净额合计最高的季度（并列取字母序最小）。

请仅返回一个 ```json 代码块，结构为：
- `regions`：对象，键为区域名，值为 `{{"net_cents": int, "top_rep": "..."}}`
- `best_quarter`：字符串
- `total_net_cents`：整数
- `total_net_units`：整数"""
    return [
        _task(
            id="office-budget-pool", track="office", title="多币种预算与共享池分配", category="budget",
            difficulty="hard", prompt=budget_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "departments": {
                        "Engineering": {"allocated_cny": 22520, "pool_used_cny": 1520},
                        "Marketing": {"allocated_cny": 26180, "pool_used_cny": 3980},
                        "Research": {"allocated_cny": 14500, "pool_used_cny": 0},
                        "Sales": {"allocated_cny": 20600, "pool_used_cny": 0},
                    },
                    "total_allocated_cny": 83800,
                    "pool_used_cny": 5500,
                    "unfunded_overage_cny": 840,
                    "fully_funded_departments": ["Sales"],
                },
            },
            tags=["办公", "预算", "汇率", "规则分配"], max_output_tokens=1000,
        ),
        _task(
            id="office-bank-reconcile", track="office", title="银行流水与总账对账", category="reconciliation",
            difficulty="hard", prompt=reconcile_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "matched_count": 8,
                    "unmatched_ledger_count": 3,
                    "unmatched_bank_count": 1,
                    "duplicate_ledger_count": 1,
                    "cleared_net_cents": 63000,
                    "reconciled_balance_cents": 188000,
                    "largest_unmatched_cents": 4200,
                },
            },
            tags=["办公", "对账", "重复项", "日期窗口"], max_output_tokens=800,
        ),
        _task(
            id="office-contract-extract", track="office", title="中文合同关键条款抽取", category="contract",
            difficulty="hard", prompt=contract_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "party_a": "星澜科技有限公司",
                    "party_b": "北辰数据服务有限公司",
                    "effective_date": "2026-11-01",
                    "initial_term_months": 24,
                    "auto_renewal": True,
                    "notice_days": 60,
                    "termination_fee_cny_cents": 3200000,
                    "governing_law": "中华人民共和国法律",
                    "payment_terms_days": 45,
                    "liability_cap_cny_cents": 10000000,
                },
            },
            tags=["办公", "合同", "信息抽取", "大小写金额"], max_output_tokens=800,
        ),
        _task(
            id="office-sales-pivot", track="office", title="带退货的销售透视表", category="pivot",
            difficulty="hard", prompt=sales_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "regions": {
                        "North": {"net_cents": 133000, "top_rep": "Alice"},
                        "South": {"net_cents": 106000, "top_rep": "Carol"},
                        "East": {"net_cents": 90600, "top_rep": "Erin"},
                    },
                    "best_quarter": "Q4",
                    "total_net_cents": 329600,
                    "total_net_units": 48,
                },
            },
            tags=["办公", "透视表", "去重", "退货"], max_output_tokens=800,
        ),
    ]
