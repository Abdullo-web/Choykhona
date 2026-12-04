// Кнопка «Скачать Excel»: книга за выбранный период (сводка, чеки, блюда, деньги, склад, долги — по правам).
import { useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { ApiError } from '../services/api'
import Icon from './Icon'

const BASE = process.env.NEXT_PUBLIC_API_URL || ''

function fileName(header, fallback) {
  const star = /filename\*=UTF-8''([^;]+)/i.exec(header || '')
  if (star) {
    try { return decodeURIComponent(star[1]) } catch { /* обычное имя ниже */ }
  }
  return fallback
}

export default function ExcelButton({ from, to }) {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const download = async () => {
    setBusy(true)
    setError(null)
    try {
      const res = await fetch(`${BASE}/api/export/excel?date_from=${from}&date_to=${to}&lang=${lang}`, { credentials: 'include' })
      if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = fileName(res.headers.get('Content-Disposition'), `report-${from}-${to}.xlsx`)
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
    } catch (err) {
      setError(err)
    }
    setBusy(false)
  }

  return (
    <>
      <button type="button" className="excel-btn" onClick={download} disabled={busy}>
        <span className="excel-icon"><Icon name="download" size={18} /></span>
        <span className="grow">
          <strong>{t(busy ? 'excel.preparing' : 'excel.download')}</strong>
          <span className="muted small block">{t('excel.hint')}</span>
        </span>
      </button>
      {error && <p className="alert" role="alert">{errorText(error)}</p>}
    </>
  )
}
