# Travel Budget App

Workspace collaborativo *Budget-First* per viaggi di gruppo: proposte e voti, budget privati con semaforo di sostenibilità, divisione spese e semplificazione debiti (*Min-Cash-Flow*).

La progettazione completa è in [`docs/`](docs/): PRD, regole di business, user flow, schema DB, API, system design e roadmap.

## Struttura

```text
travel-budget-app/
├── docs/                    # Prodotto (01-product) e architettura (02-architecture)
├── backend/                 # FastAPI + SQLAlchemy 2 async + Alembic + PostgreSQL (gestito con uv)
├── frontend/                # React 19 + Vite + TypeScript + Tailwind 4 + TanStack Query
├── docker/postgres/init/    # Script eseguiti al primo avvio di Postgres (crea il DB di test)
├── docker-compose.yml       # PostgreSQL 16 per lo sviluppo locale
└── .github/                 # CI (lint, tipi, test, build) e Dependabot
```

## Prerequisiti

- **Docker Desktop** (per PostgreSQL)
- **uv** per Python: su Windows `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. uv scarica da solo Python 3.12+ se serve.
- **Node.js 22.12 o superiore** (consigliato 24 LTS)

## Avvio in locale

### 1. Database

```bash
docker compose up -d
docker compose ps        # travel_budget_db deve risultare "healthy"
```

Al primo avvio viene creato anche il database `travel_budget_test` usato dai test.
Se il volume esisteva già da prima (vecchia versione del progetto), crealo una volta a mano:

```bash
docker compose exec db createdb -U travel_app travel_budget_test
```

### 2. Backend

```bash
cd backend
cp .env.example .env              # su Windows PowerShell: Copy-Item .env.example .env
uv sync                           # crea .venv e installa le versioni esatte di uv.lock
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

- Documentazione API interattiva: <http://localhost:8000/docs> (disattivata in produzione)
- Health check: <http://localhost:8000/health/live> e <http://localhost:8000/health/ready>

### 3. Frontend

```bash
cd frontend
cp .env.example .env
npm ci                            # installa le versioni esatte di package-lock.json
npm run dev
```

Apri <http://localhost:5173>: crea un account, crea un viaggio e copia il link di invito. Aprendolo in un'altra finestra in incognito puoi registrare un secondo utente ed entrare nel viaggio. Se ricarichi la pagina resti dentro (la sessione si ripristina dal cookie). La riga in fondo all'elenco viaggi verifica il collegamento frontend → API → database.
In sviluppo Vite inoltra `/api` e `/health` al backend, quindi browser e API condividono la stessa origine (cookie e CORS semplici).

## Controlli di qualità

Gli stessi comandi girano in CI a ogni push e pull request.

| Dove | Comando | Cosa fa |
| --- | --- | --- |
| backend | `uv run ruff check .` | Lint (incluse regole di sicurezza Bandit) |
| backend | `uv run ruff format .` | Formattazione |
| backend | `uv run mypy` | Controllo tipi in modalità strict |
| backend | `uv run pytest` | Test (richiede il DB `travel_budget_test` attivo) |
| backend | `uv run alembic check` | Verifica che le migrazioni siano allineate ai modelli |
| frontend | `npm run lint` | ESLint con regole type-aware |
| frontend | `npm run typecheck` | TypeScript strict |
| frontend | `npm test` | Vitest + Testing Library |
| frontend | `npm run build` | Build di produzione |

## Note su sicurezza e configurazione

- Con `APP_ENV=production` il backend **si rifiuta di partire** se trova il segreto JWT di sviluppo, la password DB di sviluppo, `DEBUG=true`, `COOKIE_SECURE=false` o origini CORS non `https://`.
- L'access token JWT resta solo in memoria nel browser; il refresh token vive solo in un cookie `HttpOnly` (vedi `docs/02-architecture/system_design_travel_budget_app.md` §3).
- Gli endpoint a cookie (`/auth/refresh`, `/auth/logout`, `/auth/logout-all`) accettano solo richieste con `Origin` presente in `CORS_ORIGINS` (in sviluppo `localhost` e `127.0.0.1` valgono come lo stesso indirizzo). Se apri il frontend da un altro indirizzo, aggiungilo lì.
- `login`, `register` e `refresh` hanno limiti di frequenza in memoria (`429` con `Retry-After`). In produzione dietro un reverse proxy avvia uvicorn con `--proxy-headers --forwarded-allow-ips=<ip del proxy>`, altrimenti tutti gli utenti sembrano arrivare dallo stesso IP.
- I log del backend sono JSON con `request_id` (header `X-Request-ID`). Non loggare mai password, token o budget personali.
- I test usano esclusivamente un database il cui nome finisce con `_test` e lo azzerano a ogni esecuzione.

## Stato

- **Fase A (fondamenta):** completata.
- **Fase B, taglio 1 (autenticazione):** completato. Tabelle `users` e `refresh_tokens` (prima migrazione), endpoint `register`, `login`, `refresh` con rotazione e rilevamento riuso, `logout`, `logout-all`, `GET`/`PATCH /users/me`; pagine di accesso e registrazione, rotte protette e sessione ripristinata al ricarico.
- **Fase B, taglio 2 (viaggi, inviti e membri):** completato. Tabelle `trips`, `trip_members` e `audit_logs` (seconda migrazione); creazione e modifica dei viaggi, link di invito con scadenza e rigenerazione, anteprima pubblica e ingresso, ruoli con almeno un admin garantito, uscita e rientro, budget personali privati, storico attività. Nel frontend: elenco viaggi, creazione, pagina del viaggio e pagina di invito.
- **Fase B, taglio 3 (proposte, voti e itinerario):** completato. Tabelle `trip_items`, `item_votes` e `item_participants` (terza migrazione); lavagna delle proposte con voti, conferma nell'itinerario riservata all'admin, partecipazione alle singole tappe con quota a testa stimata, tappe da riprogrammare quando cambiano le date del viaggio. Nel frontend: schede Panoramica, Proposte e Itinerario del viaggio.
- **Fase B, taglio 4 (budget e semaforo):** completato. Riepilogo personale con speso, pianificato e residuo per categoria, semaforo di gruppo sul caso peggiore senza esporre i budget altrui, calcolo con o senza gli "in forse", simulazione dell'impatto di una proposta e avviso prima di confermare una proposta che porta al rosso. Lo speso resta a zero fino al taglio delle spese.
- **Fase B, taglio 5 (spese reali):** completato. Tabelle `expenses`, `expense_payers`, `expense_splits` e `idempotency_keys` (quarta migrazione); spese con uno o più paganti, divisione in parti uguali, tra alcuni, a percentuale o a importi esatti con quadratura obbligatoria, centesimo residuo assegnato a rotazione, `Idempotency-Key` contro i doppi invii, acconti e saldi collegati alle tappe senza doppio conteggio nel budget. Chi esce dal viaggio con spese resta nei conti come ritirato con saldo aperto; un viaggio con spese non si elimina. Nel frontend: scheda Spese con form rapido e filtri, «Registra pagamento» dall'itinerario.
- **Prossimo taglio:** saldi netti, rimborsi minimi (*Min-Cash-Flow*) e "Segna come saldato". Poi il filone *Trova, compra e collega* (vedi roadmap).

Vedi [`docs/01-product/roadmap_di_progetto_travel_budget_app.md`](docs/01-product/roadmap_di_progetto_travel_budget_app.md).
