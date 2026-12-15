# Einsatzkontext statt fest verdrahteter Schule: Umsetzungsplan

**Ziel:** Bildungsstufe und Zielgruppe sind im Dienst nicht mehr fest eingebaut, sondern kommen von außen. Der Dienst
soll auf einer Plattform auch außerhalb des Schulkontexts Themenbäume erzeugen (Hochschule, Berufsbildung,
Unternehmen, Verwaltung, Vereine …). Ohne Angabe gilt ein **neutraler** Standard.

**Entscheidungen (Manuel, 11.12.2026):**
- Ein gemeinsames Kontextformat für die LLM-Dienste (topic-tree-generator zuerst, danach compendious-text-generator
  und contentjudge).
- Perspektivisch bauen Kunden eigene RDF-/SKOS-Vokabulare; der Dienst muss deren URIs annehmen, nicht nur OEH-URIs.
- Mischung aus benannten Kontexten beim Dienst (Presets) und Werten je Anfrage; die Anfrage überschreibt.
- Standard ohne Angabe: neutral.
- Höchstens Standardwerte, nichts fest verdrahtet.
- v1 (`/generate-topic-tree`, `/generate-collection-description`) bleibt nach E7 eingefroren und wird nicht
  angefasst.

## Bestandsaufnahme (fest Verdrahtetes in v2)

| Stelle | Problem |
|---|---|
| `schemas/request_parts.py` `Frame` | nur URIs; Bezeichnungen nur aus dem OEH-Snapshot, Kunden-URIs werden zu `VOCAB_UNKNOWN` |
| `pipeline/effective.py` `recommended_shape` | Wortsuche in URIs und `hints.context` („elementarbereich“, „kita“, „unternehmen“ …) |
| `prompts/system.md` | „Lehrende, Redaktionen und Lernende“, Beschreibungen „wofür Lehrende und Lernende …“ |
| `pipeline/finalize.py` `_audience` | ohne Zielgruppe immer „Lehrkräfte“; `Metadata.target_audience` hat Vorgabe „Lehrkräfte“ |
| `pipeline/steps/infer_metadata.py` | Kandidaten nur mit Snapshot-Label; Kunden-URIs fallen still heraus |

## Entwurf

### 1. Bezeichnungen im `frame`: `frame.labels`

`frame` bekommt ein Feld `labels: {URI: Bezeichnung}`. Die URI-Listen bleiben unverändert, damit kein Aufrufer
bricht und alle Stellen, die URIs in Properties schreiben, gleich bleiben. Das Feld spiegelt
`metadata.vocab_labels` der Antwort.

Auflösung einer Bezeichnung: `frame.labels` → OEH-Snapshot → letztes URI-Segment mit Warnung `VOCAB_UNKNOWN`
(wie bisher). `labels` wandert mit `generation.frame` in den nächsten refine. Eine geänderte Bezeichnung allein
gilt nicht als geänderter Rahmen.

### 2. Neutraler Standard in den Prompts

- `system.md`: Nutzende der Sammlung statt „Lehrende und Lernende“; ohne Rahmen allgemein verständlich und ohne
  Festlegung auf eine Bildungsstufe. Die Beispiele für Schule, Kita, Hochschule usw. bleiben als Beispiele.
- Anfragekontext: Fehlen Bildungsstufe, Zielgruppe und Zweck, steht dort ausdrücklich „Bildungsstufe und
  Zielgruppe: nicht angegeben …“.
- `metadata.target_audience` ohne Zielgruppe: leer statt „Lehrkräfte“.

### 3. Presets (benannte Kontexte)

- Dateien `app/presets/data/<name>.json`; ein anderes Verzeichnis über `PRESETS_DIR`. JSON statt YAML: keine neue
  Abhängigkeit.
- Inhalt: `name`, `description` (für Menschen), `frame` (inklusive `labels`), `hints` (`context`, `order`),
  `shape` (Standardform).
- Anfrage: `preset: "<name>"` auf oberster Ebene. Ein unbekannter Name ergibt 422 `PRESET_UNKNOWN`.
- Vorrang: gesendeter Wert > geerbter Wert aus `generation` (refine) > Preset > neutraler Standard.
  - `frame` und `hints` des Presets füllen nur Felder, die die Anfrage nicht gesendet hat; `labels` werden
    zusammengeführt, die Anfrage gewinnt.
  - Das `shape` des Presets ersetzt die neutrale Empfehlung. Es gilt als Empfehlung, nicht als „(Vorgabe)“.
- Die Wortsuche in `recommended_shape` entfällt. Die neutrale Standardform ist die bisherige allgemeine Zeile
  (3 Ebenen, 5–15 Hauptthemen, 3–8 Kinder).
- Mitgeliefert werden Presets, die die bisherigen Regeln abbilden: `elementarbereich`, `erwachsenenbildung`,
  `organisation`, `redaktion` (die alte Wortsuche kannte auch „redaktion“, „themenwelt“, „community“), `schule`.
- `frame` wird optional (Standard leer), damit `{"preset": "schule"}` ohne leeres `frame` auskommt; ein refine ohne
  `frame` erbt wie einer mit leerem `frame`.
- Ungültige Preset-Dateien verhindern den Start (keine stille Lücke). `generation.preset` hält fest, welches
  Preset galt.

### 4. Kandidaten für `auto_metadata`

- Mehrwertiger `frame` ist die Kandidatenliste (wie bisher), jetzt mit Bezeichnungen aus `frame.labels`. Kunden-URIs
  fallen nicht mehr heraus.
