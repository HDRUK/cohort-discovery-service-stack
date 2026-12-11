# Run locally

This page runs the whole stack on your laptop with Tilt: the services, a throwaway Keycloak with three fictional users, the minimal OMOP vocabulary, and three synthetic collections that answer queries straight away. To run it on a shared cluster, see [Deploy to a cluster](deploying/index.md).

No local Kubernetes cluster? [Docker Compose](alternatives/docker-compose.md) describes a community alternative.

## You need

- **A local Kubernetes cluster** with about 4 CPUs, 8 GB of memory and 20 GB of free disk. If you already have Docker Desktop, its built-in cluster is the easiest choice. Rancher Desktop (with the Docker runtime), OrbStack, minikube, or kind or k3d with a cluster named `cohort-discovery` also work. Tilt refuses any other context, so it can't touch a shared cluster by mistake.
- **`kubectl`, `helm` 3 or 4, `tilt` and `openssl`.** Rancher Desktop comes with Helm 4, which works.
- **Docker with BuildKit and buildx.** Tilt builds the images with Docker. Docker Desktop, Rancher Desktop and Docker Engine installed from Docker's own packages include both.
- **A GitHub token.** The API image build needs one to install its `hdruk/*` composer packages. Any GitHub account works, and the GitHub CLI can supply the token.
- **Ports 3000, 8100, 5001 and 8180 free**, or other ports chosen as in [Host ports](#host-ports). Stop local development servers of the web, API or NLP first, and anything that polls them, such as BUNNY containers from `somop run`.

??? tip "First time with Kubernetes, Helm or Tilt? Set up your machine"

    **What you're installing.** Docker builds and runs containers. Kubernetes runs a set of containers as one system and restarts them when they fail; Docker Desktop and Rancher Desktop each include a small single-machine Kubernetes cluster. Helm installs that set of containers from one package, the stack's chart. Tilt ties them together: it builds the images with Docker, installs the chart with Helm, and rebuilds when you change something. `kubectl` is the command line for looking inside the cluster.

    **1. Turn on a local cluster.**

    === "Docker Desktop"

        1. Open **Settings → Resources** and give Docker at least 4 CPUs, 8 GB of memory and 20 GB of disk. On Windows with the WSL 2 backend, set memory and CPUs in `.wslconfig` instead.
        2. Open **Settings → Kubernetes**, tick **Enable Kubernetes**, choose **Kubeadm** if asked for a cluster type, and select **Apply & restart**.
        3. Wait until the Kubernetes status at the bottom of the window turns green. The cluster's context is `docker-desktop`, and Docker Desktop installs `kubectl` for you.

    === "Rancher Desktop"

        1. Open **Preferences → Container Engine** and choose **dockerd (moby)**.
        2. Open **Preferences → Kubernetes** and tick **Enable Kubernetes**.
        3. Open **Preferences → Virtual Machine** and give it at least 4 CPUs and 8 GB of memory.
        4. The cluster's context is `rancher-desktop`. Rancher Desktop installs `kubectl`, `helm` and `docker` for you.

    **2. Install the tools.** Install whichever of `helm`, `tilt`, `gh` and `openssl` you don't already have.

    === "macOS"

        With [Homebrew](https://brew.sh):

        ```bash
        brew install helm tilt gh
        ```

        macOS already includes `openssl`.

    === "Linux"

        Follow each tool's install page: [Helm](https://helm.sh/docs/intro/install/), [Tilt](https://docs.tilt.dev/install.html) and the [GitHub CLI](https://github.com/cli/cli#installation). `openssl` is usually installed already, or comes from your distribution's `openssl` package.

        Without Docker Desktop for Linux, install Docker Engine from [Docker's own packages](https://docs.docker.com/engine/install/), which include buildx (Ubuntu's `docker.io` package doesn't). Docker Engine has no cluster of its own, so add one with [kind](https://kind.sigs.k8s.io/), [k3d](https://k3d.io/) or [minikube](https://minikube.sigs.k8s.io/), and install [`kubectl`](https://kubernetes.io/docs/tasks/tools/). Name a kind or k3d cluster `cohort-discovery`.

    === "Windows (WSL 2)"

        !!! warning "Untested"
            The stack's scripts are bash, so on Windows everything runs inside WSL 2. Nobody has tested this path yet. Please report what works and what doesn't.

        1. Install [WSL 2](https://learn.microsoft.com/windows/wsl/install) with Ubuntu, and Docker Desktop with the WSL 2 backend.
        2. In Docker Desktop, open **Settings → Resources → WSL integration** and turn it on for Ubuntu.
        3. Open an Ubuntu terminal and follow the Linux tab's install pages there. Run every command on this page in that terminal, and clone the stack into your Linux home folder rather than under `/mnt/c`, which is much slower.

    **3. Sign in to GitHub.**

    ```bash
    gh auth login
    ```

    The token only lets composer download the public `hdruk/*` packages without hitting GitHub's rate limit, so the default scopes are fine. Run `export GITHUB_TOKEN=$(gh auth token)` in each new terminal before `tilt up` or `tilt down`.

    **4. Check it works.**

    | Command | You should see |
    |---|---|
    | `docker info` | Server details, not "Cannot connect to the Docker daemon" |
    | `docker buildx version` | A version, not "unknown command" |
    | `kubectl config current-context` | `docker-desktop` or `rancher-desktop` (or your kind, k3d, minikube or OrbStack context) |
    | `kubectl get nodes` | One node with status `Ready` |
    | `helm version` | Version 3 or 4 |
    | `tilt version` | A version |
    | `gh auth status` | Logged in to github.com |

    If the context is wrong, switch with `kubectl config use-context docker-desktop` (or your cluster's name).

## Clone

```bash
git clone --recurse-submodules https://github.com/HDRUK/cohort-discovery-service-stack.git
cd cohort-discovery-service-stack
```

If you cloned without `--recurse-submodules`, run `git submodule update --init`. `git submodule status` shows which release of each service is pinned.

## Start it

```bash
export GITHUB_TOKEN=$(gh auth token)
tilt up
```

Press space to open the Tilt UI at http://localhost:10350. On start, Tilt:

1. refuses any context that isn't a known local cluster;
2. writes random credentials to `generated/secrets.values.yaml` the first time (git-ignored, mode 0600). Later runs only add keys the file is missing, and never change or print existing ones;
3. turns `customisations/` into chart values in `generated/customisations.values.yaml`;
4. builds the API, NLP, web and somop images from `services/`, the web with the branding in `customisations/web/branding/`;
5. installs the chart into the `cohort-discovery` namespace.

The first build takes a while: the API and web images each take several minutes. In the Tilt UI, the API image builds under the `api-init` resource, because that Job is the first to use it, so `api` only shows the deploy. The token reaches the API build only as a BuildKit secret, never on disk or in an image layer.

When every resource is green:

| URL | What |
|---|---|
| http://localhost:3000 | The web app |
| http://localhost:8100 | The API (`/up` is its health check) |
| http://localhost:5001/health/ready | NLP readiness |
| http://localhost:8180 | Keycloak (admin console at `/admin`) |
| http://localhost:10350 | The Tilt UI, with each resource's logs |

Tilt picks up changes as you save: to `customisations/`, to the chart and to the service source.

## Sign in

Open http://localhost:3000 and choose **Single Sign-On**. Email and password sign-in is turned off, so everyone signs in through Keycloak. The stack has three fictional users:

| User | Is | Sees |
|---|---|---|
| `admin@example.com` | An admin, and a member of "Demo Custodian" | Everything |
| `researcher@example.com` (Jane Doe) | A researcher in the `UK-RESEARCH` workgroup | Both synthetic collections |
| `custodian@example.com` (John Smith) | A custodian user of "Demo Custodian" | That custodian's hosts and collections |

### Credentials

Every password is generated for your install. They're in `generated/secrets.values.yaml` and in the cluster Secret `cohort-discovery-secrets`. To print one:

```bash
kubectl -n cohort-discovery get secret cohort-discovery-secrets -o jsonpath='{.data.<key>}' | base64 -d; echo
```

| For | `<key>` |
|---|---|
| `admin@example.com` | `admin-password` |
| `researcher@example.com` | `keycloak-user-researcher-password` |
| `custodian@example.com` | `keycloak-user-custodian-password` |
| The Keycloak admin console (user `admin`) | `keycloak-admin-password` |
| MySQL `root` | `mysql-root-password` |

The BUNNYs' API credentials are in the Secret `bunny-<host>`, written by the provision Job (see [Collections](customising/collections.md)).

## Run a first query

1. Sign in as `researcher@example.com`.
2. Build a query, for example people with a condition, or type one in plain words and let the NLP turn it into a query.
3. Run it. "Synthetic Collection A", "Synthetic Collection B" and "Vaccine Study Cohort" each answer within a few seconds.

Counts are rounded to the nearest 10, and counts below 10 are reported as 0, as a real collection would do. The synthetic data describes no real people. Collection A has 1,000 synthetic people and Collection B has 100. Vaccine Study Cohort has 2,750, generated by [somop](customising/collections.md#somop-collections), with COVID-19 vaccinations to search for.

If no collections appear, or queries never finish, see the [FAQ](faq.md).

## Host ports

To run beside a development stack that already uses 3000, 8100 and 5001, choose other host ports in a `tilt_config.json` beside the `Tiltfile`. Git ignores the file, so your ports stay on your machine. Leave out any you don't want to change:

```json title="tilt_config.json"
{
  "web-port": "13000",
  "api-port": "18100",
  "nlp-port": "15001",
  "keycloak-port": "18180"
}
```

Ports are strings, in quotes. Tilt reloads when you save the file, so this works while the stack is running too. For a one-off, pass them as flags instead, which win over the file:

```bash
tilt up -- --api-port=18100
tilt args -- --api-port=18100    # while Tilt is already running
```

Use the same ports in the URLs above. Changing the API port also rebuilds the web image, because the task URL the web shows custodians is built in. Changing the API, web or Keycloak port on a kept volume needs a [realm re-import](customising/identity-and-access.md#re-import-the-realm). The realm stores the API and web URLs it redirects to, and keeps the ones it was first imported with, so sign-in and the provision Job fail until it is re-imported.

The older `CDS_WEB_PORT`, `CDS_API_PORT`, `CDS_NLP_PORT`, `CDS_KEYCLOAK_PORT` and `CDS_KEYCLOAK_ENABLED` environment variables still work, but a flag or `tilt_config.json` wins over them.

Browsers share cookies across ports on the same host, so the stack's web app names its sign-in cookie `cds_stack_token` rather than the default `token`. A development web app on `localhost` and the stack can then both be signed in at once.

## Working on the services

The web, API and NLP source is in `services/`, pinned to releases. Make changes in each service's own repo, then move the pin here. Tilt rebuilds an image whenever its source changes: for the web that's a full production build, which takes several minutes, so it's for checking changes in the real image rather than for day-to-day development. To develop a service, follow the service docs' developer guide for the [web](https://hdruk.github.io/cohort-discovery-service-docs/developers/web/), [API](https://hdruk.github.io/cohort-discovery-service-docs/developers/api/) or [NLP](https://hdruk.github.io/cohort-discovery-service-docs/developers/nlp/).

## Without Keycloak

Add `"keycloak": false` to `tilt_config.json`, or for a one-off:

```bash
tilt up -- --keycloak=false
```

Single sign-on is then off, the API offers email and password sign-in again (as `admin@example.com` with the admin password), and the provision Job and synthetic collections are off too, because the Job signs in through Keycloak.

## Stop, restart and reset

`tilt down` reads the `Tiltfile` too, so it needs `GITHUB_TOKEN` set like `tilt up` does. In a new terminal, run `export GITHUB_TOKEN=$(gh auth token)` first.

`tilt down` removes everything except the namespace, three volumes, MySQL (`cohort-discovery-mysql-data`), Keycloak (`cohort-discovery-keycloak-data`) and the synthetic data (`cohort-discovery-synthetic-db-data`), and the BUNNY Secrets `bunny-<host>` the provision Job wrote. The next `tilt up` finds the same data, and the setup Jobs run again without changing anything. The volume for uploaded distribution files is deleted; the BUNNYs upload them again on their next schedule.

To start from scratch, delete the volumes and the generated secrets together:

```bash
tilt down
kubectl -n cohort-discovery delete pvc cohort-discovery-mysql-data cohort-discovery-keycloak-data cohort-discovery-synthetic-db-data
rm generated/secrets.values.yaml
tilt up
```

Delete the secrets file and the volumes together, or neither. MySQL, Keycloak and the synthetic Postgres keep the passwords they were first given, so new credentials won't match old data.

To remove the stack completely, run the reset above without `tilt up`, then `kubectl delete namespace cohort-discovery`. Tilt has no single command for this: the volumes are marked to survive `tilt down`, and `tilt down --delete-namespaces` doesn't remove the namespace, because the `Tiltfile` creates it outside Tilt.

The images Tilt built stay in Docker after `tilt down`: the API, NLP and web `ghcr.io/hdruk/cohort-discovery-*` images, tagged `tilt-…`, several GB in all. To remove them by tag (the web images have two tags each, so removing by image ID would fail):

```bash
docker image rm $(docker image ls --format '{{.Repository}}:{{.Tag}}' 'ghcr.io/hdruk/cohort-discovery-*')
```

## Next

- [Customise](customising/index.md) the users, branding, collections, vocabulary and NLP rules.
- [Deploy to a cluster](deploying/index.md) when you're ready to run it for real.
- Import the [full OMOP vocabulary](customising/vocabulary.md), so queries can use every concept.
- Read the [Overview](overview.md) for how the parts fit together.
