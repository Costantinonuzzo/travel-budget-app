# Roadmap di Progetto — Stato Attuale e Sviluppo Incrementale

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `01-product`

**Versione:** 1.1 — rev. 13/12/2026: `v0.1` alleggerita (governance e slot in `v1.0`), audit log anticipato in `v0.1`

**Riferimenti:** `PRD_Travel_Budget_App.md`, `business-rules.md`, `database-schema.md`

## 1. Fotografia Attuale del Progetto (Stato dei Lavori)

Il progetto si trova attualmente nella **Fase 0 (Fondamenta di Prodotto & Architettura)**: l'intera analisi funzionale è stata completata e lo schema relazionale del database PostgreSQL è già definito. Prima di avviare la scrittura del codice (`v0.1`), mancano soltanto due documenti tecnici di raccordo e l'inizializzazione della repository.

### 1.1 Documentazione Completata

* `docs/01-product/PRD_Travel_Budget_App.md` — Visione, moduli funzionali e priorità MoSCoW.

* `docs/01-product/user-stories-edge-cases.md` — Scenari d'uso e regole di gestione dei casi limite.

* `docs/01-product/user-flows.md` — I 5 flussi utente principali end-to-end.

* `docs/01-product/business-rules.md` — Formule budget, privacy, regole multi-valuta e arrotondamenti.

* `docs/01-product/competitor-analysis.md` — Analisi di mercato e posizionamento *Budget-First*.

* `docs/02-architecture/database-schema.md` — Schema relazionale PostgreSQL, vincoli contabili, indici e DDL.

### 1.2 Prossimi Passi Immediati per Chiudere la Fase 0

1. Redazione di `docs/02-architecture/api-endpoints.md` (contratto REST, payload JSON ed eventi WebSocket).

2. Redazione di `docs/02-architecture/system-design.md` (architettura FastAPI, autenticazione JWT, caching Redis e strategia sync).

3. Setup della Monorepo su GitHub (`backend/`, `frontend/`, `docker-compose.yml` con PostgreSQL avviato).

## 2. Principi Guida dello Sviluppo

Calibrata per uno **sviluppo individuale (solo developer)** con stack **Python/FastAPI + Web**, la roadmap segue tre regole operative:

1. **Taglio Verticale (Vertical Slices):** Ogni release consegna un flusso completo utilizzabile da un gruppo reale, evitando di sviluppare moduli isolati che restano fermi per mesi.

2. **Validazione del Flusso prima dell'Automazione:** Si verifica prima sul campo che la combinazione *Budget Privato + Votazione + Split* funzioni con inserimento manuale, introducendo parser automatici e API esterne solo nelle release successive.

3. **Isolamento dei Rischi Tecnici:** I nodi più complessi (sincronizzazione Real-Time vs. Offline, blocchi anti-bot sullo scraping dei link, limiti delle API voli/hotel) vengono confinati in milestone dedicate.

## 3. Panoramica delle Milestone

| Fase | Versione | Stato Attuale | Obiettivo Principale | Focus Tecnico | 
| ----- | ----- | :---: | ----- | ----- | 
| **Fase 0** | **Foundations** | 🟡 **In corso (75%)** | Chiudere specifica API/Sistema e avviare il repo | Docs, PostgreSQL DDL, Monorepo GitHub | 
| **Fase 1** | **`v0.1` Core Alpha** | ⬜ Pianificata | Testare il flusso *Budget-First* su un viaggio reale | FastAPI REST, PostgreSQL, UI Web base | 
| **Fase 2** | **`v1.0` MVP Pubblico** | ⬜ Pianificata | Esperienza collaborativa completa per gruppi | Link Importer, Multi-valuta, Mappa, WebSocket | 
| **Fase 3** | **`v1.5` Ricerca & PWA** | ⬜ Pianificata | Ricerca offerte interna e affidabilità in viaggio | API Voli/Hotel, Redis, PWA Offline, Vault PDF | 
| **Fase 4** | **`v2.0` Scala & AI** | ⬜ Pianificata | Automazione avanzata e monetizzazione | Price Alert, OCR scontrini, Routing, Export | 

