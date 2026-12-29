# FootballTrainer dashboard

React + Vite front end for the FootballTrainer API: upcoming predictions, team pages,
track record and news. Features and the full setup are in the [main README](../README.md).

## Run it

Needs Node.js 24 (the version used for hosting) and the API running on port 8000.

```bash
npm ci
npm run dev      # http://localhost:5173
```

| Command | What it does |
|---|---|
| `npm test` | Node unit tests in `tests/` |
| `npm run lint` | ESLint |
| `npm run build` | Production build in `dist/` |
| `npm run preview` | Serves the production build locally |

`VITE_API_URL` sets the API address and is fixed at build time. Without it, `npm run dev`
calls `http://localhost:8000` and builds call `/api`, which nginx proxies in the Docker image.

## Layout

- `src/components/`: pages and UI parts
- `src/hooks/`: data loading, routing, theme and favourites
- `src/lib/`: logic without React, covered by the tests
- `src/styles/`, `src/index.css`: styles and design tokens

The API contract is in [docs/api_contract.md](../docs/api_contract.md).
