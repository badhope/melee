"""SQL analytics track: complex analytical queries over seeded schemas."""

from __future__ import annotations

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# SQL analytics (4)
# ---------------------------------------------------------------------------

_SQL_RETENTION_SCHEMA = (
    "CREATE TABLE users (id INTEGER PRIMARY KEY, signup_date TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, ordered_at TEXT NOT NULL, amount_cents INTEGER NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE refunds (order_id INTEGER NOT NULL, refunded_at TEXT NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_RETENTION_SEED = (
    "INSERT INTO users VALUES (1,'2026-01-05'),(2,'2026-01-10'),(3,'2026-01-20'),(4,'2026-01-31'),(5,'2026-01-15'),(6,'2026-01-28'),(7,'2026-02-03'),(8,'2026-02-14'),(9,'2026-02-27'),(10,'2026-02-11'),(11,'2026-03-02'),(12,'2026-03-19');\n"
    "INSERT INTO orders VALUES (1,1,'2026-01-12',5000,'paid'),(2,1,'2026-02-01',4000,'paid'),(3,2,'2026-02-10',3000,'delivered'),(4,3,'2026-01-22',2500,'paid'),(5,3,'2026-02-28',2500,'shipped'),(6,4,'2026-01-31',6000,'paid'),(7,4,'2026-02-01',4500,'paid'),(8,5,'2026-01-20',2000,'paid'),(9,5,'2026-02-14',3000,'shipped'),(10,6,'2026-01-29',3500,'paid'),(11,6,'2026-02-18',4200,'pending'),(12,7,'2026-03-01',5000,'paid'),(13,8,'2026-03-15',2000,'shipped'),(14,9,'2026-03-31',1000,'paid'),(15,10,'2026-03-31',7000,'delivered'),(16,11,'2026-04-02',1500,'paid'),(17,12,'2026-04-30',500,'paid');\n"
    "INSERT INTO refunds VALUES (5,'2026-03-02',2500),(9,'2026-02-15',1000),(13,'2026-03-16',2000),(15,'2026-04-01',500);"
)
_SQL_RETENTION_EXPECTED = (
    "WITH valid_orders AS (\n"
    "  SELECT o.* FROM orders o\n"
    "  WHERE o.status IN ('paid','shipped','delivered')\n"
    "    AND NOT EXISTS (SELECT 1 FROM refunds r WHERE r.order_id = o.id AND r.amount_cents = o.amount_cents)\n"
    "), cohorts AS (\n"
    "  SELECT id, substr(signup_date,1,7) AS cohort,\n"
    "         strftime('%Y-%m', date(signup_date,'start of month','+1 month')) AS next_month\n"
    "  FROM users\n"
    "), flags AS (\n"
    "  SELECT c.cohort, c.id,\n"
    "         EXISTS(SELECT 1 FROM valid_orders o WHERE o.user_id = c.id AND substr(o.ordered_at,1,7) = c.next_month) AS retained\n"
    "  FROM cohorts c\n"
    ")\n"
    "SELECT cohort, COUNT(*) AS cohort_size,\n"
    "       SUM(CASE WHEN retained THEN 1 ELSE 0 END) AS retained_next_month,\n"
    "       ROUND(1.0 * SUM(CASE WHEN retained THEN 1 ELSE 0 END) / COUNT(*), 4) AS retention_rate\n"
    "FROM flags GROUP BY cohort ORDER BY cohort;"
)

