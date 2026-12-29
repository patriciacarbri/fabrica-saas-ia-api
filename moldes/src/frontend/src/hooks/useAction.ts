import { useState } from 'react'

import { ApiError } from '../services/api'

const GENERIC_MESSAGE = 'Não foi possível conectar. Verifique sua internet e tente de novo.'

export function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_MESSAGE
}

/** Runs one request at a time and keeps the error message to be shown. */
export function useAction() {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string>()

  async function run(action: () => Promise<unknown>) {
    setPending(true)
    setError(undefined)
    try {
      await action()
    } catch (failure) {
      setError(messageOf(failure))
    } finally {
      setPending(false)
    }
  }

  return { pending, error, run }
}
