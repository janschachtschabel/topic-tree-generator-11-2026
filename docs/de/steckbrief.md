# Technischer Service-Steckbrief: `topic-tree` (Themenbaum-Dienst)

> 🇬🇧 English version: [`../en/service-profile.md`](../en/service-profile.md) · Details zu Betrieb, Runbook und Messungen: [Betriebshandbuch][betrieb]

Stand: **15.12.2026** · Version: **`3.1.1`** (GitHub; GitLab-Release `0.6.1`) · Repository: [GitLab, Branch `v2`][repo]

Status: `vorhanden` / `geprüft` (umgesetzt, durch Tests belegt) · `nicht vorhanden` · `In Klärung` / `In Nacharbeit` (vor Übergabe an T6 offen)

## Stammdaten

| Feld | Status |
|---|---|
| **Service** | `topic-tree` (Themenbaum-Dienst) |
| **Funktionalität / Kurzbeschreibung** | Erzeugt Themenbäume (Sammlungsstrukturen) für Bildungsinhalte: aus einem Thema, einem Strukturdokument wie einem Lehrplan, aus Ordnern und Dateien oder aus unstrukturierten Inhalten. Entwürfe lassen sich mit Rückmeldungen weiterentwickeln, Inhalte werden den Knoten zugeordnet. |
| **Fähigkeiten / Use Cases** | • `topic`: Baum aus einem Thema<br>• `document`: Baum aus Strukturdokument (z. B. Lehrplan)<br>• `folders`: Baum aus Ordnern und Dateien<br>• `contents`: Baum aus unstrukturierten Inhalten<br>• `refine`: Baum überarbeiten (Text-Rückmeldung oder gezielte Änderungen `add`/`remove`/`move`/`edit`/`split` …)<br>• `describe`: neue Knotenbeschreibungen mit Baum als Kontext<br>• `assign_only`: Inhalte in bestehenden Baum einsortieren (auch Repo-Sammlungen, `nodeId` bleibt)<br>• Inhaltszuordnung mit Konfidenz<br>• Vokabular-Klassifikation (SkoHub-URIs, eigene Vokabulare über `frame.labels`)<br>• Einsatzkontexte (`preset`: Schule, Hochschule, Kita, Erwachsenenbildung, Organisation, Redaktion; `GET /v2/presets`), ohne Kontext neutral<br>• Kombinationen (z. B. Thema + Dokument + Inhalte) |
| **Stabile Version** | `vorhanden` (GitLab-Tag `0.6.1`, Image + Chart `0.6.1` aus der GitLab-CI; gebaut aus GitHub `3.1.1` (Tag `v3.1.1`, Image + Chart auf GHCR), GitLab und GitHub zählen getrennt) |
| **Technischer Owner** | Jan Schachtschabel · Vertretung `In Klärung` |
| **Jira** | `vorhanden` (WLO-87) |
| **Autodeployment** | `In Klärung` (`delete-pod` vorbereitet, auskommentiert: Projekt hat keinen Zugriff auf die Komponente; T6 muss Zugriff, Agent und Namespace freigeben) |
| **Deployment Status** | `extern` (Docker-Testinstanz) · `staging` (`0.4.0`, Upgrade auf `0.6.1` vorbereitet) · `prod` (ausstehend) |
| **Repository** | `vorhanden` ([GitLab][repo], Branch `v2` und `main` auf Stand GitHub `3.1.1`; Entwicklung auf GitHub, gespiegelt) |
| **OpenAPI Spec** | `vorhanden` (`GET /openapi.json`, `/docs`, `/redoc`; [API-Referenz][api]) |
| **Pipeline und Git-Tags** | `vorhanden` ([`.gitlab-ci.yml`][gitlabci]; Lint, Tests, Helm-Lint; je Branch Image `:<branch-slug>` + Chart `0.0.0-<slug>`, je Tag Image + Chart mit der Version aus dem GitLab-Tag (`0.6.1`); kein `latest`) |
| **Endpunkte** | `vorhanden` (öffentlich: `POST /v2/topic-tree`, `GET /v2/presets`, `POST /generate-topic-tree` (v1), `POST /generate-collection-description` (v1), `GET /`, optional `/ui/*`; Infrastruktur: `/_ping`, `/health`, `/ready`, `/metrics`) |
| **Endpunkte auf zwei Ports** | `vorhanden` (`8000` öffentlich; `9000` intern: `/health`, `/ready`, `/metrics`) |
| **Header / Content-Types** | `geprüft` (nur JSON; `Authorization: Bearer bdt_…`, `b3`/`X-B3-*`, `x-client-trace-id`; Erfolg immer `200`, kein 201/202/204; keine personenbezogenen GET-Antworten, daher kein `Cache-Control` nötig) |
| **Asynchrone Job-Endpunkte** | `geprüft` (keine, alles synchron; Hintergrund über Kestra-Flow) |
| **Timeout für Requests** | `geprüft` (Dienst 280 s; Proxy `responseTimeout` ≥ 310 000 ms) |
| **Readiness Status** | `geprüft` (Probes ohne externe Abhängigkeiten) |
| **Qualität** | `geprüft` (731 pytest, 44 UI-Tests, 9 Alarmregel-Tests, Audits + [Live-Test][livetest]) |

## Architektur

![Architektur topic-tree](../architecture/topic-tree-architektur.png)

