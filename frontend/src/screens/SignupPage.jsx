// Регистрация новой чайханы с сайта. Каждое поле проверяется отдельно, ошибка — прямо под полем:
// название, город (буквы), адрес (улица), имя (буквы), телефон и WhatsApp (только номер), логин, пароль.
// Примеры в полях начинаются со слова «Например», чтобы их не путали с уже введённым текстом.
// Пароль один, с кнопкой 👁 «показать» — вместо второго поля «повторите пароль».
// Сразу после отправки владелец входит в свою программу.
import { useRef, useState } from 'react'
import AuthLayout from '../components/AuthLayout'
import Icon from '../components/Icon'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'

const digitsIn = (v) => (v.match(/\d/g) || []).length
const letters = (v) => (v.match(/\p{L}/gu) || []).length
const onlyPhone = (v) => v.replace(/[^\d+ ()-]/g, '')

// Самые простые пароли — те же, что на сервере (backend/app/modules/users/schemas.py)
const COMMON = new Set(['123456', '1234567', '12345678', '123456789', '1234567890', '654321', '987654321', '123123',
  '123321', '112233', '121212', '123654', 'qwerty', 'qwerty1', 'qwerty12', 'qwerty123', 'qwertyu', 'qwertyui', 'asdfgh',
  'zxcvbn', 'password', 'password1', 'passw0rd', 'abc123', 'abcdef', '1q2w3e', '1q2w3e4r', 'q1w2e3', 'iloveyou',
  'admin1', 'admin123', 'parol', 'parol1', 'parol123', 'пароль', 'йцукен', 'чайхана', 'chaikhana', 'choyxona'])
const digitsInRow = (v) => /^\d+$/.test(v) && [...v].every((c, i) => i === 0 || Math.abs(c - v[i - 1]) === 1)
const passwordRule = (v, login) => {
  const low = v.toLowerCase()
  if (v.length < 6) return 'password_short'
  if (COMMON.has(low) || new Set(low).size === 1 || digitsInRow(low)) return 'password_weak'
  if (login.trim() && low === login.trim().toLowerCase()) return 'password_same_as_login'
  return null
}
const PHONE_OK = (v) => /^\+?[\d\s()-]+$/.test(v.trim()) && digitsIn(v) >= 9 && digitsIn(v) <= 15

