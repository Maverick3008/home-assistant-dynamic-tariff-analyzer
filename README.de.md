# Dynamic Tariff Analyzer für Home Assistant

Eine eigenständige Home-Assistant-Custom-Integration, die historischen Stromverbrauch mit einem aktuellen Tarif und einem dynamischen Tarif vergleicht – **inklusive optionaler Simulation verschiebbarer Verbraucher wie Elektroauto und Batteriespeicher**.

Die Integration ist eine echte Home-Assistant-Integration unter `custom_components/dynamic_tariff_analyzer`: **kein Helper, keine YAML-Lösung und keine Verbindung zu anderen Projekten**.

## Lastverschiebung simulieren

Unter **Konfigurieren → Verschiebbarer Anteil des täglichen Netzbezugs** kannst du 0 bis 100 % einstellen. Bei 0 % bleibt der Verbrauch unverändert. Bei 10 kWh Netzbezug und 20 % verschiebt das Modell bis zu 2 kWh aus den teuersten Intervallen in das günstigste Intervall desselben lokalen Tages. Von 40 auf 10 ct/kWh spart das für 2 kWh 60 Cent.

Drei Sensoren zeigen die dynamischen Kosten inklusive Grundpreis, die Ersparnis gegenüber dem dynamischen Tarif ohne Verschiebung und den tatsächlich verschobenen Netzbezug. Der Kostensensor enthält zusätzlich den Vergleich zum bisherigen Tarif als Attribut `savings_vs_current_eur`.

Das Modell nutzt nur Intervalle mit Verbrauchsdaten und vollständiger Preisabdeckung. Es setzt keine Leistungsgrenze und berechnet das theoretische Potenzial unabhängig von Auto und Akku. Die Ersparnisse der Szenarien können sich überschneiden. Geräte werden nicht gesteuert.

## Drei Vergleichsszenarien

Der Analyzer beantwortet jetzt drei getrennte Fragen:

1. **Aktueller Tarif** – Was hat der tatsächlich gemessene Netzbezug gekostet?
2. **Dynamisch, unverändert** – Was hätte exakt derselbe Netzbezug zur selben Zeit mit historischen dynamischen Preisen gekostet?
3. **Dynamisch, optimiert** – Was hätte der Strom gekostet, wenn ausgewählte flexible Verbraucher historisch in günstigere Zeiten verschoben worden wären?

Damit bleibt der unveränderte Tarifvergleich als Referenz erhalten, während zusätzlich ein realistischer Flexibilitäts-Backtest möglich ist.

## Wichtigstes Prinzip

Nicht:

`Jahresverbrauch × durchschnittlicher Börsenpreis`

sondern jedes Zeitintervall wird mit dem Preis desselben Zeitintervalls verrechnet.

Beispiel:

| Uhrzeit | Verbrauch | dynamischer Endkundenpreis | Kosten |
|---|---:|---:|---:|
| 01:00 | 1,0 kWh | 0,20 €/kWh | 0,20 € |
| 12:00 | 1,0 kWh | 0,10 €/kWh | 0,10 € |
| 19:00 | 1,0 kWh | 0,50 €/kWh | 0,50 € |

Ergebnis: **0,80 €**.

## Flexible Verbraucher

### Elektroauto

Optional kann ein kumulativer Energiezähler der Wallbox oder des Fahrzeugs ausgewählt werden.

Die Integration erkennt historische Ladephasen und verschiebt den gleichen Energiebedarf innerhalb eines konfigurierbaren Ladefensters auf die günstigsten historischen Preisintervalle.

Konfigurierbar:

- EV-Energiezähler
- maximale Ladeleistung in kW
- frühester Ladebeginn
- spätestes Ladeende

Die maximale Ladeleistung wird eingehalten. Reicht das konfigurierte Fenster nicht aus, bleibt der nicht verschiebbare Rest an seiner historischen Position.