| Feld | Status |
|---|---|
| **Überblick** | FastAPI-Anwendung (Python 3.13, Gunicorn + Uvicorn, LLM über b-api) |
| **Horizontale Skalierbarkeit** | `geprüft` (ja, zustandslos; HPA 2–6 Pods) |
| **Integriert in B-API** | `In Klärung` (Proxy `topic-tree`, Route-Vorlage [`route-topic-tree-generator.json`][route]; Einrichtung durch b-api-Admin; Rechte am Schlüssel: `topic-tree` + LLM) |
| **Schreibt Suggestions** | `geprüft` (nein) |
| **Nutzt Routing** | `geprüft` (ja, Route `topic-tree-generator`) |
| **Nutzt API Keys** | `geprüft` (nein, nur Delegations-Token; Keys nur im Standalone-Modus) |
| **Repo über B-API** | `geprüft` (nein, kein Repo-Zugriff; `nodeId` nur durchgereicht) |
| **Benötigte Dienste** | `geprüft` (nur b-api LLM-Router `…/llm/router/chat/completions`; keine Person nötig, Gäste gehen) |
| **Delegations-Scopes** | `geprüft` (`llm`) |
| **Kompatibilitätsmatrix** | `geprüft` (braucht keine Dienste; Route `topic-tree-generator`; Repository-Bezug keiner; eigenständig nutzbar) |

## Deployment und Infrastruktur

| Feld | Status |
|---|---|
| **HELM** | `vorhanden` ([`deploy/helm/topic-tree`][helm], [`values.yaml`][values]; Common Lib 1.x.x, Werte wie b-api-Chart, `pullPolicy: Always`, ohne Werte ausrollbar) |
| **Docker-Files** | `vorhanden` ([`Dockerfile`][dockerfile], [`docker-compose.yml`][compose]; 70 MB komprimiert, 0 MB Modelle) |
| **Abschaltbare Komponenten** | `geprüft` (Test-UI, Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule, HPA, PDB; alle im Standard aus) |
| **Datenbank** | `geprüft` (nein) |
| **Große Daten** | `geprüft` (nein; Vokabular-Snapshot < 200 KB) |
| **Updates und CronJobs** | `geprüft` (keine; Vokabular-Snapshot wird mit dem Release erneuert) |

## Security und Konfiguration

| Feld | Status |
|---|---|
| **Authentifizierung** | `geprüft` (Delegations-Token der b-api, ohne Token `401`) |
| **Network Policy** | `vorhanden` ([Helper der Common Lib][netpol], nur eingehend: `bildungs-api` → API, Monitoring → `9000`; standardmäßig aus; Namespaces `In Klärung`) |
| **ENV Variablen** | `vorhanden` ([`.env.example`][env], [`values.yaml`][values]) |
| **Benötigte Secrets** | `geprüft` (keine hinter b-api; standalone: `OPENAI_API_KEY`, `SERVICE_API_KEYS`) |
| **Pod Security** | `geprüft` (`restricted`, Non-Root, read-only Root-FS) |

## Monitoring und Betrieb

| Feld | Status |
|---|---|
| **Prometheus** | `vorhanden` (`:9000/metrics`, Präfix `topic_tree_*`) |
| **Alarmregeln** | `vorhanden` ([5 Alarme][rules] unter `config.metrics.rules`, auf eigenen Namespace begrenzt, mit Runbook, `promtool`-getestet) |
| **B3-Tracing** | `vorhanden` (B3 + `x-client-trace-id` gelesen, geloggt, an b-api weitergegeben; kein OTel-Export) |
| **Logging** | `vorhanden` (JSON nach stdout, ohne Tokens) |

## Ressourcen und Kosten

| Feld | Status |
|---|---|
| **CPU, RAM und Storage** | `geprüft` (Requests 100m / 256Mi, Limit 512Mi; kein Storage) |
| **Laufzeit** | `geprüft` (2 Ebenen 14–20 s, 3 Ebenen ~20 s, unter Last P90 112 s; [Messung][messung]) |
| **Kostenschätzung** | `In Nacharbeit` (Token-Modell [vorhanden][messung]; Kosten aus b-api-Staging offen; LLM-Cache der b-api greift nicht, da ohne `temperature: 0`) |

## Abweichungen vom Leitfaden (begründet)

- Antwortzeit > 30 s bei großen Bäumen (synchron, Token endet mit dem Request)
- B3 ohne OpenTelemetry-Export (schlankes Image)
- uid/gid `10001` statt `1000` (Benutzer des Images), auf Pod-Ebene
- Standalone-Modus für Entwicklung (`SERVICE_MODE=standalone`)
- `401` statt anonymer Antwort ohne Token (LLM nur mit Token)
- v1-Endpunkte behalten Fehlerformat `{"detail": …}`
- `/ready` prüft nur Konfiguration, nicht die b-api

## Offen vor Übergabe an T6

- b-api: Proxy `topic-tree` + Route `topic-tree-generator` einrichten (inkl. `GET /v2/presets`)
- Staging: Upgrade auf `0.6.1` (Deployment einmal mit `--cascade=orphan` löschen), Kostenmessung
- T6: Namespaces für NetworkPolicy, Zugriff auf die `delete-pod`-Komponente, Agent und Namespace, Registry-Pfad (`projects/wlo` oder `community`), Vertretung benennen, festlegen wer Updates anstößt

[repo]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/tree/v2
[betrieb]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/de/betrieb.md
[api]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/de/api.md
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
[messung]: https://scm.edu-sharing.com/edu-sharing/projects/wlo/topic-tree-generator/-/blob/v2/docs/measurements/2026-11-24-openai-gpt-6-luna.md
