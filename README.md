# Shift Generator
Shift Generator is a workforce scheduling tool designed to efficiently allocate resources in shift-based working environments.

The application uses **Linear Programming (LP)** to generate mathematically optimized schedules.
The problem is modeled as a system of linear constraints and an objective function.
The optimization problem is then solved using the PuLP CBC solver (PULP_CBC_CMD).


## Usage
The tool provides 2 usage methods:
1. Streamlit Web UI (recommended)
2. Command Line Interface (CLI)

### Streamlit UI
Shift Generator is distributed with a Docker setup that provides a user-friendly web interface built with Streamlit.

Start the application with: `docker compose up`

Once the build is complete, open: `http://localhost:8501`

The application consists of 4 pages:
* `/` - Upload input files, run the optimizer, and view the generated schedule.
* `/model_config` - Customize optimization parameters and model configuration.
* `/shifts_analyzer` - Analyze generated schedules or upload existing schedules for better visualization.
* `/docu` - Built-in documentation page.

### Command Line Interface
Install the required dependencies: `pip install -r requirements.txt`

Display all available options: `python shift_generator_cli.py -h`

Common usage:
```
python shift_generator_cli.py -c examples/june_canvas.csv -p examples/may_shifts.csv -o examples/june_shifts.csv
```


## Input Files
The optimizer requires 2 input files:
* The Previous Schedule
* A Canvas describing the schedule to be generated

### Previous Schedule
This file contains the shifts immediately preceding the schedule being generated.

Historical data is required to ensure balanced scheduling and to avoid constraint violations at the boundary between consecutive schedules.

By default, the optimizer considers the last 28 days before the scheduling period (this value is configurable). Additional historical data may be present in the file and will be ignored.

The CSV file should be structured as follows:
* One column per employee, using the employee's name as the column header.
* One row per day.
* Each cell `(i, j)` contains a two-character shift code (see the Legend) representing the shift assigned to employee `j` on day `i`.
* Optionally, a column named "Date" may be included to store row labels.

### Canvas
The Canvas contains all information required to generate the new schedule, including employee requests, availability, and day priorities.

The CSV file should be structured as follows:
* One column per employee, using the employee's name as the column header. Employees should be ordered by seniority, with the most senior employees appearing first (leftmost columns). This enables the optimizer to avoid creating shifts staffed exclusively by newly hired employees.
* One row per day. There is no hard limit on the number of days that can be scheduled. However, the complexity of the optimization problem grows rapidly as the planning horizon increases. For best performance, it is recommended to keep the canvas shorter than **40 days**.
* Each cell `(i, j)` is either empty or contains a two-character shift code (see the Legend) representing a shift request for employee `j` on day `i`.
* An additional column named Priority specifying the priority level of each day.
* Optionally, a column named "Date" may be included to store row labels.

It is recommended to include at least **4 additional days** beyond the actual scheduling horizon and discard them from the final schedule.
This provides the optimizer with sufficient visibility near the end of the planning period and helps prevent undesirable edge cases, such as assigning the beginning of a night-shift rotation to an employee who would become unavailable immediately after the scheduling horizon ends.


## Output
Before returning the generated schedule, the optimizer reports the model status.

Possible statuses are:
* Optimal: The optimal solution was found.
* Time limit reached: The solver stopped because the configured time limit was exceeded. The returned schedule may still be feasible and useful. Check the reported objective score to evaluate solution quality.
* Infeasible: No feasible solution exists for the given constraints. This can have 2 causes:
    - a shortage of employees that make it impossible to satisfy all the requirements.
    - there is something wrong in the inputs.

The output schedule has the same structure as the Previous Schedule input:
* One column per employee.
* One row per day.
* Each cell `(i, j)` contains a two-character shift code representing the assigned shift.
* If the canvas included a "Date" column, its values are preserved in the output.


## Legend
The shift labels shown below are the default values and can be customized from the page `http://localhost:8501/model_config`.

| Code | Description |
|------|-------------|
| **MS** | Morning Shift (07:00–15:00) |
| **ES** | Evening Shift (15:00–23:00) |
| **NS** | Night Shift (23:00–07:00) |
| **SB** | Shift Break (day off) |
| **LV** | Vacation / unavailable for scheduling |


## Mathematical Model

The following notation is used throughout the mathematical formulation.

Symbol | Description
i | Calendar-day index
j | Employee index
k | Relative-day index
n | Night-shift rotation slot
I | Set of all calendar days considered by the model
I_F | Set of days belonging to the scheduling horizon
I_P | Set of historical days
J | Set of employees
N | Set of night-shift rotation slots
T | Total number of days, including historical days
P | Number of historical days
M | Number of employees
R | Maximum working-window length
N_0 | Number of newly hired employees
o | Night-shift rotation offset
n(i) | Night-shift slot associated with calendar day i
K | Minimum spacing between night-shift slots


\[
x^{MS}_{i,j},
x^{ES}_{i,j},
x^{NS}_{n,j},
x^{SB}_{i,j},
x^{LV}_{i,j}
\in \{0,1\}
\]


_objective_function

* _one_shift_per_day
* _no_ms_after_es
* _resource_allocation
* _consecutive_days_off
* _working_ratio
* _night_shifts_spacing
* _days_off_around_night_shifts
* _past_shifts
* _shift_requests
* _ms_es_balance
* _avoid_noobs_shifts
* _everyone_has_night_shift
* _proportional_morning_shifts_cap



## TODO
* complete this README and Docu
* improve streamlit UI
* Add a way to balance days off between employees since the constraint `_days_off_bounds` does not work well.
* remove all the assumptions based on the fact that the canvas would be around 30 days long.
