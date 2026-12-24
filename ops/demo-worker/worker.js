// Public demo: serves the built frontend (static assets, see wrangler.jsonc)
// and passes /api/* to the backend on Render's free plan, on the same origin.
//
// Render stops the backend when idle and holds the first request while it
// boots. So before passing anything on, make sure the backend is up; if not,
// answer the 503 SERVER_WAKING that the frontend holds and retries on
// (frontend/src/api/serverWake.ts). The probe is a separate GET /health, so a
// "waking" answer always means the caller's own request was never sent.

const PROBE_WAIT_MS = 3_000
// Per isolate. Well under Render's idle limit, so "recently up" stays true.
const TRUST_AWAKE_MS = 60_000

let lastAwakeAt = 0

export default {
  async fetch(request, env, ctx) {
    if (Date.now() - lastAwakeAt > TRUST_AWAKE_MS && !(await isAwake(env, ctx))) {
      return wakingResponse()
    }
    const url = new URL(request.url)
    const response = await fetch(
      new Request(env.BACKEND_URL + url.pathname + url.search, request),
      { redirect: 'manual' },
    )
    if (response.status < 500) lastAwakeAt = Date.now()
    return response
  },
}

async function isAwake(env, ctx) {
  const probe = fetch(`${env.BACKEND_URL}/health`, { headers: { Accept: 'application/json' } })
    .then(async (r) => r.ok && (await r.json()).status === 'ok')
    .catch(() => false)
    .then((up) => {
      if (up) lastAwakeAt = Date.now()
      return up
    })
  // Let a slow probe finish: it is what wakes the backend.
  ctx.waitUntil(probe)
  return Promise.race([probe, new Promise((done) => setTimeout(done, PROBE_WAIT_MS, false))])
}

function wakingResponse() {
  return Response.json(
    {
      error: {
        type: 'http_error',
        message: 'The server is starting. This takes about a minute.',
        code: 'SERVER_WAKING',
      },
    },
    { status: 503, headers: { 'Cache-Control': 'no-store', 'Retry-After': '5' } },
  )
}
