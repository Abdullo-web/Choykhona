// Переключатель языка RU / TJ
import { useI18n } from '../hooks/useI18n'

export default function LangSwitch() {
  const { lang, setLang } = useI18n()
  return (
    <div className="lang-switch">
      {['ru', 'tj'].map((code) => (
        <button key={code} type="button" className={lang === code ? 'active' : ''} onClick={() => setLang(code)}>
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  )
}
