# One image per site version. Build from the version's web/ folder:
#   docker build -f deploy/web.Dockerfile --build-context switch=v2/web/src/components --build-context tools=deploy \
#     --build-arg API_URL=http://v1-api:8000 --build-arg ADD_VERSION_SWITCH=v1 v1/web
# In production Caddy sends /api/* straight to the API; API_URL only backs up the site's own rewrite.
FROM node:22-bookworm-slim AS build
ARG API_URL
ENV MISE_API_URL=${API_URL} NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# v1 only: add the "Old version / New version" switch to the header at build time. Its single source
# is v2/web/src/components/version-switch.tsx (build context `switch`), applied by
# deploy/add-version-switch.mjs (build context `tools`), so v1's code in git stays as it was before AI.
ARG ADD_VERSION_SWITCH=
COPY --from=switch version-switch.tsx /tmp/version-switch.tsx
COPY --from=tools add-version-switch.mjs /tmp/add-version-switch.mjs
RUN if [ "$ADD_VERSION_SWITCH" = "v1" ]; then node /tmp/add-version-switch.mjs /tmp/version-switch.tsx; fi
RUN npx next build && npm prune --omit=dev

FROM node:22-bookworm-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
WORKDIR /app
COPY --from=build --chown=node:node /app ./
USER node
EXPOSE 3000
CMD ["npx", "next", "start", "-p", "3000"]
