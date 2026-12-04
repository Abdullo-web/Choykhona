// /t/<токен> — меню стола по QR. Одна страница-шаблон «_», настоящий токен — из адреса (как у карты гостя).
import TokenPage from '../../TokenPage'

export const generateStaticParams = () => [{ token: '_' }]

export default function Page() {
  return <TokenPage kind="t" />
}
