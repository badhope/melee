# OBS / CasparCG 叠加层模板契约

`/overlay.html` 是 melee 的透明直播叠加层，既可以直接作为 OBS Browser Source，也可以作为 CasparCG HTML Producer 的页面模板。它只读事件流，不写任何比赛状态；画面语义由 `view.js` 的 reducer 决定，和观战页共用同一套规则。

## 地址

```
/overlay.html?match=<matchId>&lang=zh&preview=1
```

| 参数 | 说明 |
| --- | --- |
| `match` | 比赛 ID；省略时读取本机上一次观战的比赛 |
| `lang` | `zh` / `en`，省略时按浏览器语言 |
| `preview` | `1` 时加不透明深色底，方便在普通浏览器里预览；默认透明 |
| `token` | 开启鉴权时用媒体票据访问，与其它只读接口一致 |

叠加层 DOM 保持稳定：`.ob-panel`、`.ob-board`、`.ob-last`、`.ob-narr` 等类名不变，供 OBS 自定义 CSS 或外部脚本复用。

## 生命周期（CasparCG HTML 模板）

页面加载后暴露 `window.meleeOverlay`，同时为了兼容 CasparCG 默认模板约定，也把同名函数挂到 `window.update` / `window.play` / `window.stop`。

```js
// 控制室下发数据；debug 仅记录到事件 detail，不影响画面
window.meleeOverlay.update({ matchId: 'm_123', lang: 'zh' }, false)

// 继续/恢复拉取事件流并绘制（stop() 之后调用）
window.meleeOverlay.play()

// 暂停：断开 SSE、取消重连定时器，保留最后一帧不黑屏
window.meleeOverlay.stop()

// 查询当前状态（用于模板调试）
window.meleeOverlay.getState()
// => { ok, version: 1, playing, matchId, lang, status, seq, events, connected }
```

### `update(data, debug)` 支持字段

| 字段 | 类型 | 行为 |
| --- | --- | --- |
| `matchId` | string | 切换比赛，清空当前视图并重新拉取事件流（`stop()` 状态下只更新等待画面） |
| `lang` | `'zh' \| 'en'` | 切换语言并立即重绘 |
| `preview` | boolean | 切换 `body.preview` 预览底色 |
| `visible` | boolean | `false` 时隐藏面板，但保留内部状态 |
| `view` | object | 直接写入一份 `view.js` 视图快照（离线/控制室推流模式） |
| `event` | object | 单条事件，经 `reduce(view, event)` 合并进当前画面 |

非法 `data`（非对象或数组）不会抛异常，返回 `{ ok: false, error: 'invalid-data', ...getState() }`。

### 事件（可选监听）

页面在每次生命周期调用时派发：

- `meleeoverlay:update`，`detail = { keys, debug, matchChanged }`
- `meleeoverlay:play`，`detail = { resumed }`
- `meleeoverlay:stop`，`detail = { wasPlaying }`

## 状态语义

- `play()`：若之前处于 `stop()`，重新调用 `/matches/{id}/events` 拉取最近 320 条事件并接上 SSE。
- `stop()`：只断开数据流、清掉重连定时器，不销毁 DOM；OBS/CasparCG 保留最后的记分牌画面，避免停播瞬间黑屏。
- 重连：`stop()` 之后不会触发 5 秒重连；再次 `play()` 才恢复。
- 幂等：重复 `play()` / `stop()` 返回当前状态，不重复建立连接。
- 页面卸载时自动断开 SSE 和定时器，避免遗留连接。

## 本地验证

```bash
python scripts/serve.py --port 8099
# 打开
http://127.0.0.1:8099/overlay.html?match=<matchId>&preview=1
# 控制台
window.meleeOverlay.getState()
window.meleeOverlay.stop()
window.meleeOverlay.play()
window.meleeOverlay.update({ lang: 'en', preview: false })
```

相关实现：`apps/web/src/overlay.js`、`apps/web/overlay.html`、`apps/web/src/overlay.css`；默认透明背景的约束由 `test_overlay_static_surface_is_wired` 与浏览器生命周期测试共同守住。