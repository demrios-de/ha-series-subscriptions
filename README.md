<p align="center">
  <img src="custom_components/series_subscriptions/brand/icon@2x.png" alt="Logo" width="160">
</p>

<h1 align="center">Series Subscriptions (Sonarr & Seerr)</h1>

<p align="center">
  <a href="#deutsch">Deutsch</a> · <a href="#english">English</a>
</p>

---

<a id="deutsch"></a>
## 🇩🇪 Deutsch

Kennst du das? Auf deinem Medienserver laufen **Sonarr**, **Seerr** (bzw. Overseerr/Jellyseerr) und **Jellyfin**, aber sobald eine neue Folge erscheint, weiß niemand in der Familie so recht, ob wieder etwas da ist. Oder alle bekommen eine Nachricht, obwohl die Serie nur eine Person schaut.

Genau dafür ist diese Integration entstanden: Jeder in der Familie verwaltet seine eigenen Serien-Abos direkt in Home Assistant, einfach durch Antippen der Poster.

### Was drin ist

* **Serien-Sync:** Alle Serien samt Poster kommen direkt aus Sonarr. Für jede Person gibt es eigene Schalter (`switch.abo_<name>_<serie>`). Neue Serien tauchen von selbst auf.
* **Eigene Poster-Karte:** Mit Suchfeld, einstellbaren Spalten und Reihen und grün hinterlegten Abos. Weitere Karten aus Marketplace oder HACS brauchst du nicht.
* **Auto-Abo über Seerr:** Wer eine Serie anfragt, hat sie auch gleich abonniert.
* **Push nur für Abonnenten:** Ist eine neue Folge importiert, bekommen nur die Leute eine Nachricht (mit Poster und Episodentitel), die die Serie abonniert haben.
* **Einrichtung per Oberfläche:** Kein YAML nötig.

### Voraussetzungen

* Home Assistant **2024.12** oder neuer. Den Marketplace gibt es ab 2026.11, davor HACS. Das Logo erscheint ab 2026.3
* Sonarr mit API-Schlüssel (API v3)
* Optional Seerr, Overseerr oder Jellyseerr für das Auto-Abo
* Optional die Home-Assistant-Companion-App für Push-Nachrichten

### Installation über Marketplace oder HACS

Seit Home Assistant **2026.11** ist HACS als **Marketplace** fest eingebaut. Auf älteren Versionen nutzt du weiter HACS.

**Marketplace (Home Assistant 2026.11 oder neuer)**

1. **Einstellungen → Marketplace** öffnen und oben rechts **Hinzufügen per Link** wählen (englisch *Add from link*).
2. Unter *GitHub-Link* `demrios-de/ha-series-subscriptions` eintragen und **Hinzufügen** klicken. Wird nach dem Typ gefragt, wähle **Integration**. Für eigene Repositories musst du einmalig dein GitHub-Konto verbinden.
3. **Series Subscriptions (Sonarr & Seerr)** öffnen und installieren.
4. Home Assistant neu starten.

**HACS (ältere Versionen)**

1. In **HACS** oben rechts auf `⋮` → **Benutzerdefinierte Repositories**.
2. `https://github.com/demrios-de/ha-series-subscriptions` mit der Kategorie **Integration** hinzufügen.
3. **Series Subscriptions (Sonarr & Seerr)** suchen und **Herunterladen**.
4. Home Assistant neu starten.

Ohne beides: den Ordner `custom_components/series_subscriptions` nach `/config/custom_components/` kopieren und neu starten.

### Einrichtung

