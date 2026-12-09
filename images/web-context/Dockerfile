# syntax=docker/dockerfile:1.19.0
FROM scratch
COPY --from=web --exclude=**/.git --exclude=**/node_modules --exclude=**/.next --exclude=**/.env --exclude=**/.env.* / /
COPY --from=branding / /branding/
