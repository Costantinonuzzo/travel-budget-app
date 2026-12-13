# Specifica API REST & WebSocket

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `02-architecture`

**Versione:** 1.2 (Scope `v0.1` + predisposizione `v1.0`) — rev. 13/12/2026: refresh token in cookie, inviti con scadenza, idempotenza, audit log in `v0.1`, governance e slot rinviati a `v1.0`. v1.2: finestra di tolleranza sul riuso del refresh token, regole password e limiti di frequenza; `GET /trips`, dettagli di viaggi, inviti, membri e storico allineati all'implementazione (Fase B). v1.3: proposte, voti, conferma e partecipazione allineati all'implementazione (§2.4), con la convenzione sugli orari delle tappe. v1.4: budget personale e semaforo allineati all'implementazione (§2.3)

**Riferimenti:** `database-schema.md`, `business-rules.md`, `roadmap.md`

## 1. Convenzioni Generali e Sicurezza

* **Base URL:** `/api/v1`
* **Autenticazione:** Access token JWT nell'header `Authorization: Bearer <access_token>`, restituito nel body JSON e conservato dal client **solo in memoria**. Il refresh token **non compare mai nel body JSON**: viaggia esclusivamente nel cookie `refresh_token` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/api/v1/auth`), con rotazione a ogni rinnovo e revoca lato server (tabella `refresh_tokens`).
* **Protezione CSRF sugli endpoint a cookie:** `POST /auth/refresh`, `/auth/logout` e `/auth/logout-all` accettano la richiesta solo se l'header `Origin` è presente in `CORS_ORIGINS`; in caso contrario rispondono `403 CSRF_ORIGIN_REJECTED`.
* **Idempotenza delle scritture contabili:** `POST /trips/{trip_id}/expenses` e `POST /trips/{trip_id}/settlements` accettano l'header opzionale `Idempotency-Key: <uuid>` (generato dal client a ogni apertura del form). Una richiesta ripetuta con la stessa chiave e lo stesso payload restituisce la risposta originale senza duplicare la scrittura; la stessa chiave con un payload diverso restituisce `409 IDEMPOTENCY_KEY_REUSED`. Le chiavi scadono dopo 7 giorni (tabella `idempotency_keys`).
* **Formato Monetario (Anti-Errori Float):** Tutti gli importi (`NUMERIC(12, 2)`) viaggiano nei payload JSON come **stringhe decimali** (es. `"125.50"`, mai `125.5`) per evitare perdite di precisione in virgola mobile tra Python (`Decimal`) e JavaScript (`number`).
* **Date e Valute:** Date e orari in formato ISO 8601 UTC (`2026-08-10T14:30:00Z`); codici valuta in formato ISO 4217 (`"EUR"`).
* **Orari delle tappe (`start_datetime`, `end_datetime`):** sono l'ora "da orologio" della destinazione salvata come UTC nominale. Una cena alle 20:30 a Lisbona viaggia come `2026-08-11T20:30:00Z` e il client la mostra come 20:30 senza conversioni di fuso, così chi pianifica da un altro paese vede gli stessi orari di chi è già sul posto. Il giorno del viaggio in cui cade una tappa è la sua data UTC. In ingresso l'orario deve avere un fuso esplicito (`Z` o `+02:00`), altrimenti la richiesta risponde `422`. Con il multi-valuta della `v1.0` arriverà anche il fuso della destinazione.
* **Predisposizione Multi-Valuta (`v0.1` $\rightarrow$ `v1.0`):** In `v0.1` i campi valuta usano di default `trips.base_currency` e `exchange_rate_frozen = "1.000000"`, ma il contratto JSON include già i campi originali per evitare *breaking changes* in `v1.0`.

### 1.1 Matrice Permessi (RBAC)

Ogni endpoint protetto verifica l'appartenenza dell'utente al `trip_id` e il ruolo in `trip_members`:

| Livello | Chi può accedere |
| :--- | :--- |
| `PUBLIC` | Chiunque (anche senza token JWT). |
| `AUTH` | Qualsiasi utente autenticato. |
| `COOKIE` | Richiede il cookie `refresh_token` valido (nessun header `Authorization`). |
| `VIEWER+` | `VIEWER`, `EDITOR`, `ADMIN` del viaggio (il `VIEWER` vede solo panoramica viaggio e itinerario confermato; **non** accede a spese, saldi o budget). |
| `PARTICIPANT` | `EDITOR` e `ADMIN` (esclude `VIEWER`). |
| `ADMIN` | Solo `ADMIN` del viaggio. |

*In `v0.1` la conferma delle proposte nell'itinerario è riservata all'`ADMIN`. Il livello `GOVERNANCE` (modalità `GUIDED` / `HORIZONTAL`) arriva in `v1.0`: vedi sezione 4.*

## 2. Rotte REST per Dominio (`v0.1`)

### 2.1 Autenticazione e Profilo

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `POST` | `/auth/register` | `PUBLIC` | Registra un nuovo utente. Restituisce `access_token` e profilo nel body e imposta il cookie `refresh_token`. L'email è confrontata senza distinzione tra maiuscole e minuscole. |
| `POST` | `/auth/login` | `PUBLIC` | Autentica via email/password. Stessa risposta di `register`. |
| `POST` | `/auth/refresh` | `COOKIE` | Legge il cookie `refresh_token`, lo revoca e ne emette uno nuovo (rotazione), restituendo un nuovo `access_token`. Se riceve un token già revocato, revoca l'intera famiglia di sessioni (furto sospetto) e risponde `401 REFRESH_TOKEN_INVALID`. Eccezione: un token ruotato da meno di `REFRESH_REUSE_GRACE_SECONDS` (default 20 s) risponde `401` **senza** revocare la famiglia, perché è quasi sempre una corsa tra due schede aperte. |
| `POST` | `/auth/logout` | `COOKIE` | Revoca il refresh token corrente e cancella il cookie. Risponde `204`. |
| `POST` | `/auth/logout-all` | `AUTH` | Revoca tutti i refresh token dell'utente (logout da tutti i dispositivi) e cancella il cookie. Risponde `204`. |

**Regole di registrazione:** password da 10 a 128 caratteri, senza obblighi di simboli o maiuscole. Vengono rifiutate le password più comuni, quelle composte da un solo carattere ripetuto e quelle uguali all'email o alla sua parte prima della `@` (`422 VALIDATION_ERROR` con il dettaglio sul campo `password`). `display_name` da 1 a 100 caratteri; `preferred_currency` codice ISO 4217 di 3 lettere maiuscole (default `EUR`). Campi non previsti nel body vengono rifiutati.

**Limiti di frequenza (`429 RATE_LIMITED`, header `Retry-After`):**

| Endpoint | Limite |
| :--- | :--- |
| `POST /auth/login` | 10 tentativi ogni 15 minuti per coppia IP + email, 50 ogni 15 minuti per IP |
| `POST /auth/register` | 10 ogni ora per IP |
| `POST /auth/refresh` | 120 ogni 5 minuti per IP |

In `v0.1` i contatori vivono nella memoria del processo (una sola istanza del backend). Con più istanze, in `v1.0`, passano su Redis (vedi system design §7.1).

**Esempio — `POST /api/v1/auth/login` (Response `200`):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": { "id": "u-marco", "email": "marco@example.com", "display_name": "Marco", "preferred_currency": "EUR" }
}
```
```http
Set-Cookie: refresh_token=<opaco>; HttpOnly; Secure; SameSite=Lax; Path=/api/v1/auth; Max-Age=1209600
```

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/users/me` | `AUTH` | Profilo dell'utente corrente. I suoi viaggi si leggono da `GET /trips`. |
| `PATCH` | `/users/me` | `AUTH` | Aggiorna `display_name` o `preferred_currency`. |