## 4. Dettaglio Operativo delle Fasi

### Fase 0: Fondamenta, Architettura & Setup Repo *(Attuale)*

*Obiettivo: azzerare le ambiguità tecniche prima di avviare lo sviluppo del backend e del frontend.*

* **Deliverable residui:**

  * Definizione delle rotte REST e degli schemi di richiesta/risposta (`api-endpoints.md`).

  * Definizione dell'architettura di sistema (`system-design.md`).

  * Creazione della struttura Monorepo su GitHub con ambiente locale containerizzato (PostgreSQL pronto con le tabelle già progettate).

* **Criterio di chiusura:** Database avviato in locale con migrazioni iniziali applicate e contratto API pronto per essere implementato.

### Fase 1: `v0.1` — Core Alpha *(Il Cuore Budget-First)*

*Obiettivo: avere una web app funzionante da testare in un weekend vero con 3–5 amici, sfruttando direttamente lo schema database già progettato.*

* **Incluso:**

  * **Workspace & Accesso:** Registrazione/Login (JWT con refresh token in cookie `HttpOnly`, rotazione e logout), creazione viaggio, link invito con scadenza e rigenerazione, stato partecipazione (`CONFIRMED` / `MAYBE`).

  * **Budget Privato & Semaforo:** Impostazione `personal_budget_limit` invisibile agli altri e calcolo del semaforo di sostenibilità (*Verde / Giallo / Rosso*).

  * **Lavagna Proposte & Voti:** Inserimento **manuale** di proposte (`trip_items`), votazione semplice (`APPROVE / NEUTRAL / OPPOSE`) e promozione nell'itinerario da parte dell'`ADMIN`.

  * **Itinerario Base:** Vista giornaliera cronologica (senza mappa) e pulsante *"Non partecipo"* (`item_participants`) sulle attività facoltative.

  * **Contabilità & Pareggio:** Registro spese nella **sola valuta base**, collegamento a tappe pianificate (inclusi acconti parziali), 4 modalità di split, *Penny Allocation* e algoritmo **Min-Cash-Flow** (`settlements`).

  * **Storico Attività:** `audit_logs` immutabile scritto in transazione su spese, rimborsi, conferme, membri e viaggio, consultabile dal gruppo. Scritture contabili protette da `Idempotency-Key` contro i doppi invii.

* **Escluso di proposito:** WebSocket (si usa polling/refresh), multi-valuta, mappa interattiva, Link Importer automatico, modalità offline, modalità di governance (`GUIDED` / `HORIZONTAL`), slot di alternative mutuamente esclusive.

* **Criterio di uscita (Definition of Done):** Un gruppo reale completa l'organizzazione e il consuntivo di un viaggio breve con quadratura contabile esatta (`SUM(saldi) == 0.00`).

### Fase 2: `v1.0` — MVP Pubblico *(Collaborazione Real-Time & Multi-Valuta)*

*Obiettivo: introdurre gli strumenti che riducono il lavoro manuale e rendono il workspace competitivo rispetto a Wanderlog + Splitwise.*

* **Incluso:**

  * **Smart Link Importer:** Estrazione automatica di titolo, immagine e prezzo da URL esterni (via metadati OpenGraph/JSON-LD) con popup di fallback manuale a 1 clic per i portali protetti da anti-bot.

  * **Multi-Valuta Completa:** Aggiornamento giornaliero dei tassi (`exchange_rates`) per i preventivi, congelamento del cambio al momento della spesa reale (`exchange_rate_frozen`) e *override* dell'addebito bancario.

  * **Mappa Interattiva (Mapbox):** Pin colorati per giornata sincronizzati con la timeline dell'itinerario.

  * **Sincronizzazione Real-Time (WebSocket):** Aggiornamento istantaneo di voti, spostamenti di tappe, semaforo budget e nuove spese tra tutti i membri connessi.

  * **Governance & Slot Alternativi:** Modalità `GUIDED` / `HORIZONTAL` per la conferma delle proposte e raggruppamento in `proposal_slots` con archiviazione automatica delle alternative.

  * **Trasparenza & Casi Limite:** Commenti per singola proposta, gestione cambio date (*Tappe da riprogrammare*) e stato *Ritirato con saldo aperto*.

