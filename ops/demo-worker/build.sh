#!/usr/bin/env bash
# Build the frontend for the public demo into ./web.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here/../../frontend"
VITE_API_BASE_URL=/api/v1 npx vite build --outDir "$here/web" --emptyOutDir
# The built-in name shows until the backend answers; the demo must not carry
# a client's name.
grep -rlZ 'Sri Adithya Finance' "$here/web" | xargs -0 -r sed -i 's/Sri Adithya Finance/Demo Vehicle Finance/g'
if grep -rq 'Sri Adithya' "$here/web"; then echo 'Client name still in the build' >&2; exit 1; fi
printf '/*\n  X-Robots-Tag: noindex\n' > "$here/web/_headers"
