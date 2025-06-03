# Shift Generator
Shift Generator è uno strumento sviluppato per l'allocazione efficiente di risorse in un contesto di lavoro su turni.
Lo strumento sfrutta la programmazione lineare per generare turni matematicamente ottimizzati.
Il problema dell'allocazione di risorse viene quindi modellato come un sistema di equazioni lineari.
Successivamente, viene definita una funzione obbiettivo che viene massimizzata con l'utilizzo di un risolutore, in questo caso PULP_CBC_CMD.

## Come si utilizza?
* installare le dependencies richieste con il comando: `python -m pip install -r dependencies.txt`
* utilizzo semplice: `python ShiftOptimizer.py --canvas path/to/canvas.xlsx -o path/to/output.csv`
* esempio con opzioni (i valori impostati in questo esempio corrispondono a quelli di default): `python ShiftOptimizer.py --mode 1 --ms-cap 2 --timelimit 120 --canvas path/to/canvas.xlsx -o path/to/output.csv`

## Come Impostare l'Input
L'input richiesto consiste in una tabella contenente tutte le informazioni necessarie per la generazione dei turni.
Alcuni esempi sono contenuti della cartella `examples` e una loro descrizione è presente in basso nella sezione *Examples*.
Per convenienza, l'input viene salvato in formato `.xlsx`.
Il numero di colonne che costituiscono la tabella di input varia a seconda del numero di analisti, mentre il numero di righe varia in base al numero di giorni.
**IMPORTANTE:** È fondamentale non scrivere in nessuna cella al di fuori di quella richieste, poichè andrebbero ad influenzare il numero di giorni e analisti rendendo quindi inutile la soluzione ottenuta.

Ogni riga (meno la prima di legenda) corrisponde ad un giorno.
Le prime righe dovranno contenere gli ultimi 28 giorni del mese precedente. Questi sono neccessari per la corretta distribuzione dei riposi e soprattutto dei turni notturni.
Successivamente andrà inserita una riga per ogni giorno per cui si vuole generare i turni.
Queste righe dovranno contenere le richieste degli analisti per quanti riguarda turni e ferie.
È consigliato aggiungere qualche giorno extra (almeno 4) cosi da evitare che lo strumento assegni un turno notturno ad un analista prossimo alle ferie. Questi giorni extra andranno poi scartati manualmente.
Non c'è limite al numero di giorni che può essere aggiunto, ma bisogna considerare che ogni giorno extra aggiunto andrà ad aumentare esponenzialmente la complessità del problema.

La prima colonna è etichettata `Priority` e viene utilizzata per definire lo **Shift Priority** di ciascun giorno. Se non viene definita una priorità, verrà assegnato il valore 2 di default. Ovviamente non sarà necessario assegnare una priorità alle prime 28 righe le quali corrispondo a turni già generati in precedenza.
La seconda e terza colonna non hanno alcuna funzione, ma è suggerito utilizzarle per etichettare i giorni, cosi da rendere il file più comprensibile.
Le colonne successive rappresentano gli analisti, una per ciascun analista, etichettate con il loro nome.
**IMPORTANTE:** È importante inserire gli analisti in ordine di esperienza, partendo dal più esperto a sinistra fino ad arrivare al nuovo assunto a destra.

## Shift Priority
Lo **Shift Priority** definisce i limiti di assegnazione risorse per ciascun giorno ed è rappresentato con un numero intero compreso tra 0 e 3 inclusi:
* 0: Lowest Priority with a lower bound of 3+2 analysts. It does NOT contribute in the object function. Recommended for holidays and weekends.
* 1: Low Priority with a lower bound of 2+2 analysts. It contributes in the object function.
* 2: Medium Priority with a lower bound of 3+3 analysts. It contributes in the object function. Default priority level.
* 3: High Priority with a lower bound of 4+3 analysts. It contributes in the object function.

## Flags
* `--canvas`: utilizzato per impostare il percoso del file di input
* `-o`: utilizzato per impostare il file di output
* `--mode [0,1]`: Lo strumento dispone di 2 objective functions.
	- `0`: Massimizza il numero di giorni di riposo.
	- `1`: Massimizza il numero di analisti in turno nei giorni lavorativi (ovvero i giorni con priorità != 0). Questa è la funzione di default.
* `--time-limit`: set time limit for the solver in seconds. Il valore di default è 120 (2 min).
* `--night-alone`: enable the model to place a single analyst in a night shift. WARNING! Use with Caution!
* `--ms-cap [0,1,2]`: This bound is introduced in order to reduce disparity among analyst but, in some short-staff conditions, it leads to infeasible problems.
	- `0`: remove the upper bound to the number of ms shifts an analyst can do.
	- `1`: fixed bound
	- `2`: each analyst cannot work more ms shifts than double the amount of es shifts (Default)
* `--night-supply [0,1]`: the night availability check is an analysis performed on the canvas before the model creation. It is used to prevent infeasible scenarios on the night shifts allocation.
	- `0`: Disabled
	- `1`: Enabled (Default)

## Capire i log
```
Result - Optimal solution found

Objective value:                193.00000000
Enumerated nodes:               728
Total iterations:               246077
Time (CPU seconds):             84.71
Time (Wallclock seconds):       84.71

Option for printingOptions changed from normal to all
Total time (CPU seconds):       84.77   (Wallclock seconds):       84.77

----------

Solver Terminated with Status: Optimal
Computed Night Skip: 6
Night Contraint Diabled for:
Analyst n
MS Cap Diabled for:
Analyst n
```
`Solver Terminated with Status: Infeasible`
```
Result - Stopped on time limit

Objective value:                362.00000000
Upper bound:                    365.236
Gap:                            -0.01
Enumerated nodes:               370
Total iterations:               337811
Time (CPU seconds):             119.72
Time (Wallclock seconds):       119.72

Option for printingOptions changed from normal to all
Total time (CPU seconds):       119.80   (Wallclock seconds):       119.80
```
```
Result - Stopped on time limit

No feasible solution found
```
`1e+50`
`Solver Terminated with Status: Not Solved`

If no feasible solution is found, one can try lowering the assigned Shift Priorities or using the `--no-ms-cap` option (if necessary also the `--night-alone` option).


## Examples
La corretta compilazione del file di input è fondamentale per la generazione dei turni.
Di seguiti vengono descritti alcuni esempi che mostrano come rappresentare al meglio situazioni particolari.

### April

### June
intero mese ms

### July
richiesto `--relax-nights`

### August
necessario `--ms-cap 0` o `--ms-cap 1`


## Constraints
Finally, the most interesting section. Here are listed all the constraints that will be met by whatever solution the tool proposes.
* One shift per day. 
* An ES shift cannot be followed by an MS.
* Each shift should satisfy resource allocation constraints. This are defined using the priority system.
* Each analyst should not work more than 5 out of 7 days.
* Every shift break must consist by at least 2 consecutive days off.
* The solution must respect the vacations picked by the analysts.
* Each analyst can work up to a maximum of morning shifts. This bound is introduced in order to reduce disparity among analysts. This constraint can be turned off using the flag `--no-ms-cap`.
* An analyst cannot have too many or too few days off.
* Every day more analysts in MS than ES. Morning shifts are known to be more demanding.
* Every shift should not be composed by only new hired.
* For each analyst, avoid 2 night shifts too close to each other.
* A night shift must be preceeded by 2 days off and followed by 3. A night shift is composed by 4 consecutive days, but this is defined in the matrix design and it is not a constraint.
* At least one night shift for each analyst.