# Builds the React app, then serves it with Caddy. Build from the repository
# root: docker compose -f docker-compose.prod.yml build web
FROM node:24-slim AS build
RUN npm install -g pnpm@12.16.1
WORKDIR /repo
COPY . .
RUN pnpm install --frozen-lockfile --filter web...
# Built into the pages, so anyone can read it. Not a secret.
ARG VITE_SENTRY_DSN=""
ENV VITE_SENTRY_DSN=$VITE_SENTRY_DSN
RUN pnpm --filter web build

FROM caddy:2.11.9-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /repo/apps/web/dist /srv
