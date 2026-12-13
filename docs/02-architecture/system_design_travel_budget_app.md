# System Design & Architettura di Sistema

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `02-architecture`

**Versione:** 1.0 (Scope `v0.1` + evoluzione `v1.0` / `v1.5`)

**Riferimenti:** `PRD_Travel_Budget_App.md`, `business-rules.md`, `database-schema.md`, `api-endpoints.md`, `roadmap.md`

## 1. Panoramica Architetturale ed Evoluzione

Il sistema adotta un'architettura **Monolite Modulare** (FastAPI + PostgreSQL) abbinata a un frontend Web SPA convertibile in PWA. Questa scelta elimina la complessità operativa dei microservizi in fase di sviluppo individuale, mantenendo confini netti tra i moduli interni per facilitare l'evoluzione incrementale da `v0.1` a `v1.5`.

```text
                       ┌──────────────────────────────────────┐
                       │      Client Web SPA / PWA (v1.5)     │
                       │  UI Responsive • Cache Locale (IDB)  │
                       └──────────────────┬───────────────────┘
                                          │ HTTPS (REST) / WSS (v1.0)
                                          ▼
                       ┌──────────────────────────────────────┐
                       │     Reverse Proxy / TLS Gateway      │
                       └──────────────────┬───────────────────┘
                                          │
                                          ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                     Backend FastAPI (Modular Monolith)                       │
│                                                                              │
│  ┌─────────────┐  ┌───────────────┐  ┌───────────────┐  ┌─────────────────┐  │
│  │ Auth & RBAC │  │ Budget Engine │  │  Expenses &   │  │ Link Importer & │  │
│  │  (JWT/Role) │  │  (Semaphore)  │  │ Min-Cash-Flow │  │  Travel APIs    │  │
│  └──────┬──────┘  └───────┬───────┘  └───────┬───────┘  └────────┬────────┘  │
└─────────┼─────────────────┼──────────────────┼───────────────────┼───────────┘
          │                 │                  │                   │
          ▼                 ▼                  ▼                   ▼
┌───────────────────┐  ┌─────────────────────────┐  ┌──────────────────────────┐
│   PostgreSQL 16   │  │    Redis 7 (v1.0+)      │  │   Esterni (v1.0 / v1.5)  │
│  Source of Truth  │  │ Pub/Sub WS • Rate Limit │  │ S3 Vault • Mapbox • FX   │
│  (ACID / NUMERIC) │  │   Cache API Voli/FX     │  │   Amadeus / Kiwi APIs    │
└───────────────────┘  └─────────────────────────┘  └──────────────────────────┘
```

### 1.1 Attivazione dei Componenti per Milestone

| Componente | `v0.1` (Core Alpha) | `v1.0` (MVP Pubblico) | `v1.5` (Ricerca & PWA) |
| :--- | :---: | :---: | :---: |
| **FastAPI REST + SQLAlchemy Async** | Attivo | Attivo | Attivo |
| **PostgreSQL 16 + Alembic** | Attivo | Attivo | Attivo |
| **Redis (Pub/Sub, Cache, Rate Limit)** | Non necessario | Attivo (WS + FX) | Attivo (+ API Voli/Hotel) |
| **WebSocket Real-Time** | Polling/Refresh | Attivo | Attivo |
| **PWA Service Worker + IndexedDB** | No | No | Attivo (*Append-Only*) |
| **Object Storage S3 (Vault PDF)** | No | No | Attivo (Presigned URL) |

## 2. Architettura Interna del Backend (Layered Architecture)

Per evitare di mescolare logica contabile, query SQL e rotte HTTP, `backend/app/` segue una separazione rigida in 4 livelli:

