# Collections

`customisations/provision.json` lists the custodians, collection hosts and collections the stack creates. The provision Job creates them through the API, shares each collection with its workgroups and makes it active, so researchers in those workgroups can query it straight away. Collections marked `synthetic` or `somop` also get a BUNNY serving made-up data.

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
| `…collections[].bunnyVersion` | No | The BUNNY image tag for this collection's BUNNYs, such as `1.9.8`. Default `images.bunny.tag`. Use it to run collections on different BUNNY versions. Older BUNNYs, such as 1.7.0, don't read the `OMOP_*_ENABLED` settings, so keep them on omop-lite collections: a somop collection on one can't answer queries on deaths, locations or specimens |
| `…collections[].somop` | No | A somop config in `customisations/somop/`, such as `simple.yaml`. The collection is served from data generated from it. Use it in place of `synthetic`, not with it. See [somop collections](#somop-collections) |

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

The stack ships one somop collection, "Vaccine Study Cohort", served from `customisations/somop/simple.yaml` (a copy of `examples/somop/simple.yaml`). It gives 2,750 people, 72% of them female, with Pfizer, Moderna and AstraZeneca COVID-19 vaccinations. Search for one of the vaccines in the app to see its counts. To turn it off, remove its custodian from `provision.json`.

### Add one

1. Copy a config into `customisations/somop/`, for example one from `examples/somop/` or somop's own `configs/` (see [Writing a config](#writing-a-config)):

    ```bash
    cp examples/somop/simple.yaml customisations/somop/my-study.yaml
    ```

2. Add a collection that names it to `customisations/provision.json`, under a custodian and host of your choice. The shipped collection looks like this:

    ```json
    {
      "name": "Vaccine Study Cohort",
      "description": "Synthetic COVID-19 vaccination data generated by somop. It describes no real people.",
      "somop": "simple.yaml",
      "workgroups": ["UK-RESEARCH"]
    }
    ```

3. Under Tilt, save the files. The provision Job creates the custodian, host and collection, and the collection's BUNNY pod, `bunny-<collection>`, generates the data, loads it and starts polling. With Helm, run `helm upgrade` with the regenerated `generated/customisations.values.yaml`, and build the somop image first (see [Supporting services](../deploying/services.md)).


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
