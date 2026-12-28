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

### 1. Sets and Indices

Let:

- $i \in D$ be an index representing a day.
- $j \in E$ be an index representing an employee.
- $n \in N$ be an index representing a night-shift slot. Night shifts are represented differently because a night shift is modeled as a four-day rotation rather than an independent daily assignment.
- $n(i): I \rightarrow N$ is a mapping function that associates each day index $i \in I$ with its corresponding night-shift slot $n \in N$.
- $p_i$ be the priority level assigned to day $i$.

Where:

- $D$ is the set of days in the scheduling horizon, including historical days required for boundary constraints.
- $E$ is the set of employees.
- $N$ is the set of night-shift slots.
- $D_{\text{new}}$ is the set of days for which a new schedule must be generated.

### 2. Decision Variables

The model uses binary decision variables to represent shift assignments.

For each employee $j$ and day $i$:

- $MS_{i,j} = 1$ if employee $j$ is assigned a Morning Shift (MS) on day $i$; otherwise $0$.
- $ES_{i,j} = 1$ if employee $j$ is assigned an Evening Shift (ES) on day $i$; otherwise $0$.
- $SB_{i,j} = 1$ if employee $j$ is assigned a Shift Break (SB) on day $i$; otherwise $0$.
- $LV_{i,j} = 1$ if employee $j$ is assigned Leave (LV) on day $i$; otherwise $0$.
- $NS_{n,j} = 1$ if employee $j$ is assigned to night-shift slot $n$; otherwise $0$.

All decision variables are binary:

$$
MS_{i,j} \; , \; ES_{i,j} \; , \; SB_{i,j} \; , \; LV_{i,j} \; , \; NS_{n,j} \in \{0,1\}
$$


### 4. Objective Functions

The optimizer supports two independent objective functions, selected through the configuration parameter `mode`.

Both objective functions are maximization problems.

#### 4.1 Mode 0: Maximize Days Off

The first objective maximizes the total number of Shift Break assignments across all employees and all days in the new scheduling horizon.

$$
\max Z_0 =
\sum_{i \in D_{\text{new}}}
\sum_{j \in E}
SB_{i,j}
$$

Since every employee must be assigned exactly one status per day, maximizing Shift Break assignments is equivalent to minimizing the total number of working assignments, subject to all scheduling constraints.

#### 4.2 Mode 1: Maximize Staffing on Working Days

The second objective maximizes the number of employees assigned to Morning and Evening Shifts on days with a priority level greater than zero.

$$
\max Z_1 =
\sum_{\substack{i \in D_{\text{new}} \\ p_i > 0}}
\sum_{j \in E}
\left( MS_{i,j} + ES_{i,j} \right)
$$

When night-shift relaxation is enabled, the objective also includes a weighted contribution from night-shift assignments:

$$
\max Z_1 =
\sum_{\substack{i \in D_{\text{new}} \\ p_i > 0}}
\sum_{j \in E}
\left( MS_{i,j} + ES_{i,j} \right)
+
\lambda
\sum_{n \in N_{\text{new}}}
\sum_{j \in E}
NS_{n,j}
$$

Where $\lambda$ is the configurable night-shift multiplier (`night_multiplier`). This acts as a penalty for assigning a single employee to a night shift. In fact, this multiplier can be seen as a potentially available large amount of point obtainable by placing more than one employee on every night shift.


### 5. Constraints

#### Constraint 1: Exactly One Assignment per Day

Every employee must have exactly one assignment for each day in the new scheduling horizon.

The possible assignments are Morning Shift, Evening Shift, Night Shift, Shift Break, and Leave.

$$
MS_{i,j} + ES_{i,j} + NS_{n(i),j} + SB_{i,j} + LV_{i,j} = 1
$$
$$
\forall i \in D_{\text{new}} \; , \quad \forall j \in E
$$

#### Constraint 2: No Morning Shift After an Evening Shift

