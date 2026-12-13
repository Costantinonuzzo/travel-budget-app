# Regole di Business (Business Rules)

**Progetto:** Piattaforma Collaborativa di Group Travel & Budget Management

**Modulo Documentale:** `01-product`

**Versione:** 1.0

**Riferimenti:** `PRD_Travel_Budget_App.md`, `user-stories-edge-cases.md`, `user-flows.md`

## Scopo del Documento

Questo documento definisce in modo deterministico le logiche finanziarie, i vincoli di privacy, le regole di governance e le invarianti contabili dell'applicazione. Costituisce la base vincolante per l'implementazione della logica di business (backend e frontend) e per la scrittura dei test automatici.

## 1. Privacy del Budget e Semaforo di Sostenibilità

### 1.1 Privacy del Budget Personale

* **Default Privato:** Il campo `Budget Massimo Personale` è strettamente riservato al singolo proprietario. Nessun altro membro del viaggio — incluso l'Admin — può visualizzare le cifre individuali degli altri partecipanti.
* **Opt-in di Trasparenza:** L'Admin può opzionalmente attivare l'impostazione di viaggio *"Budget visibili tra i partecipanti"* solo se concordato dal gruppo (disattivata di default).

### 1.2 Regola del "Collo di Bottiglia" (Soglia Comune)

Per guidare le scelte collettive senza esporre le finanze individuali, il sistema calcola la soglia massima sostenibile dal gruppo come il valore minimo tra i budget dei partecipanti con stato **`Confermato`**:

$$\text{Soglia Comune} = \min_{i \in \text{Confermati}} (\text{Budget}_i)$$

* *Eccezione:* I partecipanti che non hanno ancora impostato un budget personale vengono esclusi dal calcolo del minimo (mostrando un avviso discreto: *"Calcolato su X di Y partecipanti"*).

### 1.3 Semaforo di Sostenibilità

Ogni proposta o scenario combinato viene valutato rispetto al budget residuo di ciascun partecipante confermato. Il colore mostrato al gruppo riflette sempre il **caso peggiore** tra i membri:

| Colore Semaforo | Condizione (su almeno un partecipante confermato) | Messaggio Visibile al Gruppo |
| :--- | :--- | :--- |
| **Verde** | Costo totale stimato $\le 80\%$ del budget personale | *"In budget per tutti"* |
| **Giallo** | Costo totale stimato compreso tra $81\%$ e $100\%$ del budget personale | *"Vicino al limite per almeno un partecipante"* |
| **Rosso** | Costo totale stimato $> 100\%$ del budget personale | *"Fuori budget per almeno un partecipante"* |

## 2. Formule del Budget Personale (Preventivo vs. Consuntivo)

La barra di avanzamento individuale di ogni partecipante è composta da tre grandezze:

1. **Speso ($S$):** Somma delle proprie quote su tutte le spese reali già registrate e pagate.
2. **Pianificato ($P$):** Somma delle proprie quote su tutte le tappe/proposte confermate nell'itinerario ma **non ancora pagate**.
3. **Residuo ($R$):** Margine ancora disponibile:

$$R = \text{Budget Personale} - (S + P)$$

* Se $R < 0$, l'interfaccia evidenzia lo sforamento in rosso indicando l'importo esatto del deficit.

### 2.1 Regole di Transizione dei Costi (Anti-Doppio Conteggio)

