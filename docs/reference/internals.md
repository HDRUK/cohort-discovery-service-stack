# Internals

What the setup Jobs do, for when you need to know why something is the way it is. Every Job is safe to run again.

```mermaid
flowchart LR
  db[(MySQL)] --> init[api-init<br/>migrate, seed, first admin]
  init --> vocab[vocab-import<br/>only with an Athena download]
  init --> api[API running]
  api --> provision[provision<br/>custodians, hosts, collections]
  kc[Keycloak running] --> provision
  provision --> bunnies[Synthetic BUNNYs start]
```

## `api-init`

Runs `charts/cohort-discovery/files/api-init/api-init.sh` in the API image, as a Helm post-install and post-upgrade hook.

| Step | When it runs again |
|---|---|
| Database migrations, the `omop` migrations, `deploy:run` | Only pending ones run |
| `WorkgroupSeeder` | Every time. Creates the workgroups in `customisations/api/workgroups.php` that are missing, and never deletes one |
| `RolesAndPermissionsSeeder` | Only when `roles` is empty |
| `StateSeeder`, `PersonalAccessClientSeeder` | Every time. They create only what's missing |
| `FeatureSeeder` | Every time. Deletes stored flags that `customisations/api/features.php` doesn't list, and per-user or per-workgroup values of flags that can't be overridden. Flags take their default when first read |
| `MinimalOmopSeeder` | Only when `omop.concept` is empty, so it never touches a full import |
| `ensure-admin.php`: the custodian `bootstrap.custodianName`, and the admin `bootstrap.adminEmail` with role `admin`, as a member of it | Only when `users` is empty, so an install with users is never rewritten. It finds each record before creating it, so a run that failed part-way can be repeated |
| The scheduler's service account, from the `scheduler-client-id` and `scheduler-client-secret` secrets | Every time. Left alone when it matches, updated when it doesn't |

The Passport signing keys come from the Secret, so sign-ins survive pod restarts.

## `provision`

Runs `charts/cohort-discovery/files/provision/provision.py` in a Python image, as a post-install and post-upgrade hook after `api-init`. It:

1. signs in to the API as `bootstrap.adminEmail`, by filling in the Keycloak login form. With the bundled Keycloak it uses that user's Keycloak password (`keycloak-user-<passwordKey>`); with an external Keycloak, the `admin-password` secret;
2. checks every workgroup named in `provision.json` exists, and stops before changing anything if one doesn't;
3. creates each custodian, host and collection that's missing, matched by name;
4. writes each new host's credentials to the Secret `bunny-<host>`, and the collection IDs to the same Secret;
5. shares each collection with its workgroups, makes it active, and adds its distribution schedules;
6. restarts a host's BUNNYs when it created that host or one of its collections.

See [Collections](../customising/collections.md).

## Synthetic BUNNYs

Each synthetic collection is a Deployment whose init containers load its data into the shared synthetic Postgres before the two BUNNYs start. omop-lite collections load a bundled dataset once. somop collections generate their data from the config, write stub `concept` rows for it, and reload whenever the config's checksum changes. [somop collections](../customising/collections.md#what-happens-on-start) lists the steps.

## `vocab-import`

Runs only when `vocab.athena.hostPath` or `vocab.athena.existingClaim` is set, as a post-install and post-upgrade hook after `api-init`. It mounts the folder or volume read-only, compares the release in `VOCABULARY.csv` with the one imported, and if they differ replaces each table from the CSV files, `VOCABULARY` last. See [Vocabulary](../customising/vocabulary.md).

## The web build context

The branding is built into the web image, so `scripts/build-web.sh` has to add `customisations/web/branding/` to the web's source before the web's own Dockerfile runs. The stack doesn't change that Dockerfile.

The web's `.dockerignore` leaves out `node_modules`, `.next` and `.env*.local` only, so a plain build of `services/web` would also send `.git` and a developer's `.env` into the image. The script prevents this in two steps:

1. `docker buildx build` runs `images/web-context/Dockerfile`, with `services/web` and the branding folder as named build contexts. Its `COPY --exclude` leaves out `.git`, `node_modules`, `.next`, `.env` and `.env.*` at any depth, then copies the branding over `branding/`. Files the stack doesn't supply keep the web's own version. The result comes out as a tar stream.
2. That stream is gzipped and piped into `docker build -` as the context for the web's own Dockerfile.

The gzip step matters. `docker build -` decides whether stdin is a context or a Dockerfile from its first 1024 bytes: it looks for a compression signature, then tries to read a tar header. When the first file in the context needs an extended (PAX) tar header, for example because it has extended attributes such as SELinux labels or `com.apple.provenance`, or a long or non-ASCII name, that header doesn't fit in 1024 bytes. A plain tar is then read as a Dockerfile, and the build fails with `Dockerfile exceeds maximum allowed size` or a Dockerfile parse error. The gzip signature is recognised whatever follows it.

Both steps run inside BuildKit, so the build behaves the same on macOS, Linux and WSL2 and needs nothing on the host but Docker with buildx. The first build pulls the small `docker/dockerfile` frontend image pinned in `images/web-context/Dockerfile`. BuildKit receives the whole `services/web` folder, `.env` included, but the excluded files never reach a layer or the exported context. `tests/build_web` checks this, and also checks that the script builds a context whose first file needs an extended tar header.

## How pods reach `localhost` URLs

The browser, the API and the provision Job must all use the same URLs for the API and Keycloak, because sign-in redirects and tokens are tied to them. Locally those are `localhost` URLs, which inside a pod would mean the pod itself. So the API and web pods run small `socat` containers that listen on the URL's port and forward to the right Service, and `*.localhost` names are mapped to `127.0.0.1`. The provision Job reroutes those hosts itself (`ROUTE_HOSTS`). On a shared cluster with real hostnames, the pods need DNS for them or `hostAliases`.