An employee assigned to an Evening Shift cannot be assigned to a Morning Shift on the following day.

$$
ES_{i,j} + MS_{i+1,j} \leq 1
$$

For every consecutive pair of days in the scheduling horizon and every employee.

#### Constraint 3: Resource Allocation Bounds

The number of employees assigned to Morning and Evening Shifts must remain within the configured lower and upper bounds for each day's priority level.

Let:

- $L_{MS}[p]$ be the minimum number of employees required for a Morning Shift at priority level $p$.
- $U_{MS}[p]$ be the maximum number of employees allowed for a Morning Shift at priority level $p$.
- $L_{ES}[p]$ be the minimum number of employees required for an Evening Shift at priority level $p$.
- $U_{ES}[p]$ be the maximum number of employees allowed for an Evening Shift at priority level $p$.

Morning Shift bounds:

$$
L_{MS}[p_i] \leq
\sum_{j \in E} MS_{i,j}
\leq U_{MS}[p_i]
$$

Evening Shift bounds:

$$
L_{ES}[p_i] \leq
\sum_{j \in E} ES_{i,j}
\leq U_{ES}[p_i]
$$

Night-shift resource allocation is controlled by separate bounds.

Let:

- $L_{NS}$ be the minimum number of employees required per night-shift slot.
- $U_{NS}$ be the maximum number of employees allowed per night-shift slot.

For every new night-shift slot:

$$
L_{NS} \leq
\sum_{j \in E} NS_{n,j}
\leq U_{NS}
$$

When night-shift relaxation is enabled, the lower bound is replaced by $1$:

$$
1 \leq
\sum_{j \in E} NS_{n,j}
\leq U_{NS}
$$

This allows the optimizer to reduce night-shift staffing while ensuring that every required night-shift slot has at least one assigned employee.

#### Constraint 4: Days-Off Bounds (Disabled)

This constraint limits the number of Shift Break assignments per employee within the first 30 days of the new scheduling horizon.

Let:

- $L_{OFF}$ be the minimum number of days off.
- $U_{OFF}$ be the maximum number of days off.
- $D_{30}$ be the set containing the first 30 days of the new scheduling horizon, or all remaining days if the horizon is shorter.

The upper bound counts only Shift Break assignments:

$$
\sum_{i \in D_{30}} SB_{i,j} \leq U_{OFF}
$$

The lower bound counts both Shift Break and Leave assignments:

$$
\sum_{i \in D_{30}}
\left( SB_{i,j} + LV_{i,j} \right)
\geq L_{OFF}
$$

These constraints are currently disabled in the model.


#### Constraint 5: Consecutive Days Off

This constraint encourages employees to receive days off in pairs.

##### 5.5.1 Original Implementation (Disabled)

For an employee to have a Shift Break on day $i$, at least one adjacent day must also be a Shift Break or Leave.

$$
SB_{i,j} \leq
SB_{i-1,j} + SB_{i+1,j}
+ LV_{i-1,j} + LV_{i+1,j}
$$

An additional constraint limits consecutive Shift Break assignments:

$$
SB_{i,j} + SB_{i-1,j} + SB_{i+1,j} + SB_{i-2,j}
\leq 3
$$

This prevents four consecutive Shift Break assignments.

##### 5.5.2 Alternative Implementation: Consecutive Days Off Frequency (Enabled)

The alternative implementation introduces an auxiliary binary variable:

$$
CD_{i,j} \in \{0,1\}
$$

This variable identifies whether employee $j$ has two consecutive days off, where a day off includes either Shift Break or Leave.

The following constraints define the auxiliary variable:

$$
CD_{i,j} \leq SB_{i,j} + LV_{i,j}
$$

$$
CD_{i,j} \leq SB_{i-1,j} + LV_{i-1,j}
$$

$$
CD_{i,j} \geq
SB_{i,j} + SB_{i-1,j}
+ LV_{i,j} + LV_{i-1,j} - 1
$$

