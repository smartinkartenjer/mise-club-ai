---
paths:
  - "v2/web/**"
---

# The v2 site (Next.js 16)

- Pages are client components that load data with SWR through `useApi` / `useStaffApi` in `src/lib/api.ts`; `/api/*` is rewritten to FastAPI, so the session cookie is same-origin.
- Cache Components is on: a page that reads the URL (`useSearchParams`) must sit inside `<Suspense>`, or the build fails.
- Next 16 keeps visited pages mounted. Redirect to login only when the session endpoint says the user is logged out, never on a single 401.
- Set state in event handlers or derive it during render; the lint rules reject setState inside an effect.
- Shared types for API payloads live in `src/lib/types.ts`; update them with the API.
