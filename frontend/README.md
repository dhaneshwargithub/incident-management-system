# IMS Frontend

React-based Incident Management Dashboard built with Vite.

## Pages

- **Live Feed** — View active incidents sorted by severity with metric cards
- **Incident Detail** — Full detail view with raw signal log from MongoDB and lifecycle timeline
- **RCA Form** — Root Cause Analysis submission with date pickers, dropdowns, and field validation

## Tech Stack

- React 19 + React Router
- Vite 8
- Axios (API client)
- Recharts (data visualization)
- Lucide React (icons)
- date-fns (date formatting)

## Development

```bash
npm install
npm run dev    # http://localhost:5173
```

## Production Build

```bash
npm run build  # outputs to dist/
```

The production build is served by nginx in Docker (see `Dockerfile` and `nginx.conf`).