### 2.2 Viaggi, Inviti e Membri

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips` | `AUTH` | Viaggi di cui l'utente è membro (esclusi quelli da cui è uscito), dal più recente: titolo, destinazione, date, valuta, numero di partecipanti, il proprio ruolo e il proprio stato. |
| `POST` | `/trips` | `AUTH` | Crea un nuovo viaggio (il creatore diventa `ADMIN` + `CONFIRMED`). Body: `title` (obbligatorio, max 150), `destination`, `start_date`, `end_date`, `base_currency` (default: valuta preferita dell'utente), `budget_visibility` (default `PRIVATE`) e `personal_budget_limit` facoltativo dell'organizzatore. Risponde `201` con lo stesso corpo di `GET /trips/{trip_id}`. |
| `GET` | `/trips/{trip_id}` | `VIEWER+` | Dettagli generali del viaggio (date, valuta, conteggio membri) con `my_role`, `my_participation_status` e `my_personal_budget_limit`. Per l'`ADMIN` include anche `invite: { invite_code, invite_expires_at }`, per gli altri `invite` è `null`. |
| `PATCH` | `/trips/{trip_id}` | `ADMIN` | Modifica titolo, destinazione, date o `budget_visibility` (aggiornamento parziale: `null` svuota destinazione e date). La valuta base non è modificabile. Se le date si accorciano, sposta automaticamente le tappe fuori range in `NEEDS_RESCHEDULE` (dal taglio Proposte). |
| `DELETE` | `/trips/{trip_id}` | `ADMIN` | Elimina il viaggio con membri e storico (`204`). Dal taglio Spese, un viaggio con spese o rimborsi registrati viene archiviato invece che eliminato. |
| `POST` | `/trips/{trip_id}/invite/regenerate` | `ADMIN` | Genera un nuovo `invite_code` (il precedente smette subito di funzionare) con nuova scadenza. Body opzionale: `{ "expires_in_days": 14 }` (da 1 a 30, default 14). |
| `GET` | `/invites/{invite_code}` | `PUBLIC` | Anteprima pubblica in sola lettura del viaggio prima di registrarsi: titolo, destinazione, date, valuta, `organizer_name` e `member_count`. Se la richiesta porta un Bearer valido di un membro, `member_trip_id` contiene l'id del viaggio (il client lo apre direttamente), altrimenti è `null`. Codice inesistente: `404`; codice scaduto: `410 INVITE_EXPIRED`. Massimo 60 richieste ogni 5 minuti per IP, insieme a `join`. |
| `POST` | `/invites/{invite_code}/join` | `AUTH` | Aggiunge l'utente al viaggio come `EDITOR` (impostando subito stato `CONFIRMED`/`MAYBE` e budget opzionale; body facoltativo, default `CONFIRMED`) e risponde `201`. Stessi errori dell'anteprima; se l'utente è già membro risponde `200` senza modifiche. Chi era uscito (`LEFT`) rientra come `EDITOR`. |
| `GET` | `/trips/{trip_id}/members` | `PARTICIPANT` | Lista membri e stati. **Privacy:** `personal_budget_limit` è sempre `null` per gli altri utenti se `budget_visibility = 'PRIVATE'`. |
| `PATCH` | `/trips/{trip_id}/members/me` | `PARTICIPANT` | Aggiorna il proprio `participation_status` (`CONFIRMED`/`MAYBE`) o il proprio `personal_budget_limit`. |
| `PATCH` | `/trips/{trip_id}/members/{user_id}` | `ADMIN` | Cambia il ruolo (`ADMIN`, `EDITOR`, `VIEWER`) di un membro. Il viaggio deve conservare almeno un `ADMIN` attivo: togliere il ruolo all'ultimo risponde `409 LAST_ADMIN`. |
| `POST` | `/trips/{trip_id}/members/me/leave` | `VIEWER+` | Uscita dal viaggio: passa a `LEFT` se saldo = `0.00` e nessuna spesa collegata, altrimenti passa a `WITHDRAWN_OPEN_BALANCE` (restituendo il saldo residuo in `open_balance`). L'ultimo `ADMIN` non può uscire (`409 LAST_ADMIN`): deve prima nominare un altro admin, oppure eliminare il viaggio se è rimasto solo. Anche un `VIEWER` può uscire. |

**Esempio — `POST /api/v1/invites/{invite_code}/join` (Request):**
```json
{
  "participation_status": "CONFIRMED",
  "personal_budget_limit": "850.00"
}
```

### 2.3 Budget Personale e Semaforo di Sostenibilità

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips/{trip_id}/budget/summary` | `PARTICIPANT` | Restituisce la barra tripartita personale ($S$, $P$, $R$), il dettaglio per categoria e il **Semaforo di Gruppo** calcolato lato server senza esporre i budget altrui. |
| `POST` | `/trips/{trip_id}/budget/simulate` | `PARTICIPANT` | Body `{ "item_id": "..." }`. Simula la conferma di una scheda del viaggio (di solito una proposta) e restituisce `my_share`, il riepilogo attuale (`current`) e quello simulato (`simulated`). Non scrive nulla. Scheda inesistente o di un altro viaggio: `404`. |

