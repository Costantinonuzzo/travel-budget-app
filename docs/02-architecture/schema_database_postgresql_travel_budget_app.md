# Schema Database PostgreSQL

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `02-architecture`

**Versione:** 1.2 — rev. 13/12/2026: `CITEXT` per le email, scadenza inviti, tabelle `refresh_tokens` e `idempotency_keys`, governance e slot spostati in `v1.0`. v1.2: colonna `expenses.is_deposit` e spese create dalla migrazione Alembic `0004`

**Riferimenti:** `PRD_Travel_Budget_App.md`, `business-rules.md`

## 1. Scelte Architetturali Fondamentali

* **Precisione Monetaria (`NUMERIC`, mai `FLOAT`):** Tutti gli importi utilizzano `NUMERIC(12, 2)` e i tassi di cambio `NUMERIC(14, 6)` per evitare errori di arrotondamento in virgola mobile.
* **Tabella Unificata `trip_items`:** Proposte in lavagna, tappe confermate nell'itinerario e tappe da riprogrammare condividono la stessa tabella variando lo stato (`status`), evitando duplicazioni e perdite di dati (voti, commenti, allegati).
* **Separazione `expenses` / `expense_payers` / `expense_splits`:** Modellare i paganti in una tabella dedicata permette di gestire nativamente sia pagamenti singoli sia pagamenti multipli (es. conto pagato su più carte).
* **Tracciabilità e Soft Delete:** Le spese adottano *soft delete* (`deleted_at`) abbinato a una tabella `audit_logs` immutabile con payload `JSONB` (stato precedente e successivo).
* **Email Case-Insensitive (`CITEXT`):** `users.email` usa il tipo `CITEXT`, quindi `Mario@x.it` e `mario@x.it` sono la stessa email sia per il vincolo `UNIQUE` sia nelle ricerche di login. Il backend salva comunque l'email in minuscolo e senza spazi.
* **Sessioni Revocabili:** I refresh token non sono salvati in chiaro: la tabella `refresh_tokens` conserva solo l'hash SHA-256, la famiglia di rotazione e lo stato di revoca, per supportare logout, logout da tutti i dispositivi e rilevamento del riuso.
* **Audit Log dalla `v0.1`:** `audit_logs` è attiva fin dalla prima release, scritta nella stessa transazione di ogni operazione su spese, rimborsi, conferme, membri e viaggio.
* **Vincoli `CHECK` su `VARCHAR`:** Preferiti ai tipi `ENUM` nativi di PostgreSQL per semplificare le future migrazioni con Alembic/SQLAlchemy senza blocchi di schema.

## 2. Panoramica dei Domini e Relazioni

```text
users ──< trip_members >── trips
  ├──< refresh_tokens        ├──< trip_items
                             │                          ├──< item_votes
                             │                          ├──< item_comments
                             │                          ├──< item_participants
                             │                          └──< item_documents
                             ├──< expenses (linked_item_id -> trip_items)
                             │       ├──< expense_payers
                             │       └──< expense_splits
                             ├──< settlements
                             └──< audit_logs

idempotency_keys (per utente, TTL 7 giorni)
exchange_rates (tabella globale tassi giornalieri)

(v1.0: proposal_slots ──< trip_items, trips.governance_mode — vedi sezione 5)
```

## 3. Invarianti e Regole di Calcolo

1. **Quadratura Obbligatoria in Transazione:** Ogni `INSERT` o `UPDATE` su `expenses` deve avvenire in una singola transazione SQL verificando che:
   $$\sum \text{expense\_payers.amount\_paid\_base} = \sum \text{expense\_splits.amount\_owed\_base} = \text{expenses.amount\_base}$$
2. **Calcolo Acconti (Anti-Doppio Conteggio):** Per ogni `trip_item` confermato, il residuo ancora in **Pianificato ($P$)** è:
   $$\max\left(0,\ \text{CostoStimatoBase} - \sum_{\text{spese collegate attive}} \text{amount\_base}\right)$$
3. **Invariante dei Saldi Netti:** Per ogni viaggio vale sempre:
   $$\sum_{i=1}^{N} \text{Saldo}_i = 0,00$$
4. **Privacy del Budget:** Il campo `trip_members.personal_budget_limit` non deve mai essere restituito nelle risposte API ad altri utenti se `trips.budget_visibility = 'PRIVATE'`, né essere scritto in `audit_logs`.
5. **Validità Invito:** Un `invite_code` è accettato solo se `now() < trips.invite_expires_at`. Rigenerare il codice sostituisce `invite_code` e `invite_expires_at` nella stessa riga, invalidando subito il codice precedente.

## 4. Script SQL DDL (PostgreSQL 15+)

