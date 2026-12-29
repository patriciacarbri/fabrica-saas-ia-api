import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { api, ApiError, unwrap, type Organization, type Profile } from '../services/api'

interface Session {
  /** undefined while loading, null when signed out. */
  profile: Profile | null | undefined
  activeOrganization: Organization | undefined
  failed: boolean
  refresh: () => Promise<Profile | null>
}

export const SessionContext = createContext<Session | null>(null)

async function fetchProfile(): Promise<Profile | null> {
  try {
    return await unwrap(api.GET('/api/v1/me'))
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile | null>()
  const [failed, setFailed] = useState(false)

  const refresh = useCallback(async () => {
    const current = await fetchProfile()
    setProfile(current)
    setFailed(false)
    return current
  }, [])

  useEffect(() => {
    fetchProfile().then(setProfile, () => setFailed(true))
  }, [])

  const session = useMemo(
    () => ({
      profile,
      failed,
      refresh,
      activeOrganization: profile?.organizations.find(
        ({ id }) => id === profile.active_organization_id,
      ),
    }),
    [profile, failed, refresh],
  )
  return <SessionContext value={session}>{children}</SessionContext>
}

export function useSession(): Session {
  const session = use(SessionContext)
  if (!session) throw new Error('useSession requires SessionProvider')
  return session
}