*Query param opzionale su entrambi:* `?scope=CONFIRMED` (default) oppure `?scope=ALL` (include i membri `MAYBE` nel divisore dei costi condivisi). Un valore diverso risponde `422`.

**Regole di calcolo (`v0.1`):**
* **Viaggiatori:** i membri `CONFIRMED` (e `MAYBE` con `scope=ALL`) con ruolo `EDITOR` o `ADMIN`. I `VIEWER` non dividono costi e non entrano nel semaforo.
* **Pianificato ($P$):** somma delle proprie quote sulle schede `CONFIRMED` e `NEEDS_RESCHEDULE` a cui si partecipa. Le proposte in lavagna non contano: servono solo a `simulate`. Quota: costo diviso tra i viaggiatori che partecipano alla scheda (`TOTAL_SHARED`, arrotondata al centesimo) oppure prezzo fisso (`FIXED_PER_PERSON`). Il divisore include sempre chi guarda: un membro `MAYBE` con `scope=CONFIRMED` vede quanto spenderebbe venendo.
* **Speso ($S$):** proprie quote sulle spese reali. Fino al taglio spese vale `"0.00"`.
* **Residuo ($R$):** `budget_limit - (S + P)`, può essere negativo; `null` (con `utilization_pct`) se non si è indicato un budget. Con budget `0` la percentuale è `null`.
* **Semaforo:** per ogni viaggiatore del perimetro che ha indicato un budget si calcola $(S + P) / \text{budget}$; vince il caso peggiore. `GREEN` fino all'80% compreso, `YELLOW` oltre l'80% e fino al 100%, `RED` oltre il 100%. Se nessuno ha indicato un budget lo stato è `NO_DATA`. `members_in_scope` e `members_with_budget` permettono di mostrare *"Calcolato su X di Y partecipanti"*.
* **Soglia comune:** `common_threshold` (il budget più basso tra i `CONFIRMED`) compare solo se il viaggio ha `budget_visibility = PUBLIC`; con budget privati rivelerebbe la cifra di qualcuno.

**Esempio — `GET /api/v1/trips/{trip_id}/budget/summary?scope=CONFIRMED` (Response `200`):**
```json
{
  "base_currency": "EUR",
  "scope": "CONFIRMED",
  "active_participants_count": 4,
  "confirmed_count": 4,
  "maybe_count": 1,
  "personal": {
    "budget_limit": "850.00",
    "spent": "210.00",
    "planned": "390.00",
    "remaining": "250.00",
    "utilization_pct": 70.59,
    "by_category": {
      "TRANSPORT": { "spent": "110.00", "planned": "0.00" },
      "ACCOMMODATION": { "spent": "100.00", "planned": "250.00" },
      "ACTIVITY": { "spent": "0.00", "planned": "140.00" },
      "FOOD": { "spent": "0.00", "planned": "0.00" },
      "OTHER": { "spent": "0.00", "planned": "0.00" }
    }
  },
  "group_semaphore": {
    "status": "YELLOW",
    "message": "Vicino al limite per almeno un partecipante",
    "members_in_scope": 4,
    "members_with_budget": 3,
    "common_threshold_visible": false,
    "common_threshold": null
  }
}
```

