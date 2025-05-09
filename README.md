# Shift Generator

## How to use?
* install required dependencies using: `python -m pip install -r dependencies.txt`
* usage: `python ShiftOptimizer.py --mode 1 --canvas path/to/canvas.xlsx -o path/to/output.csv`
* examples:
	- `python ShiftOptimizer.py --canvas examples/april_canvas.xlsx -o test_shifts.csv`

## How to set up Canvas
**IMPORTANT** Do not fill any cells outside the canvas table, as it would interfere with the number of available analysts or the number of days. Thus making the solution useless.

The canvas is a table containing the information needed to generate efficient shifts.
An example is available at `examples/april_canvas.xlsx`.
The number of columns and rows varies depending on the number of analysts and days respectively.
The first column is labeled `Priority` and it is used to define the **Shift Priority** of each day.
The second and third columns are not assigned, but it is suggested to use them to label the days, thus making the canvas more human readable.
The next columns are used for analysts, one for each analyst, labeled with their names.

Rows represent days. The first rows should contain the shifts of the last 28 days of the previous month (it is useless to assign a priority to these days).
Next, a row should be added for each day, assigning priority to it.
These rows should contain analysts' shift requests and vacations.

It is recommended to add some extra days (suggested 4) at the end of the month to prevent the tool to assign to a night cycle an analyst that goes on vacation on the first days of the next month. This extra days should be discarded from the solution.
There is no limit to the number of days that can be added, but each extra day will exponentially increase the problem complexity.


## Shift Priority
Shift priorities are expressed as an integer in range (0,3):
* 0: Lowest Priority with a lower bound of 3+2 analysts. It does NOT contribute in the object function. Recommended for holidays and weekends.
* 1: Low Priority with a lower bound of 2+2 analysts. It contributes in the object function.
* 2: Medium Priority with a lower bound of 3+3 analysts. It contributes in the object function. Default priority level.
* 3: High Priority with a lower bound of 4+3 analysts. It contributes in the object function.

## Flags:
* `--canvas`: set your custom canvas file path
* `-o`: set your custom output file path
* `--mode [0,1]`: Thera are 2 objective functions available.
	- 0: Maximize number of days off
	- 1: Maximize analysts in working days (i.e. priority level != 0). This is the default mode.
* `--time-limit`: set time limit for the solver in seconds. Default value is 120 (2 min)
* `--night-alone`: enable the model to place a single analyst in a night shift. WARNING! Use with Caution!
* `--no-ms-cap`: remove the upper bound to the number of ms shifts an analyst can do. This bound is introduced in order to reduce disparity among analysts but, in some short-staff conditions, it leads to infeasible problems.

## Understanding Output Logs
TODO

If no feasible solution is found, one can try lowering the assigned Shift Priorities or using the `--no-ms-cap` option (if necessary also the `--night-alone` option).

## Legend
* **MS**: Morning Shift (7:00 - 15:00)
* **ES**: Evening Shift (15:00 - 23:00)
* **NS**: Night Shift (23:00 - 7:00)
* **SB**: Shift Break i.e. a day off (the best shift)
* **Leave**: The analyst is on vacation (or no longer employed)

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