1. **API Layer (`app/api/`):** Riceve richieste HTTP/WS, valida i payload con **Pydantic v2**, applica le dependency di autenticazione/RBAC e delega al Service Layer. Non contiene mai logica di calcolo o query SQL dirette.
2. **Service Layer (`app/services/`):** Contiene tutte le regole di business e gestisce i confini delle transazioni (*Unit of Work*):
   * `budget_service.py`: calcolo barra tripartita ($S, P, R$), gestione acconti e semaforo di sostenibilità.
   * `expense_service.py`: validazione quadratura, *Penny Allocation*, congelamento cambi e scrittura `audit_logs`.
   * `debt_service.py`: calcolo saldi netti e algoritmo *Min-Cash-Flow*.
   * `link_parser_service.py` (`v1.0`): fetch asincrono sicuro (anti-SSRF) ed estrazione OpenGraph/JSON-LD.
3. **Data Access / Models (`app/models/` & `app/repositories/`):** Modelli **SQLAlchemy 2.0 (async)** con driver `asyncpg`. Tutte le migrazioni dello schema sono versionate tramite **Alembic**.
4. **Core (`app/core/`):** Configurazione via variabili d'ambiente (`pydantic-settings`), hashing password, gestione JWT ed exception handler globale coerente con il formato errore definito in `api-endpoints.md`.

## 3. Autenticazione, RBAC e Privacy-by-Design

### 3.1 Gestione Sessioni (JWT Dual-Token)