### 2.4 Proposte, Voti e Itinerario

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips/{trip_id}/items` | `VIEWER+` | Schede del viaggio, filtrabili per stato con valori separati da virgola (`?status=PROPOSAL,CONFIRMED,NEEDS_RESCHEDULE`; uno stato sconosciuto risponde `422`). Senza filtro restituisce tutte le schede, dalla più vecchia. *I `VIEWER` ricevono solo l'itinerario (`CONFIRMED` e `NEEDS_RESCHEDULE`) con costi, quote, partecipazione e voti a `null`.* |
| `POST` | `/trips/{trip_id}/items` | `PARTICIPANT` | Crea una proposta nella lavagna (`status = PROPOSAL`). `pricing_mode` è obbligatorio; `estimated_cost_original` vale `"0.00"` se omesso; in `v0.1` `original_currency`, se presente, deve coincidere con la valuta del viaggio (altrimenti `422` sul campo). Risponde `201` con la scheda. |
| `PATCH` | `/trips/{trip_id}/items/{item_id}` | `PARTICIPANT` | Aggiornamento parziale di titolo, categoria, `pricing_mode`, costo stimato, link, luogo, coordinate, `is_multi_day` e orari (`null` svuota i campi facoltativi; lo stato **non** si modifica qui). Le proposte le modifica qualsiasi partecipante; le tappe `CONFIRMED` o `NEEDS_RESCHEDULE` solo l'`ADMIN` (`403 FORBIDDEN_ROLE`), con voce in `audit_logs`. |
| `DELETE` | `/trips/{trip_id}/items/{item_id}` | `PARTICIPANT` | L'`ADMIN` elimina qualsiasi scheda; chi l'ha creata può eliminarla finché è in `PROPOSAL`. Voti e partecipazioni si cancellano a cascata; l'eliminazione di una tappa dell'itinerario finisce in `audit_logs`. Risponde `204`. |
| `PUT` | `/trips/{trip_id}/items/{item_id}/vote` | `PARTICIPANT` | Inserisce o cambia il proprio voto (`APPROVE`, `NEUTRAL`, `OPPOSE`). Solo sulle proposte: altrimenti `409 ITEM_NOT_VOTABLE`. Risponde con la scheda aggiornata. |
| `POST` | `/trips/{trip_id}/items/{item_id}/confirm` | `ADMIN` | Porta la scheda (`PROPOSAL` o `NEEDS_RESCHEDULE`) a `CONFIRMED` e scrive la voce in `audit_logs`. Idempotente se è già confermata. Se l'orario cade fuori dalle date del viaggio risponde `409 ITEM_OUTSIDE_TRIP_DATES`. Risponde con la scheda aggiornata. |
| `PUT` | `/trips/{trip_id}/items/{item_id}/participation` | `PARTICIPANT` | Imposta `is_participating: true/false` sulla singola scheda (di default si partecipa) e risponde con la scheda, con quota e partecipanti ricalcolati. |

**Quota stimata a testa (`share_per_person`):** con `TOTAL_SHARED` è il costo diviso tra i partecipanti alla scheda, arrotondato al centesimo (metà per eccesso); con `FIXED_PER_PERSON` è il prezzo stesso. In `v0.1` i partecipanti (`participants_count`) sono i membri `CONFIRMED` con ruolo `EDITOR` o `ADMIN` che non hanno tolto la partecipazione: restano fuori gli "in forse" e i `VIEWER`, che seguono il viaggio da casa. Se nessuno partecipa la quota è `null`.

**Cambio delle date del viaggio:** dopo un `PATCH /trips/{trip_id}` che modifica `start_date` o `end_date`, le tappe `CONFIRMED` che cadono fuori dalle nuove date passano a `NEEDS_RESCHEDULE` nella stessa transazione, con una voce in `audit_logs` per ciascuna. Nessuna tappa viene eliminata: l'`ADMIN` la sposta (`PATCH`) e la riconferma (`confirm`). Le proposte e le tappe senza orario non cambiano.

**Esempio — `POST /api/v1/trips/{trip_id}/items` (Request):**
```json
{
  "title": "Appartamento Alfama vista fiume",
  "category": "ACCOMMODATION",
  "pricing_mode": "TOTAL_SHARED",
  "estimated_cost_original": "800.00",
  "original_currency": "EUR",
  "external_url": "https://www.airbnb.it/rooms/12345",
  "is_multi_day": true,
  "start_datetime": "2026-08-10T15:00:00Z",
  "end_datetime": "2026-08-14T11:00:00Z"
}
```

`external_url` e `image_url` accettano solo link `http`/`https` (massimo 2000 caratteri): un link `javascript:` cliccabile sarebbe un XSS.

**Esempio — scheda restituita da `GET`, `POST`, `PATCH`, `vote`, `confirm` e `participation`:**
```json
{
  "id": "3d1e9a20-...",
  "title": "Appartamento Alfama vista fiume",
  "category": "ACCOMMODATION",
  "status": "CONFIRMED",
  "pricing_mode": "TOTAL_SHARED",
  "external_url": "https://www.airbnb.it/rooms/12345",
  "image_url": null,
  "location_name": "Alfama",
  "latitude": null,
  "longitude": null,
  "is_multi_day": true,
  "start_datetime": "2026-08-10T15:00:00Z",
  "end_datetime": "2026-08-14T11:00:00Z",
  "created_by": "u-marco",
  "created_by_name": "Marco",
  "created_at": "2026-12-13T10:00:00Z",
  "updated_at": "2026-12-13T10:05:00Z",
  "estimated_cost_original": "800.00",
  "original_currency": "EUR",
  "estimated_cost_base": "800.00",
  "share_per_person": "266.67",
  "participants_count": 3,
  "my_participation": true,
  "votes": { "approve": 2, "neutral": 1, "oppose": 0 },
  "my_vote": "APPROVE"
}
```

*Dopo una conferma il client rilegge `GET /budget/summary`: la risposta di `confirm` resta la scheda. Prima di confermare, il client chiama `simulate` e, se il semaforo simulato è `RED`, chiede un ok esplicito (regole di business §3).*

### 2.5 Spese Reali e Split Contabile

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips/{trip_id}/expenses` | `PARTICIPANT` | Elenco delle spese attive (`deleted_at IS NULL`), filtrabili per categoria, pagante o `linked_item_id`. |
| `POST` | `/trips/{trip_id}/expenses` | `PARTICIPANT` | Registra una spesa reale in transazione atomica (supporta `Idempotency-Key`). Esegue quadratura e *Penny Allocation* lato server per split `EQUAL`, `SELECTIVE` e `PERCENTAGE`. |
| `GET` | `/trips/{trip_id}/expenses/{expense_id}` | `PARTICIPANT` | Dettaglio completo con `payers` e `splits`. |
| `PATCH` | `/trips/{trip_id}/expenses/{expense_id}` | `PARTICIPANT` | Modifica la spesa ricalcolando integralmente `payers` e `splits` in transazione. |
| `DELETE` | `/trips/{trip_id}/expenses/{expense_id}` | `PARTICIPANT` | Esegue *soft delete* (`deleted_at = now()`) e riallinea i saldi e il residuo $P$ se era collegata a un item. |

