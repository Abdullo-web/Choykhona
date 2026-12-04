// /join/<токен> — «Взять карту» по QR на стойке. Сайт собирается заранее, поэтому здесь одна страница-шаблон «_»,
// а настоящий токен берётся из адреса в браузере (nginx отдаёт этот шаблон для любого токена).
import TokenPage from '../../TokenPage'

export const generateStaticParams = () => [{ token: '_' }]

export default function Page() {
  return <TokenPage kind="join" />
}
