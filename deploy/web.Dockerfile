# One image per site version. Build from the version's web/ folder:
#   docker build -f deploy/web.Dockerfile --build-arg API_URL=http://v2-api:8000 v2/web
# In production Caddy sends /api/* straight to the API; API_URL only backs up the site's own rewrite.
FROM node:22-bookworm-slim AS build
ARG API_URL
ENV MISE_API_URL=${API_URL} NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npx next build && npm prune --omit=dev

FROM node:22-bookworm-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
WORKDIR /app
COPY --from=build --chown=node:node /app ./
USER node
EXPOSE 3000
CMD ["npx", "next", "start", "-p", "3000"]
