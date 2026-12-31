---
name: react-typescript
description: >-
  Guides development and review of the React, TypeScript, Vite, Tailwind CSS,
  TanStack Query, Recharts, and React Flow dashboard in frontend/. Use when
  modifying pages, components, API helpers, or frontend lint/build checks.
---

# React and TypeScript Development

## Conventions

- Keep routes lazy-loaded in `frontend/src/App.tsx`.
- Centralize API calls and response types in `frontend/src/lib/api.ts` and
  `frontend/src/lib/types.ts`; keep formatting helpers in `format.ts`.
- Use TanStack Query for server state and invalidate affected query keys on
  mutations (e.g., asset labeling, alert acknowledgment).
- Maintain the existing light teal/slate observability theme and reuse
  `MetricCard` and `StatusBadge`.
- Declare helper components at module scope (not inside render functions) and
  avoid synchronous `setState` inside `useEffect` so `oxlint` stays warning-free.
- Do not add frontend dependencies without clear justification.
- On Windows PowerShell, always use `npm.cmd` instead of `npm`.

## Verification

```powershell
Push-Location frontend
npm.cmd run lint -- src
npm.cmd run build
Pop-Location
```

Confirm zero lint errors, clean TypeScript (`tsc -b`), and a passing Vite build.
