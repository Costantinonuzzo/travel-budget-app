# Architettura Frontend & Wireframe Logici (`v0.1`)

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `02-architecture`

**Versione:** 1.0 (Scope `v0.1` + predisposizione PWA / Capacitor) — aggiornata a ogni taglio della Fase B (ultimo: spese reali)

**Riferimenti:** `user-flows.md`, `business-rules.md`, `api-endpoints.md`, `system-design.md`, `roadmap.md`

---

## 1. Stack Tecnologico Frontend

Lo stack è progettato come **SPA (Single Page Application)** pura, così da mantenere massima semplicità in `v0.1` ed evitare frizioni quando il progetto evolverà verso **PWA Offline-First (`v1.5`)** e impacchettamento nativo con **Capacitor** (iOS/Android).

| Strato | Tecnologia Scelta | Motivazione Architetturale |
| :--- | :--- | :--- |
| **Framework & Build** | **React 19 + Vite + TypeScript** | Build SPA rapida e leggera, compatibile al 100% con PWA e Capacitor senza complessità SSR. |
| **Server State & Cache** | **TanStack Query (v5)** | Gestisce caching, refetch al focus in `v0.1` e invalidazione mirata guidata da eventi WebSocket in `v1.0`. |
| **Client & Auth State** | **Zustand** | Store minimale per mantenere l'`access_token` JWT **solo in memoria** (mai in `localStorage`) e gestire preferenze UI (es. toggle `scope`). |
| **Styling & UI Kit** | **Tailwind CSS + shadcn/ui** | Componenti accessibili e personalizzabili (modali, drawer/bottom-sheet mobile, tab, progress bar) senza lock-in. |
| **Form & Validazione** | **React Hook Form + Zod** | Validazione istantanea lato client (quadratura split, importi positivi, date coerenti) prima dell'invio alle API. |
| **Aritmetica Valutaria** | **`decimal.js` (o centesimi interi)** | Le API scambiano importi come stringhe decimali (`"125.50"`). L'aritmetica esatta lato UI evita discrepanze di 1 centesimo nelle anteprime rispetto al backend Python. |
| **Routing** | **React Router v7** | Gestione rotte protette, redirect post-login verso `/invites/:code` e viste annidate per singolo viaggio. |

---

## 2. Struttura delle Cartelle (`frontend/src/`)

La struttura rispecchia i domini del backend (`trips`, `budget`, `items`, `expenses`, `balances`) per abilitare lo sviluppo a **micro-sprint verticali**:

```text
frontend/src/
├── api/
│   ├── client.ts          # Wrapper fetch/axios con Bearer token e refresh silente su 401
│   └── types.ts           # Tipi TypeScript allineati ai payload di api-endpoints.md
├── components/
│   ├── ui/                # Componenti base shadcn/ui (Button, Dialog, Sheet, Tabs, Badge)
│   └── layout/            # AppShell, TripHeader, MobileBottomNav, RoleGuard
├── features/
│   ├── auth/              # Login, Register, AuthGuard
│   ├── trips/             # Lista viaggi, Creazione viaggio, Invito (/invites/:code), Membri & RBAC
│   ├── budget/            # Barra tripartita (S, P, R), Semaforo, Breakdown categorie, Simulatore
│   ├── board-itinerary/   # Lavagna Proposte, Votazione, Timeline giornaliera
│   └── expenses-balances/ # Lista Spese, Form Spesa (4 split), Saldi Netti, Min-Cash-Flow, Settlements
├── stores/
│   ├── authStore.ts       # Access token in memoria + profilo utente corrente
│   └── tripUiStore.ts     # Stato locale viaggio (scope CONFIRMED/ALL, filtri attivi)
├── utils/
│   ├── money.ts           # Parsing/formattazione stringhe decimali e verifica quadratura
│   └── date.ts            # Formattazione date ISO 8601 UTC in timezone locale
├── App.tsx
└── main.tsx
```

