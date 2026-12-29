import { useCallback, useEffect, useState } from 'react'

import { messageOf } from './useAction'

/** Loads data when the component mounts. `load` must be a stable function. */
export function useData<Data>(load: () => Promise<Data>) {
  const [data, setData] = useState<Data>()
  const [error, setError] = useState<string>()

  const reload = useCallback(async () => {
    try {
      setData(await load())
      setError(undefined)
    } catch (failure) {
      setError(messageOf(failure))
    }
  }, [load])

  useEffect(() => {
    let active = true
    load().then(
      (loaded) => active && setData(loaded),
      (failure) => active && setError(messageOf(failure)),
    )
    return () => {
      active = false
    }
  }, [load])

  return { data, error, reload }
}
