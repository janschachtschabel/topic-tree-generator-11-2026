# Vergleich: Wie stark ändert der Einsatzkontext den Themenbaum?

Stand: **11.12.2026** · Branch `flexibilität-bildungsstufe` (Commit `6559390`) · Modell: **`gpt-4o-mini`** über die
Staging-b-api (Provider `openai`, `LLM_PARAM_FAMILY=classic`, `SERVICE_MODE=standalone`)

**Frage:** Ändert sich das richtige Ergebnis des Dienstes, wenn sich Bildungsstufe oder Zielgruppe ändern? Und hält
der neue neutrale Standard (ohne Kontext keine Festlegung auf die Schule)?

## 1. Versuchsaufbau

- **4 Themen:** Optik, Klimawandel, Datenschutz, Ernährung. Nur `topic`, keine Hinweise.
- **5 Kontexte je Thema:**
  - `neutral`: kein `frame`, kein `preset`.
  - `neutral_wdh`: dieselbe Anfrage noch einmal. Sie misst, wie stark zwei Läufe ohne jede Änderung voneinander
    abweichen (Grundrauschen).
  - `grundschule`: `frame.educational_context_uri` = Primarstufe.
  - `hochschule`: `frame.educational_context_uri` = Hochschule.
  - `organisation`: `preset: "organisation"` (Zweck und Ordnungsprinzip eines Unternehmens bzw. einer Behörde).
- **Feste Form für alle:** 2 Ebenen, 5–8 Hauptthemen, 3–5 Unterthemen. Unterschiede kommen damit nur aus dem Kontext,
  nicht aus der Form eines Presets.
- **Wiederholung bei Zusammenbruch:** `gpt-4o-mini` lieferte im Planungsschritt oft nur **ein** Hauptthema
  (`SHAPE_WIDTH`). Jede Kombination wurde bis zu fünfmal wiederholt, bis ein vollständiger Baum vorlag; alle 20
  Kombinationen kamen so zustande (40 Läufe insgesamt).

Gemessen wurden:
- **Überlappung:** Jaccard-Überlappung der Titelwörter mit dem Lauf `neutral`, über alle Knoten und nur über die
  Hauptthemen.
- **Lesbarkeit:** LIX der Beschreibungen (höher heißt schwerer; über 50 gilt als Sachtext).
- **Schulbegriffe:** Treffer für Schüler, Unterricht, Klasse, Lehrkraft, Lehrer, Schule, schulisch, Lehrplan in den
  Beschreibungen.

## 2. Ergebnisse

### Überlappung der Titelwörter mit `neutral` (alle Knoten / Hauptthemen)

| Thema | neutral_wdh | grundschule | hochschule | organisation |
|---|---:|---:|---:|---:|
| Optik | 0.34 / 0.38 | 0.24 / 0.21 | 0.31 / 0.27 | 0.15 / 0.15 |
| Klimawandel | 0.11 / 0.09 | 0.10 / 0.11 | 0.13 / 0.09 | 0.12 / 0.00 |
| Datenschutz | 0.16 / 0.41 | 0.05 / 0.00 | 0.10 / 0.10 | 0.17 / 0.05 |
| Ernährung | 0.12 / 0.18 | 0.14 / 0.20 | 0.09 / 0.06 | 0.09 / 0.06 |
| **Mittel** | **0.18 / 0.26** | **0.13 / 0.13** | **0.16 / 0.13** | **0.13 / 0.06** |

### Lesbarkeit, Schulbegriffe, Umfang

| Kontext | LIX (Mittel) | Schulbegriffe | Knoten (Mittel) | Läufe bis zum vollständigen Baum |
|---|---:|---:|---:|---:|
| neutral | 59.2 | 1 | 36 | 8 |
| neutral_wdh | 59.8 | 0 | 33 | 9 |
| grundschule | **53.8** | **28** | 30 | 9 |
| hochschule | 60.9 | 1 | 31 | 5 |
| organisation | **62.5** | 2 | 33 | 9 |

Die Schulbegriffe der Läufe ohne Schulkontext sind inhaltlich, nicht an ein Publikum gerichtet:
- „Schulen“ (Klimawandel, `neutral`) steht im Hauptthema „Bildung und Aufklärung“.
- „schulen“ und „Klassen“ (Datenschutz, `organisation`) meinen Mitarbeitende schulen und Datenklassen.

### Hauptthemen im Vergleich

**Optik**
- neutral: Licht · Optische Geräte · Optische Phänomene · Farben · Wellenoptik · Geometrische Optik
- neutral_wdh: Licht · Reflexion · Brechung · Optische Instrumente · Farben · Wellenoptik · Digitale Optik · Optische Eigenschaften
- grundschule: Licht · Reflexion · Brechung · Optische Geräte · Sehen · Schatten · Farbenlehre · Naturphänomene
- hochschule: Lichtstrahlung · Optische Gesetze · Optische Geräte · Wellenoptik · Quantenoptik
- organisation: Lichtübertragung · Optische Instrumente · Lichtquellen · Wellenoptik · Optische Eigenschaften · Sicherheitsaspekte

**Klimawandel**
- neutral: Ursachen · Folgen · Lösungsansätze · Internationale Politik · Gesellschaftliche Auswirkungen · Ökologische Auswirkungen · Bildung und Aufklärung · Technologische Innovationen
- grundschule: Klimawandel Ursachen · Folgen Klimawandel · Maßnahmen gegen Klimawandel · Klimawandel in Natur · Klimawandel und Mensch · Klimaschutzprojekte · Klimawandel und Technik
- hochschule: Klimawissenschaft · Ursachen des Klimawandels · Folgen des Klimawandels · Maßnahmen zur Bekämpfung · Globale Initiativen · Zukunftsperspektiven · Klimawandel in der Forschung · Wissenschaftliche Debatten
- organisation: Risiken beurteilen · Maßnahmen planen · Sensibilisierung fördern · Kooperationen aufbauen · Berichterstattung erstellen · Technologien nutzen · Gesetzliche Vorgaben umsetzen · Monitoring etablieren