* **Password Hashing:** Algoritmo **Argon2id** (via `argon2-cffi` / `pwdlib`), mai plaintext o hash veloci (MD5/SHA).
* **Access Token:** JWT a scadenza breve (**15–30 minuti**), inviato nell'header `Authorization: Bearer <token>`. Mantenuto solo in memoria lato client (mai in `localStorage` per ridurre la superficie di attacco XSS).
* **Refresh Token:** Scadenza lunga (**14 giorni**), stringa opaca casuale (non JWT) consegnata **solo** nel cookie `refresh_token` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/v1/auth`) e mai nel body JSON. Nel database si salva soltanto l'hash SHA-256 (tabella `refresh_tokens`).
  * **Rotazione:** ogni `POST /auth/refresh` revoca il token usato e ne emette uno nuovo della stessa famiglia (`family_id`).
  * **Rilevamento riuso:** se arriva un token già revocato, l'intera famiglia viene revocata e l'utente deve rifare login (indizio di furto del cookie). Eccezione: se il token è stato ruotato da meno di `REFRESH_REUSE_GRACE_SECONDS` (default 20 secondi) la richiesta riceve `401` ma la famiglia resta valida, perché di solito sono due schede che rinnovano nello stesso momento. La riga del token viene letta con `SELECT ... FOR UPDATE`, così due rinnovi simultanei non possono emettere due successori.
  * **Revoca:** `POST /auth/logout` revoca il token corrente; `POST /auth/logout-all` e il cambio password revocano tutti i token dell'utente.
  * **CSRF:** gli endpoint basati su cookie verificano che l'header `Origin` sia tra le origini consentite, oltre alla protezione di `SameSite=Lax`. Solo fuori dalla produzione `localhost` e `127.0.0.1` sono considerati la stessa origine, così il frontend di sviluppo funziona con entrambi gli indirizzi.
  * **Refresh single-flight lato client:** se più richieste ricevono `401` contemporaneamente, il client esegue un solo `POST /auth/refresh` e le altre attendono il suo esito, altrimenti la rotazione invaliderebbe le richieste parallele. Se il rinnovo riceve `401`, il client riprova una sola volta dopo 300 ms (nel frattempo un'altra scheda può aver già aggiornato il cookie); se fallisce ancora chiude la sessione. Un errore di rete non chiude la sessione.
  * **Ripristino al ricarico:** all'avvio dell'app il client chiama `POST /auth/refresh`; finché la risposta non arriva le pagine protette mostrano un caricamento, poi l'utente entra direttamente o viene mandato al login.
* **Claim JWT verificati:** `sub`, `type = "access"`, `exp`, `iat`, `iss` e `aud`. Un token con `type` diverso viene rifiutato.
* **Email:** normalizzata in minuscolo in ingresso e salvata come `CITEXT`, così il vincolo di unicità e il login non distinguono maiuscole e minuscole.
* **Login senza enumerazione:** email inesistente e password errata danno lo stesso `401 INVALID_CREDENTIALS`; con email inesistente il server verifica comunque un hash fittizio, così i tempi di risposta non rivelano quali email sono registrate. Al login riuscito l'hash viene ricalcolato se i parametri Argon2 sono cambiati.
* **Limiti di frequenza:** finestra scorrevole su `login`, `register` e `refresh` (valori nella specifica API §2.1). In `v0.1` i contatori sono in memoria (una sola istanza); in `v1.0` passano su Redis.

### 3.2 Controllo Accessi (RBAC) e Anti-Enumeration

* Ogni rotta sotto `/trips/{trip_id}/...` esegue una FastAPI Dependency (`get_trip_membership`) che verifica l'appartenenza dell'utente al viaggio su `trip_members`.
* **Anti-Enumeration:** Se `trip_id` non esiste **oppure** l'utente autenticato non ne è membro, il server restituisce sempre `404 RESOURCE_NOT_FOUND` (mai `403`), impedendo di scoprire l'esistenza di viaggi altrui tramite UUID.
* **Almeno un admin:** cambi di ruolo e uscite bloccano prima la riga del viaggio (`SELECT ... FOR UPDATE`) e poi contano gli `ADMIN` attivi, così due admin che si tolgono il ruolo a vicenda nello stesso istante non possono lasciare il viaggio senza admin (`409 LAST_ADMIN`).
* **Conferma proposte in `v0.1`:** riservata all'`ADMIN`. Le modalità di governance `GUIDED` / `HORIZONTAL` arrivano in `v1.0`.
* **Link invito:** `invite_code` casuale (almeno 128 bit) con scadenza `invite_expires_at` (default 14 giorni, massimo 30). L'`ADMIN` può rigenerarlo in qualsiasi momento: il codice precedente smette subito di funzionare. Un codice scaduto restituisce `410 INVITE_EXPIRED`.
* **Isolamento del ruolo `VIEWER`:** I `VIEWER` accedono solo a `GET /trips/{id}` e `GET /trips/{id}/items` (filtrati automaticamente su `status = 'CONFIRMED'` e privati dei campi di costo/budget).

### 3.3 Protezione della Privacy del Budget (`personal_budget_limit`)

* **Calcolo Server-Side Esclusivo:** Il semaforo di sostenibilità (*Verde / Giallo / Rosso*) viene sempre calcolato dentro `budget_service.py`. Gli importi `personal_budget_limit` degli altri partecipanti non lasciano mai il server quando `budget_visibility = 'PRIVATE'`.
* **Schemi Pydantic Separati:** Il modello di risposta di `GET /members` forza `personal_budget_limit = None` per ogni record dove `member.user_id != current_user.id` e `trip.budget_visibility == 'PRIVATE'`.
* **Privacy nei Broadcast WebSocket:** Gli eventi real-time non trasportano mai cifre di budget personale; notificano soltanto che lo stato del viaggio è cambiato.

## 4. Integrità Contabile e Gestione della Concorrenza

Per garantire le invarianti definite in `business-rules.md` anche con operazioni simultanee:

1. **Aritmetica Decimale Esatta:** Nessun `float` in tutto il flusso finanziario. Si utilizza `decimal.Decimal` in Python (con `ROUND_DOWN` per i troncamenti del *Penny Allocation*), `NUMERIC(12, 2)` in PostgreSQL e stringhe nei payload JSON.
2. **Transazioni Atomiche (ACID):** Le seguenti operazioni girano sempre in un'unica transazione SQL:
   * Creazione/modifica spesa (`expenses` + `expense_payers` + `expense_splits` + aggiornamento `penny_allocation_count` + inserimento `audit_logs`).
   * Conferma proposta (`UPDATE` item a `CONFIRMED` + `audit_logs`). Dalla `v1.0`, se la proposta appartiene a uno slot, nella stessa transazione le alternative passano a `ARCHIVED_ALTERNATIVE`.
   * Creazione spesa o rimborso con `Idempotency-Key` (scrittura dell'operazione + riga in `idempotency_keys` con la risposta).
   * Cambio date viaggio (`UPDATE trips` + spostamento automatico tappe fuori range a `NEEDS_RESCHEDULE`).
3. **Lock Deterministico sul *Penny Allocation*:** Per evitare race condition su `penny_allocation_count` in caso di spese simultanee, la transazione acquisisce un lock di riga ordinato per `user_id` (`SELECT ... FROM trip_members WHERE trip_id = :tid AND user_id = ANY(:uids) ORDER BY user_id FOR UPDATE`), prevenendo sia race condition sia deadlock.
4. **Audit Log Immutabile in Transazione (attivo dalla `v0.1`):** La scrittura su `audit_logs` avviene nella stessa transazione dell'operazione finanziaria: se il log fallisce, la transazione esegue rollback. Il log è consultabile da `GET /trips/{trip_id}/audit-logs` già in `v0.1`. Non esistono endpoint di modifica o cancellazione per `audit_logs`, e `personal_budget_limit` non viene mai scritto nei payload del log.
5. **Idempotenza delle Scritture Contabili (dalla `v0.1`):** `POST /expenses` e `POST /settlements` accettano `Idempotency-Key`. In `v0.1` protegge da doppi clic e retry di rete; in `v1.5` la stessa tabella `idempotency_keys` serve la coda di sincronizzazione offline.

## 5. Strategia Real-Time (WebSocket — `v1.0`)

In `v0.1` il frontend sincronizza i dati tramite invalidazione cache sulle mutazioni e polling/focus-refetch. In `v1.0` viene attivato il canale WebSocket:

* **Handshake Sicuro (WS Ticket):** Per evitare di esporre il JWT nella query string (visibile nei log di proxy e server), il client richiede via REST un **ticket monouso** (`POST /api/v1/ws/ticket`, valido 30 secondi su Redis) e apre `WSS /api/v1/ws/trips/{trip_id}?ticket=<one_time_ticket>`.
* **Pattern "Event-Driven Cache Invalidation":** I messaggi broadcast sono leggeri e privi di dati sensibili:

```json
{
  "event": "EXPENSE_CREATED",
  "trip_id": "a1b2c3...",
  "actor_id": "u-marco",
  "timestamp": "2026-08-10T20:15:00Z"
}
```

Alla ricezione, il frontend invalida le query impattate (`expenses`, `balances`, `budget/summary`) e richiama gli endpoint REST autenticati per il singolo utente.
* **Scalabilità Multi-Worker (Redis Pub/Sub):** Ogni worker FastAPI si iscrive al canale Redis `ws:trip:{trip_id}`. Al termine di una mutazione REST, l'evento viene pubblicato su Redis e inoltrato a tutti i client connessi su qualsiasi worker.

## 6. Strategia Offline-First "Append-Only" (PWA — `v1.5`)

Per evitare la complessità dei conflitti di merge distribuiti (CRDT) quando un utente è senza connessione:

* **Lettura Offline (Cache Snapshot):** Un Service Worker (Workbox) + **IndexedDB** conservano localmente l'ultima copia autenticata di itinerario confermato, lista spese, saldi e file PDF/QR del Vault salvati per l'uso offline.
* **Scrittura Offline (*Append-Only*):** Quando `navigator.onLine === false`, l'interfaccia consente **esclusivamente l'inserimento di nuove spese** (`POST /expenses`). Modifica/eliminazione spese esistenti, votazioni e conferma tappe restano disabilitate offline.
* **Idempotenza e Sync Queue:**
  1. Ogni spesa creata offline riceve un UUID client (`client_mutation_id`) ed è accodata in IndexedDB in stato `PENDING_SYNC`.
  2. Al ritorno della connessione, la coda invia le richieste in ordine cronologico con header `Idempotency-Key: <client_mutation_id>`.
  3. Il backend verifica la chiave (tabella `idempotency_keys`, già attiva dalla `v0.1`, TTL 7 giorni): se già elaborata, restituisce la risposta originale `200/201` senza duplicare la spesa.
  4. *Cambio valuta offline:* Le spese offline in valuta estera usano l'ultimo tasso locale come stima provvisoria e vengono congelate al tasso della data della spesa al momento del sync (salvo *override bancario* manuale).

## 7. Caching, Link Importer Sicuro e Storage File

### 7.1 Politiche di Caching (Redis — `v1.0` / `v1.5`)

| Dato | Chiave Logica | TTL | Motivazione |
| :--- | :--- | :---: | :--- |
| **Tassi di Cambio** | `fx:{base}:{target}` | 24 ore | Aggiornamento giornaliero schedulato; zero chiamate live durante il caricamento proposte. |
| **Ricerche Voli / Hotel (`v1.5`)** | `search:{type}:{hash_params}` | 15–30 min | Riduce il consumo delle quote API esterne mentre il gruppo confronta opzioni. |
| **Rate Limiting** | `rl:{user_id}:{endpoint}` | 1 min | Protegge endpoint costosi (`parse-url`, `search`, `auth/login`) tramite finestra scorrevole. |

### 7.2 Sicurezza dello Smart Link Importer (`v1.0`)

Poiché il backend scarica URL forniti dagli utenti, `link_parser_service.py` implementa difese contro **SSRF (Server-Side Request Forgery)** e DoS:

* Consentiti solo schemi `http://` e `https://`.
* Risoluzione DNS preventiva con blocco categorico di range IP privati/riservati (`127.0.0.0/8`, `10.0.0.0/8`, `169.254.169.254` metadata cloud, IPv6 loopback/link-local).
* Timeout rigido di connessione/lettura (**4 secondi**), massimo 3 redirect e tetto alla dimensione HTML scaricata (**2 MB**).
* Estrazione in cascata: `JSON-LD (schema.org)` $\rightarrow$ `OpenGraph / meta tags` $\rightarrow$ fallback immediato `price_extracted: false` per attivare il popup manuale lato frontend.

