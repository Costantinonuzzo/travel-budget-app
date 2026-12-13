# Analisi Competitor e Posizionamento

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `01-product`

**Versione:** 1.0

**Riferimenti:** `PRD_Travel_Budget_App.md`, `user-stories-edge-cases.md`, `user-flows.md`, `business-rules.md`

## Scopo del Documento

Questo documento analizza il panorama competitivo attuale, identifica i limiti strutturali degli strumenti oggi utilizzati per organizzare viaggi di gruppo e definisce il posizionamento strategico e la Unique Selling Proposition (USP) della piattaforma.

## 1. Mappa del Mercato: i 4 Archetipi di Competitor

Attualmente nessun prodotto copre in modo nativo e integrato l'intero ciclo del viaggio di gruppo (*Ricerca* $\rightarrow$ *Decisione su Budget* $\rightarrow$ *Itinerario* $\rightarrow$ *Spese Reali*). Gli utenti sono costretti a combinare strumenti appartenenti a quattro categorie separate:

### 1.1 Pianificatori di Itinerari Collaborativi

*Esempi: Wanderlog, TripIt, Stippl, Lambus*

* **Punti di forza:** Mappe interattive, organizzazione giorno per giorno, importazione di prenotazioni via email, raccolta ordinata di note e link.

* **Limiti principali:** La gestione finanziaria è secondaria o passiva (spesso un semplice campo di testo o un registro spese basico a posteriori). Non integrano il concetto di *budget privato per singolo membro* né un sistema di votazione legato all'impatto economico delle scelte prima della prenotazione.

### 1.2 App di Divisione Spese

*Esempi: Splitwise, Tricount, Settle Up*

* **Punti di forza:** Inserimento rapido delle spese in viaggio, gestione multi-valuta, semplificazione dei debiti (algoritmi Min-Cash-Flow).

* **Limiti principali:** Entrano in gioco **solo quando i soldi sono già stati spesi**. Non conoscono l'itinerario, non gestiscono preventivi, non confrontano offerte e hanno introdotto limiti restrittivi nei piani gratuiti (es. limite giornaliero di spese inseribili su Splitwise).

### 1.3 Comparatori e OTA (Online Travel Agencies)

*Esempi: Skyscanner, Kayak, Booking.com, Airbnb*

* **Punti di forza:** Database vastissimi di voli e alloggi, filtri avanzati, alert di prezzo individuali.

* **Limiti principali:** Sono progettati per il **singolo acquirente**. Le liste condivise (es. Wishlist di Airbnb) permettono al massimo una reazione o un voto semplice, ma non calcolano l'impatto del costo pro-capite rispetto al resto del viaggio (volo + auto + attività) né gestiscono scenari alternativi.

### 1.4 Soluzioni "Fai-da-te" (Il Competitor Quotidiano)

*Esempi: WhatsApp + Google Sheets / Notion*

* **Punti di forza:** Flessibilità totale e zero barriere d'ingresso (tutti hanno già WhatsApp installato).

* **Limiti principali:** Dispersione elevata. I link si perdono tra centinaia di messaggi, i fogli di calcolo sono scomodi da aggiornare da smartphone in viaggio e richiedono sempre un "volontario" del gruppo che gestisca manualmente formule, tassi di cambio e conti.

## 2. Matrice Comparativa Funzionale

| Funzionalità Chiave | Wanderlog / Stippl | Splitwise / Tricount | Skyscanner / Booking | WhatsApp + Excel | **La Nostra App** | 
| ----- | ----- | ----- | ----- | ----- | ----- | 
| **Itinerario collaborativo + Mappa** | Sì | No | No | Manuale | **Sì** | 
| **Ricerca prezzi / Smart Link Importer** | Parziale | No | Sì (chiuso) | Solo link grezzi | **Sì (Integrato)** | 
| **Votazione proposte & Slot alternativi** | Limitata | No | No | Sondaggi sparsi | **Sì** | 
| **Budget Privato + Semaforo di Gruppo** | No | No | No | No (tutto pubblico) | **Sì (Core USP)** | 
| **Collegamento Preventivo** $\rightarrow$ **Spesa Reale** | No | No | No | Manuale | **Sì (Automatico)** | 
| **Split avanzato & Pareggio Conti** | Base / A pagamento | Sì (con limiti free) | No | Formule manuali | **Sì** | 
| **Modalità Offline-First in viaggio** | A pagamento | Parziale | No | No | **Sì** | 

## 3. I 3 Gap di Mercato Risolti dalla Piattaforma

1. **Il Gap Temporale ("Prima vs. Durante"):**
   Le app attuali separano il *preventivo* (fatto a mente o su Excel settimane prima) dal *consuntivo* (registrato su Splitwise in loco). Unendo i due mondi, ogni scelta confermata in fase di pianificazione diventa automaticamente la base del registro spese in viaggio, eliminando doppi inserimenti e sforamenti a sorpresa.

2. **Il Gap Sociale (La Privacy Finanziaria nei Gruppi):**
   Nei gruppi di amici o colleghi è frequente avere capacità di spesa molto diverse, ma quasi nessuno vuole dichiarare apertamente in chat il proprio limite economico. Il **Budget Privato con Semaforo di Sostenibilità** risolve un attrito psicologico reale che nessun competitor affronta.

3. **Il Gap Decisionale (Valutare il Totale, non il Singolo Pezzo):**
   Un volo low-cost che atterra a tarda notte e obbliga a prendere un taxi costoso può risultare meno conveniente di un volo diurno. Il **Simulatore di Scenario ("What-if")** legato al budget residuo permette al gruppo di votare sul *costo reale complessivo* e non sul prezzo isolato di una singola scheda.

## 4. Posizionamento e Strategia di Ingresso

### 4.1 Target di Riferimento

* **Target Primario:** Gruppi di amici (3–10 persone), coppie e giovani viaggiatori (18–38 anni) che organizzano viaggi fai-da-te (weekend europei, road trip, viaggi a lungo raggio) con attenzione al budget.

* **Target Secondario:** Viaggiatori solitari che desiderano tenere traccia rigorosa di itinerario, documenti e budget previsionale/reale in un unico ambiente.

### 4.2 Positioning Statement

> *Per i gruppi di amici che organizzano viaggi fai-da-te e perdono tempo tra chat, fogli Excel e app separate, la nostra piattaforma è l'unico workspace **Budget-First** che integra ricerca prezzi, votazione dell'itinerario e divisione delle spese in un solo flusso, garantendo che ogni scelta rispetti le tasche di tutti senza esporre la privacy finanziaria di nessuno.*

### 4.3 Strategia di Adozione ("Bridge Strategy")

Chiedere agli utenti di abbandonare subito Booking o Skyscanner al primo utilizzo creerebbe troppo attrito. Lo **Smart Link Importer** funge da ponte naturale:

1. L'utente continua a cercare offerte sui portali che già conosce.

2. Incolla il link nell'app per condividerlo col gruppo in modo ordinato.

3. Sperimenta immediatamente il valore aggiunto (votazione, semaforo budget, passaggio automatico alle spese reali).

4. Nelle fasi successive, la ricerca integrata via API riduce progressivamente la necessità di uscire dalla piattaforma.