---

## 3. Architettura Informativa, Navigazione e RBAC

L'interfaccia copre due contesti d'uso distinti: **desktop** durante la pianificazione a casa e **smartphone a una mano** durante il viaggio.

### 3.1 Mappa delle Rotte
*   **Rotte Pubbliche / Auth:** `/login`, `/register`, `/invites/:inviteCode` (anteprima pubblica del viaggio).
*   **Rotte Workspace:** `/trips` (dashboard dei propri viaggi), `/trips/new` (creazione viaggio).
*   **Panoramica del viaggio (`/trips/:tripId`):** dettagli, link di invito con copia e rigenerazione (`ADMIN`), la propria partecipazione (stato e budget), elenco partecipanti con cambio ruolo (`ADMIN`), impostazioni ed eliminazione (`ADMIN`), uscita dal viaggio.
*   **Shell del Singolo Viaggio (`/trips/:tripId/...`):** intestazione con titolo, ruolo e date, più le schede *Panoramica*, *Proposte* e *Itinerario* (il `VIEWER` vede solo *Panoramica* e *Itinerario*; aprendo `/board` viene portato all'itinerario). Le pagine figlie ricevono il viaggio già caricato con `useTrip()`.
    *   `/trips/:tripId/board` — Lavagna Proposte & Voti.
    *   `/trips/:tripId/activity` — Storico Attività (Audit Log).
    *   `/trips/:tripId/itinerary` — Itinerario Giornaliero Confermato.
    *   `/trips/:tripId/expenses` — Spese Reali, Saldi Netti e Pareggio Conti.

### 3.2 Adattamento Desktop vs. Mobile
*   **Header Persistente (sempre visibile):** Titolo viaggio, date, accesso al drawer *Membri & Impostazioni* e **Barra Budget + Semaforo**.
*   **Navigazione Desktop:** Tab orizzontali sotto l'header + pulsante primario *"Aggiungi Spesa"* sempre accessibile in alto a destra.
*   **Navigazione Mobile:** Bottom Navigation Bar fissa con 3 voci (**Proposte**, **Itinerario**, **Spese & Saldi**) + pulsante flottante (`+`) per inserire una spesa o una proposta in massimo 3 tap.
*   **Drawer Impostazioni / Membri:** Gestione lista membri, copia link invito con data di scadenza e pulsante *Rigenera link* (`ADMIN`), cambio ruoli (`ADMIN`) e azione *Esci dal viaggio*.

### 3.3 Regola di Rendering RBAC (`VIEWER`)
Se l'utente autenticato ha ruolo `VIEWER`, il componente `RoleGuard` nasconde automaticamente Header Budget, tab Proposte, tab Spese e pulsante `+`, mostrando esclusivamente la tab **Itinerario** (solo tappe `CONFIRMED`, prive di campi di costo). Il backend rimane comunque l'unico garante effettivo dei permessi.

---

## 4. Wireframe Logico delle 4 Schermate Core (`v0.1`)

### 4.1 Schermata 1 — Ingresso via Invito e Onboarding Budget (`/invites/:code`)
*Obiettivo: portare un amico dal link WhatsApp dentro il viaggio in meno di 30 secondi.*

1.  **Card Anteprima Pubblica (`GET /invites/{code}`):** Titolo del viaggio, destinazione, date (o *"Date flessibili"*) e numero di partecipanti già presenti.
2.  **Accesso Rapido:** Se l'utente non è autenticato, form compatto Accedi / Registrati che conserva il `inviteCode` e prosegue automaticamente allo step 3.
3.  **Modale di Ingresso (`POST /invites/{code}/join`):**
    *   Selettore stato a due card: **Confermato** (`CONFIRMED`) oppure **In forse** (`MAYBE`).
    *   Campo opzionale **Il tuo Budget Massimo** nella valuta base del viaggio, accompagnato da badge lucchetto: *"Privato: visibile solo a te, usato in forma anonima per il semaforo di gruppo"*.

### 4.2 Schermata 2 — Header Persistente: Budget Tripartito & Semaforo
*Obiettivo: comunicare la sostenibilità economica in 2 secondi senza esporre cifre private.*

*   **Riga Superiore (Gruppo):**
    *   **Pillola Semaforo** (`GREEN` / `YELLOW` / `RED`) con messaggio testuale da `group_semaphore.message`. Un clic apre un tooltip che spiega la regola del collo di bottiglia.
    *   **Toggle Scope:** Interruttore compatto `Solo Confermati (N)` / `Includi In forse (M)` che pilota il parametro `?scope=CONFIRMED|ALL`.
*   **Riga Inferiore (Personale):**
    *   **Barra Tripartita:** segmento pieno per **Speso ($S$)**, segmento tratteggiato per **Pianificato ($P$)**, area vuota per **Residuo ($R$)**. Se $R < 0$, la barra passa in rosso evidenziando lo sforamento esatto.
    *   **Cassetto Espandibile:** Un clic sulla barra mostra il dettaglio per categoria (`TRANSPORT`, `ACCOMMODATION`, `ACTIVITY`, `FOOD`, `OTHER`) e il link diretto per aggiornare il proprio `personal_budget_limit` (`PATCH /members/me`).

*   **Implementato in `v0.1` (Fase B):** riquadro *Budget* sopra le schede del viaggio, solo per i partecipanti. Pillola del semaforo con il messaggio del server (il colore è ripetuto in testo per gli screen reader), avviso *"Calcolato su X di Y partecipanti"*, soglia comune solo con budget pubblici. Barra tripartita con *Speso*, *Pianificato* e *Ti restano* (*Oltre il budget* in rosso se si sfora); senza budget personale compare il link *Indica il tuo budget*. Selettore *Solo confermati (N) / Anche in forse (M)* visibile solo se ci sono membri in forse; la scelta vale anche per *Simula impatto* e resta nello store `tripUiStore`. Dettaglio per categoria a scomparsa.

### 4.3 Schermata 3 — Lavagna Proposte & Itinerario Giornaliero

*   **Tab Proposte (Fase Decisionale):**
    *   **Raggruppamento per Categoria:** Le card proposte sono raggruppate per categoria e ordinate per voti. *(Il raggruppamento per slot alternativi arriva in `v1.0`.)*
    *   **Card Proposta:** Titolo, categoria, link esterno, costo totale + **tua quota stimata**, pulsanti voto rapido (`APPROVE` / `NEUTRAL` / `OPPOSE`) con contatori.
    *   **Anteprima Impatto ("What-if"):** Pulsante *"Simula impatto"* (`POST /budget/simulate`) che mostra un banner inline con il nuovo residuo personale e l'eventuale cambio colore del semaforo di gruppo.
    *   **CTA Conferma (`ADMIN`):** Visibile solo all'`ADMIN` in `v0.1`. Se il semaforo previsto è `RED`, richiede conferma esplicita prima dell'invio.
*   **Implementato in `v0.1` (Fase B):** form proposta con scelta obbligatoria tra *Costo totale da dividere* e *Prezzo a persona*, importo con virgola, link solo `http`/`https` (si aggiunge `https://` se manca), orari come ora della destinazione mostrati senza conversioni di fuso; card con *"≈ X a testa (su N)"*, voti `Favorevole` / `Indifferente` / `Contrario` con contatori (`aria-pressed`), badge *Da votare*, modifica per tutti i partecipanti ed eliminazione per admin o autore. *Simula impatto* mostra il riquadro *"Se la confermiamo"* con la propria quota, il residuo dopo e il semaforo previsto; quando l'admin conferma, l'app simula prima e, se il semaforo diventerebbe rosso, chiede *Conferma comunque*.
*   **Tab Itinerario (Fase Operativa):**
    *   **Banner Emergenza (condizionale):** Visibile in alto se esistono tappe in stato `NEEDS_RESCHEDULE` dopo una riduzione delle date del viaggio.
    *   **Lista Cronologica per Giorno:** Blocchi `Giorno 1`, `Giorno 2`, ecc. Le tappe `is_multi_day` (es. hotel) appaiono come badge compatto in cima ai giorni coperti.
    *   **Azioni Rapide sulla Tappa:** Toggle *"Partecipo / Non partecipo"* (`PUT /items/{id}/participation`) e pulsante **"Registra pagamento / acconto"** che apre il form spesa con `linked_item_id`, titolo e categoria precompilati.
    *   **Implementato in `v0.1` (Fase B):** giorni numerati dall'inizio del viaggio (*"Giorno 2 · martedì 11 agosto"*), tappe in ordine di orario, tappe di più giorni come badge su ogni giorno coperto e con la scheda completa in *"Alloggi e tappe di più giorni"*, sezione *"Senza data"*, banner *"N tappe da riprogrammare"* con *Sposta*, *Riconferma* ed *Elimina* per l'`ADMIN`. La casella *Partecipo* compare solo ai membri confermati e risponde subito al clic. Sotto ogni tappa compaiono il badge *Acconto versato* o *Pagata* con l'importo e il link *Registra pagamento* (o *Registra il saldo*), che apre la scheda Spese con tappa, titolo, categoria e importo ancora da pagare già compilati.

### 4.4 Schermata 4 — Spese Reali, Form Rapido & Pareggio Conti
*Obiettivo: registrare una spesa da smartphone in meno di 15 secondi con quadratura garantita.*

*   **Lista Spese:** Elenco cronologico decrescente filtrabile per categoria o pagante. Ogni riga evidenzia descrizione, pagante/i, totale, badge eventuale tappa collegata (es. *"Acconto Hotel"*) e **propria quota personale**.
*   **Form Spesa (Bottom Sheet Mobile / Modale Desktop):**
    1.  Importo (`amount_original`) con tastierino numerico, descrizione, categoria e selettore opzionale *"Collega a tappa pianificata"* (mostra il residuo pianificato della tappa).
    2.  **Chi ha pagato:** Default sull'utente corrente; opzione *"Più paganti"* con controllo somma in tempo reale.
    3.  **Come dividere (4 tab):**
        *   `Equa` (default: tutti i `CONFIRMED`).
        *   `Selettiva` (checkbox sui partecipanti inclusi).
        *   `Percentuale` (input `%` con indicatore live fino a `100.00%`).
        *   `Importi esatti` (input importi con contatore residuo fino a `0.00`).
    *   *Regola UX:* Il pulsante **Salva** si abilita solo quando la quadratura di paganti e quote è esatta.
*   **Implementato in `v0.1` (Fase B, taglio 5):** scheda *Spese* (route `/trips/:tripId/expenses`, caricata solo quando serve) per i partecipanti. Form nella pagina con importo, data, descrizione, categoria, *Collega a una tappa* con la casella *È un acconto*, *Ha pagato* (default chi registra) o *Hanno pagato più persone* con la somma in tempo reale, e quattro modalità: *In parti uguali* (i confermati, elencati), *Solo alcuni* (caselle), *Percentuali* e *Importi esatti* con il messaggio *Totale X% su 100%* o *Restano da assegnare X €*. Salva resta disabilitato finché paganti e quote non quadrano; la `Idempotency-Key` nasce a ogni apertura del form. Elenco con totale del gruppo e propria quota, filtri *per categoria* e *per chi ha pagato*, badge *Acconto · tappa* o *Pagamento · tappa*, quote a scomparsa, *Modifica* ed *Elimina* per chi ha inserito o pagato la spesa e per l'admin. Chi si è ritirato vede le spese in sola consultazione. Dopo ogni scrittura si rileggono `['expenses', id]`, `['budget', id]` e `['items', id]` (lo stato di pagamento delle tappe).
*   **Bilancio & Rimborsi (`GET /balances`):**
    *   **Saldi Netti:** Lista partecipanti con chip verde (creditore) o rosso (debitore). I membri in stato `WITHDRAWN_OPEN_BALANCE` mostrano il badge *"Ritirato — saldo aperto"*.
    *   **Piano Rimborsi Minimi (*Min-Cash-Flow*):** Card chiare (es. *"Luca → Marco: 33,33 €"*) con pulsante **"Segna come saldato"** (`POST /settlements`) e sezione inferiore con lo storico dei rimborsi già effettuati.

---

## 5. Mappa Azioni UI, Endpoint e Invalidazione Cache

Questa mappa collega direttamente `api-endpoints.md` alle query key di **TanStack Query**, predisponendo la stessa logica per l'invalidazione via WebSocket nella `v1.0`:

| Azione Utente nella UI | Endpoint REST | Query Key da Invalidare al Successo |
| :--- | :--- | :--- |
| Modifica proprio budget o stato | `PATCH /trips/{id}/members/me` | `['members', id]`, `['budget', id]`, `['items', id]` |
| Voto su una proposta | `PUT /trips/{id}/items/{itemId}/vote` | `['items', id]` *(in `v0.1` la scheda restituita sostituisce quella in cache)* |
| Simula impatto di una proposta | `POST /trips/{id}/budget/simulate` | nessuna *(sola lettura)* |
| Conferma proposta nell'itinerario | `POST /trips/{id}/items/{itemId}/confirm` | `['items', id]`, `['budget', id]`, `['audit', id]` |
| Toggle *"Non partecipo"* su tappa | `PUT /trips/{id}/items/{itemId}/participation` | `['items', id]`, `['budget', id]` |
| Creazione / Modifica / Delete spesa | `POST/PATCH/DELETE /trips/{id}/expenses` | `['expenses', id]`, `['balances', id]`, `['budget', id]`, `['items', id]` *(stato di pagamento delle tappe)* |
| Registrazione rimborso saldato | `POST /trips/{id}/settlements` | `['balances', id]`, `['settlements', id]` *(non tocca `budget`)* |
| Cambio date del viaggio | `PATCH /trips/{id}` | `['trip', id]`, `['items', id]`, `['budget', id]` |
| Cambio ruolo di un membro | `PATCH /trips/{id}/members/{userId}` | `['members', id]`, `['trip', id]`, `['items', id]` *(i `VIEWER` non contano nelle quote)* |

---

## 6. Gestione Errori e Stati Vuoti (UX Guardrails)

*   **Refresh Silente JWT:** Se una chiamata REST restituisce `401 UNAUTHORIZED`, il client HTTP tenta una sola volta `POST /auth/refresh` (il refresh token viaggia solo nel cookie `HttpOnly`, il client non lo legge mai). Il refresh è *single-flight*: richieste parallele che ricevono `401` attendono lo stesso rinnovo. All'avvio dell'app, un `POST /auth/refresh` ripristina la sessione dopo un ricaricamento della pagina. Se il refresh fallisce, pulisce `authStore` e reindirizza a `/login` preservando la rotta di ritorno.
*   **Errori di Dominio (`409` / `403`):** I codici applicativi (`SPLIT_SUM_MISMATCH`, `PAYERS_SUM_MISMATCH`, `INVITE_EXPIRED`, `IDEMPOTENCY_KEY_REUSED`) vengono mappati a messaggi italiani chiari mostrati inline nel form o come toast.
*   **Stati Vuoti Guidati:** Ogni tab vuota (nessuna proposta, nessuna tappa confermata, nessuna spesa) mostra una singola CTA chiara invece di una tabella vuota, guidando il gruppo lungo il flusso naturale *Proposta → Voto → Itinerario → Spesa*.