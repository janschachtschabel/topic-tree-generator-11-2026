# Technical service profile: `topic-tree` (Themenbaum-Dienst)

> 🇩🇪 Deutsche Fassung: [`../de/steckbrief.md`](../de/steckbrief.md) (authoritative for the T6 handover) · Operations, runbook and measurements: [operations guide][ops]

As of: **15.12.2026** · Version: **`3.1.0`** (GitHub; GitLab release `0.6.0`) · Repository: [GitLab, branch `v2`][repo]

Status: `present` / `verified` (implemented, backed by tests) · `not present` · `being clarified` / `follow-up` (open before handover to T6)

## Master data

| Field | Status |
|---|---|
| **Service** | `topic-tree` (Themenbaum-Dienst) |
| **Functionality / short description** | Generates topic trees (collection structures) for educational content: from a topic, a structure document such as a curriculum, from folders and files or from unstructured contents. Drafts can be developed further with feedback; contents are assigned to the nodes. |
| **Capabilities / use cases** | • `topic`: tree from a topic<br>• `document`: tree from a structure document (e.g. curriculum)<br>• `folders`: tree from folders and files<br>• `contents`: tree from unstructured contents<br>• `refine`: revise a tree (text feedback or targeted changes `add`/`remove`/`move`/`edit`/`split` …)<br>• `describe`: new node descriptions with the tree as context<br>• `assign_only`: sort contents into an existing tree (also repository collections, `nodeId` kept)<br>• Content assignment with confidence<br>• Vocabulary classification (SkoHub URIs)<br>• Deployment contexts (`preset`: school, university, Kita, adult education, organisation, editorial team; `GET /v2/presets`), neutral without context<br>• Own vocabularies via `frame.labels`<br>• Combinations (e.g. topic + document + contents) |
| **Stable version** | `present` (GitLab tag `0.6.0`, image + chart `0.6.0` from GitLab CI; built from GitHub `3.1.0` (tag `v3.1.0`, image + chart on GHCR), GitLab and GitHub number separately) |
| **Technical owner** | Jan Schachtschabel · deputy `being clarified` |
| **Jira** | `present` (WLO-87) |
| **Autodeployment** | `being clarified` (`delete-pod` prepared, commented out: the project has no access to the component; T6 has to grant access, agent and namespace) |
| **Deployment status** | `external` (Docker test instance) · `staging` (`0.4.0`, upgrade to `0.6.0` prepared) · `prod` (pending) |
| **Repository** | `present` ([GitLab][repo], branches `v2` and `main` at GitHub `3.1.0`; developed on GitHub, mirrored) |
| **OpenAPI spec** | `present` (`GET /openapi.json`, `/docs`, `/redoc`; [API reference][api]) |
| **Pipeline and Git tags** | `present` ([`.gitlab-ci.yml`][gitlabci]; lint, tests, Helm lint; per branch image `:<branch-slug>` + chart `0.0.0-<slug>`, per tag image + chart with the version from the GitLab tag (`0.6.0`); no `latest`) |
| **Endpoints** | `present` (public: `POST /v2/topic-tree`, `GET /v2/presets`, `POST /generate-topic-tree` (v1), `POST /generate-collection-description` (v1), `GET /`, optional `/ui/*`; infrastructure: `/_ping`, `/health`, `/ready`, `/metrics`) |
| **Endpoints on two ports** | `present` (`8000` public; `9000` internal: `/health`, `/ready`, `/metrics`) |
| **Headers / content types** | `verified` (JSON only; `Authorization: Bearer bdt_…`, `b3`/`X-B3-*`, `x-client-trace-id`; success always `200`, no 201/202/204; no personal GET responses, so no `Cache-Control` needed) |
| **Asynchronous job endpoints** | `verified` (none, all synchronous; background runs via a Kestra flow) |
| **Request timeout** | `verified` (service 280 s; proxy `responseTimeout` ≥ 310 000 ms) |
| **Readiness status** | `verified` (probes without external dependencies) |
| **Quality** | `verified` (731 pytest, 44 UI tests, 9 alert rule tests, audits + [live test][livetest]) |

## Architecture

![Architecture topic-tree](../architecture/topic-tree-architektur.png)