1. **Einstellungen → Geräte & Dienste → + Integration hinzufügen**.
2. **Series Subscriptions** suchen.
3. Sonarr-URL (z. B. `http://sonarr.local:8989`) und API-Schlüssel eingeben. Den Schlüssel findest du in Sonarr unter *Settings → General*.
4. Optional: Seerr-URL und API-Schlüssel eintragen (in Seerr unter *Einstellungen → Allgemein*). Dann kannst du die Benutzer gleich aus einer Liste auswählen. Beide Felder leer lassen überspringt den Schritt, die Verbindung lässt sich später über **Konfigurieren → Seerr-Verbindung** nachholen.
5. Familienmitglieder anlegen: Name, Seerr-Benutzer (Auswahlliste oder Freitext, mehrere sind möglich) und Smartphone. Später geht das über **Konfigurieren**.

Trag den Seerr-Benutzer möglichst immer ein, sonst klappt das Auto-Abo für diese Person nicht. Verglichen wird mit dem Anzeigenamen aus Seerr, stimmt etwas nicht, kannst du den Namen auch von Hand eintippen.

### Webhooks verbinden

Jede Installation bekommt beim Einrichten eigene, zufällige Webhook-IDs. Deine persönlichen Adressen findest du unter **Einstellungen → Geräte & Dienste → Series Subscriptions → Konfigurieren → Sync-Intervall & Webhook-Pfade**. Hänge den dort angezeigten Pfad an die Adresse deines Home Assistant an (z. B. `http://DEIN-HOME-ASSISTANT:8123/api/webhook/series_subscriptions_seerr_<zufall>`).

**Seerr** (*Einstellungen → Benachrichtigungen → Webhook*)

* URL: Seerr-Pfad aus den Einstellungen
* Haken bei **Anfrage genehmigt** und **Anfrage automatisch genehmigt**
* Das vorgegebene JSON-Payload unverändert lassen

**Sonarr** (*Settings → Connect → + → Webhook*)

* URL: Sonarr-Pfad aus den Einstellungen
* Method: `POST`
* Haken bei **On File Import**

### Karte aufs Dashboard

Dashboard bearbeiten → **+ Karte hinzufügen** → **Serien-Abos** suchen. Oder per YAML:

```yaml
type: custom:series-subscriptions-card
title: Serien-Abos
columns: 4      # Spalten
rows: 3         # sichtbare Reihen, der Rest wird gescrollt
user: papa      # optional
```

Ohne `user` gibt es oben einen Reiter pro Person. Die ID ist der Name in Kleinbuchstaben, Sonderzeichen und Umlaute werden zu `_`.

### Alternative: Eigene Karten mit `auto-entities` & `card-mod`

Du bist nicht an die mitgelieferte Karte gebunden. Die Integration legt für jedes Familienmitglied ganz normale Schalter nach dem Schema `switch.abo_<name>_<serie>` an (das Serien-Cover steckt im Attribut `entity_picture`). Du kannst dein Dashboard also genauso mit deinen Lieblingskarten bauen, zum Beispiel mit den Erweiterungen **auto-entities**, **card-mod** oder **Mushroom Cards**.

Hier ein fertiges Beispiel für ein 3er-Raster mit großen Postern und grünem Rahmen bei abonnierten Serien. Ersetze `switch.abo_papa_*` durch den Namen der Person:

```yaml
type: custom:auto-entities
card:
  type: grid
  columns: 3
  square: false
card_param: cards
filter:
  include:
    - entity_id: switch.abo_papa_*
      options:
        type: tile
        show_entity_picture: true
        vertical: true
        color: green
        tap_action:
          action: toggle
        icon_tap_action:
          action: toggle
        card_mod:
          style: |
            ha-card {
              padding: 0px 0px 8px 0px !important;
              overflow: hidden !important;
              border-radius: 10px !important;
              {% if is_state(config.entity, 'on') %}
              border: 2px solid #4caf50 !important;
              background: rgba(76, 175, 80, 0.22) !important;
              {% endif %}
            }
            .content {
              padding: 0px !important;
              gap: 6px !important;
            }
            ha-tile-icon, .icon-container {
              --mdc-icon-size: 100% !important;
              --tile-icon-size: 100% !important;
              width: 100% !important;
              height: auto !important;
              aspect-ratio: 2 / 3 !important;
              margin: 0 !important;
              border-radius: 0px !important;
            }
            ha-tile-icon img, .icon-container img, ha-tile-image {
              width: 100% !important;
              height: 100% !important;
              border-radius: 0px !important;
              object-fit: cover !important;
            }
sort:
  method: friendly_name
```

