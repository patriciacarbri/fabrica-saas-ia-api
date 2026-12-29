import type { ReactNode } from 'react'

import { useAction } from '../hooks/useAction'
import { ErrorMessage } from './ErrorMessage'

interface Props {
  submitLabel: string
  inline?: boolean
  children: ReactNode
  onSubmit: (values: Record<string, string>, form: HTMLFormElement) => Promise<unknown>
}

export function Form({ submitLabel, inline, children, onSubmit }: Props) {
  const { pending, error, run } = useAction()
  return (
    <form
      className={inline ? 'form inline' : 'form'}
      onSubmit={(event) => {
        event.preventDefault()
        const form = event.currentTarget
        const values = Object.fromEntries(new FormData(form)) as Record<string, string>
        void run(() => onSubmit(values, form))
      }}
    >
      {children}
      <button type="submit" disabled={pending}>
        {submitLabel}
      </button>
      <ErrorMessage>{error}</ErrorMessage>
    </form>
  )
}