Beim einfachen EV-Backtest auf Basis des Netzbezugs wird nur der Anteil der EV-Energie verschoben, der im jeweiligen historischen Intervall auch tatsächlich im Netzbezug sichtbar war. Dadurch werden PV- oder Akkustrom nicht doppelt abgezogen.

### Batteriespeicher

Für den Batteriespeicher reicht der historische Netzbezug allein nicht aus, weil dessen Verlauf bereits durch die damalige Akku-Steuerung beeinflusst wurde.

Für einen belastbaren Akku-Backtest werden deshalb zusätzlich benötigt:

- **Hausverbrauch Energie** – echte Verbraucherlast, ohne Batterie-Ladeenergie als normalen Verbraucher zu zählen
- **PV-Erzeugung Energie**

Aus diesen Daten rekonstruiert die Integration den Bedarf ohne historische Akku-Steuerung und berechnet danach einen neuen kostenoptimalen Tagesplan.

Berücksichtigt werden:

- Akkukapazität
- minimaler SOC
- maximaler SOC
- Start-/End-SOC des Tages
- maximale Ladeleistung
- maximale Entladeleistung
- Ladewirkungsgrad
- Entladewirkungsgrad
- optionaler Akkuverschleiß in €/abgegebener kWh
- Netzladung erlaubt / verboten
- optionale Einspeisevergütung als Opportunitätswert für PV-Strom
- tatsächliche historische dynamische Preise
- historischer Hausverbrauch
- historische PV-Erzeugung
- optional bereits optimiertes EV-Laden

Der Akku muss am Ende jedes simulierten Tages wieder den konfigurierten Start-SOC erreichen. Dadurch entsteht keine künstliche Ersparnis durch kostenlos angenommene Anfangsenergie.

Die Simulation entlädt den Akku nicht absichtlich ins Netz. Sie optimiert Eigenverbrauch und Netzbezug.

## Day-Ahead-Optimierung

Die Akku- und EV-Simulation nutzt die historischen Preise des jeweiligen Day-Ahead-Zeitraums und bildet damit ein Verhalten nach, das Home Assistant mit bekannten Day-Ahead-Preisen grundsätzlich hätte planen können.

Es handelt sich weiterhin um eine **historische Simulation**. Die Integration steuert keine Wallbox und keinen Akku.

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
- optionaler EV-Backtest
- optionaler Batteriespeicher-Backtest
- getrennte Ersparnis durch EV und Akku
- simulierte Akku-Vollzyklen
- lokale Preis-Zwischenspeicherung
- Diagnostics
- Deutsch und Englisch

## Auflösung

Für lange historische Zeiträume stehen in Home Assistant normalerweise stündliche Langzeitstatistiken zur Verfügung. Für jüngere Zeiträume können zusätzlich 5-Minuten-Statistiken vorhanden sein.

Bei `Auto` versucht die Integration zuerst 5-Minuten-Daten. Nur wenn mindestens 95 % des angeforderten Zeitraums damit abgedeckt sind, werden sie verwendet. Sonst erfolgt automatisch der Rückfall auf Stundenwerte.

- 5-Minuten-Verbrauch → viertelstündliche SMARD-Preise
- Stundenverbrauch → stündliche SMARD-Preise

Alle optionalen Energiezähler werden mit derselben Recorder-Auflösung wie der Netzbezug geladen.

## Voraussetzung

Für den Basisvergleich eignet sich ein Netzbezugs-Energiesensor mit:

- Einheit `kWh`
- `device_class: energy`
- `state_class: total_increasing`
- aktivierten Recorder-Statistiken

Für EV und Akku sollten die zusätzlich ausgewählten Energiezähler ebenfalls Langzeitstatistiken besitzen.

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

### 1. Historische Stromdaten

Netzbezugs-Energiesensor, Analysezeitraum und Recorder-Auflösung auswählen.

### 2. Aktueller Tarif

Unterstützt werden:

- einheitlicher Arbeitspreis
- Tag-/Nachttarif mit frei einstellbarem Zeitfenster

Der monatliche Grundpreis wird anteilig berücksichtigt.

### 3. Dynamischer Tarif

