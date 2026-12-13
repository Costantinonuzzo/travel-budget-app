# Flussi Utente (User Flows)

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `01-product`

**Versione:** 1.0

**Riferimenti:** `PRD_Travel_Budget_App.md`, `user-stories-edge-cases.md`

## Scopo del Documento

Questo documento mappa passo-passo i percorsi operativi principali degli utenti all'interno dell'applicazione, dalla creazione del viaggio fino al pareggio finale dei conti. Evidenzia le azioni chiave, i punti di decisione (**bivi**) e le reazioni del sistema per garantire un'esperienza fluida sia su desktop (fase di pianificazione) che su mobile (fase in viaggio).

---

## Flusso 1: Onboarding, Creazione Viaggio e Invito Gruppo

**Obiettivo:** Permettere a un gruppo di iniziare a organizzare un viaggio in meno di 60 secondi senza attriti.

1. **Creazione Workspace:**
   * L'Organizzatore (`Admin`) clicca su **"Nuovo Viaggio"**.
   * Inserisce i dati minimi: *Titolo* (es. "Lisbona 2026"), *Destinazione* (opzionale/aperta), *Date* (fisse o "Da definire") e *Valuta Base* del viaggio (es. `EUR`).
2. **Budget Iniziale Organizzatore:**
   * L'Organizzatore imposta il proprio **Budget Massimo Personale** (opzionalmente saltabile e compilabile in seguito).
   * Il sistema crea il Workspace e genera un **Link / Codice di Invito** pronto per essere copiato e condiviso, valido 14 giorni. L'Organizzatore può rigenerarlo in qualsiasi momento (il vecchio link smette subito di funzionare); chi apre un link scaduto vede un messaggio che lo invita a chiederne uno nuovo.
3. **Accesso tramite Invito (Bivio Autenticazione):**
   * *Utente già registrato:* accede direttamente al Workspace del viaggio.
   * *Nuovo utente:* visualizza una **schermata di anteprima** (sola lettura) con titolo, date e partecipanti già presenti, poi completa la registrazione rapida per entrare.
4. **Configurazione Rapida Partecipante:**
   * Al primo ingresso nel viaggio, il partecipante sceglie il proprio stato: **`Confermato`** oppure **`In forse`**.
   * Inserisce il proprio **Budget Massimo Personale** (privato rispetto agli altri membri).
5. **Aggiornamento Real-Time:**
   * Il sistema ricalcola il *Semaforo di Sostenibilità del Gruppo* e aggiorna la lista partecipanti in tempo reale sugli schermi degli altri utenti connessi.

---

## Flusso 2: Ricerca Prezzi, Inserimento Proposte e Votazione

**Obiettivo:** Raccogliere opzioni (voli, hotel, attività) e valutarle in base al budget e alle preferenze collettive prima di prenotare.

1. **Creazione Proposta (Bivio Modalità di Inserimento):**
   * *Smart Link Importer:* l'utente incolla un URL esterno (Booking, Airbnb, compagnia aerea, ecc.). Il sistema estrae automaticamente titolo, foto, posizione e prezzo.
     * *Bivio Errore Parsing:* se il sito blocca la lettura del prezzo, la card viene creata comunque e un mini-popup chiede all'utente di digitare il prezzo visibile a schermo.
   * *Ricerca Interna / Inserimento Manuale:* l'utente cerca tramite i filtri integrati (con opzione *"In-Budget"*) oppure compila manualmente la scheda.
2. **Configurazione Economica della Card:**
   * L'utente seleziona la categoria (`Trasporti`, `Alloggi`, `Attività`, `Cibo`).
   * Indica obbligatoriamente la tipologia di costo: **`Prezzo Totale da dividere`** oppure **`Prezzo Fisso a persona`**.
   * *(Opzionale, dalla `v1.0`)* Associa la card a uno **Slot di Alternative** (es. "Alloggio Centro: Opzione A vs Opzione B") per evitare doppi conteggi nel simulatore.
3. **Anteprima Impatto Budget:**
   * Prima della pubblicazione definitiva, l'utente vede l'impatto immediato sul proprio budget residuo (es. *"+180€ a testa -> Residuo: 320€"*).
4. **Discussione e Votazione:**
   * La card appare nella lavagna condivisa.
   * I partecipanti votano (👍 / 👎), lasciano commenti nel thread dedicato alla singola card e possono simulare scenari combinati (*"What-if"*).
5. **Promozione a Itinerario:**
   * L'Organizzatore (dalla `v1.0` anche qualsiasi `Editor` in modalità viaggio orizzontale) clicca **"Conferma nell'Itinerario"**.
   * La card passa nello stato *Confermata* e il suo costo viene bloccato nella voce **Pianificato** del budget.