_SQL_FIFO_SCHEMA = (
    "CREATE TABLE products (id INTEGER PRIMARY KEY, sku TEXT NOT NULL);\n"
    "CREATE TABLE stock_movements (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, moved_at TEXT NOT NULL, kind TEXT NOT NULL, qty INTEGER NOT NULL);"
)
_SQL_FIFO_SEED = (
    "INSERT INTO products VALUES (1,'SKU-A'),(2,'SKU-B'),(3,'SKU-C');\n"
    "INSERT INTO stock_movements VALUES (1,1,'2026-10-01T09:00:00','receipt',10),(2,1,'2026-10-02T09:00:00','order',6),(3,1,'2026-10-03T09:00:00','order',7),(4,1,'2026-10-04T09:00:00','receipt',5),(5,1,'2026-10-05T09:00:00','order',8),(6,2,'2026-10-01T09:00:00','receipt',5),(7,2,'2026-10-02T09:00:00','order',5),(8,2,'2026-10-03T09:00:00','order',2),(9,2,'2026-10-04T09:00:00','receipt',4),(10,2,'2026-10-05T09:00:00','order',4),(11,3,'2026-10-01T10:00:00','order',3),(12,3,'2026-10-01T10:00:00','receipt',4),(13,3,'2026-10-02T09:00:00','order',4);"
)
_SQL_FIFO_EXPECTED = (
    "WITH ev AS (\n"
    "  SELECT id, product_id, moved_at, kind, qty,\n"
    "         ROW_NUMBER() OVER (PARTITION BY product_id ORDER BY moved_at, CASE kind WHEN 'receipt' THEN 0 ELSE 1 END, id) AS rn\n"
    "  FROM stock_movements\n"
    "), calc AS (\n"
    "  SELECT product_id, kind, qty,\n"
    "         SUM(CASE WHEN kind='receipt' THEN qty ELSE 0 END) OVER (PARTITION BY product_id ORDER BY rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_recv,\n"
    "         SUM(CASE WHEN kind='order' THEN qty ELSE 0 END) OVER (PARTITION BY product_id ORDER BY rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_ord\n"
    "  FROM ev\n"
    "), shortages AS (\n"
    "  SELECT product_id,\n"
    "         SUM(CASE WHEN kind='order' THEN qty ELSE 0 END) AS total_ordered,\n"
    "         MAX(MAX(0, cum_ord - cum_recv)) AS stockout_units\n"
    "  FROM calc GROUP BY product_id\n"
    ")\n"
    "SELECT p.sku, s.total_ordered, s.total_ordered - s.stockout_units AS fulfilled_units, s.stockout_units,\n"
    "       ROUND(1.0 * (s.total_ordered - s.stockout_units) / s.total_ordered, 4) AS fill_rate\n"
    "FROM shortages s JOIN products p ON p.id = s.product_id ORDER BY p.sku;"
)