```sql
-- Estensioni: generazione UUID ed email case-insensitive
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "citext";

-- ============================================================================
-- DOMINIO A: UTENTI, SESSIONI, VIAGGI E MEMBRI
-- ============================================================================

CREATE TABLE users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email               CITEXT NOT NULL UNIQUE CHECK (char_length(email) <= 255),
    display_name        VARCHAR(100) NOT NULL,
    password_hash       TEXT,
    preferred_currency  CHAR(3) NOT NULL DEFAULT 'EUR',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Refresh token opachi: in DB solo l'hash. Rotazione a ogni /auth/refresh.
-- family_id raggruppa i token nati dallo stesso login: se un token già revocato
-- viene riusato, si revoca l'intera famiglia (sospetto furto).
CREATE TABLE refresh_tokens (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    family_id       UUID NOT NULL,
    token_hash      CHAR(64) NOT NULL UNIQUE,          -- SHA-256 esadecimale
    expires_at      TIMESTAMPTZ NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at      TIMESTAMPTZ,
    replaced_by     UUID REFERENCES refresh_tokens(id) ON DELETE SET NULL,
    user_agent      VARCHAR(255)
);

CREATE TABLE trips (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title               VARCHAR(150) NOT NULL,
    destination         VARCHAR(150),
    start_date          DATE,
    end_date            DATE,
    base_currency       CHAR(3) NOT NULL DEFAULT 'EUR',
    budget_visibility   VARCHAR(20) NOT NULL DEFAULT 'PRIVATE'
                        CHECK (budget_visibility IN ('PRIVATE', 'PUBLIC')),
    status              VARCHAR(20) NOT NULL DEFAULT 'PLANNING'
                        CHECK (status IN ('PLANNING', 'ACTIVE', 'COMPLETED', 'ARCHIVED')),
    invite_code         VARCHAR(32) NOT NULL UNIQUE,      -- casuale, almeno 128 bit (base64url)
    invite_expires_at   TIMESTAMPTZ NOT NULL DEFAULT (now() + INTERVAL '14 days'),
    created_by          UUID NOT NULL REFERENCES users(id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE TABLE trip_members (
    trip_id                 UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    user_id                 UUID NOT NULL REFERENCES users(id),
    role                    VARCHAR(20) NOT NULL DEFAULT 'EDITOR'
                            CHECK (role IN ('ADMIN', 'EDITOR', 'VIEWER')),
    participation_status    VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED'
                            CHECK (participation_status IN (
                                'CONFIRMED', 'MAYBE', 'WITHDRAWN_OPEN_BALANCE', 'LEFT'
                            )),
    personal_budget_limit   NUMERIC(12, 2) CHECK (personal_budget_limit >= 0),
    penny_allocation_count  INTEGER NOT NULL DEFAULT 0 CHECK (penny_allocation_count >= 0),
    joined_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (trip_id, user_id)
);

-- ============================================================================
-- DOMINIO B: PROPOSTE, VOTAZIONI E ITINERARIO
-- ============================================================================

CREATE TABLE trip_items (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id                 UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    created_by              UUID NOT NULL REFERENCES users(id),
    title                   VARCHAR(200) NOT NULL,
    category                VARCHAR(30) NOT NULL
                            CHECK (category IN ('TRANSPORT', 'ACCOMMODATION', 'ACTIVITY', 'FOOD', 'OTHER')),
    status                  VARCHAR(30) NOT NULL DEFAULT 'PROPOSAL'
                            CHECK (status IN (
                                'PROPOSAL', 'CONFIRMED', 'NEEDS_RESCHEDULE'
                            )),
    pricing_mode            VARCHAR(20) NOT NULL DEFAULT 'TOTAL_SHARED'
                            CHECK (pricing_mode IN ('TOTAL_SHARED', 'FIXED_PER_PERSON')),
    estimated_cost_original NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (estimated_cost_original >= 0),
    original_currency       CHAR(3) NOT NULL,
    external_url            TEXT,
    image_url               TEXT,
    location_name           VARCHAR(200),
    latitude                DECIMAL(9, 6),
    longitude               DECIMAL(9, 6),
    is_multi_day            BOOLEAN NOT NULL DEFAULT false,
    start_datetime          TIMESTAMPTZ,
    end_datetime            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_datetime IS NULL OR start_datetime IS NULL OR end_datetime >= start_datetime),
    CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);
-- start_datetime / end_datetime: ora "da orologio" della destinazione salvata come UTC
-- nominale (la cena delle 20:30 a Lisbona è 20:30Z). Il giorno della tappa è la data UTC.
-- pricing_mode ha un default solo lato database: l'API lo richiede sempre in creazione.

CREATE TABLE item_votes (
    item_id     UUID NOT NULL REFERENCES trip_items(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES users(id),
    vote        VARCHAR(20) NOT NULL CHECK (vote IN ('APPROVE', 'NEUTRAL', 'OPPOSE')),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (item_id, user_id)
);

-- Predisposizione Commenti (Release v1.0): non ancora creata, la migrazione 0003 della
-- v0.1 crea solo trip_items, item_votes e item_participants
CREATE TABLE item_comments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id     UUID NOT NULL REFERENCES trip_items(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES users(id),
    body        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Di default ogni membro confermato partecipa: si salva una riga solo quando qualcuno
-- cambia la propria scelta sulla scheda.
CREATE TABLE item_participants (
    item_id             UUID NOT NULL REFERENCES trip_items(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES users(id),
    is_participating    BOOLEAN NOT NULL DEFAULT true,
    PRIMARY KEY (item_id, user_id)
);

-- Predisposizione Vault Documenti (Release v1.5): non ancora creata
CREATE TABLE item_documents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id     UUID NOT NULL REFERENCES trip_items(id) ON DELETE CASCADE,
    uploaded_by UUID NOT NULL REFERENCES users(id),
    file_name   VARCHAR(255) NOT NULL,
    storage_key TEXT NOT NULL,
    mime_type   VARCHAR(100) NOT NULL,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================================
-- DOMINIO C: SPESE REALI, MULTI-VALUTA E PAREGGIO CONTI
-- ============================================================================

CREATE TABLE expenses (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id                 UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    linked_item_id          UUID REFERENCES trip_items(id) ON DELETE SET NULL,
    -- Con una tappa collegata: true = acconto (il resto stimato resta in P),
    -- false = pagamento completo (la tappa esce da P). Senza tappa è sempre false.
    is_deposit              BOOLEAN NOT NULL DEFAULT false,
    description             VARCHAR(200) NOT NULL,
    category                VARCHAR(30) NOT NULL
                            CHECK (category IN ('TRANSPORT', 'ACCOMMODATION', 'ACTIVITY', 'FOOD', 'OTHER')),
    expense_date            TIMESTAMPTZ NOT NULL,
    amount_original         NUMERIC(12, 2) NOT NULL CHECK (amount_original > 0),
    currency_original       CHAR(3) NOT NULL,
    exchange_rate_frozen    NUMERIC(14, 6) NOT NULL CHECK (exchange_rate_frozen > 0),
    amount_base             NUMERIC(12, 2) NOT NULL CHECK (amount_base > 0),
    is_bank_override        BOOLEAN NOT NULL DEFAULT false,
    split_mode              VARCHAR(20) NOT NULL
                            CHECK (split_mode IN ('EQUAL', 'SELECTIVE', 'PERCENTAGE', 'EXACT')),
    created_by              UUID NOT NULL REFERENCES users(id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at              TIMESTAMPTZ
);

CREATE TABLE expense_payers (
    expense_id          UUID NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES users(id),
    amount_paid_base    NUMERIC(12, 2) NOT NULL CHECK (amount_paid_base > 0),
    PRIMARY KEY (expense_id, user_id)
);

CREATE TABLE expense_splits (
    expense_id          UUID NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES users(id),
    amount_owed_base    NUMERIC(12, 2) NOT NULL CHECK (amount_owed_base >= 0),
    share_value         NUMERIC(10, 4),  -- percentuale con split PERCENTAGE, altrimenti NULL
    PRIMARY KEY (expense_id, user_id)
);
-- Implementazione v0.1 (migrazione 0004): expenses, expense_payers, expense_splits e
-- idempotency_keys. settlements arriverà con il taglio dei saldi.

CREATE TABLE settlements (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id     UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    payer_id    UUID NOT NULL REFERENCES users(id),
    receiver_id UUID NOT NULL REFERENCES users(id),
    amount_base NUMERIC(12, 2) NOT NULL CHECK (amount_base > 0),
    note        VARCHAR(200),
    settled_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by  UUID NOT NULL REFERENCES users(id),
    CHECK (payer_id <> receiver_id)
);

-- ============================================================================
-- DOMINIO D: TASSI DI CAMBIO, AUDIT LOG E IDEMPOTENZA
-- ============================================================================

CREATE TABLE exchange_rates (
    base_currency   CHAR(3) NOT NULL,
    target_currency CHAR(3) NOT NULL,
    rate            NUMERIC(14, 6) NOT NULL CHECK (rate > 0),
    fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (base_currency, target_currency)
);

CREATE TABLE audit_logs (
    id          BIGSERIAL PRIMARY KEY,
    trip_id     UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    actor_id    UUID NOT NULL REFERENCES users(id),
    entity_type VARCHAR(30) NOT NULL
                CHECK (entity_type IN ('EXPENSE', 'SETTLEMENT', 'ITEM', 'MEMBER', 'TRIP')),
    entity_id   UUID NOT NULL,
    action      VARCHAR(20) NOT NULL
                CHECK (action IN ('CREATE', 'UPDATE', 'DELETE')),
    old_values  JSONB,
    new_values  JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Idempotenza delle scritture contabili (POST expenses / settlements).
-- request_hash = SHA-256 del body normalizzato: stessa chiave + hash diverso => 409.
CREATE TABLE idempotency_keys (
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    idempotency_key UUID NOT NULL,
    endpoint        VARCHAR(100) NOT NULL,
    request_hash    CHAR(64) NOT NULL,
    response_status SMALLINT NOT NULL,
    response_body   JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL DEFAULT (now() + INTERVAL '7 days'),
    PRIMARY KEY (user_id, idempotency_key)
);

-- ============================================================================
-- INDICI PRIORITARI
-- ============================================================================

-- Caricamento rapido lavagna proposte vs itinerario confermato
CREATE INDEX idx_trip_items_trip_status ON trip_items(trip_id, status);

-- Query di bilancio e calcolo acconti sulle sole spese attive
CREATE INDEX idx_expenses_trip_active ON expenses(trip_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_expenses_linked_item ON expenses(linked_item_id) WHERE linked_item_id IS NOT NULL AND deleted_at IS NULL;

-- Consultazione rapida saldi e storico attività
CREATE INDEX idx_settlements_trip ON settlements(trip_id);
-- Storico per viaggio dal più recente, con paginazione a cursore su id (?before=<id>)
CREATE INDEX idx_audit_logs_trip_id ON audit_logs(trip_id, id);

-- "I miei viaggi": la PK di trip_members parte da trip_id, serve l'indice per utente
CREATE INDEX idx_trip_members_user ON trip_members(user_id);

-- Sessioni attive per utente e pulizia periodica dei token scaduti
CREATE INDEX idx_refresh_tokens_user_active ON refresh_tokens(user_id) WHERE revoked_at IS NULL;
CREATE INDEX idx_refresh_tokens_family ON refresh_tokens(family_id);
CREATE INDEX idx_refresh_tokens_expires ON refresh_tokens(expires_at);

-- Pulizia periodica delle chiavi di idempotenza scadute
CREATE INDEX idx_idempotency_keys_expires ON idempotency_keys(expires_at);
```