Together with the binary domain of $CD$, these constraints ensure that:

$$
CD_{i,j} =
\begin{cases}
1 & \text{if both days are days off} \\
0 & \text{otherwise}
\end{cases}
$$

A further constraint requires at least one pair of consecutive days off within every sliding window of eight days.

Let $W=8$ be the window size.

$$
\sum_{k=0}^{W-1} CD_{i-k,j} \geq 1
$$

For every employee and every applicable eight-day window.

This alternative implementation is the version currently enabled in the optimizer.

#### Constraint 6: Maximum Working Ratio

The optimizer limits the number of working assignments within a configurable sliding window for each employee.

Let:

- $R_{\max}$ be the maximum number of working days allowed.
- $W_{\max}$ be the length of the working-ratio window.

A working assignment includes Morning Shift, Evening Shift, and Night Shift.

$$
\sum_{k=0}^{W_{\max}-1}
\left(
MS_{i-k,j}
+ ES_{i-k,j}
+ NS_{n(i-k),j}
\right)
\leq R_{\max}
$$

For every employee and every applicable day in the scheduling horizon.

This constraint ensures that the number of working assignments within any evaluated window does not exceed the configured maximum.

#### Constraint 7: Minimum Spacing Between Night Shifts

An employee cannot be assigned to multiple night-shift slots within the configured spacing interval.

Let $S_{NS}$ be the minimum spacing parameter (`night_skip`).

The constraint is:

$$
\sum_{k=0}^{S_{NS}-1}
NS_{n-k,j} \leq 1
$$

For every employee and every applicable night-shift slot.

This ensures that two night-shift rotations assigned to the same employee are sufficiently separated.

#### Constraint 8: Days Off Around Night Shifts

Night-shift assignments impose additional restrictions on the employee's schedule.

For a night-shift slot $n$, define the corresponding daily index:

$$
q(n) = o + 4(n-1)
$$

The model uses this index to identify the days immediately before and after the night-shift rotation.

##### 8.1 Two Days Off Before a Night Shift

An employee assigned to a night-shift slot must have two days off immediately before the corresponding rotation.

Days off include Shift Break and Leave.

$$
SB_{q(n)-1,j} + SB_{q(n)-2,j}
+ LV_{q(n)-1,j} + LV_{q(n)-2,j}
\geq 2NS_{n,j}
$$

This constraint is applied when the two preceding days are within the modeled index range.

##### 8.2 No Leave Immediately After a Night Shift

The employee cannot be assigned Leave on the day immediately following the four-day night-shift rotation.

$$
NS_{n,j} + LV_{q(n)+4,j} \leq 1
$$

##### 8.3 No Morning or Evening Shifts Immediately After a Night Shift

For the three days following the four-day night-shift rotation, the employee cannot be assigned Morning or Evening Shifts.

$$
NS_{n,j} + MS_{k,j} + ES_{k,j} \leq 1
$$

For:

$$
k \in \{q(n)+4, q(n)+5, q(n)+6\}
$$

These constraints ensure that employees receive an appropriate recovery period following a night-shift rotation.

#### Constraint 9: Historical Shift Preservation

Historical assignments are fixed and cannot be changed by the optimizer.

Let:

- $H_{i,j}$ represent the historical assignment of employee $j$ on day $i$.
- $X_H[i,j]$ represent the decision variable corresponding to that assignment.

For each non-empty historical assignment:

$$
X_H[i,j] = 1
$$

More explicitly:

$$
H_{i,j} = MS \Rightarrow MS_{i,j} = 1
$$

$$
H_{i,j} = ES \Rightarrow ES_{i,j} = 1
$$

$$
H_{i,j} = SB \Rightarrow SB_{i,j} = 1
$$

$$
H_{i,j} = LV \Rightarrow LV_{i,j} = 1
$$

$$
H_{i,j} = NS \Rightarrow NS_{n(i),j} = 1
$$

