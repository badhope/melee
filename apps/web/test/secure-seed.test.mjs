// 观战页「新对局」不能替用户塞 seed：后端只有没收到 seed 才用 secure 随机种子；
// 前端塞一个 Math.random() 的"随机数"会让每场都落进 replay 模式并把种子写进
// 公开事件，代号配色 / 二十问答案都能被反推（main.js 的 btnNew 曾这么做）。
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const main = readFileSync(new URL('../src/main.js', import.meta.url), 'utf8')

test('arena 的「新对局」请求体不带 seed', () => {
  const start = main.indexOf("el('btnNew').addEventListener")
  assert.ok(start >= 0, 'main.js 里应能找到 btnNew 处理器')
  const handler = main.slice(start, start + 1200)
  assert.ok(handler.includes("api.createMatch(body)"), '切片应覆盖到发请求的那一行')
  assert.ok(!/\bseed\s*:/.test(handler), 'btnNew 的请求体不能含 seed 字段')
})

test('前端源码不再用 Math.random() 造 seed', () => {
  assert.ok(!/seed\s*:\s*Math\.random/.test(main))
})