**Esempio — `POST /api/v1/trips/{trip_id}/expenses` (Acconto pagato su due carte, divisione selettiva tra 3 persone):**
```json
{
  "description": "Acconto Appartamento Alfama",
  "category": "ACCOMMODATION",
  "linked_item_id": "3d1e9a20-...",
  "expense_date": "2026-07-01T18:20:00Z",
  "amount_original": "200.00",
  "currency_original": "EUR",
  "split_mode": "SELECTIVE",
  "payers": [
    { "user_id": "u-marco", "amount_paid_base": "100.00" },
    { "user_id": "u-giulia", "amount_paid_base": "100.00" }
  ],
  "participants": ["u-marco", "u-giulia", "u-luca"]
}
```

**Regole sul payload degli split:**
* `EQUAL`: `participants` può essere omesso (il backend usa tutti i membri `CONFIRMED`).
* `SELECTIVE`: si invia l'array `participants` (il backend divide equamente e applica il *Penny Allocation* deterministico tramite `penny_allocation_count`).
* `PERCENTAGE`: si invia `splits: [{ "user_id": "...", "share_value": "40.00" }, ...]` (somma obbligatoria = `100.00`).
* `EXACT`: si invia `splits: [{ "user_id": "...", "amount_owed_base": "32.50" }, ...]` (somma obbligatoria = `amount_base`).