* **Proposta in Lavagna:** Non altera né $S$ né $P$; viene utilizzata esclusivamente per l'anteprima *"Impatto stimato"*.
* **Promozione a Itinerario Confermato:** Il costo stimato entra in $P$:
  * Se marcato come *Prezzo Totale da dividere*: $\text{Quota} = \frac{\text{Costo}}{N_{\text{partecipanti all'attività}}}$.
  * Se marcato come *Prezzo Fisso a persona*: $\text{Quota} = \text{Costo}$.
* **Pagamento Completo Collegato a una Tappa:** L'importo stimato viene rimosso da $P$ e l'importo **reale** pagato entra in $S$. Eventuali scostamenti (es. stimati $100,00\text{ €}$, pagati $112,00\text{ €}$) aggiornano immediatamente il Residuo $R$.
* **Acconti e Pagamenti Parziali:** Se viene registrato un acconto collegato a una tappa pianificata (es. $200,00\text{ €}$ su un alloggio da $800,00\text{ €}$), l'acconto passa in $S$ e la differenza rimanente ($600,00\text{ €}$) resta in $P$ fino al saldo finale.

## 3. Governance, Votazioni e Slot Alternativi

* **Regola `v0.1`:** tutti i partecipanti (`Editor` e `Admin`) propongono e votano; **solo l'Admin** conferma le proposte nell'itinerario. Modalità di governance e slot alternativi descritti sotto entrano in vigore dalla `v1.0`.
* **Modalità di Governance (`v1.0`, impostabile dall'Admin):**
  * *Guidata (Default):* Tutti i partecipanti propongono e votano; solo l'Admin può confermare le proposte nell'itinerario o archiviare le alternative.
  * *Orizzontale:* Qualsiasi partecipante con ruolo `Editor` può confermare proposte nell'itinerario.
* **Valore del Voto:** Ogni utente dispone di un solo voto modificabile per card (`Approvo` / `Neutro` / `Contrario`). Il voto è sempre consultivo e non blocca le operazioni; tuttavia, prima di confermare una proposta con semaforo **Rosso**, il sistema mostra un avviso di conferma esplicito.
* **Slot Mutualmente Esclusivi (`v1.0`):** Se più proposte appartengono allo stesso slot (es. *Alloggio 10–13 Agosto*), confermare l'opzione A sposta automaticamente le opzioni B e C in stato **`Archiviata (Alternativa)`**. Le alternative restano recuperabili in caso di imprevisti (es. sold-out) ma non incidono sul budget.

## 4. Regole Multi-Valuta e Tassi di Cambio

Ogni viaggio ha un'unica **Valuta Base** (es. `EUR`) scelta al momento della creazione.

* **Preventivi e Proposte (Tasso Dinamico):** Finché una voce si trova in stato *Proposta* o *Pianificato* in valuta estera (es. `JPY`, `USD`), il suo controvalore nella Valuta Base si aggiorna automaticamente una volta al giorno al tasso di mercato corrente.
* **Spese Reali (Regola del Congelamento):** Al momento della registrazione di una spesa reale in valuta estera, il tasso di cambio applicato viene **congelato permanentemente** su quella transazione. Le oscillazioni valutarie future non modificano mai i debiti pregressi.
* **Override dell'Addebito Bancario:** Chi ha effettuato il pagamento può sovrascrivere manualmente l'importo convertito inserendo l'addebito esatto riportato dalla propria banca/carta (incluse eventuali commissioni di cambio). Tale valore prevale sul tasso automatico e diventa la base ufficiale per la divisione del gruppo.

## 5. Regole Contabili: Split, Arrotondamenti e Pareggio Conti

### 5.1 Vincolo di Quadratura

Per qualsiasi modalità di divisione (*Equa*, *Selettiva*, *Percentuale/Quote*, *Importi Esatti*), la somma delle quote assegnate ai partecipanti deve sempre coincidere esattamente con il totale pagato:

$$\sum_{i=1}^{k} \text{Quota}_i = \text{Totale Spesa}$$

Il sistema impedisce il salvataggio se la somma delle percentuali $\neq 100\%$ o se la somma degli importi esatti differisce dal totale.

### 5.2 Gestione del Centesimo Residuo (Penny Allocation)

Quando una divisione genera frazioni di centesimo (es. $10,00\text{ €} \div 3 = 3,333\dots\text{ €}$):

1. Tutti i calcoli interni vengono eseguiti in centesimi interi (evitando errori floating-point).
2. Le quote base vengono troncate al centesimo inferiore ($3,33\text{ €}$).
3. Il resto in centesimi ($+0,01\text{ €}$) viene assegnato in modo deterministico al partecipante che, fino a quel momento del viaggio, ha ricevuto il minor numero di centesimi extra (a parità, in ordine di ingresso nel viaggio).

### 5.3 Saldi Netti e Semplificazione Debiti

* Il saldo netto di ogni partecipante è calcolato come:
  $$\text{Saldo}_i = \text{Totale Pagato}_i - \text{Totale Dovuto}_i$$
* Vale sempre l'invariante contabile di sistema:
  $$\sum_{i=1}^{N} \text{Saldo}_i = 0,00$$
* L'algoritmo di pareggio (*Min-Cash-Flow*) riduce il numero di trasferimenti necessari al minimo matematico (al massimo $N - 1$ transazioni per $N$ partecipanti con saldo diverso da zero).
* **Registrazione Rimborsi:** Un rimborso segnato come *"Saldato"* è registrato come trasferimento diretto che azzera o riduce i rispettivi saldi netti, **senza alterare** il totale speso del viaggio né le statistiche di budget per categoria.

### 5.4 Tracciabilità (Audit Log)

Qualsiasi creazione, modifica di importo/quote o eliminazione di una spesa o di un rimborso genera una voce immutabile nell'**Audit Log** del viaggio, riportando autore, data/ora e valori precedenti/aggiornati. La regola vale **dalla `v0.1`** e copre anche conferma delle proposte, cambi di ruolo o stato dei membri e modifiche al viaggio. Il budget personale (`personal_budget_limit`) non viene mai registrato nel log.