The implementation aggregates all historical assignments into a single equality constraint:

$$
\sum_{(i,j)\in H} X_H[i,j] = |H|
$$

Where $|H|$ is the number of non-empty historical assignments.

Because all variables are binary, this equality forces every historical assignment to be preserved.

#### Constraint 10: Employee Requests and Availability

The Canvas defines employee requests and availability.

The optimizer interprets each non-empty cell as a restriction on the assignments that can be made.

Let $C_{i,j}$ represent the content of the Canvas cell for employee $j$ on day $i$.

The following rules apply.

##### 10.1 Empty Cell

An empty cell imposes no restriction on the assignment, except that Leave is not allowed unless explicitly requested.

$$
LV_{i,j} = 0
$$

##### 10.2 Shift Break Request

If an employee requests a Shift Break:

$$
C_{i,j} = SB
$$

Then the employee cannot be assigned a working shift:

$$
MS_{i,j} + ES_{i,j} + NS_{n(i),j} = 0
$$

##### 10.3 Morning Shift Request

If an employee requests a Morning Shift:

$$
C_{i,j} = MS
$$

Then Evening and Night Shifts are forbidden:

$$
ES_{i,j} + NS_{n(i),j} = 0
$$

##### 10.4 Evening Shift Request

If an employee requests an Evening Shift:

$$
C_{i,j} = ES
$$

Then Morning and Night Shifts are forbidden:

$$
MS_{i,j} + NS_{n(i),j} = 0
$$

##### 10.5 Leave Request

If an employee requests Leave:

$$
C_{i,j} = LV
$$

Then the employee must be assigned Leave:

$$
LV_{i,j} = 1
$$

Working shifts are forbidden:

$$
MS_{i,j} + ES_{i,j} + NS_{n(i),j} = 0
$$

Additionally, if the previous day is not a Night Shift, a Shift Break is forbidden:

$$
SB_{i,j} = 0
$$

This additional condition prevents a Leave request from being interpreted as an ordinary day off.

##### 10.6 Explicit Night Shift Assignments

Night shifts are also fixed when explicitly present in the Canvas.

For every night-shift assignment in the Canvas:

$$
NS_{n(i),j} = 1
$$

The night-shift assignments are aggregated into an equality constraint to ensure that all explicitly specified night shifts are preserved.

#### Constraint 11: Morning and Evening Shift Balance

The number of employees assigned to Morning Shifts must be greater than or equal to the number assigned to Evening Shifts on every day.

$$
\sum_{j \in E} ES_{i,j}
\leq
\sum_{j \in E} MS_{i,j}
$$

This ensures that Evening Shift staffing never exceeds Morning Shift staffing.

#### Constraint 12: Avoid Shifts Composed Exclusively of New Employees

Every shift must include at least one sufficiently experienced employee.

Let $E_{\text{senior}}$ be the set of employees excluding the `noobs` least senior employees.

For Morning Shifts:

$$
\sum_{j \in E_{\text{senior}}} MS_{i,j} \geq 1
$$

For Evening Shifts:

$$
\sum_{j \in E_{\text{senior}}} ES_{i,j} \geq 1
$$

For Night Shifts:

$$
\sum_{j \in E_{\text{senior}}} NS_{n,j} \geq 1
$$

These constraints ensure that no shift is staffed exclusively by newly hired employees.

The seniority ordering is determined by the employee column order in the Canvas.

#### Constraint 13: At Least One Night Shift per Available Employee

When night-shift relaxation is disabled, every employee considered available for night shifts must receive at least one night-shift assignment.

Let:

- $A_j = 1$ if employee $j$ is considered available for night shifts; otherwise $0$.
- $N_{\text{eligible}}$ be the set of night-shift slots considered by the optimizer.

For every employee with $A_j=1$:

$$
\sum_{n \in N_{\text{eligible}}} NS_{n,j} \geq 1
$$

Employees considered unavailable for night shifts are excluded from this requirement.