_SQL_REFUND_SCHEMA = (
    "CREATE TABLE products (id INTEGER PRIMARY KEY, category TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, delivered_at TEXT, order_total_cents INTEGER NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE order_items (order_id INTEGER NOT NULL, product_id INTEGER NOT NULL);\n"
    "CREATE TABLE refunds (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, refunded_at TEXT NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_REFUND_SEED = (
    "INSERT INTO products VALUES (1,'books'),(2,'electronics'),(3,'home'),(4,'books');\n"
    "INSERT INTO orders VALUES (1,'2026-09-01',1000,'refunded'),(2,'2026-09-02',2000,'refunded'),(3,'2026-09-03',1500,'refunded'),(4,'2026-09-10',1200,'refunded'),(5,'2026-09-01',50000,'refunded'),(6,'2026-09-05',30000,'refunded'),(7,'2026-09-10',45000,'refunded'),(8,'2026-09-11',60000,'refunded'),(9,'2026-09-01',8000,'refunded'),(10,'2026-09-02',9000,'refunded'),(11,'2026-09-04',7000,'refunded'),(12,'2026-09-05',6000,'refunded');\n"
    "INSERT INTO order_items VALUES (1,1),(2,4),(3,1),(4,4),(5,2),(6,2),(7,2),(8,2),(9,3),(10,3),(11,3),(12,3);\n"
    "INSERT INTO refunds VALUES (1,1,'2026-09-06',600),(2,1,'2026-09-11',400),(3,2,'2026-09-05',2000),(4,3,'2026-09-04',500),(5,4,'2026-09-08',1200),(6,5,'2026-09-03',20000),(7,5,'2026-09-08',30000),(8,6,'2026-09-07',30000),(9,7,'2026-09-12',45000),(10,8,'2026-09-11',60000),(11,9,'2026-09-11',8000),(12,10,'2026-09-03',9000),(13,11,'2026-09-04',7000),(14,12,'2026-09-15',6000);"
)
_SQL_REFUND_EXPECTED = (
    "WITH full_ref AS (\n"
    "  SELECT o.id, p.category, o.order_total_cents AS amount_cents,\n"
    "         CAST(julianday(date(MAX(r.refunded_at))) - julianday(date(o.delivered_at)) AS INTEGER) AS days\n"
    "  FROM orders o JOIN refunds r ON r.order_id = o.id JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id\n"
    "  WHERE o.status = 'refunded' AND o.delivered_at IS NOT NULL\n"
    "  GROUP BY o.id, p.category, o.order_total_cents, o.delivered_at\n"
    "  HAVING SUM(r.amount_cents) = o.order_total_cents AND date(MAX(r.refunded_at)) > date(o.delivered_at)\n"
    "), ranked AS (\n"
    "  SELECT category, days, amount_cents,\n"
    "         ROW_NUMBER() OVER (PARTITION BY category ORDER BY days) AS rn,\n"
    "         ROW_NUMBER() OVER (PARTITION BY category ORDER BY amount_cents) AS rn_amt,\n"
    "         COUNT(*) OVER (PARTITION BY category) AS cnt\n"
    "  FROM full_ref\n"
    "), med AS (\n"
    "  SELECT category, MAX(cnt) AS refund_orders,\n"
    "         AVG(CASE WHEN rn IN ((cnt+1)/2, (cnt+2)/2) THEN days END) AS median_days,\n"
    "         AVG(CASE WHEN rn_amt IN ((cnt+1)/2, (cnt+2)/2) THEN amount_cents END) AS median_amount_cents\n"
    "  FROM ranked GROUP BY category\n"
    ")\n"
    "SELECT category, refund_orders, ROUND(median_days,2) AS median_days, ROUND(median_amount_cents,2) AS median_amount_cents\n"
    "FROM med ORDER BY category;"
)