* **Criterio di uscita:** Sessioni simultanee desktop/mobile sincronizzate senza ricaricamento pagina e gestione completa dei viaggi extra-UE in valuta estera.

### Fase 3: `v1.5` — Ricerca Integrata & Modalità Viaggio *(PWA)*

*Obiettivo: portare la ricerca delle offerte migliori dentro l'app e garantire l'operatività su smartphone anche senza connessione dati.*

* **Incluso:**

  * **Motore Ricerca Voli e Alloggi:** Integrazione API aggregatrici (es. Amadeus/Kiwi per voli, partner alloggi) con caching su **Redis** e filtro automatico *"In-Budget"*.

  * **Simulatore di Scenario ("What-if"):** Confronto rapido tra combinazioni diverse di proposte (es. *Volo A + Hotel B* vs *Volo C + Airbnb D*) sul budget residuo.

  * **PWA & Offline-First (*Append-Only*):** Consultazione offline dell'itinerario e inserimento offline di **nuove spese** salvate in coda locale e sincronizzate al ritorno della rete (modifica/eliminazione disabilitate offline per evitare conflitti di merge).

  * **Vault Documenti:** Allegato PDF/QR Code (carte d'imbarco, voucher) alle tappe, accessibile offline.

* **Criterio di uscita:** Inserimento di spese in modalità aereo con sincronizzazione automatica senza duplicati e riduzione delle chiamate API esterne tramite cache Redis.

### Fase 4: `v2.0` — Automazione Avanzata & Monetizzazione

*Obiettivo: automatizzare le operazioni ripetitive e attivare i modelli di sostenibilità economica.*

* **Incluso:**

  * **Price Drop Alert Collettivi:** Monitoraggio periodico dei prezzi sulle proposte salvate con notifica al gruppo in caso di ribasso.

  * **Scansione Scontrini (OCR / AI):** Acquisizione foto dello scontrino per estrarre le singole voci e assegnarle ai partecipanti.

  * **Logistica Mappa Avanzata:** Calcolo automatico tempi di spostamento tra tappe consecutive e segnalazione di sovrapposizioni orarie irrealistiche.

  * **Export & Integrazioni:** Esportazione itinerario in PDF, sincronizzazione con Google/Apple Calendar e link affiliati nei risultati di ricerca.

## 5. Matrice Rischi Tecnici e Mitigazioni

| Rischio | Fase | Strategia di Mitigazione | 
| ----- | :---: | ----- | 
| **Dispersione prima del lancio** (troppo tempo su feature secondarie) | `v0.1` | Blocco rigido delle feature `v1.0+` finché il ciclo `v0.1` non è testato su un viaggio reale. | 
| **Blocchi anti-bot sui portali di prenotazione** (Booking, Ryanair, Airbnb) | `v1.0` | Parsing leggero lato server con fallback manuale immediato se il prezzo non è estraibile. | 
| **Conflitti di sincronizzazione Offline vs. Real-Time** | `v1.5` | Regola *Append-Only* offline: senza rete si creano solo nuove spese con UUID generato dal client (idempotenza), bloccando modifiche su record esistenti. | 
| **Esaurimento quote gratuite API Voli/Mappe** | `v1.5` | Cache su Redis (15–30 minuti per ricerca/tratta) e rate limiting per utente. | 