**Datenschutz**
- neutral: Rechtliche Grundlagen · Technische Maßnahmen · Datenverarbeitung · Besondere Datenarten · Praktische Umsetzung · Digitale Anwendungen · Internationale Aspekte · Zukunftsthemen
- grundschule: Einführung Datenschutz · Rechte der Nutzer · Sicherheitsmaßnahmen · Daten in den Medien · Umgang mit Daten
- hochschule: Datenschutzrecht · Technische Maßnahmen · Datenschutzmanagement · Anwendungsgebiete · Rechtsfolgen bei Verstößen
- organisation: Datenschutzrichtlinien · Datenverarbeitung · Datensicherheit · Schulung und Sensibilisierung · Rechtsvorschriften · Datenmigration · Compliance · Datenaufbewahrung

**Ernährung**
- neutral: Lebensmittelgruppen · Ernährungsgrundlagen · Ernährungsmuster · Gesunde Ernährung · Besondere Ernährungsformen · Nachhaltige Ernährung · Kulinarische Aspekte · Ernährungstrends
- grundschule: Grundnahrungsmittel · Gesunde Ernährung · Zubereitung · Ernährungsmythen · Besondere Ernährungsweisen
- hochschule: Ernährungsphysiologie · Ernährungspsychologie · Ökonomie der Ernährung · Ernährungsberatung · Kostformen · Lebensmittelrecht
- organisation: Ernährungsberatung · Lebensmittelbeschaffung · Lebensmittelzubereitung · Ernährungsforschung · Ernährungsbildung · Ernährungsrichtlinien · Ernährungsdiagnostik · Ernährungstrends

## 3. Einordnung

1. **Der neutrale Standard hält.** Ohne Kontext enthalten die Beschreibungen keine Schulbegriffe (1 inhaltlicher
   Treffer in 8 Bäumen), und `target_audience` bleibt leer. Der alte Schul-Standard ist aus den Ergebnissen
   verschwunden.
2. **Der Kontext ändert das Ergebnis, am stärksten das Ordnungsprinzip.**
   - `organisation` ordnet nach Tätigkeiten und Prozessen („Risiken beurteilen“, „Maßnahmen planen“, „Compliance“,
     „Datenaufbewahrung“) statt nach Fachsystematik. Bei den Hauptthemen ist die Überlappung mit `neutral` am
     geringsten (0,06).
   - `grundschule` wählt anschaulichere Themen („Schatten“, „Sehen“, „Zubereitung“, „Einführung Datenschutz“) und
     schreibt messbar leichter (LIX −5,4 gegenüber `neutral`; zwei neutrale Läufe unterscheiden sich nur um 0,6).
   - `hochschule` wählt wissenschaftliche Teilgebiete („Quantenoptik“, „Ernährungsphysiologie“, „Lebensmittelrecht“,
     „Datenschutzrecht“). Die Lesbarkeit ändert sich nur wenig (+1,7).
3. **Bei der Titelüberlappung ist das Grundrauschen genauso groß wie der Kontexteffekt.** Zwei Läufe derselben
   Anfrage teilen im Mittel nur 18 % der Titelwörter (26 % bei den Hauptthemen). Die Kontexte liegen mit 13–16 % nur
   knapp darunter. Mit 4 Themen und `gpt-4o-mini` lässt sich der Effekt über diese Kennzahl nicht sicher vom Zufall
   trennen. Deutlich sind dagegen die qualitativen Unterschiede oben, die Lesbarkeit bei Grundschule und das
   Ordnungsprinzip bei Organisation.
4. **Folgerung für den Dienst:** Der Kontext gehört als Information ins Prompt, nicht als Regelwerk in den Code. Das
   Modell setzt die Bezeichnungen selbst sinnvoll um. Der größte Hebel ist ein Ordnungsprinzip für Nicht-Schulkontexte
   (`hints.order` im Preset).

## 4. Einschränkungen und Nebenbefunde

- **Nicht das Produktionsmodell.** Die Route `topic-tree-generator` antwortete auf Staging mit 503, `gpt-6-luna`
  über den OpenAI-Provider mit 400. Erreichbar war nur `gpt-4o-mini`. Absolute Qualität und Rauschen sind deshalb
  nicht repräsentativ; die Messung sollte mit der Produktionsroute wiederholt werden.
- **`gpt-4o-mini` bricht den Plan oft auf ein Hauptthema zusammen.** Das betraf etwa die Hälfte aller Läufe, in allen
  Kontexten. Ein Gegenversuch mit dem Stand vor dieser Änderung (`6d30310`) zeigte dasselbe (5 von 6 Läufen
  gegenüber 3 von 6 mit dem neuen Stand). Das ist also eine Schwäche des Modells, keine Folge der Änderung. Der Dienst
  meldet es korrekt als `SHAPE_WIDTH`.
- **Beschreibungsregeln werden verletzt.** `gpt-4o-mini` hält sich nicht an alle Regeln des Systemprompts
  („Diese Kategorie behandelt …“, „Inhalte in diesem Knoten …“).
- **Kleine Stichprobe:** 4 Themen, je Kontext ein vollständiger Baum. Die Rohantworten liegen nicht im Repository.
