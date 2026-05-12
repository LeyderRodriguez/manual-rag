# manual-rag frontend

React + TypeScript + Vite + shadcn/ui + Tailwind v4 + react-router-dom + axios + TanStack Query.

## Commands

```bash
npm run dev      # dev server (port 5173)
npm run build    # production build
npx tsc --noEmit # type check
```

## Architecture — Feature-Sliced

```
src/
├── features/          # isolated business use-cases
│   ├── query/         # RAG query (useQueryRag)
│   ├── documents/     # list / delete documents (useDocuments, useDeleteDocument, useManufacturers)
│   └── ingest/        # upload flow (useInferMetadata, useConfirmDocument)
├── pages/             # route-level components — only compose features, no business logic
│   ├── QueryPage.tsx
│   ├── DocumentsPage.tsx
│   └── AddManualPage.tsx
├── components/        # shared UI components
│   ├── Layout.tsx     # sidebar + outlet shell — do not add logic here
│   └── ui/            # shadcn primitives
└── lib/
    ├── api.ts         # axios client — all types and calls live here
    ├── queryClient.ts # TanStack QueryClient singleton
    └── utils.ts       # cn() and other generic utils
```

## Layer rules (enforce strictly)

1. **Pages** only import from `features/` and `components/` — no direct API calls
2. **Feature hooks** contain all data-fetching and mutation logic — components receive data as props or from hooks
3. **Presentational components** in `features/` receive typed props only — no hooks, no API calls
4. **`api.ts`** is the single source of truth for types and HTTP calls — do not redefine types elsewhere
5. **Layers import downward only**: `pages → features → lib` — never the reverse

## State management

- **Server state** (API data): always use TanStack Query — never `useEffect + useState` for fetching
- **UI state** (modals, form inputs, filters): local `useState` inside the component that owns it
- **Query keys** are exported constants from their feature hook file (e.g., `DOCUMENTS_KEY`)
- After a mutation, invalidate the relevant query keys via `useQueryClient().invalidateQueries`

## Design system

- **Tailwind v4** — CSS-first, no `tailwind.config.js`. Tokens are defined as `@theme {}` in `src/index.css`
- **Colors** come from `DESIGN.md` / Material Design 3 tokens — use semantic names (`text-primary`, `bg-surface-container-low`)
- **Icons**: Material Symbols Outlined font (loaded in `index.html`). Usage: `<span className="material-symbols-outlined">icon_name</span>`
- **Utilities**: `glass-card`, `glass-surface`, `blue-glow`, `scrollbar-thin` — defined in `@layer utilities` in `index.css`
- **Border radius**: always pill (`rounded-full`) for buttons and chips; `rounded-2xl` for cards and panels
- **Typography**: Geist Variable for all text, JetBrains Mono for code. Use `text-xs tracking-widest uppercase font-bold` for labels/metadata

## Conventions

- `@/` alias for all imports (e.g. `import { Button } from '@/components/ui/button'`)
- shadcn components installed via `npx shadcn add <component>` — never written by hand
- All API calls go through `src/lib/api.ts`
- No hardcoded colors — always use Tailwind tokens from `index.css`
- No `any` types
- `App.css` is unused — do not add styles there

## Key constraints (do not change)

- `vite.config.ts` — proxy `/api` → `http://localhost:8000` already configured
- `tsconfig*.json` — do not touch
- `components.json` — shadcn config, do not touch
- `src/lib/api.ts` — add new endpoints here but do not restructure the file