---

## Flusso 3: Costruzione dell'Itinerario Giornaliero e Mappa

**Obiettivo:** Organizzare le proposte approvate in una timeline ordinata, gestendo attività facoltative e spostamenti.

1. **Assegnazione ai Giorni:**
   * L'utente trascina o assegna le tappe confermate nei singoli giorni del viaggio, impostando eventualmente gli orari.
   * *Regola Multi-Giorno:* gli alloggi e i noleggi compaiono come fascia riepilogativa in testa ai giorni coperti, generando slot orari puntuali solo per *Check-in/Ritiro* e *Check-out/Riconsegna*.
2. **Gestione Attività Facoltative (Opt-Out):**
   * Su una specifica attività (es. escursione o museo), un partecipante può cliccare **"Non partecipo"**.
   * Il sistema esclude quel costo dal suo budget personale e ricalcola automaticamente la quota per i soli partecipanti attivi.
3. **Verifica Geografica su Mappa:**
   * L'utente apre la vista **Mappa** (o il pannello affiancato su desktop).
   * Visualizza i pin numerati e colorati per giornata, controllando distanze e tempi di spostamento tra tappe consecutive.
4. **Bivio — Modifica Date del Viaggio:**
   * Se l'Admin sposta o accorcia le date del viaggio, le tappe rimaste fuori dal nuovo intervallo **non vengono eliminate**, ma spostate automaticamente nell'area **`Tappe da riprogrammare`**.

---

## Flusso 4: Gestione Spese in Viaggio (Preventivo vs. Consuntivo)

**Obiettivo:** Registrare qualsiasi spesa reale in meno di 10 secondi da smartphone, anche offline o in valuta estera.

1. **Accesso Rapido:**
   * L'utente tocca il pulsante flottante **`+ Spesa`** (sempre accessibile nella vista mobile).
2. **Inserimento Dati Essenziali:**
   * Digita *Importo*, *Descrizione*, *Categoria* e seleziona la *Valuta* (default: valuta del viaggio).
   * *Bivio Valuta Estera:* il sistema applica e congela il tasso di cambio del giorno, lasciando all'utente la possibilità di sovrascrivere l'importo esatto addebitato dalla propria banca.
3. **Selezione Pagante/i:**
   * Indica chi ha pagato (singolo utente o **Multi-Pagante**, es. due carte diverse sullo stesso conto).
4. **Scelta Modalità di Divisione (Split):**
   * Seleziona una delle 4 modalità: *Equa tra tutti*, *Selettiva (escludendo assenti)*, *Per quote/percentuali* oppure *Importi esatti*.
5. **Riconciliazione Preventivo (Opzionale):**
   * Se la spesa corrisponde a una tappa già a preventivo (es. hotel o biglietto), l'utente la collega: il costo reale **sostituisce** la stima nella sezione *Pianificato* e passa in *Speso*.
6. **Salvataggio e Sincronizzazione (Bivio Connessione):**
   * *Online:* i saldi, la barra del budget e l'Audit Log si aggiornano istantaneamente per tutto il gruppo.
   * *Offline:* la spesa viene salvata in locale con badge *"In attesa di sync"* e inviata automaticamente al ritorno della connessione.

---

## Flusso 5: Chiusura Viaggio e Pareggio dei Conti

**Obiettivo:** Azzerare tutti i debiti del gruppo in modo trasparente e con il numero minimo di transazioni.

1. **Consultazione Bilancio Finale:**
   * L'utente apre la sezione **"Bilancio & Saldi"**.
   * Visualizza il riepilogo totale speso, la distribuzione per categoria e il proprio saldo netto (`+ Credito` o `- Debito`).
2. **Piano di Rimborso Ottimizzato:**
   * Il sistema applica l'algoritmo di semplificazione dei debiti (*Min-Cash-Flow*) e mostra l'elenco minimo dei trasferimenti necessari (es. *"Marco deve 45,00 € a Giulia"*).
3. **Registrazione dei Rimborsi:**
   * Effettuato il pagamento tramite canale esterno (bonifico, contanti, Satispay, PayPal), il pagante o il beneficiario clicca **"Segna come saldato"**.
   * Il saldo si aggiorna in tempo reale e l'operazione viene registrata nell'Audit Log.
4. **Archiviazione del Viaggio:**
   * Quando tutti i saldi sono a `0,00 €` (o su decisione dell'Admin), il viaggio passa in stato **`Completato / Archiviato`**.
   * Itinerario, note, documenti e storico spese restano consultabili in sola lettura come archivio del viaggio.