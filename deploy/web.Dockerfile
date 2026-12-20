# One image per site version. Build from the version's web/ folder:
#   docker build -f deploy/web.Dockerfile --build-context switch=v2/web/src/components --build-context tools=deploy \
#     --build-arg API_URL=http://v1-api:8000 --build-arg BASE_PATH=/mise-club --build-arg PREPARE_V1=1 v1/web
# In production Caddy sends /api/* straight to the API; API_URL only backs up the site's own rewrite.
FROM node:22-bookworm-slim AS build
ARG API_URL
# Where the site lives under the domain, e.g. /mise-club (empty = at the root).
ARG BASE_PATH=
ENV MISE_API_URL=${API_URL} MISE_BASE_PATH=${BASE_PATH} NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# v1 only: deploy/prepare-v1-web.mjs adds the "Old version / New version" switch (single source:
# v2/web/src/components/version-switch.tsx, build context `switch`) and base-path support, inside the
# image only, so v1's code in git stays as it was before AI.
ARG PREPARE_V1=
COPY --from=switch version-switch.tsx /tmp/version-switch.tsx
COPY --from=tools prepare-v1-web.mjs /tmp/prepare-v1-web.mjs
RUN if [ "$PREPARE_V1" = "1" ]; then node /tmp/prepare-v1-web.mjs /tmp/version-switch.tsx; fi
RUN npx next build && npm prune --omit=dev

FROM node:22-bookworm-slim
# `next start` reads next.config.ts again at startup, so the base path and API address must be set here too.
ARG API_URL
ARG BASE_PATH=
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0 \
    MISE_API_URL=${API_URL} MISE_BASE_PATH=${BASE_PATH}
WORKDIR /app
COPY --from=build --chown=node:node /app ./
USER node
EXPOSE 3000
CMD ["npx", "next", "start", "-p", "3000"]
