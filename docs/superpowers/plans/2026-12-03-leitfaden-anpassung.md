# Anpassung an den Entwicklerleitfaden vom 03.12.2026 – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Den Themenbaum-Dienst an den Leitfaden vom 03.12.2026 (geprüft gegen b-api `6e42873`, Common Lib 1.3.1) anpassen.

**Architecture:** Der Dienst ruft die b-api nur für den LLM-Router (Scope `llm`) und liest kein Repository; die meisten
Code-Aussagen des Leitfadens gelten daher schon. Hauptarbeit ist das Helm-Chart (Common Lib, Values nach Anhang A),
die CI (Branch-Tags, `delete-pod`) und die Doku (Cache, Streaming, Statuscodes, Steckbrief).

**Tech Stack:** Helm 3, Common Lib `edu_sharing-community-common-lib` 1.x.x, GitLab CI, GitHub Actions, pytest.

**Spec:** `leitfaden/2026-12-03-entwicklerleitfaden-dienste.md` und `…-abweichungen-bapi-code.md` (Projektordner)

## Global Constraints

- Chart unter `deploy/helm/topic-tree`; Dienst-ID `topic-tree`; `version` = `appVersion` = Dienstversion.
- `helm install` ohne Values lauffähig; Ingress, NetworkPolicy, Monitoring, Autoscaling, PDB im Standard aus.
- `global.image.pullPolicy: Always`; Image `<global.image.registry>/<global.image.repository>/<image.name>:<tag>`.
- Image je Branch `:$CI_COMMIT_REF_SLUG`, Release `X.Y.Z`; kein `latest`, kein Commit-SHA.
- Alarmregeln unter `config.metrics.rules.<regel>` (`enabled`, `for`, `labels`), Schalter unter `global.metrics.*`.
- NetworkPolicy nur über `edusharing_common_lib.networkpolicy`, eingehend: `clients` (Vorgabe `[bildungs-api]`) auf `api`, `prometheus` auf `management`.

## Review Focus

- Chart mit allen Schaltern an: Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule rendern (Test `test_optional_parts_render_when_enabled`).
- PrometheusRule auf den eigenen Namespace begrenzt; promtool-Tests passen zu den neuen Labels.
- Große Zahlen in der ConfigMap ohne Float-Schreibweise (`int64`).
- Selektoren nur aus `labels.app`, nie mit Versionslabel (sonst bricht jedes Upgrade den Selektor).
- OpenAPI ohne 201/202/204 (Proxy macht 2xx zu 200).

---

### Task 1: Code-Aussagen absichern
- [x] Test: keine Operation der OpenAPI dokumentiert 201/202/204 (`tests/api/test_openapi_docs.py`).
- [x] Test: b-api-Fehler als `{"error": "<String>"}` mit `NOT_ELIGIBLE`/`Model pricing unavailable` gelten als dauerhaft (502, kein `Retry-After`).
- [x] AGENTS.md: Begründung „kein Streaming“ aktualisieren (kein 30-s-Abbruch mehr; Teilergebnisse nicht nötig, abgebrochene Streams werden nicht wiederholt).

### Task 2: Helm-Chart auf Common Lib
- [x] `Chart.yaml` mit Abhängigkeit, `Chart.lock` per CI (`helm dependency build`), `charts/` in `.gitignore`.
- [x] `values.yaml` nach Anhang A (`global`, `nameOverride`, `image.name/tag`, `service.port.*`, `ingress`, `networkPolicy`, `config.*`, `config.metrics.rules.*`, Proben, Sicherheit, Ressourcen, Autoscaling).
- [x] Templates: `configmap-env.yaml` (+ Checksum am Pod), `deployment.yaml`, `service.yaml` (`ClusterIP`, Ports `api`/`management`), `ingress.yaml` (nur ohne Istio), `networkpolicy.yaml` (Lib-Helper), `servicemonitor.yaml`/`prometheusrule.yaml` (nur mit `monitoring.coreos.com/v1`), `pdb.yaml` (`global.cluster.pdb.enabled`), `hpa.yaml`; `_helpers.tpl` entfällt.
- [x] `tests/test_chart.py` und `tests/alerts/topic-tree.test.yml` an die neue Struktur.

### Task 3: CI
- [x] GitHub: `helm dependency build` vor Tests und Paketierung; Rendern mit allen Schaltern (`--api-versions monitoring.coreos.com/v1`); Image `:main` statt `latest`.
- [x] GitLab: Branch-Image für jeden Branch, Branch-Chart `0.0.0-<slug>`, `delete-pod` für Staging (manuell, bis T6 Agent und Namespace bestätigt).
- [x] `docker-compose.yml`: Vorgabe-Image `:main`.

### Task 4: Doku und Steckbrief
- [x] README de/en: Helm-Installation mit neuen Values.
- [x] `docs/de/betrieb.md`, `docs/en/operations.md`: Values, NetworkPolicy, Monitoring, Autodeployment, Proxy-Eintrag (`responseTimeout` ist Leerlaufzeit), Cache der b-api (greift nicht ohne `temperature: 0`), 2xx → 200, `Cache-Control`.
- [x] Steckbrief de/en: Stand 03.12.2026, Helm/Common Lib, Branch-Tags, Abweichungen.
- [x] CHANGELOG „Unreleased“.
