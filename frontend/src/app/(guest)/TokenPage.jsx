'use client'
import GuestCardPage from '../../guest/GuestCardPage'
import JoinPage from '../../guest/JoinPage'
import TableMenuPage from '../../guest/TableMenuPage'

export default function TokenPage({ kind }) {
  const token = window.location.pathname.split('/')[2]
  if (kind === 't') return <TableMenuPage token={token} />
  return kind === 'c' ? <GuestCardPage token={token} /> : <JoinPage token={token} />
}