Berechnung:

```text
Börsenpreis × Faktor
+ variable Steuern/Umlagen/Netzkosten
+ Anbieteraufschlag
= dynamischer Endkunden-Arbeitspreis
```

Der monatliche Grundpreis kommt separat hinzu. Negative Börsenpreise werden nicht automatisch auf 0 begrenzt.

### 4. Optimierbare Verbraucher

Hier kann EV- und/oder Batteriespeicher-Simulation aktiviert werden. Beide sind optional.

Ohne flexible Verbraucher arbeitet die Integration genauso wie bisher als reiner Tarifvergleich.

## Wichtige Sensoren

Basis:

- Kosten aktueller Tarif
- Kosten dynamischer Tarif
- Ersparnis dynamischer Tarif
- Ersparnis dynamischer Tarif Prozent
- analysierter Netzbezug
- Datenabdeckung
- effektiver Durchschnittspreis aktueller Tarif
- effektiver Durchschnittspreis dynamischer Tarif
- verbrauchsgewichteter Börsenpreis
- Ersparnis Winter
- Eignung dynamischer Tarif

Optimierung:

- **Kosten dynamisch optimiert**
- **Ersparnis dynamisch optimiert**
- **Ersparnis dynamisch optimiert Prozent**
- **Ersparnis durch EV-Verschiebung**
- **Zusätzliche Ersparnis durch Akku**
- **Optimierte EV-Ladeenergie**
- **Optimierter Netzbezug**
- **Simulierte Akku-Vollzyklen**
- **Optimierungsmodus**

Der Sensor `Kosten dynamisch optimiert` enthält zusätzliche Attribute zu:

- Akku-Netzladung
- Akku-PV-Ladung
- Akku-Entladung
- simuliertem Akkuverschleiß
- Modell-Basiskosten
- EV-optimierten Modellkosten
- Hinweisen zu unvollständigen Daten

## Beispiel

Eine Jahresanalyse könnte z. B. zeigen:

```text
Aktueller Tarif                         1.680 €
Dynamischer Tarif, Verhalten unverändert 1.540 €
Dynamisch + EV optimiert                1.410 €
Dynamisch + EV + Akku optimiert         1.260 €
```

Damit wird sichtbar, wie viel des Vorteils bereits vom Tarif selbst kommt und wie viel zusätzliche Flexibilität wert gewesen wäre.

## Datenqualität

Fehlende Werte werden nicht erfunden.

- Der Basisvergleich weist seine Datenabdeckung aus.
- EV-Optimierung wird übersprungen, wenn die historischen EV-Statistiken zu lückenhaft sind.
- Akku-Optimierung wird nur ausgeführt, wenn Hausverbrauch und PV-Erzeugung mindestens 95 % der verwendeten Netzbezugsintervalle abdecken.

In diesem Fall bleibt der normale Tarifvergleich weiterhin verfügbar.

## Datenschutz

Der persönliche Stromverbrauch bleibt vollständig in Home Assistant. Extern wird ausschließlich die öffentliche Preishistorie von SMARD heruntergeladen. Verbrauchsdaten werden nicht übertragen.

Keine Telemetrie.

## Einschränkungen v0.2.0

- derzeit nur Deutschland / DE-LU
- Genauigkeit hängt von der historischen Recorder-Auflösung und Sensorqualität ab
- die EV-Simulation verwendet ein konfigurierbares tägliches Ladefenster; historische Plug-in-Zustände werden noch nicht ausgewertet
- für die Akku-Simulation muss der Hausverbrauch ein sinnvoller Verbraucherlast-Zähler sein; falsch berechnete Hausverbrauchssensoren verfälschen das Ergebnis
- die Akkuoptimierung wird tageweise durchgeführt und setzt denselben Start-/End-SOC pro Tag voraus
- individuelle Tarifregeln wie Preisdeckel oder besondere Behandlung negativer Preise sind noch nicht abgebildet
- die Integration simuliert ausschließlich und steuert keine Geräte

## Lizenz

MIT
