# Collections

`customisations/provision.json` lists the custodians, collection hosts and collections the stack creates. The provision Job creates them through the API, shares each collection with its workgroups and makes it active, so researchers in those workgroups can query it straight away. Collections marked `synthetic` or `somop` also get a BUNNY serving made-up data, and collections with a `database` get a BUNNY querying an OMOP database you already have.

## `provision.json`

```json
{
  "custodians": [
    {
      "name": "Demo Custodian",
      "hosts": [
        {
          "name": "Synthetic Host",
          "collections": [
            {
              "name": "Synthetic Collection A",
              "description": "Synthetic OMOP data for trying the service. It describes no real people.",
              "synthetic": true,
              "syntheticSize": 1000,
              "workgroups": ["UK-RESEARCH", "UK-INDUSTRY"]
            }
          ]
        }
      ]
    }
  ]
}
```

| Field | Required | What |
|---|---|---|
| `custodians[].name` | Yes | The custodian. Users in a Keycloak group with the same name, ignoring case, become its members |
| `custodians[].hosts[].name` | Yes | A collection host: one set of BUNNY credentials |
| `…collections[].name` | Yes | The collection's name |
| `…collections[].description` | Yes, when the collection is created | Shown in the app |
| `…collections[].workgroups` | No | The workgroups that can query it. Each must exist (see [Workgroups](identity-and-access.md#workgroups)), or the run stops before creating anything |
| `…collections[].synthetic` | No | `true` serves the collection from synthetic data. Default `false` |
| `…collections[].syntheticSize` | No | The synthetic bundle: 100, 1000 or 1001 people. Default `synthetic.defaultSize` (100). Any other value fails the install |
| `…collections[].bunnyVersion` | No | The BUNNY image tag for this collection's BUNNYs, such as `1.9.8`. Default `images.bunny.tag`. Use it to run collections on different BUNNY versions. Older BUNNYs, such as 1.7.0, don't read the `OMOP_*_ENABLED` settings, so keep them on omop-lite collections: a somop or `database` collection on one can't answer queries on deaths, locations or specimens |
| `…collections[].somop` | No | A somop config in `customisations/somop/`, such as `simple.yaml`. The collection is served from data generated from it. Use it in place of `synthetic`, not with it. See [somop collections](#somop-collections) |
| `…collections[].database.secret` | No | A Secret in the release namespace holding the BUNNY datasource settings for an existing OMOP database. The collection is served from that database. Use it in place of `synthetic` and `somop`, not with them. See [Existing OMOP databases](#existing-omop-databases) |
| `…collections[].database.synthetic` | No | `true` marks a `database` collection as synthetic in the app. Default `false` |

Records are matched by name, so the Job can run again without changing anything. It **never deletes or renames** anything, and never takes a workgroup away from a collection: do that in the app. Renaming an entry in the file creates a new record.

## When it runs

- Under Tilt, after the API and Keycloak are up, and again whenever `provision.json` changes.
- With Helm, after every `helm install` and `helm upgrade`.

It signs in as `bootstrap.adminEmail` through the Keycloak login form, so it's off when Keycloak is (`provision.enabled: false`). With an identity provider other than Keycloak, create collections in the app instead.

To see what it did:

```bash
kubectl -n cohort-discovery logs job/cohort-discovery-provision
```

## Host credentials

For each host, the Job writes a Secret `bunny-<host>` (for example `bunny-synthetic-host`) with the BUNNY's `TASK_API_BASE_URL`, `TASK_API_USERNAME` and `TASK_API_PASSWORD`, and a `collection-<collection>` key with each collection's ID. `TASK_API_BASE_URL` is the API's address inside the cluster; a BUNNY outside the cluster needs `api.appUrl` plus `/api/v1` instead, with the same username and password. See [Connect a collection](../deploying/connect-a-collection.md).

The API shows a host's credentials only once, when it creates the host, so **the Secret is the only copy**. If the host exists and its Secret doesn't, the Job stops and asks you to delete the host in the app or restore the Secret.

When the Job creates a host or collection, it restarts that host's BUNNYs so they read the new IDs.

## Distributions

The provision Job gives each collection two distribution schedules, as the API's own seeders do: `GENERIC` (concept counts) weekly and `DEMOGRAPHICS` monthly, at 23:59 London time. The schedule is stored with the collection; the `distributions-collector` scheduled job checks every minute for schedules that are due, and the collection's type B BUNNY does the work. Without them the term directory and the "Last Distribution" columns stay empty. When the Job adds a schedule it also runs it once, so distributions arrive within a minute or so. A schedule you've changed in the app is left alone.

## Synthetic collections

Each collection with `"synthetic": true` gets a Deployment, `cohort-discovery-bunny-<collection>`, serving synthetic OMOP data from omop-lite's bundled datasets. They describe no real people. Collections of the same size return the same counts.

- One Postgres, `cohort-discovery-synthetic-db`, holds a database per synthetic collection. Under Tilt its volume survives `tilt down`.
- On start, the BUNNY's init containers create the collection's database if it's missing and load the synthetic data once. Restarts don't reload it.
- Each Deployment runs two BUNNY containers: `bunny-a` (type A, answers queries) and `bunny-b` (type B, collects distributions), as the service docs' [two-instance pattern](https://hdruk.github.io/cohort-discovery-service-docs/bunny/two-instance-pattern/) describes. They start once the provision Job has written their host's Secret.
- For data you describe yourself, distinct for each collection, see [somop collections](#somop-collections).

Settings, under `synthetic` in the values:

| Value | Default | What |
|---|---|---|
| `enabled` | `true` | Turns synthetic BUNNYs off even when `provision.json` marks collections synthetic |
| `defaultSize` | `100` | The bundle for collections without `syntheticSize` |
| `bunny.pollingInterval.a`, `bunny.pollingInterval.b` | `5`, `20` | Seconds between polls for `bunny-a` and `bunny-b` |
| `bunny.lowNumberSuppressionThreshold` | `10` | Counts below this are reported as 0. See the service docs on [disclosure control](https://hdruk.github.io/cohort-discovery-service-docs/architecture/governance/) |
| `bunny.roundingTarget` | `10` | Counts are rounded to the nearest multiple |

To reload a collection's data, drop its database and restart its BUNNY. The database name is the collection's name in lower case, with underscores for spaces and punctuation:

```bash
kubectl -n cohort-discovery exec cohort-discovery-synthetic-db-0 -- dropdb --username=postgres synthetic_collection_a
kubectl -n cohort-discovery rollout restart deployment/cohort-discovery-bunny-synthetic-collection-a
```

## somop collections

[somop](https://github.com/HDRUK/somop) generates synthetic OMOP data from a YAML config that describes the people and their events: how many, their gender and race, and the drugs, conditions, measurements and other records they have. Use it when a collection needs its own data, instead of the same bundle as every other synthetic collection. The data describes no real people.

The stack ships the two omop-lite collections above. No somop collection is on until you add one.

### Add one

1. Copy a config into `customisations/somop/`. The stack has an example:

    ```bash
    cp examples/somop/simple.yaml customisations/somop/
    ```

2. Add a collection that names it to `customisations/provision.json`, under a custodian and host of your choice. [`examples/somop/provision.json`](https://github.com/HDRUK/cohort-discovery-service-stack/blob/main/examples/somop/provision.json) adds a "Vaccine Study" custodian with one collection:

    ```json
    {
      "name": "Vaccine Study Cohort",
      "description": "Synthetic COVID-19 vaccination data generated by somop. It describes no real people.",
      "somop": "simple.yaml",
      "workgroups": ["UK-RESEARCH"]
    }
    ```

3. Under Tilt, save the files. Tilt builds the somop image the first time, the provision Job creates the custodian, host and collection, and `bunny-vaccine-study-cohort` generates the data, loads it and starts polling. With Helm, run `helm upgrade` with the regenerated `generated/customisations.values.yaml`, and build the somop image first (see [Supporting services](../deploying/services.md)).

`examples/somop/simple.yaml` gives 2,750 people, 72% of them female, with Pfizer, Moderna and AstraZeneca COVID-19 vaccinations. Search for one of the vaccines in the app to see its counts.

### What happens on start

Each somop collection's pod runs these init containers before its BUNNYs:

| Step | What |
|---|---|
| `create-database` | Creates the collection's database if it's missing |
| `reset-changed-somop-data` | Compares a checksum of the config with the one stored when the data was loaded. If they match, the next steps do nothing. If not, it drops the `omop` schema |
| `generate-somop-data` | Runs `somop generate` with the config, then writes a `CONCEPT.csv` for every concept ID in the generated data |
| `load-synthetic-data` | omop-lite loads the files into schema `omop` |
| `record-somop-config` | Stores the config's checksum |

**Changing a config reloads its collection.** The checksum is also on the pod, so a changed file rolls the Deployment: under Tilt as soon as you save, and with Helm on the next `helm upgrade`. A restart with an unchanged file keeps the data. Each regeneration dates the records relative to the day it runs, so counts by date can shift between reloads.

**Concept names come from the config.** BUNNY needs a `concept` row for every concept it serves, and somop doesn't write any. The stack writes one per concept ID, with the domain taken from the column it appears in, such as `drug_concept_id` → `Drug`. The name is the item's `concept_name`, or else the comment after the ID (`concept_id: 3955321 # Pfizer - SARS-CoV-2 vaccine`), or `somop concept <id>` without either. The rows have vocabulary `somop`, not the real vocabulary's.

### Writing a config

Start from `examples/somop/simple.yaml` or a config in somop's [`configs/`](https://github.com/HDRUK/somop/tree/main/configs) folder (also at `services/somop/configs/` in this repo). somop's README describes every field. Points that matter in the stack:

- `out_dir` is ignored: the stack chooses where the files go.
- Give each concept a `concept_name` or a comment after its ID, or the app shows `somop concept <id>`.
- Configs that use `location.prebuilt_file` (`neuro_biomarkers`, `specimen_longitudinal`, `ckd_antibodies_v2`) don't work, because the file they name isn't in somop's repository.
- Don't use the `CPRD` configs. They are derived from CPRD and are very large.
- Size matters. Generation runs in the pod each time the config changes, and the data sits in the synthetic Postgres. Up to around 20,000 people fits the default resources. For configs in the hundreds of thousands (`respiratory_asthma_copd`, `conditions`) raise `synthetic.generateResources`, `synthetic.loadResources` and `synthetic.storageSize`. Configs in the millions (`symptoms`, `massive_dataset`) are too big for a laptop.

### Remove one

Delete the collection in the app, remove it from `provision.json` and delete the config. The provision Job never deletes anything, and the collection's database stays in the synthetic Postgres until you drop it:

```bash
kubectl -n cohort-discovery exec cohort-discovery-synthetic-db-0 -- dropdb --username=postgres vaccine_study_cohort
```

To force a reload without changing the config, drop the database and restart the BUNNY, as for the other synthetic collections.

## Existing OMOP databases

A collection can be served from an OMOP CDM database that is already loaded, such as a custodian's own, or one you generated with somop's `load` command. The stack runs the collection's BUNNYs against it, and the provision Job does everything else as for any collection: it creates the custodian, host and collection, shares it with its workgroups, makes it active and runs its distributions. **The stack only reads the database.** It never creates, loads or changes anything in it.

### Add one

1. Create a Secret in the release namespace holding the connection. For Postgres, pipe a URI into `scripts/database-secret.py`. It reads the URI from stdin, so the password stays out of your shell history:

    ```bash
    read -rs DATABASE_URI && echo "$DATABASE_URI" | scripts/database-secret.py cprd-db; unset DATABASE_URI
    ```

    Type or paste `postgresql://user:password@host:5432/database?schema=public`, then press Enter. Percent-encode any `@`, `:` or `/` in the user or password. The port defaults to 5432 and the schema to `public`. Add `--namespace` for a namespace other than `cohort-discovery`, and `--context` for a kubectl context other than the current one.

    The Secret's keys are BUNNY's own settings, loaded into both BUNNYs as they are. For any other database BUNNY supports, such as SQL Server, create it with those keys yourself:

    ```bash
    kubectl -n cohort-discovery create secret generic cprd-db \
      --from-literal=DATASOURCE_DB_DRIVERNAME=mssql \
      --from-literal=DATASOURCE_DB_HOST=omop.example.com \
      --from-literal=DATASOURCE_DB_PORT=1433 \
      --from-literal=DATASOURCE_DB_DATABASE=omop \
      --from-literal=DATASOURCE_DB_SCHEMA=dbo \
      --from-literal=DATASOURCE_DB_USERNAME=reader \
      --from-literal=DATASOURCE_DB_PASSWORD="$DATABASE_PASSWORD"
    ```

2. Add a collection that names the Secret to `customisations/provision.json`:

    ```json
    {
      "name": "CPRD CKD",
      "description": "Synthetic CPRD-shaped OMOP data generated by somop. It describes no real people.",
      "database": { "secret": "cprd-db", "synthetic": true },
      "workgroups": ["UK-RESEARCH"]
    }
    ```

    Leave out `"synthetic": true` for real data.

3. Under Tilt, save the file. The provision Job creates the collection and `bunny-cprd-ckd` starts polling. With Helm, run `helm upgrade` with the regenerated `generated/customisations.values.yaml`.

Until the Secret exists, the BUNNY pod waits in `CreateContainerConfigError`, and starts once you create it. If you change the Secret, restart the BUNNY so it reads the change:

```bash
kubectl -n cohort-discovery rollout restart deployment/cohort-discovery-bunny-cprd-ckd
```

### Reaching the database

The BUNNY connects from inside the cluster, so the host in the Secret must resolve and be reachable from a pod:

- **A database on your machine**, under Rancher Desktop or Docker Desktop: use `host.docker.internal` and the port it's published on, not `localhost`. A database inside the same cluster: use its Service name.
- **A database elsewhere**: the cluster needs a network route to it and the database must accept the connection. Give the BUNNY a read-only user that can read the OMOP schema, and nothing else.

Check the connection from a pod before adding the collection:

```bash
kubectl -n cohort-discovery run pg-check --rm -it --restart=Never --image=postgres:16 -- \
  pg_isready --host=host.docker.internal --port=5432
```

### What it serves

- Both BUNNYs read the deaths, locations and specimens tables (`OMOP_*_ENABLED`), as on somop collections. They're in OMOP CDM 5.3 and 5.4.
- The suppression and rounding settings under `synthetic.bunny` apply to these BUNNYs too. **For real data, check them against the custodian's disclosure rules before you add the collection.** See [Personal data](../data-protection/personal-data-inventory.md).
- BUNNY queries the database directly, so query and distribution times grow with its size. On a large database, watch `bunny-b`'s first distribution run, and raise `synthetic.bunnyResources` if it runs out of memory.

### Remove one

Delete the collection in the app, remove it from `provision.json` and delete its Secret:

```bash
kubectl -n cohort-discovery delete secret cprd-db
```

The database itself is untouched.