- Schritt A (Werte der Inhalte) übernimmt URIs, die im `frame` stehen, auch wenn der Snapshot sie nicht kennt.
- Leerer `frame`: Der OEH-Snapshot bleibt Standard-Kandidatenliste, abschaltbar über
  `AUTO_METADATA_DEFAULT_VOCAB=oeh|none`.

## Globale Vorgaben

- TDD, Conventional Commits, ein logischer Schritt je Commit, Branch `flexibilität-bildungsstufe`.
- Prompts und API-Texte deutsch, Code und Kommentare englisch.
- `system.md` bleibt statisch (Prompt-Cache); alles Anfragebezogene steht im Anfrageblock.
- Neue Settings in `.env.example`, `README.md`, `README.de.md`; die Schemas unter `docs/schemas` neu exportieren.

## Review-Fokus

1. Kunden-URI mit `frame.labels`: Die Bezeichnung steht im Prompt, keine `VOCAB_UNKNOWN`-Warnung, die URI steht in
   den Properties, die Bezeichnung in `vocab_labels`.
2. Anfrage ohne `frame` und `hints.context`: keine Schulbegriffe im Anfragekontext, `target_audience` leer,
   neutrale Form.
3. `preset: "elementarbereich"` ohne `shape`: 2 Ebenen wie bisher; mit `shape.depth: 3`: 3 Ebenen.
4. refine eines Baums aus einem Preset ohne erneutes `preset`: Rahmen und Form werden geerbt.
5. Unbekanntes Preset: 422 `PRESET_UNKNOWN`.

# Aufgaben

### Aufgabe 1: `frame.labels` und Auflösung der Bezeichnungen
**Dateien:** `app/schemas/request_parts.py`, `app/vocab/labels.py`, `app/pipeline/context_block.py`,
`app/pipeline/finalize.py`, `app/pipeline/orchestrator.py`, `app/pipeline/unused_inputs.py`.
- [x] Tests: Kunden-URI mit Bezeichnung im Anfragekontext und in `vocab_labels`, ohne `VOCAB_UNKNOWN`; `labels` ohne
      URI-Änderung gilt nicht als geänderter Rahmen.
- [x] Umsetzen, Commit `feat: accept labels for vocabulary URIs in frame`.

### Aufgabe 2: Neutraler Standard
**Dateien:** `app/prompts/system.md`, `app/pipeline/context_block.py`, `app/pipeline/finalize.py`,
`app/schemas/response_v2.py`.
- [x] Tests: Prompt ohne „Lehrende und Lernende“; Hinweiszeile ohne Rahmen; `target_audience` leer ohne Rolle.
- [x] Umsetzen, Commit `feat: neutral default instead of school when no context is given`.

### Aufgabe 3: Presets
**Dateien:** `app/presets/` (neu), `app/settings.py`, `app/schemas/request_v2.py`, `app/schemas/response_v2.py`,
`app/pipeline/effective.py`, `app/pipeline/input_checks.py`, `app/main.py`.
- [x] Tests: Laden und Validieren; unbekanntes Preset → 422; Vorrangregeln; Preset-Form als Empfehlung;
      Wortsuche entfernt; refine erbt.
- [x] Umsetzen, Commit `feat: named context presets replace keyword-based shape defaults`.

### Aufgabe 4: Kandidaten für `auto_metadata`
**Dateien:** `app/pipeline/steps/infer_metadata.py`, `app/settings.py`.
- [x] Tests: Kunden-URIs als Kandidaten mit Bezeichnung; Schritt A übernimmt Kunden-URIs aus dem `frame`;
      `AUTO_METADATA_DEFAULT_VOCAB=none` ohne Snapshot-Kandidaten.
- [x] Umsetzen, Commit `feat: auto_metadata candidates from caller vocabularies`.

### Aufgabe 5: Doku und Version
- [x] `v2_description.py`, `README.md`, `README.de.md`, `.env.example`, `docs/de/api.md`, `docs/en/api.md`,
      `docs/schemas`, `CHANGELOG.md` (Abschnitt „Unreleased“). Die Versionsnummer setzt erst das Release, weil sie auch
      in Image-Tags und der GitLab-Zuordnung steht.
- [x] Commit `docs: document context presets and frame labels`.

# Folgearbeiten

Erledigt (11.12.2026, nach diesem Plan):
- [x] Helm: `config.presets` als eingehängte ConfigMap (ersetzt die mitgelieferten), `config.autoMetadataDefaultVocab`.
- [x] `GET /v2/presets` listet die Presets mit `id`, `name`, `description` und ihren Werten.
- [x] Vergleichslauf ohne Kontext, Grundschule, Hochschule, Organisation:
      [`docs/measurements/2026-12-11-einsatzkontext-vergleich.md`](../measurements/2026-12-11-einsatzkontext-vergleich.md).
- [x] Commits je Aufgabe.
- [x] Test-UI: Auswahl „Einsatzkontext“ (GitHub, Commit `feat(ui): choose a deployment context preset in the test UI`).

Offen:
- Vergleichslauf mit der Produktionsroute wiederholen (auf Staging nur `gpt-4o-mini` erreichbar).
- Gleiches Kontextformat in compendious-text-generator (Prompts „für Lehrkräfte“) und contentjudge (`context` noch
  experimentell).
- Bezeichnungen aus Kunden-Vokabularen abrufen (SKOS, nur von freigegebenen Hosts), statt sie mitzuschicken.
- Die b-api muss `GET /v2/presets` für Plattform-Aufrufer weiterreichen.
