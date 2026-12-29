import { expect, test } from 'vitest'

import { safePath } from './safePath'

test.each([
  [null, '/'],
  ['/auditoria?pagina=2#fim', '/auditoria?pagina=2#fim'],
  ['https://evil.example/x', '/'],
  ['//evil.example', '/'],
  ['/\\evil.example', '/'],
  ['javascript:alert(1)', '/'],
])('%s becomes %s', (target, expected) => {
  expect(safePath(target)).toBe(expected)
})