Un job giornaliero (in `v0.1` basta un comando schedulato o un task all'avvio) elimina le righe di `refresh_tokens` e `idempotency_keys` con `expires_at < now()`. Nel frattempo ogni nuova chiave di idempotenza cancella quelle scadute dello stesso utente, e una chiave scaduta riusata viene trattata come nuova.

**Note di implementazione delle spese (`v0.1`):**
* `trip_members.penny_allocation_count` si legge e si aggiorna con `SELECT ... FOR UPDATE` sulle righe dei membri del viaggio in ordine di `user_id`, così due spese registrate insieme non assegnano due volte lo stesso centesimo e non si bloccano a vicenda.
* Due richieste con la stessa `Idempotency-Key` si mettono in fila con `pg_advisory_xact_lock` su un hash di utente e chiave: la seconda trova la risposta salvata dalla prima.
* L'eliminazione di una spesa è logica (`deleted_at`): saldi, budget e tappe pagate considerano solo le spese con `deleted_at IS NULL`. Un viaggio con spese attive non si può eliminare.

## 5. Estensioni previste per `v1.0` (migrazione Alembic dedicata)

Governance e slot alternativi sono rinviati alla `v1.0` per alleggerire la prima release. La migrazione che li introduce è additiva e non tocca i dati esistenti:

```sql
-- Modalità di governance del viaggio
ALTER TABLE trips
    ADD COLUMN governance_mode VARCHAR(20) NOT NULL DEFAULT 'GUIDED'
    CHECK (governance_mode IN ('GUIDED', 'HORIZONTAL'));

-- Slot di proposte mutuamente esclusive
CREATE TABLE proposal_slots (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id     UUID NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    title       VARCHAR(120) NOT NULL,
    category    VARCHAR(30) NOT NULL
                CHECK (category IN ('TRANSPORT', 'ACCOMMODATION', 'ACTIVITY', 'FOOD', 'OTHER')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE trip_items
    ADD COLUMN slot_id UUID REFERENCES proposal_slots(id) ON DELETE SET NULL;

-- Nuovo stato per le alternative scartate (il nome del vincolo va verificato
-- con \d trip_items o fissato esplicitamente nella migrazione v0.1)
ALTER TABLE trip_items DROP CONSTRAINT trip_items_status_check;
ALTER TABLE trip_items ADD CONSTRAINT trip_items_status_check
    CHECK (status IN ('PROPOSAL', 'CONFIRMED', 'ARCHIVED_ALTERNATIVE', 'NEEDS_RESCHEDULE'));

CREATE INDEX idx_trip_items_slot ON trip_items(slot_id) WHERE slot_id IS NOT NULL;
```