### 2.6 Bilancio, Min-Cash-Flow e Rimborsi (`settlements`)

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips/{trip_id}/balances` | `PARTICIPANT` | Restituisce i saldi netti di ogni membro (inclusi eventuali `WITHDRAWN_OPEN_BALANCE`) e il piano di rimborsi minimi calcolato con *Min-Cash-Flow*. |
| `GET` | `/trips/{trip_id}/settlements` | `PARTICIPANT` | Storico dei rimborsi già saldati. |
| `POST` | `/trips/{trip_id}/settlements` | `PARTICIPANT` | Registra un rimborso avvenuto (*"Segna come saldato"*). Supporta `Idempotency-Key`. |
| `DELETE` | `/trips/{trip_id}/settlements/{settlement_id}` | `PARTICIPANT` | Annulla un rimborso inserito per errore (solo autore, pagante, ricevente o `ADMIN`). |

**Esempio — `GET /api/v1/trips/{trip_id}/balances` (Response `200`):**
```json
{
  "base_currency": "EUR",
  "invariant_check": "0.00",
  "member_balances": [
    { "user_id": "u-marco", "display_name": "Marco", "net_balance": "33.33", "status": "CONFIRMED" },
    { "user_id": "u-giulia", "display_name": "Giulia", "net_balance": "33.34", "status": "CONFIRMED" },
    { "user_id": "u-luca", "display_name": "Luca", "net_balance": "-66.67", "status": "CONFIRMED" }
  ],
  "suggested_transfers": [
    { "from_user_id": "u-luca", "to_user_id": "u-marco", "amount_base": "33.33" },
    { "from_user_id": "u-luca", "to_user_id": "u-giulia", "amount_base": "33.34" }
  ]
}
```

### 2.7 Storico Attività (Audit Log)

| Metodo | Endpoint | Permessi | Descrizione |
| :--- | :--- | :---: | :--- |
| `GET` | `/trips/{trip_id}/audit-logs` | `PARTICIPANT` | Storico immutabile, dal più recente, di creazioni, modifiche ed eliminazioni su spese, rimborsi, proposte confermate, membri e viaggio. Paginazione a cursore (`?limit=50&before=<id>`, `limit` da 1 a 100), filtro opzionale `?entity_type=EXPENSE`. Risposta: `{ items: [{ id, entity_type, entity_id, action, actor_id, actor_name, old_values, new_values, created_at }], next_before }` (`next_before` è `null` sull'ultima pagina). Non esistono endpoint di modifica o cancellazione. |

**Privacy:** le voci relative a `MEMBER` non riportano mai `personal_budget_limit` nei campi `old_values` / `new_values` (il campo viene omesso in scrittura, e un cambio del solo budget non genera alcuna voce). Le voci `TRIP` di rigenerazione dell'invito registrano la nuova scadenza, mai il codice.

## 3. Formato Standard degli Errori e Codici Applicativi

Tutte le risposte di errore seguono uno schema coerente gestito da un *exception handler* globale in FastAPI:

```json
{
  "error": {
    "code": "SPLIT_SUM_MISMATCH",
    "message": "La somma delle quote (198.00 EUR) non coincide con il totale della spesa (200.00 EUR).",
    "details": { "expected": "200.00", "actual": "198.00" }
  }
}
```

| HTTP | Codice Applicativo | Quando viene restituito |
| :---: | :--- | :--- |
| `401` | `UNAUTHORIZED` | Token JWT mancante, scaduto o non valido. |
| `401` | `INVALID_CREDENTIALS` | Email o password errate (messaggio identico nei due casi). |
| `401` | `REFRESH_TOKEN_INVALID` | Cookie `refresh_token` assente, scaduto, revocato o riutilizzato. |
| `403` | `CSRF_ORIGIN_REJECTED` | Richiesta a un endpoint `COOKIE` con `Origin` non consentito. |
| `403` | `FORBIDDEN_ROLE` | Un `VIEWER` tenta di leggere spese o un `EDITOR` chiama un endpoint riservato ad `ADMIN`. |
| `404` | `RESOURCE_NOT_FOUND` | Viaggio, item o codice invito inesistente (usato anche se l'utente non è membro del viaggio per non esporne l'esistenza). |
| `409` | `EMAIL_ALREADY_REGISTERED` | Registrazione con un'email già presente (confronto senza maiuscole). |
| `409` | `LAST_ADMIN` | Cambio di ruolo o uscita che lascerebbe il viaggio senza `ADMIN` attivi. |
| `409` | `MEMBER_NOT_ACTIVE` | Un membro `WITHDRAWN_OPEN_BALANCE` prova a cambiare stato o budget. |
| `409` | `ITEM_NOT_VOTABLE` | Voto su una scheda che non è più in `PROPOSAL`. |
| `409` | `ITEM_OUTSIDE_TRIP_DATES` | Conferma di una scheda il cui orario cade fuori dalle date del viaggio. |
| `409` | `IDEMPOTENCY_KEY_REUSED` | Stessa `Idempotency-Key` inviata con un payload diverso. |
| `410` | `INVITE_EXPIRED` | Codice invito scaduto: l'`ADMIN` deve rigenerarlo. |
| `409` | `PAYERS_SUM_MISMATCH` | La somma di `expense_payers` differisce da `amount_base`. |
| `409` | `SPLIT_SUM_MISMATCH` | La somma di `expense_splits` (o delle percentuali) non quadra. |
| `409` | `INVALID_SETTLEMENT_SELF` | Tentativo di registrare un rimborso con `payer_id == receiver_id`. |
| `422` | `VALIDATION_ERROR` | Errori di schema Pydantic (es. importi negativi, date invertite, enum errati). |
| `429` | `RATE_LIMITED` | Troppi tentativi su `login`, `register` o `refresh` (header `Retry-After`). |

## 4. Predisposizione per `v1.0` (Non implementati in `v0.1`)

Per garantire un'evoluzione pulita senza cambiare prefissi o strutture dati:

* **Smart Link Importer (`v1.0`):** `POST /api/v1/trips/{trip_id}/items/parse-url` — restituisce un payload precompilato identico a `POST /items` con flag `price_extracted: true/false` per attivare il popup manuale se il portale blocca lo scraping.
* **Commenti (`v1.0`):** `GET/POST /api/v1/trips/{trip_id}/items/{item_id}/comments`.
* **Governance (`v1.0`):** campo `governance_mode` (`GUIDED` / `HORIZONTAL`) modificabile con `PATCH /trips/{trip_id}`; nuovo livello di permesso `GOVERNANCE` (solo `ADMIN` in `GUIDED`, `EDITOR` o `ADMIN` in `HORIZONTAL`) applicato a `confirm` e `DELETE items`; nuovo errore `403 GOVERNANCE_ADMIN_ONLY`.
* **Slot Alternativi (`v1.0`):** `GET/POST /api/v1/trips/{trip_id}/slots`, campo `slot_id` su `POST/PATCH items`; `confirm` sposta le altre proposte dello slot in `ARCHIVED_ALTERNATIVE` e restituisce `archived_alternative_ids`.
* **Canale WebSocket (`v1.0`):** `POST /api/v1/ws/ticket` (ticket monouso valido 30 secondi) e poi `WS /api/v1/ws/trips/{trip_id}?ticket=<one_time_ticket>`; il JWT non compare mai nella query string — emette eventi leggeri (`ITEM_VOTED`, `ITEM_CONFIRMED`, `EXPENSE_CREATED`, `SEMAPHORE_UPDATED`) per aggiornare lo stato client in tempo reale.