### Gut zu wissen

* **Webhooks:** Sie brauchen kein Passwort, die zufällige ID in der URL ist das Geheimnis. Gib die Adresse also nicht weiter und poste sie nicht in Issues oder Screenshots. Ist sie doch einmal bekannt geworden, entferne die Integration und richte sie neu ein, dann entstehen neue IDs.
* **Updates von Version 1.0.3 und älter:** Der Ordner und die Domain heißen jetzt `series_subscriptions`. Entferne die alte Integration, lösche den Ordner `serien_abos` und richte alles neu ein. Die Schalter behalten ihre Namen (`switch.abo_…`), die Karte heißt jetzt `custom:series-subscriptions-card`.
* **Poster:** Die Bilder werden direkt von der Quelle geladen, die Sonarr angibt (also aus dem Internet), nicht von deinem Server.
* **Entfernte Personen oder Serien:** Ihre alten Schalter bleiben als „nicht verfügbar“ zurück und können in Home Assistant gelöscht werden.
* **Karte fehlt?** Nach Updates Home Assistant neu starten und den Browser mit Strg+F5 neu laden (in der App den Frontend-Cache zurücksetzen).

---

<a id="english"></a>
## 🇬🇧 English

Sound familiar? You run **Sonarr**, **Seerr** (or Overseerr/Jellyseerr) and **Jellyfin**, but when a new episode drops, nobody in the family knows it's there. Or everyone gets notified although only one person watches the show.

That's why this integration exists: everyone manages their own show subscriptions inside Home Assistant, just by tapping posters.

### Features

* **Series sync:** All shows and posters come straight from Sonarr, with one switch per person and show (`switch.abo_<name>_<series>`). New shows appear on their own.
* **Built-in poster card:** Search field, configurable columns and rows, green background for subscriptions. No extra cards from Marketplace or HACS needed.
* **Auto-subscribe via Seerr:** Request a show and you're subscribed.
* **Push for subscribers only:** When a new episode is imported, only subscribers get a notification with poster and episode title.
* **UI setup:** No YAML required.

### Requirements

* Home Assistant **2024.12** or newer. The Marketplace exists from 2026.11, HACS before that. The logo shows up from 2026.3
* Sonarr with API key (API v3)
* Optional: Seerr, Overseerr or Jellyseerr for auto-subscribe
* Optional: the Home Assistant Companion app for push notifications

### Installation via Marketplace or HACS

Since Home Assistant **2026.11**, HACS is built in as the **Marketplace**. On older versions keep using HACS.

**Marketplace (Home Assistant 2026.11 or newer)**

1. Open **Settings → Marketplace** and choose **Add from link** in the upper right.
2. Enter `demrios-de/ha-series-subscriptions` under *GitHub link* and click **Add**. If asked for the type, choose **Integration**. You need to connect your GitHub account once for custom repositories.
3. Open **Series Subscriptions (Sonarr & Seerr)** and install it.
4. Restart Home Assistant.

**HACS (older versions)**

1. In **HACS**, click `⋮` → **Custom repositories**.
2. Add `https://github.com/demrios-de/ha-series-subscriptions` as **Integration**.
3. Search for **Series Subscriptions (Sonarr & Seerr)** and **Download**.
4. Restart Home Assistant.

Without either: copy `custom_components/series_subscriptions` to `/config/custom_components/` and restart.

### Setup

1. **Settings → Devices & Services → + Add Integration**.
2. Search for **Series Subscriptions**.
3. Enter the Sonarr URL (e.g. `http://sonarr.local:8989`) and API key (*Settings → General* in Sonarr).
4. Optional: enter your Seerr URL and API key (in Seerr under *Settings → General*) to pick users from a list. Leave both empty to skip; you can add the connection later via **Configure → Seerr connection**.
5. Add family members: name, Seerr user(s) (dropdown or free text, several allowed) and phone. You can change them later via **Configure**.