_SQL_REGIONAL_SCHEMA = (
    "CREATE TABLE regions (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n"
    "CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, region_id INTEGER NOT NULL);\n"
    "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, ordered_at TEXT NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE order_lines (order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL, unit_price_cents INTEGER NOT NULL);\n"
    "CREATE TABLE returns (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_REGIONAL_SEED = (
    "INSERT INTO regions VALUES (1,'North'),(2,'South'),(3,'East'),(4,'West');\n"
    "INSERT INTO customers VALUES (1,'N1',1),(2,'S1',2),(3,'E1',3),(4,'W1',4);\n"
    "INSERT INTO products VALUES (1,'Atlas'),(2,'Beacon'),(3,'Cedar'),(4,'Delta');\n"
    "INSERT INTO orders VALUES (1,1,'2026-01-15','paid'),(2,1,'2026-02-10','delivered'),(3,1,'2026-03-05','shipped'),(4,1,'2026-04-01','paid'),(5,1,'2025-12-30','paid'),(6,1,'2026-02-01','cancelled'),(7,2,'2026-05-01','paid'),(8,2,'2026-05-02','paid'),(9,2,'2026-06-01','delivered'),(10,3,'2026-07-01','paid'),(11,3,'2026-07-02','paid'),(12,4,'2026-08-01','paid'),(13,4,'2026-08-02','paid');\n"
    "INSERT INTO order_lines VALUES (1,1,5,1000),(2,2,4,2000),(3,3,4,1500),(4,4,3,9000),(5,1,10,1000),(6,1,10,1000),(7,1,4,1000),(8,2,4,2000),(9,3,4,1500),(10,4,5,9000),(11,1,4,1000),(12,2,4,2000),(13,3,4,1500);\n"
    "INSERT INTO returns VALUES (1,1,1,1,1000),(2,3,3,2,500),(3,8,2,1,2000),(4,9,3,2,2500),(5,11,1,1,1000),(6,12,2,2,4000),(7,13,3,1,1500);"
)
_SQL_REGIONAL_EXPECTED = (
    "WITH sales AS (\n"
    "  SELECT c.region_id, ol.product_id, SUM(ol.qty) AS sold_units, SUM(ol.qty * ol.unit_price_cents) AS gross\n"
    "  FROM orders o JOIN customers c ON c.id = o.customer_id JOIN order_lines ol ON ol.order_id = o.id\n"
    "  WHERE o.status IN ('paid','shipped','delivered') AND o.ordered_at >= '2026-01-01' AND o.ordered_at < '2027-01-01'\n"
    "  GROUP BY c.region_id, ol.product_id\n"
    "), rets AS (\n"
    "  SELECT c.region_id, r.product_id, SUM(r.qty) AS returned_units, SUM(r.amount_cents) AS refunded\n"
    "  FROM returns r JOIN orders o ON o.id = r.order_id JOIN customers c ON c.id = o.customer_id\n"
    "  WHERE o.status IN ('paid','shipped','delivered') AND o.ordered_at >= '2026-01-01' AND o.ordered_at < '2027-01-01'\n"
    "  GROUP BY c.region_id, r.product_id\n"
    "), combined AS (\n"
    "  SELECT s.region_id, s.product_id, s.sold_units, COALESCE(rt.returned_units,0) AS returned_units,\n"
    "         s.gross - COALESCE(rt.refunded,0) AS net_revenue_cents\n"
    "  FROM sales s LEFT JOIN rets rt ON rt.region_id = s.region_id AND rt.product_id = s.product_id\n"
    "  WHERE s.sold_units >= 4\n"
    "), ranked AS (\n"
    "  SELECT c.region_id, p.name AS product, c.net_revenue_cents,\n"
    "         ROUND(1.0 * c.returned_units / c.sold_units, 4) AS return_rate,\n"
    "         ROW_NUMBER() OVER (PARTITION BY c.region_id ORDER BY c.net_revenue_cents DESC, p.name ASC) AS rn\n"
    "  FROM combined c JOIN products p ON p.id = c.product_id\n"
    ")\n"
    "SELECT reg.name AS region, r.product, r.net_revenue_cents, r.return_rate\n"
    "FROM ranked r JOIN regions reg ON reg.id = r.region_id WHERE r.rn <= 2 ORDER BY reg.name, r.rn;"
)


def _sql_tasks() -> list[EvaluationTask]:
    t1 = f"""一家零售公司要计算 2026 年 1–3 月注册用户的**次月留存**。数据库 schema 与数据如下：

```sql
{_SQL_RETENTION_SCHEMA}

{_SQL_RETENTION_SEED}
```

口径定义：
- 有效订单：`status IN ('paid', 'shipped', 'delivered')` 且不存在退款金额恰好等于订单金额的退款记录（部分退款不影响有效；仅存在一条或累计等于订单金额的整单退款才失效）。
- 注册月份 `cohort`：`signup_date` 的 `YYYY-MM`。
- 次月留存：用户在其注册月份的下一个自然月内至少有一笔有效订单（按 `ordered_at` 的 `YYYY-MM` 判断）；`retention_rate = retained_next_month / cohort_size`，四舍五入保留 4 位小数。
- 输出每个 cohort 一行，按 `cohort` 升序；列名与顺序为：`cohort, cohort_size, retained_next_month, retention_rate`。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询（可用 CTE / 窗口函数，禁止多条语句）。"""
    t2 = f"""仓库存货按事件流管理。请计算每个 SKU 的订单满足情况：

```sql
{_SQL_FIFO_SCHEMA}

{_SQL_FIFO_SEED}
```

口径定义：
- 对每个产品，按 `moved_at` 升序处理 `stock_movements`；同一时刻先处理 `receipt`，再处理 `order`；仍相同按 `id` 升序。
- `receipt` 增加库存，`order` 消耗当前库存；当某笔订单需求超过当时可用库存时，差额记为缺货（stockout）；后续 `receipt` 只恢复库存，**不能回补**之前订单已产生的缺货。
- 对每个产品输出：`sku, total_ordered, fulfilled_units, stockout_units, fill_rate`，其中 `fulfilled_units = total_ordered - stockout_units`，`fill_rate = fulfilled_units / total_ordered` 四舍五入保留 4 位小数；只输出有订单流水的产品，按 `sku` 升序。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    t3 = f"""请计算 2026 年 9 月每个商品类别的**整单退款**统计：

