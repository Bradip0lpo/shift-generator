# Shift Generator

## How to use?
* install required dependencies using: "python -m pip install -r dependencies.txt"
* usage: "python ShiftOptimizer.py --mode 1 --canvas path/to/canvas.xlsx -o path/to/output.csv"
* examples:
	- "python ShiftOptimizer.py --canvas april_canvas.xlsx -o april_shifts.csv"

## How to set up Canvas
TODO

## Shift Priority
Shift priorities are expressed as an integer in range (0,3):
* 0: Lowest Priority with a lower bound of 5 analysts. It does NOT contribute in the object function. Recommended for holidays and weekends.
* 1: Low Priority with a lower bound of 4 analysts. It contributes in the object function.
* 2: Medium Priority with a lower bound of 6 analysts. It contributes in the object function. Default priority level.
* 3: High Priority with a lower bound of 7 analysts. It contributes in the object function.

## Flags:
* --canvas: set your custom canvas file path
* -o: set your custom output file path
* --mode [0,1]: Thera are 2 objective functions available.
	- 0: Maximize number of days off
	- 1: Maximize analysts in working days (i.e. priority level != 0). This is the default mode.
* --time-limit: set time limit for the solver in seconds. Default value is 120 (2 min)
* --night-alone: enable the model to place a single analyst in a night shift. WARNING! Use with Caution!
* --no-ms-cap: remove the upper bound to the number of ms shifts an analyst can do. This bound is introduced in order to reduce disparity among analyst but, in some short-staff conditions, it leads to infeasible problems.