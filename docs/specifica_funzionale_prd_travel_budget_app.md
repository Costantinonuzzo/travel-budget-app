# Product Requirements Document (PRD)
**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management  
**Versione Documento:** 1.0  
**Stato:** Approvato per Sviluppo MVP  
**Stack Target:** Python (FastAPI) + Web/PWA + PostgreSQL + Redis  

---

## 1. Visione del Prodotto e Proposta di Valore

La piattaforma centralizza in un unico ecosistema le tre fasi critiche dell'organizzazione di un viaggio (di gruppo o individuale): **ricerca delle offerte migliori**, **pianificazione collaborativa dell'itinerario** e **controllo finanziario (preventivo e consuntivo)**.

### 1.1 Problema Risolto
Chi organizza un viaggio in gruppo oggi è costretto a frammentare le informazioni su 4 o 5 strumenti diversi:
*   **App di messaggistica (WhatsApp/Telegram):** link di voli e hotel persi nelle conversazioni e sondaggi dispersivi.
*   **Fogli di calcolo o Note condivise:** difficili da consultare da smartphone e privi di mappe o calcoli dinamici.
*   **App di divisione spese (es. Splitwise):** utili solo *dopo* aver speso i soldi, ma incapaci di aiutare a pianificare il budget *prima* di partire.
*   **Portali di prenotazione (Skyscanner/Booking/Airbnb):** nessuna visibilità immediata sull'impatto economico di una scelta rispetto al budget dei singoli partecipanti.

### 1.2 Elemento Differenziante ("Budget-First Planning")
A differenza dei classici trip planner, ogni proposta di volo, alloggio o attività inserita nella lavagna aggiorna in tempo reale una **simulazione del budget** di ciascun partecipante *prima* ancora di effettuare la prenotazione, garantendo scelte sostenibili per tutto il gruppo.

---

## 2. Ruoli Utente e Permessi (RBAC)

All'interno di ogni singolo "Viaggio" (Workspace), gli utenti assumono uno dei seguenti ruoli:

| Ruolo | Permessi e Responsabilità |
| :--- | :--- |
| **Admin (Organizzatore)** | Crea ed elimina il viaggio; modifica date, destinazione e valuta base; gestisce link di invito (con scadenza e rigenerazione) e ruoli dei membri; promuove definitivamente le proposte dall'area di votazione all'Itinerario Confermato. |
| **Editor (Partecipante)** | Imposta e modifica il proprio budget personale; effettua ricerche prezzi; importa link o crea proposte manuali; vota e commenta le proposte; registra e modifica spese comuni o personali. |
| **Viewer (Ospite)** | Accesso in sola lettura all'itinerario confermato, ai documenti allegati (se autorizzato) e alla mappa interattiva (ideale per condividere il piano con familiari o amici non viaggiatori). |

---

## 3. Moduli Funzionali Dettagliati

### 3.1 Modulo A — Gestione Workspace e Onboarding Viaggio
*   **Creazione Workspace Viaggio:** Configurazione di titolo, destinazione/i (singola meta, roadtrip multi-tappa o "destinazione aperta"), date (fisse o periodo flessibile) e valuta di riferimento del viaggio (es. `EUR`).
*   **Onboarding tramite Link d'Invito:** Generazione di URL univoci con token di accesso. Al primo ingresso nel viaggio, all'utente viene richiesto di inserire il proprio **Budget Massimo Personale**.
*   **Semaforo di Sostenibilità del Gruppo:** Calcolo automatico del *tetto massimo sostenibile dal gruppo* (basato sul budget più basso tra i partecipanti). Per tutelare la privacy, le cifre individuali degli altri membri possono restare nascoste, mostrando al gruppo solo l'indicatore aggregato (Verde = sostenibile per tutti, Giallo = vicino al limite di almeno un membro, Rosso = fuori budget per uno o più partecipanti).

