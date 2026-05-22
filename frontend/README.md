# RxSafe AI — Frontend

React 18 + TypeScript + Vite + Tailwind SPA for the RxSafe AI clinical decision
support platform. Talks to the FastAPI backend at `/api/v1/*` via a Vite dev
proxy.

## Prerequisites

- Node.js **18+**
- npm **9+**
- RxSafe AI backend running on `http://localhost:8028` (see
  [../QUICKSTART.md](../QUICKSTART.md))

## Setup

```bash
cd frontend
npm install
npm run dev          # http://localhost:5028
```

The Vite dev server proxies any `/api/*` request to `http://localhost:8028`
(see `vite.config.ts`). You typically do **not** need to set any environment
variable for local development.

## Scripts

| Command | Purpose |
|---------|---------|
| `npm run dev`     | Vite dev server on `:5028` with HMR |
| `npm run build`   | TypeScript check + production build into `dist/` |
| `npm run preview` | Serve the production build locally |
| `npx tsc --noEmit`| Type-check only — useful in CI |

## Layout

```
src/
├── App.tsx                  router + protected-route HOC
├── main.tsx                 entry, providers
├── index.css                Tailwind layers
├── api/
│   ├── client.ts            Axios instance, auth interceptor, 401 handling
│   └── types.ts             TypeScript mirrors of the backend Pydantic schemas
├── store/authStore.ts       Zustand auth store (persisted to localStorage)
├── pages/
│   ├── LoginPage.tsx
│   ├── DashboardPage.tsx
│   ├── PatientsPage.tsx
│   ├── PatientDetailPage.tsx
│   ├── AlertsPage.tsx
│   ├── InteractionsPage.tsx
│   └── AnalyticsPage.tsx
└── components/
    ├── Layout.tsx
    ├── AIBadge.tsx          ✨ gradient sparkle chip for AI-generated content
    ├── AIPulseStrip.tsx     live AI activity banner (Dashboard, Analytics)
    ├── SeverityBadge.tsx
    ├── StatusBadge.tsx
    ├── RiskBadge.tsx
    ├── SkeletonCard.tsx
    └── Toast.tsx
```

## Design system

The Tailwind config (`tailwind.config.js`) declares the design tokens used
across the product. Always prefer these tokens over inline hex values:

| Token group | Purpose | Examples |
|-------------|---------|----------|
| `surface.0..4` | Dark-mode surfaces from deepest background to elevated card | `bg-surface-1`, `border-surface-3` |
| `ai.50..900`   | AI-accent (violet) used for AI badges, AI Pulse strip, voice card | `text-ai-400`, `border-ai-500/40` |
| `severity.*`   | DDI severity colors                       | `severity.contraindicated`, `severity.major`, `severity.moderate`, `severity.minor` |
| `risk.*`       | Polypharmacy risk bands                  | `risk.low`, `risk.moderate`, `risk.high`, `risk.critical` |
| `clinical.50..950` | Legacy green (safety) palette        | kept for backwards compatibility |

Custom utilities worth knowing:

- `bg-gradient-ai`, `bg-gradient-ai-soft` — the AI feature accent gradient.
- `bg-gradient-risk`, `bg-gradient-surface` — risk-CTA and full-surface gradients.
- `shadow-glow-ai`, `shadow-glow-risk`, `shadow-glow-ok` — soft halo for callouts.
- `animate-pulse-glow`, `animate-shimmer` — AI Pulse + skeleton shimmer.

Charts use **Recharts** with a unified dark theme: grid `#1f2937`, axes
`#9ca3af`, tooltip background `surface.3`. **Do not** introduce light-mode chart
panels — they break the dark aesthetic and triggered a regression in the
previous build.

## Auth flow

1. `LoginPage` → `POST /api/v1/auth/login` → JWT stored at
   `localStorage.rxsafe_token`.
2. Every Axios request gets `Authorization: Bearer <token>` via
   `src/api/client.ts` interceptors.
3. `401` responses clear the token and redirect to `/login`.
4. Protected routes are wrapped by the `PrivateRoute` HOC in `App.tsx`.

## Environment

Optional `frontend/.env.local`:

```
VITE_API_URL=http://localhost:8028
```

In dev you almost never need this — the Vite proxy in `vite.config.ts` already
forwards `/api/*` to the backend.

## License

MIT — see [../LICENSE](../LICENSE).
