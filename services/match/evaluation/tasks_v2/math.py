"""Math and logic track."""

from __future__ import annotations

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# Math & logic (4)
# ---------------------------------------------------------------------------


def _math_tasks() -> list[EvaluationTask]:
    markov_prompt = """一个马尔可夫链有状态 0、1、2、3、4、5、6；其中 0 为失败吸收态，6 为成功吸收态，1–5 为暂态。一步转移概率如下（未列出的转移概率为 0）：

- 状态 1：到 0 为 1/5，留在 1 为 1/5，到 2 为 3/5。
- 状态 2：到 1 为 1/6，留在 2 为 1/6，到 3 为 2/3。
- 状态 3：到 1 为 1/7，到 2 为 1/7，留在 3 为 3/7，到 4 为 2/7。
- 状态 4：到 2 为 1/5，留在 4 为 1/5，到 5 为 3/5。
- 状态 5：到 3 为 1/4，留在 5 为 1/4，到 6 为 1/2。

从状态 3 出发，最终先到达状态 6（而不是状态 0）的概率是多少？请以最简分数 `p/q` 给出。

只返回一个 ```text 代码块，内容为最简分数（例如 `3/7`）。"""
    ternary_prompt = """考虑由数字 0、1、2 组成的长度为 24 的字符串，满足以下全部条件：
1. 首位不能是 0；
2. 任意相邻两个数字不相同；
3. 数字 2 恰好出现 9 次；
4. 不能包含连续子串 `012`，也不能包含连续子串 `210`。

问一共有多少个这样的字符串？请给出精确整数。

只返回一个 ```text 代码块，内容为整数。"""
    gcd_prompt = """设 K = 2^5 × 3^3 × 5^2 × 7 = 151200。计算：

S = Σ_{i=1}^{20000} gcd(i², K)

即对 i 从 1 到 20000，求 i 的平方与 K 的最大公约数，再把这些最大公约数全部相加。请给出精确整数（不是取模结果）。

只返回一个 ```text 代码块，内容为整数。"""
    urn_prompt = """一个袋子里有 4 个红球和 3 个蓝球。你逐个不放回地随机摸球，每摸到一个球后（也可以在任何时刻、包括开始前）可以选择停止。

若停止时已经摸出的红球数为 R、蓝球数为 B，则你的得分是 max(0, R − 2B)²。

你采用最优停止策略以最大化期望得分。请计算开始摸球前的最大期望得分，以最简分数 `p/q` 表示。

只返回一个 ```text 代码块，内容为最简分数。"""
    return [
        _task(
            id="math-absorbing-markov", track="math", title="吸收马尔可夫链命中概率", category="probability",
            difficulty="hard", prompt=markov_prompt, answer_format="最简分数 p/q",
            verifier={"kind": "fraction", "expected": "34/47"},
            tags=["数学", "马尔可夫链", "线性方程"], max_output_tokens=300,
        ),
        _task(
            id="math-constrained-strings", track="math", title="受限三进制字符串计数", category="combinatorics",
            difficulty="hard", prompt=ternary_prompt, answer_format="整数",
            verifier={"kind": "integer", "expected": 37120},
            tags=["数学", "组合计数", "动态规划"], max_output_tokens=200,
        ),
        _task(
            id="math-gcd-square-sum", track="math", title="平方与合数的 gcd 求和", category="number-theory",
            difficulty="hard", prompt=gcd_prompt, answer_format="整数",
            verifier={"kind": "integer", "expected": 9044200},
            tags=["数学", "数论", "最大公约数"], max_output_tokens=200,
        ),
        _task(
            id="math-urn-optimal-stop", track="math", title="抽球游戏最优停时", category="probability",
            difficulty="hard", prompt=urn_prompt, answer_format="最简分数 p/q",
            verifier={"kind": "fraction", "expected": "48/35"},
            tags=["数学", "最优停时", "动态规划"], max_output_tokens=300,
        ),
    ]
