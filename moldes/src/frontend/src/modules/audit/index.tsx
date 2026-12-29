import { useCallback, useState } from 'react'

import { ErrorMessage } from '../../components/ErrorMessage'
import { useData } from '../../hooks/useData'
import { api, unwrap } from '../../services/api'
import { formatDate } from '../../utils/formatDate'
import { describeEvent } from './utils/describeEvent'

const PAGE_SIZE = 50

export function AuditModule() {
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () =>
      unwrap(
        api.GET('/api/v1/audit-events', { params: { query: { limit: PAGE_SIZE, offset } } }),
      ),
    [offset],
  )
  const { data, error } = useData(load)

  return (
    <>
      <title>Auditoria</title>
      <h1>Auditoria</h1>
      <ErrorMessage>{error}</ErrorMessage>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Quando</th>
              <th>Quem</th>
              <th>O quê</th>
            </tr>
          </thead>
          <tbody>
            {data?.items.map((event) => (
              <tr key={event.id}>
                <td>{formatDate(event.created_at)}</td>
                <td>{event.actor_email ?? 'Conta excluída'}</td>
                <td>{describeEvent(event)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        <button type="button" disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
          Mais recentes
        </button>{' '}
        <button
          type="button"
          disabled={!data || offset + PAGE_SIZE >= data.count}
          onClick={() => setOffset(offset + PAGE_SIZE)}
        >
          Mais antigos
        </button>
      </p>
    </>
  )
}