```sql
{_SQL_REFUND_SCHEMA}

{_SQL_REFUND_SEED}
```

口径定义：
- 仅统计 `orders.status = 'refunded'` 且 `delivered_at IS NOT NULL` 的订单。
- 一笔订单可能分多次退款；仅当其所有退款记录 `amount_cents` 之和**恰好等于** `order_total_cents` 时才算“整单退款”。退款时间取该订单最后一笔退款时间。
- 退款日期必须严格晚于交付日期（按日期部分比较 `date(refunded_at) > date(delivered_at)`），同日或早于交付日的退款记录不计入该类别统计。
- 每个订单在数据中只对应一个商品类别；退款天数 `days = date(refunded_at) - date(delivered_at)` 的整数天数。
- 按类别输出：`category, refund_orders, median_days, median_amount_cents`；中位数定义为排序后中间值（偶数个取中间两数平均）；两个中位数四舍五入保留 2 位小数。按 `category` 升序。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    t4 = f"""请按区域找出 2026 年净营收排名前 2 的商品：

```sql
{_SQL_REGIONAL_SCHEMA}

{_SQL_REGIONAL_SEED}
```

口径定义：
- 仅统计 `orders.status IN ('paid', 'shipped', 'delivered')` 且 `ordered_at` 在 `[2026-01-01, 2027-01-01)` 内的订单。
- `sold_units` = 该区域该商品在有效订单中的 `order_lines.qty` 总和；`gross` = `SUM(qty * unit_price_cents)`。
- 退货按 `returns.product_id` 归属到区域（通过原订单的客户区域），`returned_units = SUM(returns.qty)`，`refunded = SUM(returns.amount_cents)`；注意分别聚合销售与退货，避免连接导致重复相乘。
- 仅保留 `sold_units >= 4` 的商品；`net_revenue_cents = gross - refunded`；`return_rate = returned_units / sold_units`，四舍五入保留 4 位小数。
- 每个区域按 `net_revenue_cents DESC, product ASC` 排名取前 2；输出列 `region, product, net_revenue_cents, return_rate`，按 `region ASC`、区域内名次升序排列。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    return [
        _task(
            id="sql-retention-cohort", track="sql", title="次月留存与整单退款口径", category="cohort",
            difficulty="hard", prompt=t1, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_RETENTION_SCHEMA, "seed": _SQL_RETENTION_SEED, "expectedSql": _SQL_RETENTION_EXPECTED, "ordered": True},
            tags=["SQL", "CTE", "留存", "退款"], max_output_tokens=1600,
        ),
        _task(
            id="sql-fifo-stockout", track="sql", title="FIFO 库存缺货与满足率", category="inventory",
            difficulty="hard", prompt=t2, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_FIFO_SCHEMA, "seed": _SQL_FIFO_SEED, "expectedSql": _SQL_FIFO_EXPECTED, "ordered": True},
            tags=["SQL", "窗口函数", "FIFO", "库存"], max_output_tokens=1600,
        ),
        _task(
            id="sql-refund-median", track="sql", title="整单退款中位数统计", category="refunds",
            difficulty="hard", prompt=t3, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_REFUND_SCHEMA, "seed": _SQL_REFUND_SEED, "expectedSql": _SQL_REFUND_EXPECTED, "ordered": True},
            tags=["SQL", "中位数", "窗口函数", "多表"], max_output_tokens=1800,
        ),
        _task(
            id="sql-regional-top-products", track="sql", title="区域净营收 Top 2", category="revenue",
            difficulty="hard", prompt=t4, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_REGIONAL_SCHEMA, "seed": _SQL_REGIONAL_SEED, "expectedSql": _SQL_REGIONAL_EXPECTED, "ordered": True},
            tags=["SQL", "多表", "退货", "窗口排名"], max_output_tokens=1800,
        ),
    ]