The set of eligible employees and night-shift slots is determined during preprocessing.

This constraint is disabled when night-shift relaxation is enabled.

#### Constraint 14: Morning Shift Distribution Caps

These constraints aim to reduce disparities in the number of Morning Shifts assigned to employees.

They apply only to employees whose Canvas contains a proportion of predefined assignments below the configured threshold.

Let:

- $F_j$ be the number of non-empty Canvas cells for employee $j$.
- $H$ be the number of days in the scheduling horizon.
- $\tau$ be the configured `ms_cap_skip` threshold.

An employee is subject to the Morning Shift cap only if:

$$
\frac{F_j}{H} < \tau
$$

Two alternative implementations are available.

##### 14.1 Static Morning Shift Cap

The static cap is calculated from the maximum Morning Shift staffing allowed by the daily priority bounds.

Let:

- $U_{MS}[p_i]$ be the maximum Morning Shift staffing for the priority level of day $i$.
- $|E|$ be the number of employees.

The maximum number of Morning Shifts allowed per employee is:

$$
C_{MS} =
\left\lfloor
\frac{
\sum_{i \in D_{\text{new}}} U_{MS}[p_i]
}{
|E|
}
\right\rfloor
$$

For every employee satisfying the eligibility condition:

$$
\sum_{i \in D_{\text{new}}} MS_{i,j}
\leq C_{MS}
$$

This constraint establishes a uniform upper bound on the number of Morning Shifts assigned to each eligible employee.

##### 14.2 Proportional Morning Shift Cap

The proportional implementation limits the number of Morning Shifts relative to the number of Evening Shifts assigned to each eligible employee.

$$
\sum_{i \in D_{\text{new}}} MS_{i,j}
\leq
2 \sum_{i \in D_{\text{new}}} ES_{i,j}
$$

This ensures that an employee cannot receive more than twice as many Morning Shifts as Evening Shifts.

The two implementations are mutually exclusive. The selected implementation depends on the configuration parameter `ms_cap`:

- `ms_cap = 1`: Static cap.
- `ms_cap = 2`: Proportional cap.
- Other values: No Morning Shift cap is applied.

### 6. Model Configuration and Conditional Constraints

Some constraints are activated or modified according to the optimizer configuration.

| Configuration | Behavior |
|---|---|
| `mode = 0` | Maximize Shift Break assignments. |
| `mode = 1` | Maximize staffing on working days. |
| `relax_nights = True` | Relax minimum night staffing and disable the requirement that every available employee receives a night shift. |
| `ms_cap = 1` | Enable the static Morning Shift cap. |
| `ms_cap = 2` | Enable the proportional Morning Shift cap. |
| `ms_cap = 0` | Disable Morning Shift caps. |

The following constraints are currently disabled in the model:

- Constraint 4: Days-Off Bounds.
- Constraint 5.5.1: Original Consecutive Days Off implementation.
- Constraint 14.1 or 14.2: Only one of these alternatives can be active, depending on configuration.

### 7. Problem Classification

The complete optimization problem is a Binary Linear Programming (BLP) problem.

It can be expressed in the following general form:

$$
\max Z
$$

Subject to:

$$
A x \leq b
$$

$$
C x = d
$$

$$
x \in \{0,1\}^{m}
$$

Where:

- $x$ is the vector containing all binary decision variables.
- $A$ and $C$ are coefficient matrices representing the inequality and equality constraints.
- $b$ and $d$ are the corresponding constraint bounds.
- $m$ is the total number of decision variables.
- $Z$ is the selected objective function.

All objective functions and constraints are linear in the decision variables.

The resulting model is solved using the CBC Mixed Integer Linear Programming solver through PuLP.




## TODO
* complete this README and Docu
* improve streamlit UI
* Add a way to balance days off between employees since the constraint `_days_off_bounds` does not work well.
* remove all the assumptions based on the fact that the canvas would be around 30 days long.
