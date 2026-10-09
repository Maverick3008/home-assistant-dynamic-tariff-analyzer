# Dynamic Tariff Analyzer für Home Assistant

Eine eigenständige Home-Assistant-Custom-Integration für die Frage:

> **Was hätte mein tatsächlicher historischer Stromverbrauch mit einem dynamischen Stromtarif gekostet?**

Die Integration liest den historischen Netzbezug aus den Home-Assistant-Recorder-Statistiken, lädt die dazu passenden historischen DE/LU-Börsenpreise von SMARD/Bundesnetzagentur und verrechnet **jedes Zeitintervall mit dem Preis desselben Zeitintervalls**.

Sie ist eine echte Integration – **kein Helper, keine YAML-Lösung**.

## Wichtigstes Prinzip

Nicht:

`Jahresverbrauch × durchschnittlicher Börsenpreis`

sondern beispielsweise:

| Uhrzeit | Verbrauch | dynamischer Endkundenpreis | Kosten |
|---|---:|---:|---:|
| 01:00 | 1,0 kWh | 0,20 €/kWh | 0,20 € |
| 12:00 | 1,0 kWh | 0,10 €/kWh | 0,10 € |
| 19:00 | 1,0 kWh | 0,50 €/kWh | 0,50 € |

Ergebnis: **0,80 €**.

## Funktionen

- vollständige Einrichtung über die Home-Assistant-GUI
- letzte 7 / 30 / 90 / 180 / 365 Tage
- aktuelles oder vorheriges Kalenderjahr
- eigener Zeitraum
- aktueller Einheitstarif oder Tag-/Nachttarif
- Grundpreis beider Tarife
- historische DE/LU-Day-Ahead-Preise von SMARD
- dynamischer Endkundenpreis aus Börsenpreis + variablen Kosten + Anbieteraufschlag
- negative Börsenpreise bleiben erhalten
- verbrauchsgewichtete Durchschnittspreise
- Datenabdeckung und fehlende Intervalle
- Monatsauswertung
- Winter-/Frühling-/Sommer-/Herbstauswertung
- Tageszeit-Auswertung
- Eignungsbewertung für einen dynamischen Tarif
- lokale Preis-Zwischenspeicherung
- Diagnostics
- Deutsch und Englisch

## Auflösung

Für lange historische Zeiträume stehen in Home Assistant normalerweise stündliche Langzeitstatistiken zur Verfügung. Für jüngere Zeiträume können zusätzlich 5-Minuten-Statistiken vorhanden sein.

Bei `Auto` versucht die Integration zuerst 5-Minuten-Daten. Nur wenn mindestens 95 % des angeforderten Zeitraums damit abgedeckt sind, werden sie verwendet. Sonst erfolgt automatisch der Rückfall auf Stundenwerte.

- 5-Minuten-Verbrauch → viertelstündliche SMARD-Preise
- Stundenverbrauch → stündliche SMARD-Preise

Damit wird keine Genauigkeit vorgetäuscht, die in den historischen Recorder-Daten nicht vorhanden ist.

## Voraussetzung

Am besten eignet sich ein Netzbezugs-Energiesensor mit:

- Einheit `kWh`
- `device_class: energy`
- `state_class: total_increasing`
- aktivierten Recorder-Statistiken

## Installation per HACS

1. **HACS → Integrationen** öffnen.
2. **Benutzerdefinierte Repositories** öffnen.
3. Folgende URL eintragen:

   `https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer`

4. Kategorie **Integration** auswählen.
5. **Dynamic Tariff Analyzer** installieren.
6. Home Assistant neu starten.
7. **Einstellungen → Geräte & Dienste → Integration hinzufügen**.
8. **Dynamic Tariff Analyzer** auswählen.

Keine manuelle YAML-Konfiguration ist nötig.

## Einrichtung

### Historische Stromdaten

Netzbezugs-Energiesensor, Analysezeitraum und gewünschte Recorder-Auflösung auswählen.

### Aktueller Tarif

Unterstützt werden:

- einheitlicher Arbeitspreis
- Tag-/Nachttarif mit frei einstellbarem Zeitfenster

Der monatliche Grundpreis wird anteilig berücksichtigt.

### Dynamischer Tarif

Version 0.1.0 verwendet für Deutschland den historischen DE/LU-Marktpreis von SMARD.

Berechnung:

```text
Börsenpreis × Faktor
+ variable Steuern/Umlagen/Netzkosten
+ Anbieteraufschlag
= dynamischer Endkunden-Arbeitspreis
```

Der monatliche Grundpreis kommt separat hinzu.

Negative Börsenpreise werden nicht automatisch auf 0 begrenzt.

## Entitäten

Erzeugt werden unter anderem:

- Kosten aktueller Tarif
- Kosten dynamischer Tarif
- Ersparnis dynamischer Tarif
- Ersparnis in Prozent
- analysierter Netzbezug
- Datenabdeckung
- effektiver Durchschnittspreis aktueller Tarif
- effektiver Durchschnittspreis dynamischer Tarif
- verbrauchsgewichteter Börsenpreis
- Ersparnis Winter
- Eignung dynamischer Tarif
- Berechnungsauflösung

Buttons:

- Analyse neu berechnen
- historische Preise aktualisieren

Der Ersparnis-Sensor enthält zusätzlich kompakte Attribute mit Monats-, Saison- und Tageszeitwerten sowie Preisstatistiken und fehlenden Intervallen.

## Winterauswertung

Winter ist definiert als **November bis Februar**. Dadurch lässt sich separat erkennen, ob der dynamische Tarif gerade in der PV-armen Jahreszeit besser oder schlechter gewesen wäre.

## Tageszeit-Auswertung

- 00–06 Uhr
- 06–10 Uhr
- 10–16 Uhr
- 16–21 Uhr
- 21–24 Uhr

Für jedes Fenster werden Verbrauch, Anteil und dynamische Kosten ausgewertet.

## Datenabdeckung

Fehlende Recorder- oder Preiswerte werden **nicht erfunden**. Der Sensor `Datenabdeckung` zeigt, welcher Anteil des gewünschten Zeitraums tatsächlich verrechnet werden konnte.

## Datenschutz

Der persönliche Stromverbrauch bleibt vollständig in Home Assistant. Extern wird ausschließlich die öffentliche Preishistorie von SMARD heruntergeladen. Verbrauchsdaten werden nicht übertragen.

Keine Telemetrie.

## Einschränkungen v0.1.0

- zunächst nur Deutschland / DE-LU
- Genauigkeit hängt von der historischen Recorder-Auflösung ab
- individuelle Tarifregeln wie Preisdeckel oder eine abweichende Behandlung negativer Preise sind noch nicht abgebildet
- die Integration analysiert ausschließlich; sie steuert keinen Akku und kein E-Auto

## Lizenz

MIT
