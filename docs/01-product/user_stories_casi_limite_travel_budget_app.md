# User Stories & Casi Limite (Edge Cases)

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management  
**Modulo Documentale:** `01-product`  
**Versione:** 1.0  
**Riferimento:** Complementare a `PRD_Travel_Budget_App.md`

---

## Scopo del Documento
Questo documento traduce i requisiti funzionali del PRD in scenari reali dal punto di vista dell'utente (**User Stories**) e definisce il comportamento esatto del sistema nelle situazioni anomale o conflittuali (**Casi Limite / Edge Cases**), fungendo da guida diretta per lo sviluppo della logica di business e dei test.

---

## 1. Creazione Viaggio, Onboarding e Budget Iniziale

### 1.1 User Stories
* **US-1.1 (Creazione Flessibile):** *Come Organizzatore (Admin), voglio poter creare un viaggio anche senza date definitive o con destinazione ancora aperta, per iniziare subito a raccogliere proposte e disponibilità con il gruppo.*
* **US-1.2 (Budget Personale Privato):** *Come Partecipante (Editor), voglio inserire il mio tetto massimo di spesa in modo riservato, affinché il sistema calcoli la sostenibilità delle proposte per il gruppo senza mostrare agli altri la mia disponibilità economica esatta.*
* **US-1.3 (Anteprima pre-registrazione):** *Come Invitato che riceve un link di invito, voglio vedere una schermata di anteprima con titolo, periodo ipotetico e partecipanti già presenti prima di creare un account, per capire immediatamente il contesto.*
* **US-1.4 (Partecipazione "In Forse"):** *Come Invitato indeciso, voglio potermi unire al workspace con stato "In forse", per seguire l'organizzazione senza falsare i conti definitivi del gruppo.*

### 1.2 Casi Limite e Regole di Sistema

| Caso Limite | Comportamento Obbligatorio del Sistema |
| :--- | :--- |
| **Utenti con stato "In Forse"** | La dashboard del viaggio include un selettore rapido di simulazione: **"Calcola quote su: Solo Confermati (N) / Tutti inclusi In Forse (M)"**. I costi fissi divisibili (es. appartamento o auto a noleggio) aggiornano istantaneamente la quota pro-capite mostrata in base alla vista scelta. |
| **Abbandono durante la Pianificazione (0 spese reali)** | Se un membro abbandona il viaggio prima che siano registrate spese reali a suo nome, l'utente viene rimosso. Tutte le tappe confermate con *Prezzo Totale di Gruppo* vengono ricalcolate sui membri rimasti; se il nuovo importo pro-capite fa sforare il budget di qualcuno, il sistema invia una notifica di warning (*"Attenzione: l'uscita di un partecipante ha aumentato la quota alloggio di +50€"*). |
| **Abbandono con Spese o Debiti Aperti** | Se l'utente ha già pagato spese comuni o ha quote di debito assegnate (es. volo o caparra già versata), **il sistema impedisce l'eliminazione fisica** dal viaggio. Il membro passa allo stato `Ritirato (Saldo Aperto)`: viene automaticamente escluso da tutte le spese e attività future, ma resta visibile nel modulo contabile finché il suo saldo netto non raggiunge `0,00 €`. |
| **Ingresso Ritardatario (Viaggio già avviato)** | Un nuovo membro che entra a organizzazione avanzata o a viaggio iniziato viene associato di default **solo alle tappe e spese future** rispetto al timestamp di ingresso. L'Admin (o chi ha inserito la spesa) può comunque includerlo retroattivamente con un flag manuale nelle voci pregresse (es. divisione della casa comune). |
| **Partecipante senza Budget Impostato** | Se un membro salta l'inserimento del proprio budget iniziale, non blocca il semaforo del gruppo: il calcolo del *tetto minimo sostenibile* viene effettuato sui membri che hanno dichiarato un budget, mostrando un badge discreto *"Budget calcolato su X di Y partecipanti"*. |

---

## 2. Ricerca Prezzi, Proposte e Votazioni

### 2.1 User Stories
* **US-2.1 (Importazione Rapida Link):** *Come Partecipante, voglio incollare un URL di Booking, Airbnb, compagnie aeree o siti di attrazioni per generare automaticamente una scheda con foto, nome e prezzo, evitando il data-entry manuale.*
* **US-2.2 (Impatto Istantaneo sul Budget):** *Come Partecipante, voglio leggere su ogni card proposta l'impatto diretto sul mio portafoglio residuo (es. "+180€ a testa -> Residuo: 320€"), per votare in modo consapevole.*
* **US-2.3 (Slot di Alternative Mutuamente Esclusive — `v1.0`):** *Come Organizzatore, voglio raggruppare più proposte alternative dentro uno stesso contenitore (es. "Alloggio Tokyo: 3 opzioni"), così il sistema sa che ne verrà scelta solo una e non somma tutti e tre i prezzi nel preventivo.*

### 2.2 Casi Limite e Regole di Sistema

