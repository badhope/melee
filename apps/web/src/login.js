// Login / register page logic. No email verification is required by design (v2.6.3).
import { el, request } from './api.js'
import { safeNext } from './auth.js'
import { t } from './i18n.js'
import { bootstrapPage } from './ui.js'

bootstrapPage({ active: '', titleKey: 'auth.title', account: false })

const errorBox = el('authError')
const okBox = el('authOk')
const params = new URLSearchParams(location.search)

const ERROR_MAP = [
  ['用户名需为', 'auth.err.usernameRule'],
  ['用户名已被使用', 'auth.err.usernameTaken'],
  ['用户名或邮箱已被注册', 'auth.err.usernameTaken'],
  ['邮箱已被注册', 'auth.err.emailTaken'],
  ['邮箱格式不正确', 'auth.err.emailRule'],
  ['密码至少', 'auth.err.passwordRule'],
  ['密码不能', 'auth.err.passwordRule'],
  ['账号/邮箱或密码错误', 'auth.err.badCredentials'],
  ['当前未启用账号', 'auth.err.disabled'],
  ['请先登录', 'auth.err.needLogin'],
]

function localizeError(error) {
  const raw = String((error && error.message) || error || '')
  for (const [needle, key] of ERROR_MAP) {
    if (raw.includes(needle)) return t(key)
  }
  return raw || t('auth.err.generic')
}

function showError(message) {
  okBox.hidden = true
  okBox.textContent = ''
  errorBox.hidden = false
  errorBox.textContent = message
}

function showOk(message) {
  errorBox.hidden = true
  errorBox.textContent = ''
  okBox.hidden = false
  okBox.textContent = message
}

function clearMessages() {
  errorBox.hidden = true
  okBox.hidden = true
  errorBox.textContent = ''
  okBox.textContent = ''
}

function showTab(which) {
  const isRegister = which === 'register'
  el('tabLogin').classList.toggle('on', !isRegister)
  el('tabRegister').classList.toggle('on', isRegister)
  el('tabLogin').setAttribute('aria-selected', String(!isRegister))
  el('tabRegister').setAttribute('aria-selected', String(isRegister))
  el('loginPanel').hidden = isRegister
  el('registerPanel').hidden = !isRegister
  clearMessages()
  const target = isRegister ? el('regUsername') : el('loginIdentifier')
  if (target) target.focus()
}

function setBusy(button, busy, busyKey, idleKey) {
  button.disabled = busy
  button.textContent = t(busy ? busyKey : idleKey)
}

el('tabLogin').onclick = () => showTab('login')
el('tabRegister').onclick = () => showTab('register')
el('toRegister').onclick = () => showTab('register')
el('toLogin').onclick = () => showTab('login')

el('loginForm').addEventListener('submit', async (event) => {
  event.preventDefault()
  clearMessages()
  const identifier = el('loginIdentifier').value.trim()
  const password = el('loginPassword').value
  if (!identifier || !password) {
    showError(t('auth.fillAll'))
    return
  }
  const button = el('loginSubmit')
  setBusy(button, true, 'auth.loggingIn', 'auth.loginSubmit')
  try {
    await request('/auth/login', { method: 'POST', body: { identifier, password } })
    showOk(t('auth.loginSuccess'))
    location.href = safeNext(params.get('next'))
  } catch (error) {
    showError(localizeError(error))
    setBusy(button, false, 'auth.loggingIn', 'auth.loginSubmit')
  }
})

el('registerForm').addEventListener('submit', async (event) => {
  event.preventDefault()
  clearMessages()
  const username = el('regUsername').value.trim()
  const email = el('regEmail').value.trim()
  const password = el('regPassword').value
  if (!username || !email || !password) {
    showError(t('auth.fillAll'))
    return
  }
  if (!/^[A-Za-z0-9_\-\u4e00-\u9fff]{3,24}$/.test(username)) {
    showError(t('auth.err.usernameRule'))
    return
  }
  if (!/^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$/.test(email)) {
    showError(t('auth.err.emailRule'))
    return
  }
  if (password.length < 6) {
    showError(t('auth.err.passwordRule'))
    return
  }
  const button = el('registerSubmit')
  setBusy(button, true, 'auth.registering', 'auth.registerSubmit')
  try {
    await request('/auth/register', { method: 'POST', body: { username, email, password } })
    showOk(t('auth.loginSuccess'))
    location.href = safeNext(params.get('next'))
  } catch (error) {
    showError(localizeError(error))
    setBusy(button, false, 'auth.registering', 'auth.registerSubmit')
  }
})

if (location.hash === '#register') showTab('register')