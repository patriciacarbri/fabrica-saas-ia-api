import type { ReactNode } from 'react'

export function CenteredLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="centered">
      <title>{title}</title>
      <h1>{title}</h1>
      {children}
    </main>
  )
}
