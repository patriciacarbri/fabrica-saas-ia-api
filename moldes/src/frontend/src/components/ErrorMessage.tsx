/** Always rendered, because screen readers only announce changes in an existing region. */
export function ErrorMessage({ children }: { children: string | undefined }) {
  return (
    <div role="alert">{children && <p className="error">{children}</p>}</div>
  )
}