| Caso Limite | Comportamento Obbligatorio del Sistema |
| :--- | :--- |
| **Link Bloccato / Anti-Scraping / Prezzo Dinamico** | Se lo *Smart Link Parser* non riesce a estrarre il prezzo (es. captcha o pagina protetta), non restituisce errore bloccante: crea comunque la card recuperando titolo/dominio dall'URL e apre un micro-form immediato all'utente (*"Non siamo riusciti a leggere il prezzo aggiornato: inseriscilo manualmente"*). |
| **Prezzo Totale di Gruppo vs. Prezzo a Persona** | Ogni card proposta richiede obbligatoriamente la tipologia di costo: **`Totale da dividere`** (es. villa da 1.200€ / N partecipanti) oppure **`Fisso a persona`** (es. volo da 140€ a testa). Questo garantisce ricalcoli esatti se il numero di viaggiatori cambia. |
| **Stallo o Pareggio nelle Votazioni** | I voti (👍/👎) hanno valore consultivo e di ordinamento visivo, mai bloccante. Per evitare stalli, la promozione di una card nell'Itinerario Confermato avviene tramite azione esplicita dell'**Admin** (dalla `v1.0` anche di qualsiasi **Editor**, se l'Admin attiva nelle impostazioni del viaggio la modalità *"Gestione Orizzontale"*). |
| **Differenza tra Prezzo Preventivato e Prezzo Pagato** | Al momento dell'acquisto reale, il prezzo può variare rispetto alla card iniziale (commissioni, bagagli extra, cambio tariffa). Quando un utente clicca *"Converti in Spesa Reale"*, l'importo effettivamente pagato **sostituisce** la voce *Pianificata* nel budget, ricalcolando automaticamente il residuo reale di ciascuno. |

---

## 3. Costruzione e Gestione dell'Itinerario

### 3.1 User Stories
* **US-3.1 (Timeline Giornaliera):** *Come Partecipante, voglio organizzare e riordinare le proposte approvate all'interno delle singole giornate del viaggio, visualizzandole contemporaneamente sulla mappa.*
* **US-3.2 (Opt-out da Singola Attività):** *Come Partecipante, voglio potermi segnare come "Non partecipante" a una specifica attività facoltativa (es. escursione o museo), affinché il relativo costo stimato venga rimosso dal mio budget e ricalcolato solo su chi partecipa.*

### 3.2 Casi Limite e Regole di Sistema

| Caso Limite | Comportamento Obbligatorio del Sistema |
| :--- | :--- |
| **Modifica Date del Viaggio a Itinerario Compilato** | Se l'Admin riduce la durata del viaggio o trasla le date, nessuna tappa già inserita nei giorni rimossi viene eliminata. Le tappe orfane vengono spostate automaticamente nella colonna di parcheggio **`Da Riprogrammare`**, preservando voti, note, costi e allegati PDF. |
| **Elementi Multi-Giorno (Alloggi / Noleggio Auto)** | Gli alloggi e i noleggi che coprono più giorni non occupano l'intera timeline giornaliera come normali attività: vengono visualizzati come *intestazione compatta* nei giorni coperti, generando automaticamente due soli slot orari puntuali: **Check-in / Ritiro** (primo giorno) e **Check-out / Riconsegna** (ultimo giorno). |
| **Tappe senza Posizione Geografica** | Se viene inserita una voce priva di coordinate (es. *"Assicurazione di viaggio"* o *"Acquisto SIM dati"*), l'elemento compare regolarmente nella timeline e nel budget ma viene ignorato dal calcolo dei percorsi sulla mappa senza generare errori. |

---

## 4. Spese Reali in Viaggio, Multi-Valuta e Pareggio Conti

### 4.1 User Stories
* **US-4.1 (Inserimento Rapido Mobile & Offline):** *Come Partecipante in viaggio, voglio registrare una spesa dallo smartphone in pochi secondi anche in assenza di connessione dati, con sincronizzazione automatica appena torno online.*
* **US-4.2 (Pagamenti Condivisi / Multi-Pagante):** *Come Partecipante, voglio poter registrare una singola spesa saldata da più persone contemporaneamente (es. Marco mette 60€ e Giulia 40€ per un conto da 100€), mantenendo un'unica voce ordinata nel registro.*
* **US-4.3 (Semplificazione Rimborsi Finali):** *Come Partecipante, a fine viaggio voglio consultare un riepilogo chiaro che riduca al minimo il numero di bonifici da effettuare per azzerare tutti i debiti del gruppo.*

### 4.2 Casi Limite e Regole di Sistema

| Caso Limite | Comportamento Obbligatorio del Sistema |
| :--- | :--- |
| **Oscillazione Tassi di Cambio (Multi-Valuta)** | Quando si inserisce una spesa in valuta estera (es. `JPY`, `USD`, `GBP`), il sistema recupera e **congela il tasso di cambio storico del giorno della spesa**, salvandolo insieme alla transazione. L'utente pagante può sempre sovrascrivere manualmente il controvalore nella valuta base (es. `EUR`) per far coincidere al centesimo l'addebito reale della propria banca/carta (incluse eventuali commissioni di cambio). I saldi passati non subiscono mai fluttuazioni nei giorni successivi. |
| **Divisione con Resto Indivisibile (Il Centesimo Avanzato)** | Nelle divisioni eque con decimali periodici (es. `10,00 €` diviso `3` persone = `3,33 €` x 3 = `9,99 €`), il sistema lavora in centesimi interi e assegna il centesimo residuo (`0,01 €`) tramite rotazione deterministica equa (*round-robin*) tra i membri sulle diverse spese del viaggio. **Regola invariante:** la somma delle singole quote deve sempre essere identica al 100% all'importo totale pagato. |
| **Modifiche Concorrenti o Contestazioni sulle Spese** | Tutti gli utenti con ruolo `Editor` o `Admin` possono correggere o eliminare una spesa per velocizzare la gestione in gruppo, ma nessuna modifica è silenziosa: ogni creazione, variazione di importo/quote o cancellazione viene registrata in un **Audit Log (Storico Attività)** immutabile e consultabile da tutti i membri del viaggio (es. *"14 Ago 21:15 — Luca ha modificato 'Cena Trattoria' da 85,00€ a 92,00€"*). |
| **Sincronizzazione Offline Conflittuale** | Se due utenti modificano offline la stessa voce, al ritorno della connessione prevale l'aggiornamento con timestamp più recente (*Last-Write-Wins*), salvando comunque la versione precedente nell'Audit Log per consentire un eventuale ripristino con un clic. |