// Те же правила, что на сервере. Возвращает код ошибки или null.
const RULES = {
  tenant_name: (v) => (v.replace(/[^\p{L}\p{N}]/gu, '').length < 2 ? 'tenant_name_required'
    : !/^[\p{L}\p{N}\s.,'«»"()№#/!&+_-]+$/u.test(v.trim()) ? 'tenant_name_invalid' : null),
  city: (v) => (!v.trim() ? 'city_required' : letters(v) < 2 || !/^[\p{L}\s.'’-]+$/u.test(v.trim()) ? 'city_invalid' : null),
  address: (v) => (v.trim().length < 5 || letters(v) < 3 ? 'address_invalid' : null),
  owner_name: (v) => (letters(v) < 2 || /\d/.test(v) ? 'person_name_invalid' : null),
  phone: (v) => (!v.trim() ? 'phone_required' : !PHONE_OK(v) ? 'phone_invalid' : null),
  whatsapp: (v) => (v.trim() && !PHONE_OK(v) ? 'whatsapp_invalid' : null),
  login: (v) => (!/^[0-9A-Za-zЀ-ӿ]{3,32}$/.test(v.trim()) ? 'login_invalid' : null),
}
const ORDER = ['tenant_name', 'city', 'address', 'owner_name', 'phone', 'whatsapp', 'login', 'password']

export default function SignupPage({ onBack, onLogin }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { signup } = useAuth()
  const formRef = useRef(null)
  const [form, setForm] = useState({ tenant_name: '', city: '', address: '', owner_name: '', phone: '', whatsapp: '', login: '', password: '' })
  const [sameWa, setSameWa] = useState(true) // WhatsApp на тот же номер
  const [showPass, setShowPass] = useState(false)
  const [errors, setErrors] = useState({}) // поле → код ошибки
  const [touched, setTouched] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const check = (field, values = form) => {
    if (field === 'password') return passwordRule(values.password, values.login)
    if (field === 'whatsapp' && sameWa) return null
    return RULES[field]?.(values[field]) ?? null
  }
  const set = (field, clean = (v) => v) => (e) => {
    const next = { ...form, [field]: clean(e.target.value) }
    setForm(next)
    if (touched[field]) setErrors((er) => ({ ...er, [field]: check(field, next) }))
    // логин поменяли — пароль «такой же, как логин» мог стать нормальным (или наоборот)
    if (field === 'login' && touched.password) setErrors((er) => ({ ...er, password: check('password', next) }))
  }
  // Ошибку показываем чуть позже ухода с поля: иначе форма сдвигается и нажатие на соседнюю кнопку промахивается
  const blur = (field) => (e) => {
    const value = e.target.value
    setTimeout(() => {
      setTouched((tc) => ({ ...tc, [field]: true }))
      setErrors((er) => ({ ...er, [field]: check(field, { ...form, [field]: value }) }))
    }, 250)
  }
  // Показать первое поле с ошибкой: прокрутить к нему и поставить в него курсор
  const focusField = (name) => {
    const input = formRef.current?.querySelector(`#su-${name}`)
    if (!input) return
    input.scrollIntoView({ behavior: 'smooth', block: 'center' })
    input.focus({ preventScroll: true })
  }

  const submit = async (e) => {
    e.preventDefault()
    const all = {}
    Object.keys(form).forEach((f) => { all[f] = check(f) })
    setErrors(all)
    setTouched(Object.fromEntries(Object.keys(form).map((f) => [f, true])))
    const first = ORDER.find((f) => all[f])
    if (first) { focusField(first); return }
    setBusy(true)
    setError(null)
    try {
      await signup({ ...form, whatsapp: sameWa ? '' : form.whatsapp })
      localStorage.setItem('loggedInBefore', '1')
    } catch (err) {
      const field = err.data?.fields?.[0] ?? (err.code === 'login_taken' ? 'login' : null)
      if (field && field in form) {
        setErrors((er) => ({ ...er, [field]: err.code === 'validation_error' && field === 'password' ? 'password_short' : err.code }))
        focusField(field)
      } else setError(err)
      setBusy(false)
    }
  }

  // Поле: название, ввод, подсказка и ошибка под ним (связаны с полем через aria-describedby)
  const field = (name, label, props = {}, clean, hint, after) => {
    const ids = [hint && `su-${name}-hint`, errors[name] && `su-${name}-err`].filter(Boolean).join(' ')
    return (
      <div className={`field ${errors[name] ? 'has-error' : ''}`}>
        <label htmlFor={`su-${name}`}>{label}</label>
        <div className={after ? 'input-with-button' : undefined}>
          <input id={`su-${name}`} value={form[name]} onChange={set(name, clean)} onBlur={blur(name)}
            aria-invalid={Boolean(errors[name])} aria-describedby={ids || undefined} {...props} />
          {after}
        </div>
        {hint && <span id={`su-${name}-hint`} className="hint">{hint}</span>}
        {errors[name] && <span id={`su-${name}-err`} className="field-error" role="alert">{errorText({ code: errors[name] })}</span>}
      </div>
    )
  }

  const eye = (
    <button type="button" className="icon-button" onClick={() => setShowPass((v) => !v)}
      aria-label={showPass ? t('signup.hide_password') : t('signup.show_password')} aria-pressed={showPass}>
      <Icon name={showPass ? 'eyeOff' : 'eye'} />
    </button>
  )

  return (
    <AuthLayout onBack={onBack}>
      <form className="auth-card" onSubmit={submit} noValidate ref={formRef}>
        <h2>{t('signup.title')}</h2>
        {field('tenant_name', t('signup.tenant'), { maxLength: 120, placeholder: t('signup.tenant_example') })}
        {field('city', t('admin.city'), { maxLength: 60, placeholder: t('signup.city_example') })}
        {field('address', t('admin.address'), { maxLength: 200, placeholder: t('signup.address_example') })}
        {field('owner_name', t('signup.owner'), { maxLength: 80, autoComplete: 'name', placeholder: t('signup.owner_example') })}
        {field('phone', t('suppliers.phone'), { type: 'tel', inputMode: 'tel', maxLength: 20, placeholder: t('signup.phone_example'), autoComplete: 'tel' }, onlyPhone)}
        <label className="check">
          <input type="checkbox" checked={sameWa} onChange={(e) => { setSameWa(e.target.checked); setErrors((er) => ({ ...er, whatsapp: null })) }} />
          {t('signup.same_wa')}
        </label>
        {!sameWa && field('whatsapp', 'WhatsApp', { type: 'tel', inputMode: 'tel', maxLength: 20, placeholder: t('signup.phone_example') }, onlyPhone)}
        {field('login', t('login.login'), { maxLength: 32, autoCapitalize: 'none', autoCorrect: 'off', spellCheck: false, autoComplete: 'username', placeholder: t('signup.login_example') }, undefined, t('signup.login_hint'))}
        {field('password', t('login.password'), { type: showPass ? 'text' : 'password', maxLength: 128, autoComplete: 'new-password', autoCapitalize: 'none', autoCorrect: 'off', spellCheck: false }, undefined, t('signup.password_hint'), eye)}
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <button className="primary big" disabled={busy}>{t('signup.submit')}</button>
        <button type="button" className="auth-back" onClick={onLogin}>{t('signup.have_login')}</button>
      </form>
    </AuthLayout>
  )
}
