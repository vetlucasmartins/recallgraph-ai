# Web App

Next.js analyst UI for RecallGraph AI.

## Local Development

From `apps/web`:

```bash
npm install
npm run test
npm run typecheck
npm run build
npm run dev -- --hostname 127.0.0.1 --port 3000
```

The UI calls the FastAPI backend at `NEXT_PUBLIC_RECALLGRAPH_API_URL`.
When unset, it defaults to `http://127.0.0.1:8000`.

```bash
NEXT_PUBLIC_RECALLGRAPH_API_URL=http://127.0.0.1:8000 npm run dev -- --hostname 127.0.0.1 --port 3000
```

The Playwright smoke test mocks backend responses and can run without a live API:

```bash
npm run test:smoke
```