| Field | Status |
|---|---|
| **Overview** | FastAPI application (Python 3.13, Gunicorn + Uvicorn, LLM via b-api) |
| **Horizontal scalability** | `verified` (yes, stateless; HPA 2–6 pods) |
| **Integrated into b-api** | `being clarified` (proxy `topic-tree`, route template [`route-topic-tree-generator.json`][route]; set up by the b-api admin; key rights: `topic-tree` + LLM) |
| **Writes suggestions** | `verified` (no) |
| **Uses routing** | `verified` (yes, route `topic-tree-generator`) |
| **Uses API keys** | `verified` (no, delegation token only; keys only in standalone mode) |
| **Repository via b-api** | `verified` (no, no repository access; `nodeId` only passed through) |
| **Required services** | `verified` (b-api LLM router `…/llm/router/chat/completions` only; no person needed, guests work) |
| **Delegation scopes** | `verified` (`llm`) |
| **Compatibility matrix** | `verified` (needs no services; route `topic-tree-generator`; no repository relation; usable on its own) |

## Deployment and infrastructure

| Field | Status |
|---|---|
| **HELM** | `present` ([`deploy/helm/topic-tree`][helm], [`values.yaml`][values]; Common Lib 1.x.x, values laid out like the b-api chart, `pullPolicy: Always`, installs without values) |
| **Docker files** | `present` ([`Dockerfile`][dockerfile], [`docker-compose.yml`][compose]; 70 MB compressed, 0 MB models) |
| **Switchable components** | `verified` (test UI, Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule, HPA, PDB; all off by default) |
| **Database** | `verified` (no) |
| **Large data** | `verified` (no; vocabulary snapshot < 200 KB) |
| **Updates and CronJobs** | `verified` (none; the vocabulary snapshot is renewed with each release) |

## Security and configuration

| Field | Status |
|---|---|
| **Authentication** | `verified` (b-api delegation token, `401` without token) |
| **Network policy** | `present` ([Common Lib helper][netpol], incoming only: `bildungs-api` → API, monitoring → `9000`; off by default; namespaces `being clarified`) |
| **ENV variables** | `present` ([`.env.example`][env], [`values.yaml`][values]) |
| **Required secrets** | `verified` (none behind the b-api; standalone: `OPENAI_API_KEY`, `SERVICE_API_KEYS`) |
| **Pod security** | `verified` (`restricted`, non-root, read-only root FS) |

## Monitoring and operations

| Field | Status |
|---|---|
| **Prometheus** | `present` (`:9000/metrics`, prefix `topic_tree_*`) |
| **Alert rules** | `present` ([5 alerts][rules] under `config.metrics.rules`, limited to the own namespace, with runbook, tested with `promtool`) |
| **B3 tracing** | `present` (B3 + `x-client-trace-id` read, logged, forwarded to the b-api; no OTel export) |
| **Logging** | `present` (JSON to stdout, without tokens) |

## Resources and costs

| Field | Status |
|---|---|
| **CPU, RAM and storage** | `verified` (requests 100m / 256Mi, limit 512Mi; no storage) |
| **Run time** | `verified` (2 levels 14–20 s, 3 levels ~20 s, under load P90 112 s; [measurement][measurement]) |
| **Cost estimate** | `follow-up` (token model [present][measurement]; costs from b-api staging open; the b-api LLM cache does not apply without `temperature: 0`) |

## Deviations from the service guideline (justified)

- Response time > 30 s for large trees (synchronous, token ends with the request)
- B3 without OpenTelemetry export (slim image)
- uid/gid `10001` instead of `1000` (the image's user), at pod level
- Standalone mode for development (`SERVICE_MODE=standalone`)
- `401` instead of an anonymous answer without token (LLM needs the token)
- v1 endpoints keep the error format `{"detail": …}`
- `/ready` checks configuration only, not the b-api

## Open before handover to T6

- b-api: set up proxy `topic-tree` + route `topic-tree-generator` (incl. `GET /v2/presets`)
- Staging: upgrade to `0.6.0` (delete the Deployment once with `--cascade=orphan`), cost measurement
- T6: namespaces for the NetworkPolicy, access to the `delete-pod` component, agent and namespace, registry path (`projects/wlo` or `community`), name a deputy, decide who triggers updates

[repo]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/tree/v2
[ops]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/en/operations.md
[api]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/en/api.md
[gitlabci]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/.gitlab-ci.yml
[livetest]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/audits/2026-11-26-live-test.md
[route]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/deploy/b-api/route-topic-tree-generator.json
[helm]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/tree/v2/deploy/helm/topic-tree
[values]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/deploy/helm/topic-tree/values.yaml
[dockerfile]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/Dockerfile
[compose]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docker-compose.yml
[netpol]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/deploy/helm/topic-tree/templates/networkpolicy.yaml
[env]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/.env.example
[rules]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/deploy/helm/topic-tree/templates/prometheusrule.yaml
[measurement]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/measurements/2026-11-24-openai-gpt-6-luna.md