### 7.3 Vault Documenti (`v1.5` — Object Storage S3)

* I file PDF e QR Code (`item_documents`) **non vengono mai salvati in PostgreSQL** né sul disco locale del server applicativo.
* Vengono archiviati in un bucket privato S3-compatibile (MinIO in locale, Cloudflare R2 / AWS S3 in produzione) con limite dimensione (10 MB) e validazione MIME reale (*magic bytes*, solo PDF/PNG/JPEG).
* Upload e download avvengono tramite **Presigned URL** a scadenza breve (**5 minuti**), emesse da FastAPI solo previa verifica di appartenenza al viaggio.

## 8. Ambienti, Migrazioni e Osservabilità

* **Sviluppo Locale:** `docker-compose.yml` nella root della monorepo avvia PostgreSQL 16 (e Redis 7 dalla `v1.0`) con volumi persistenti locali e script di seed per dati di test.
* **Migrazioni DB:** Ogni modifica allo schema passa da **Alembic** (`alembic revision --autogenerate` revisionato manualmente), mai da modifiche manuali in produzione.
* **Endpoint Operativi:**
  * `GET /health/live`: verifica che il processo FastAPI risponda.
  * `GET /health/ready`: verifica la connettività reale verso PostgreSQL (e Redis quando attivo).
* **Logging e Test Automatici (CI GitHub Actions):**
  * Log strutturati in formato JSON con `request_id` univoco, senza mai loggare password, token JWT o `personal_budget_limit`.
  * Suite `pytest` eseguita automaticamente ad ogni push/PR con copertura prioritaria su: formule budget ($S, P, R$), semaforo, *Penny Allocation*, algoritmo *Min-Cash-Flow* e controllo permessi RBAC.