### 3.2 Modulo B — Ricerca Prezzi & "Smart Link Importer"
*   **Smart Link Parser (Importazione Rapida URL):**
    *   Incollando un qualsiasi link esterno (Booking, Airbnb, compagnie aeree, Trenitalia, GetYourGuide, TripAdvisor), il backend estrae automaticamente metadati OpenGraph/strutturati: **titolo, foto anteprima, prezzo rilevato, valuta e coordinate/indirizzo**, generando una *Card Proposta* pronta per essere votata.
    *   Possibilità di modifica manuale dei campi estratti in caso di siti con protezioni anti-scraping o prezzi dinamici.
*   **Motore di Ricerca Integrato (Voli & Alloggi via API):**
    *   Interfaccia interna per interrogare aggregatori di voli e strutture ricettive senza uscire dall'app.
    *   **Filtro "In-Budget":** Evidenzia e ordina le soluzioni che rispettano la quota di budget residua del gruppo.
    *   **Normalizzazione Costi Reali:** Calcolo trasparente del costo per persona comprensivo di eventuali bagagli selezionati e tasse di soggiorno stimate.
*   **Price Drop Alert Collettivo:** Monitoraggio periodico sulle opzioni salvate nella lavagna proposte con notifica al gruppo in caso di variazione significativa del prezzo.

### 3.3 Modulo C — Pianificazione Collaborativa e Itinerario
Il flusso organizzativo è diviso in due ambienti collegati:

1.  **Lavagna delle Proposte (Brainstorming & Voting):**
    *   Organizzazione delle card per categoria: `Trasporti`, `Alloggi`, `Attività & Visite`, `Ristorazione`.
    *   **Sistema di Votazione:** Upvote/Downvote (o punteggio di preferenza) per ogni card, con conteggio visibile in tempo reale e mini-thread di commenti dedicato alla singola proposta.
    *   **Simulatore di Scenari ("What-If"):** Selezione rapida di combinazioni alternative (es. *Scenario A: Volo low-cost all'alba + Hotel centrale* vs *Scenario B: Volo comodo + Airbnb periferico*) per confrontare l'impatto immediato sul budget a persona.
2.  **Itinerario Confermato (Timeline & Mappa):**
    *   **Promozione a Tappa:** Quando una proposta viene approvata, entra automaticamente nella timeline giornaliera (*Giorno 1, Giorno 2, ...*) e il relativo importo passa nello stato finanziario **Pianificato**.
    *   **Mappa Interattiva Sincronizzata:** Pin numerati e colorati in base al giorno dell'itinerario; visualizzazione dei percorsi tra tappe consecutive, stima dei tempi di spostamento (a piedi, mezzi, auto) e warning automatico in caso di conflitti d'orario.
    *   **Vault Documenti di Viaggio:** Caricamento di PDF, immagini e QR Code (carte d'imbarco, prenotazioni hotel, biglietti treni/musei) collegati direttamente alla tappa corrispondente.

### 3.4 Modulo D — Gestione Budget e Contabilità di Gruppo
Separazione chiara ma integrata tra **Preventivo (Pre-Viaggio)** e **Consuntivo (Durante/Post-Viaggio)**:

*   **Dashboard Finanziaria Tripartita:**
    *   Ogni utente visualizza la propria barra del budget suddivisa in:
        1.  **Speso (Pagato):** Esborsi già sostenuti e registrati.
        2.  **Pianificato (Impegnato):** Costi stimati di tappe confermate ma non ancora pagate (es. hotel con pagamento in struttura o attività in loco).
        3.  **Residuo (Disponibile):** Budget effettivamente libero per pasti, extra e nuove attività.
    *   Grafico di distribuzione per categoria (`Trasporti`, `Alloggi`, `Cibo`, `Attività`, `Altro`).
*   **Registro Spese Multi-Valuta & Split Avanzato:**
    *   Inserimento spesa con importo, selezione della valuta locale (conversione automatica istantanea nella valuta base del viaggio tramite tasso di cambio giornaliero salvato allo storico) e indicazione di uno o più paganti.
    *   **4 Modalità di Ripartizione:**
        1.  *Equa* tra tutti i partecipanti.
        2.  *Selettiva* (solo tra un sottoinsieme di membri presenti all'attività/pasto).
        3.  *Percentuale / Per Quote* (es. chi occupa una camera singola più costosa).
        4.  *Importi Esatti* (divisione puntuale al centesimo).
    *   **Riconciliazione Preventivo -> Reale:** Possibilità di convertire con un clic una tappa *Pianificata* in *Spesa Reale*, aggiornando automaticamente lo scostamento rispetto al budget stimato.
*   **Algoritmo di Semplificazione dei Debiti (Min-Cash-Flow):**
    *   Calcolo continuo dei saldi netti individuali (`+ credito` / `- debito`).
    *   Ottimizzazione matematica tramite grafo dei flussi di cassa per ridurre al minimo indispensabile il numero di bonifici/passaggi di denaro tra gli amici a fine viaggio, con pulsante *"Segna come rimborsato"*.

---

## 4. Requisiti Tecnici e Non Funzionali

1.  **Collaborazione Real-Time:** Aggiornamento istantaneo tramite WebSocket per votazioni, cambio stato delle proposte, riordino tappe dell'itinerario e inserimento spese, senza necessità di refresh manuale.
2.  **Architettura Caching & Rate-Limiting:** Utilizzo di Redis per memorizzare temporaneamente le risposte delle API di voli/hotel e i tassi di cambio giornalieri, riducendo la latenza e i costi delle chiamate esterne.
3.  **Precisione Contabile:** Tutti gli importi monetari devono essere gestiti tramite tipi decimali esatti (`NUMERIC`/`DECIMAL` o interi in centesimi), evitando errori di arrotondamento floating-point; la somma delle quote divise deve sempre coincidere al centesimo con il totale pagato (gestione automatica del resto).
4.  **Supporto Offline-First (PWA Mobile):** Durante il viaggio, l'utente deve poter consultare l'itinerario, aprire i PDF nel Vault e registrare nuove spese in assenza di rete dati, con coda di sincronizzazione automatica al ritorno della connessione.
5.  **UI Responsive Contestuale:**
    *   *Vista Desktop (Fase Organizzazione):* Layout multi-colonna ad alta densità informativa (Lavagna/Itinerario + Mappa + Widget Budget sempre visibile).
    *   *Vista Mobile (Fase In-Viaggio):* Navigazione rapida a tab inferiori con Floating Action Button (`+ Nuova Spesa`) e accesso immediato alla tappa corrente e ai biglietti.

---

## 5. Roadmap di Rilascio (Matrice MoSCoW)

### Fase 1 — Must Have (MVP v1.0)
*   Autenticazione utenti, creazione Workspace Viaggio e inviti tramite link con gestione ruoli.
*   Impostazione budget personale e indicatore "Semaforo di Sostenibilità" del gruppo.
*   **Smart Link Parser** (estrazione metadati da URL incollati) + creazione manuale card proposte.
*   Lavagna proposte con sistema di votazione real-time e promozione nell'Itinerario giornaliero.
*   Mappa interattiva con visualizzazione dei pin delle tappe confermate.
*   Gestione spese completa (multi-valuta, 4 modalità di split, riconciliazione col budget) e algoritmo di semplificazione debiti.

### Fase 2 — Should Have (Release v1.5)
*   Integrazione diretta API esterne per ricerca interna Voli e Alloggi con filtro "In-Budget".
*   Simulatore di scenari alternativi ("What-If").
*   Vault Documenti (upload e visualizzazione offline di PDF/QR Code per singola tappa).
*   Configurazione PWA completa con caching offline dell'itinerario e coda spese offline.

### Fase 3 — Could Have (Release v2.0)
*   Sistema automatico di *Price Drop Alert* con notifiche push/email.
*   Scansione scontrini tramite OCR/AI per estrarre le singole voci del conto e assegnarle ai partecipanti.
*   Calcolo automatico tempi di percorrenza e mezzi di trasporto tra tappe consecutive sulla mappa.
*   Esportazione itinerario in PDF stampabile e sincronizzazione bidirezionale con Google/Apple Calendar.