// Страницы для гостя — без входа в программу: его карта (/c/…) и «Взять карту» по QR на стойке (/join/…).
import GuestCardPage from './GuestCardPage'
import JoinPage from './JoinPage'

export const isPublicPath = (path) => /^\/(c|join)\/[\w-]+\/?$/.test(path)

export default function PublicApp() {
  const [, kind, token] = window.location.pathname.split('/')
  return kind === 'c' ? <GuestCardPage token={token} /> : <JoinPage token={token} />
}