Always set the Seerr user, otherwise auto-subscribe won't work for that person. Matching uses the display name from Seerr; if it doesn't match, you can type the name by hand.

### Webhooks

Every installation gets its own random webhook IDs during setup. Find yours under **Settings → Devices & Services → Series Subscriptions → Configure → Sync interval & webhook paths** and append the shown path to your Home Assistant address (e.g. `http://YOUR-HOME-ASSISTANT:8123/api/webhook/series_subscriptions_seerr_<random>`).

**Seerr** (*Settings → Notifications → Webhook*)

* URL: the Seerr path from the settings
* Enable **Request Approved** and **Request Automatically Approved**
* Keep the default JSON payload

**Sonarr** (*Settings → Connect → + → Webhook*)

* URL: the Sonarr path from the settings
* Method: `POST`
* Enable **On File Import**

### Dashboard card

Edit dashboard → **+ Add card** → search for **Serien-Abos**. Or use YAML:

```yaml
type: custom:series-subscriptions-card
title: My shows
columns: 4      # columns
rows: 3         # visible rows, scroll for more
user: dad       # optional
```

Without `user` there is one tab per person. The ID is the lowercase name; special characters become `_`.

### Alternative: build your own cards with `auto-entities` & `card-mod`

You're not tied to the built-in card. The integration creates regular switches named `switch.abo_<name>_<series>` for every family member (the cover art is in the `entity_picture` attribute), so you can build your dashboard with your favourite cards, for example the add-ons **auto-entities**, **card-mod** or **Mushroom Cards**.

A ready-made example: a 3-column grid with large posters and a green border for subscribed shows. Replace `switch.abo_papa_*` with the person's name:

```yaml
type: custom:auto-entities
card:
  type: grid
  columns: 3
  square: false
card_param: cards
filter:
  include:
    - entity_id: switch.abo_papa_*
      options:
        type: tile
        show_entity_picture: true
        vertical: true
        color: green
        tap_action:
          action: toggle
        icon_tap_action:
          action: toggle
        card_mod:
          style: |
            ha-card {
              padding: 0px 0px 8px 0px !important;
              overflow: hidden !important;
              border-radius: 10px !important;
              {% if is_state(config.entity, 'on') %}
              border: 2px solid #4caf50 !important;
              background: rgba(76, 175, 80, 0.22) !important;
              {% endif %}
            }
            .content {
              padding: 0px !important;
              gap: 6px !important;
            }
            ha-tile-icon, .icon-container {
              --mdc-icon-size: 100% !important;
              --tile-icon-size: 100% !important;
              width: 100% !important;
              height: auto !important;
              aspect-ratio: 2 / 3 !important;
              margin: 0 !important;
              border-radius: 0px !important;
            }
            ha-tile-icon img, .icon-container img, ha-tile-image {
              width: 100% !important;
              height: 100% !important;
              border-radius: 0px !important;
              object-fit: cover !important;
            }
sort:
  method: friendly_name
```

### Good to know

* **Webhooks:** They need no password, the random ID in the URL is the secret. Don't share the URL or post it in issues or screenshots. If it ever leaks, remove the integration and set it up again to get new IDs.
* **Upgrading from 1.0.3 or older:** The folder and domain are now `series_subscriptions`. Remove the old integration, delete the `serien_abos` folder and set everything up again. Switches keep their names (`switch.abo_…`), the card is now `custom:series-subscriptions-card`.
* **Posters:** Images are loaded from the remote source Sonarr reports, not from your server.
* **Removed people or shows:** Their old switches remain as "unavailable" and can be deleted in Home Assistant.
* **Card missing?** Restart Home Assistant after updates and hard-reload the browser.

---

## License

[MIT](LICENSE)
