import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import tseslint from 'typescript-eslint'

// From the innermost to the outermost. A folder may only import from those before it.
const LAYERS = [
  'utils',
  'services',
  'shared',
  'hooks',
  'contexts',
  'components',
  'layout',
  'modules',
  'pages',
]

const layerLimits = LAYERS.map((layer, position) => {
  const outer = LAYERS.slice(position + 1)
  const patterns = outer.length
    ? [
        {
          regex: `^(\\.\\./)+(${outer.join('|')})(/|$)`,
          message: `${layer} não pode depender de: ${outer.join(', ')}.`,
        },
      ]
    : []
  return { layer, patterns }
})

const siblings = (regex) => ({
  regex,
  message: 'Um módulo não usa outro. Mova o que é comum para components, hooks ou shared.',
})
const modules = layerLimits.find(({ layer }) => layer === 'modules').patterns

export default tseslint.config(
  { ignores: ['dist', 'src/services/api-schema.d.ts'] },
  js.configs.recommended,
  tseslint.configs.recommended,
  reactHooks.configs.flat.recommended,
  layerLimits.map(({ layer, patterns }) => ({
    files: [`src/${layer}/**`],
    rules: { 'no-restricted-imports': ['error', { patterns }] },
  })),
  {
    files: ['src/modules/*/*'],
    rules: {
      'no-restricted-imports': [
        'error',
        { patterns: [...modules, siblings('^\\.\\./(?!\\.\\./)')] },
      ],
    },
  },
  {
    files: ['src/modules/*/*/**'],
    rules: {
      'no-restricted-imports': [
        'error',
        { patterns: [...modules, siblings('^\\.\\./\\.\\./(?!\\.\\./)')] },
      ],
    },
  },
  {
    // Only the generated client talks to the server.
    files: ['src/**'],
    ignores: ['src/services/**', 'src/**/*.test.*'],
    rules: { 'no-restricted-globals': ['error', 'fetch', 'XMLHttpRequest', 'WebSocket'] },
  },
)
