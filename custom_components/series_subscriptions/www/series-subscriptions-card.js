const TEXTS = {
  de: {
    title: "Serien-Abos",
    search: "Serie suchen …",
    empty: "Keine Serien gefunden.",
    description: "Serien pro Person abonnieren",
    f_title: "Titel",
    f_columns: "Spalten",
    f_rows: "Reihen (sichtbar)",
    f_user: "Nur diese Person (ID, optional)",
  },
  en: {
    title: "Series subscriptions",
    search: "Search series …",
    empty: "No series found.",
    description: "Subscribe to series per person",
    f_title: "Title",
    f_columns: "Columns",
    f_rows: "Rows (visible)",
    f_user: "Only this person (ID, optional)",
  },
};
let LANG = (navigator.language || "en").slice(0, 2);
const t = (key) => (TEXTS[LANG] || TEXTS.en)[key];

class SerienAbosCard extends HTMLElement {
  static getStubConfig() {
    return { columns: 4, rows: 3 };
  }

  static getConfigForm() {
    const number = { number: { min: 1, max: 12, mode: "box" } };
        return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "columns", selector: number },
        { name: "rows", selector: number },
        { name: "user", selector: { text: {} } },
      ],
      computeLabel: (field) => t(`f_${field.name}`),
    };
  }

  setConfig(config) {
    this._config = config || {};
    this._user = this._config.user || null;
    this._search = "";
    this._signature = null;
    if (!this.shadowRoot) this._build();
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const lang = String(hass.locale?.language || hass.language || LANG).slice(0, 2);
    if (lang !== LANG) {
      LANG = lang;
      this._signature = null;
    }
    this._render();
  }

  getCardSize() {
    return 8;
  }

  _build() {
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `
      <style>
        ha-card { display: block; padding: 16px; }
        h2 { margin: 0 0 12px; font-size: 20px; font-weight: 500; }
        .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
        .tabs button { border: 1px solid var(--divider-color); border-radius: 16px; padding: 6px 14px;
          background: none; color: var(--primary-text-color); cursor: pointer; font: inherit; }
        .tabs button.active { background: var(--primary-color); color: var(--text-primary-color); }
        input { box-sizing: border-box; width: 100%; padding: 8px; margin-bottom: 12px; font: inherit;
          border: 1px solid var(--divider-color); border-radius: 8px; background: none; color: var(--primary-text-color); }
        .grid { display: grid; grid-template-columns: repeat(var(--columns), minmax(0, 1fr)); gap: 10px;
          align-content: start; overflow-y: auto; }
        .item { display: flex; flex-direction: column; min-width: 0; border: 0; border-radius: 10px; padding: 5px;
          background: none; cursor: pointer; color: var(--primary-text-color); font: inherit; font-size: 13px; }
        .item.on { background: var(--success-color, #43a047); color: #fff; }
        .poster { display: block; flex: none; width: 100%; aspect-ratio: 2 / 3; object-fit: cover; border-radius: 6px;
          background: var(--divider-color); }
        .name { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden;
          width: 100%; height: 2.6em; line-height: 1.3em; margin-top: 4px; overflow-wrap: anywhere; }
        .empty { grid-column: 1 / -1; color: var(--secondary-text-color); }
      </style>
      <ha-card>
        <h2></h2>
        <div class="tabs"></div>
        <input type="search" placeholder="">
        <div class="grid"></div>
      </ha-card>`;
    root.querySelector("input").addEventListener("input", (ev) => {
      this._search = ev.target.value.toLowerCase();
      this._signature = null;
      this._render();
    });
    new ResizeObserver(() => this._limitRows()).observe(root.querySelector(".grid"));
  }

  _limitRows() {
    const grid = this.shadowRoot.querySelector(".grid");
    const item = grid.querySelector(".item");
    const rows = Number(this._config.rows) || 3;
    const height = item && item.offsetHeight;
    grid.style.maxHeight = height ? `${rows * height + (rows - 1) * 10}px` : "";
  }

  _render() {
    if (!this._hass || !this.shadowRoot) return;
    const all = Object.values(this._hass.states).filter(
      (s) => s.entity_id.startsWith("switch.abo_") && s.attributes.user_id
    );
    const users = new Map(
      all.map((s) => [s.attributes.user_id, s.attributes.user_label || s.attributes.user_id])
    );
    const user = users.has(this._user) ? this._user : this._config.user || [...users.keys()].sort()[0];
    const list = all
      .filter((s) => s.attributes.user_id === user)
      .filter((s) => (s.attributes.friendly_name || "").toLowerCase().includes(this._search))
      .sort((a, b) => (a.attributes.friendly_name || "").localeCompare(b.attributes.friendly_name || "", "de"));

    // Nur neu zeichnen, wenn sich an den Abos etwas geändert hat
    const signature = JSON.stringify([
      LANG, user, [...users], list.map((s) => [s.entity_id, s.state, s.attributes.entity_picture, s.attributes.friendly_name]),
    ]);
    if (signature === this._signature) return;
    this._signature = signature;

    const $ = (sel) => this.shadowRoot.querySelector(sel);
    $("input").placeholder = t("search");
    $("h2").textContent = this._config.title ?? t("title");

    $(".tabs").replaceChildren(
      ...(this._config.user ? [] : [...users].sort((a, b) => a[1].localeCompare(b[1], "de"))).map(([id, label]) => {
        const button = document.createElement("button");
        button.textContent = label;
        button.className = id === user ? "active" : "";
        button.addEventListener("click", () => {
          this._user = id;
          this._render();
        });
        return button;
      })
    );

    const items = list.map((s) => {
      const button = document.createElement("button");
      button.className = s.state === "on" ? "item on" : "item";
      button.setAttribute("aria-pressed", s.state === "on");
      const poster = document.createElement(s.attributes.entity_picture ? "img" : "span");
      poster.className = "poster";
      if (s.attributes.entity_picture) {
        poster.src = s.attributes.entity_picture;
        poster.loading = "lazy";
        poster.alt = "";
      }
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = s.attributes.friendly_name || s.entity_id;
      button.append(poster, name);
      button.addEventListener("click", () =>
        this._hass.callService("switch", "toggle", { entity_id: s.entity_id })
      );
      return button;
    });
    if (!items.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = t("empty");
      items.push(empty);
    }
    $(".grid").style.setProperty("--columns", Number(this._config.columns) || 4);
    $(".grid").replaceChildren(...items);
    this._limitRows();
  }
}

if (!customElements.get("series-subscriptions-card")) {
  customElements.define("series-subscriptions-card", SerienAbosCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "series-subscriptions-card",
    name: "Series Subscriptions",
    description: "Subscribe to series per person",
  });
}
