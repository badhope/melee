"""Code-reasoning track: exact language semantics traces."""

from __future__ import annotations

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# Code reasoning (4)
# ---------------------------------------------------------------------------


def _code_tasks() -> list[EvaluationTask]:
    py_snippet = '''```python
class Box:
    items = []
    def __init__(self, value):
        self.value = value
    def add(self, item):
        self.items.append(item)
        return len(self.items)

a, b = Box(1), Box(2)
a.add("x"); b.add("y"); a.add("z")
print(a.items, a.items is b.items)

def outer():
    x = 10
    def inner():
        nonlocal x
        x += 1
        return [x + i for i in range(2)]
    return inner, x

f, v = outer()
print(f(), v, f())

def gen():
    try:
        yield "A"
        yield "B"
    finally:
        print("cleanup")

g = gen()
print(next(g), end="|")
g.close()
print("done")
```'''
    py_answer = "['x', 'y', 'z'] True\n[11, 12] 10 [12, 13]\nA|cleanup\ndone"
    js_snippet = '''```javascript
console.log('1');
setTimeout(() => console.log('2'), 0);
Promise.resolve().then(() => {
  console.log('3');
  queueMicrotask(() => console.log('4'));
});
(async () => {
  console.log('5');
  await null;
  console.log('6');
  await Promise.resolve();
  console.log('7');
})();
queueMicrotask(() => console.log('8'));
console.log('9');
```'''
    lis_snippet = '''```python
def lis_buggy(a):
    dp = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] < a[i]:
                dp[i] = max(dp[i], dp[i - 1] + 1)
    return max(dp)

print(lis_buggy([3, 10, 2, 1, 20, 4, 6, 7, 30]))
```'''
    lru_snippet = '''```python
from functools import lru_cache

calls = []

@lru_cache(maxsize=None)
def f(x):
    calls.append(x)
    print("compute", x, type(x))
    return x * 2

print(f(1), f(True), f(1.0), f(2), calls)
```'''
    lru_answer = "compute 1 <class 'int'>\ncompute True <class 'bool'>\ncompute 2 <class 'int'>\n2 2 2 4 [1, True, 2]"
    return [
        _task(
            id="code-py-scope-generator", track="code", title="Python 作用域与生成器清理", category="python-semantics",
            difficulty="hard",
            prompt=f"在 CPython 3.12 下运行下面代码，它的完整 stdout 是什么？\n\n{py_snippet}\n\n"
                   "请严格复现每行输出（包括空格、标点与顺序），只返回一个 ```text 代码块，内容为完整 stdout，不要加解释。",
            answer_format="完整 stdout",
            verifier={"kind": "text_exact", "expected": py_answer},
            tags=["Python", "闭包", "生成器", "可变默认"], max_output_tokens=400,
        ),
        _task(
            id="code-js-event-loop", track="code", title="JavaScript 事件循环精确顺序", category="javascript-semantics",
            difficulty="hard",
            prompt=f"在 Node.js 20（标准事件循环）下运行下面代码，console.log 的完整输出顺序是什么？\n\n{js_snippet}\n\n"
                   "请只输出一个 ```text 代码块，每行一个输出（不含引号），不要加解释。",
            answer_format="每行一个 token",
            verifier={"kind": "text_exact", "expected": "1\n5\n9\n3\n6\n8\n4\n7\n2"},
            tags=["JavaScript", "事件循环", "微任务"], max_output_tokens=300,
        ),
        _task(
            id="code-py-buggy-lis", track="code", title="带缺陷的 LIS 追踪", category="algorithm-trace",
            difficulty="hard",
            prompt=f"下面函数原意是求最长严格递增子序列长度，但内层更新语句有一处缺陷。请精确模拟这段**有缺陷的代码**，"
                   f"求它实际打印的整数。\n\n{lis_snippet}\n\n请只返回一个 ```text 代码块，内容为该整数，不要修正代码。",
            answer_format="整数",
            verifier={"kind": "integer", "expected": 6},
            tags=["Python", "动态规划", "代码追踪"], max_output_tokens=200,
        ),
        _task(
            id="code-py-lru-types", track="code", title="lru_cache 类型键陷阱", category="python-semantics",
            difficulty="hard",
            prompt=f"在 CPython 3.12 下运行下面代码，它的完整 stdout 是什么？\n\n{lru_snippet}\n\n"
                   "请严格复现每行输出（包括 `<class '...'>` 和列表内容），只返回一个 ```text 代码块，不要加解释。",
            answer_format="完整 stdout",
            verifier={"kind": "text_exact", "expected": lru_answer},
            tags=["Python", "lru_cache", "类型比较"], max_output_tokens=400,
        ),
    ]
