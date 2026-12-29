import { Link } from 'react-router'

import { CenteredLayout } from '../layout/CenteredLayout'

export default function NotFoundPage() {
  return (
    <CenteredLayout title="Página não encontrada">
      <Link to="/">Ir para o início</Link>
    </CenteredLayout>
  )
}
