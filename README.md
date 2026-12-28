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

Mathematical Model

The Shift Generator problem is formulated as a Binary Linear Programming (BLP) problem.

The objective is to assign shifts to employees over a given planning horizon while satisfying operational requirements, employee requests, scheduling rules, and resource allocation constraints.

The model is implemented using PuLP and solved using the CBC solver.

1. Sets and Indices

Let:

i ∈ D be an index representing a day.
j ∈ E be an index representing an employee.
n ∈ N be an index representing a night-shift slot.
p_i be the priority level assigned to day i.

Where:

D is the set of days in the scheduling horizon, including the historical days required for boundary constraints.
E is the set of employees.
N is the set of night-shift slots.

The following subsets are also defined:

D_new: days for which a new schedule must be generated.
D_past: days belonging to the historical schedule.
N_new: night-shift slots available for assignment in the new scheduling horizon.
E_senior: employees considered sufficiently experienced, excluding the noobs least senior employees.
2. Decision Variables

The model uses binary decision variables to represent the assignment of shifts to employees.

For each employee j and day i:

MS[i,j] = 1 if employee j is assigned a Morning Shift (MS) on day i; otherwise 0.
ES[i,j] = 1 if employee j is assigned an Evening Shift (ES) on day i; otherwise 0.
SB[i,j] = 1 if employee j is assigned a Shift Break (SB) on day i; otherwise 0.
LV[i,j] = 1 if employee j is assigned Leave (LV) on day i; otherwise 0.

Night shifts are represented differently because a night shift is modeled as a four-day rotation rather than an independent daily assignment.

NS[n,j] = 1 if employee j is assigned night-shift slot n; otherwise 0.

All decision variables are binary:

math
MS[i,j], ES[i,j], SB[i,j], LV[i,j], NS[n,j] \in \{0,1\}

3. Night-Shift Representation

Night shifts are modeled using a dedicated index rather than the daily index.

Let:

o be the night-shift offset.
n be the night-shift slot.
i be the corresponding daily index.

The conversion from a daily index to a night-shift slot is:

math
n(i) = \left\lfloor \frac{i-o}{4} \right\rfloor + 1


Consequently, four consecutive daily indices map to the same night-shift variable.

This means that assigning an employee to a night-shift slot implicitly reserves that employee for the corresponding four-day night-shift rotation.

The number of night-shift slots is calculated as:

math
|N| = \left\lceil \frac{T-o}{4} \right\rceil + 1


where T is the total number of days in the model.

The first night-shift slot available for new assignments is:

math
n_{\text{first}} =
\left\lceil \frac{P-o}{4} \right\rceil + 1


where P is the number of historical days.

The additional slot provides coverage for night rotations extending beyond the scheduling horizon.

4. Objective Functions

The optimizer supports two independent objective functions, selected through the configuration parameter mode.

Both objective functions are maximization problems.

4.1 Mode 0: Maximize Days Off

The first objective maximizes the total number of Shift Break assignments across all employees and all days in the new scheduling horizon.

math
\max Z_0 =
\sum_{i \in D_{\text{new}}}
\sum_{j \in E}
SB[i,j]


Since every employee must be assigned exactly one status per day, maximizing Shift Break assignments is equivalent to minimizing the total number of working assignments, subject to all scheduling constraints.

4.2 Mode 1: Maximize Staffing on Working Days

The second objective maximizes the number of employees assigned to Morning and Evening Shifts on days with a priority level greater than zero.

math
\max Z_1 =
\sum_{\substack{i \in D_{\text{new}} \\ p_i > 0}}
\sum_{j \in E}
\left( MS[i,j] + ES[i,j] \right)


When night-shift relaxation is enabled, the objective also includes a weighted contribution from night-shift assignments:

math
\max Z_1 =
\sum_{\substack{i \in D_{\text{new}} \\ p_i > 0}}
\sum_{j \in E}
\left( MS[i,j] + ES[i,j] \right)
+
\lambda
\sum_{n \in N_{\text{new}}}
\sum_{j \in E}
NS[n,j]


where:

λ is the configurable night-shift multiplier (night_multiplier).
The additional term is included only when night-shift relaxation is enabled.
5. Constraints
Constraint 1: Exactly One Assignment per Day

Every employee must have exactly one assignment for each day in the new scheduling horizon.

The possible assignments are Morning Shift, Evening Shift, Night Shift, Shift Break, and Leave.

math
MS[i,j] + ES[i,j] + NS[n(i),j] + SB[i,j] + LV[i,j] = 1


For every:

math
i \in D_{\text{new}}, \quad j \in E

Constraint 2: No Morning Shift After an Evening Shift

An employee assigned to an Evening Shift cannot be assigned to a Morning Shift on the following day.

math
ES[i,j] + MS[i+1,j] \leq 1


For every consecutive pair of days in the scheduling horizon and every employee.

Constraint 3: Resource Allocation Bounds

The number of employees assigned to Morning and Evening Shifts must remain within the configured lower and upper bounds for each day's priority level.

Let:

L_MS[p] be the minimum number of employees required for a Morning Shift at priority level p.
U_MS[p] be the maximum number of employees allowed for a Morning Shift at priority level p.
L_ES[p] be the minimum number of employees required for an Evening Shift at priority level p.
U_ES[p] be the maximum number of employees allowed for an Evening Shift at priority level p.

Morning Shift bounds:

math
L_{MS}[p_i] \leq
\sum_{j \in E} MS[i,j]
\leq U_{MS}[p_i]


Evening Shift bounds:

math
L_{ES}[p_i] \leq
\sum_{j \in E} ES[i,j]
\leq U_{ES}[p_i]


These constraints apply to every day in the new scheduling horizon.

Night-shift resource allocation is controlled by separate bounds.

Let:

L_NS be the minimum number of employees required per night-shift slot.
U_NS be the maximum number of employees allowed per night-shift slot.

For every new night-shift slot:

math
L_{NS} \leq
\sum_{j \in E} NS[n,j]
\leq U_{NS}


When night-shift relaxation is enabled, the lower bound is replaced by 1:

math
1 \leq
\sum_{j \in E} NS[n,j]
\leq U_{NS}


This allows the optimizer to reduce night-shift staffing while ensuring that every required night-shift slot has at least one assigned employee.

Constraint 4: Days-Off Bounds (Disabled)

This constraint limits the number of Shift Break assignments per employee within the first 30 days of the new scheduling horizon.

Let:

L_OFF be the minimum number of days off.
U_OFF be the maximum number of days off.

The upper bound counts only Shift Break assignments:

math
\sum_{i \in D_{30}} SB[i,j] \leq U_{OFF}


The lower bound counts both Shift Break and Leave assignments:

math
\sum_{i \in D_{30}}
\left( SB[i,j] + LV[i,j] \right)
\geq L_{OFF}


where D_30 is the set containing the first 30 days of the new scheduling horizon, or all remaining days if the horizon is shorter.

These constraints are currently disabled in the model.

Constraint 5: Consecutive Days Off

This constraint encourages employees to receive days off in pairs.

For an employee to have a Shift Break on day i, at least one adjacent day must also be a Shift Break or Leave.

math
SB[i,j] \leq
SB[i-1,j] + SB[i+1,j]
+ LV[i-1,j] + LV[i+1,j]


This constraint is applied to the days where both neighboring indices are available in the model.

An additional constraint limits consecutive Shift Break assignments.

math
SB[i,j] + SB[i-1,j] + SB[i+1,j] + SB[i-2,j]
\leq 3


This prevents four consecutive Shift Break assignments.

Alternative implementation: Consecutive Days Off Frequency

An alternative implementation introduces an auxiliary binary variable:

math
CD[i,j] \in \{0,1\}


This variable identifies whether employee j has two consecutive days off, where a day off includes either Shift Break or Leave.

The following constraints define the auxiliary variable:

math
CD[i,j] \leq SB[i,j] + LV[i,j]

math
CD[i,j] \leq SB[i-1,j] + LV[i-1,j]

math
CD[i,j] \geq
SB[i,j] + LV[i,j]
+ SB[i-1,j] + LV[i-1,j] - 1


Together with the binary domain of CD, these constraints ensure that:

math
CD[i,j] = 1


if and only if both day i and day i-1 are days off.

A further constraint requires at least one pair of consecutive days off within every sliding window of eight days.

Let W = 8 be the window size.

math
\sum_{k=0}^{W-1} CD[i-k,j] \geq 1


For every employee and every applicable eight-day window.

This alternative implementation is the version currently enabled in the optimizer.

Constraint 6: Maximum Working Ratio

The optimizer limits the number of working assignments within a configurable sliding window for each employee.

Let:

R_MAX be the maximum number of working days allowed.
W_MAX be the length of the working-ratio window.

A working assignment includes Morning Shift, Evening Shift, and Night Shift.

math
\sum_{k=0}^{W_{\text{MAX}}-1}
\left(
MS[i-k,j]
+ ES[i-k,j]
+ NS[n(i-k),j]
\right)
\leq R_{\text{MAX}}


For every employee and every applicable day in the scheduling horizon.

This constraint ensures that the number of working assignments within any evaluated window does not exceed the configured maximum.

Constraint 7: Minimum Spacing Between Night Shifts

An employee cannot be assigned to multiple night-shift slots within the configured spacing interval.

Let S_NS be the minimum spacing parameter (night_skip).

The constraint is:

math
\sum_{k=0}^{S_{\text{NS}}-1}
NS[n-k,j] \leq 1


For every employee and every applicable night-shift slot.

This ensures that two night-shift rotations assigned to the same employee are sufficiently separated.

The spacing parameter is calculated adaptively using the number of experienced employees.

Initially:

math
S_{\text{NS}} =
\left\lfloor
\frac{|E| - N_{\text{NOOBS}}}{2}
\right\rfloor


where N_NOOBS is the number of employees excluded from the experienced-employee group.

When night-supply preprocessing is enabled, the parameter is recalculated using the number of experienced employees considered available for night assignments:

math
S_{\text{NS}} =
\left\lfloor
\frac{|E_{\text{available}}|}{2}
\right\rfloor


The resulting value is used by the night-shift spacing constraint.

Constraint 8: Days Off Around Night Shifts

Night-shift assignments impose additional restrictions on the employee's schedule.

For a night-shift slot n, define the corresponding daily index:

math
q(n) = o + 4(n-1)


The model uses this index to identify the days immediately before and after the night-shift rotation.

8.1 Two Days Off Before a Night Shift

An employee assigned to a night-shift slot must have two days off immediately before the corresponding rotation.

Days off include Shift Break and Leave.

math
SB[q(n)-1,j] + SB[q(n)-2,j]
+ LV[q(n)-1,j] + LV[q(n)-2,j]
\geq 2NS[n,j]


This constraint is applied when the two preceding days are within the modeled index range.

8.2 No Leave Immediately After a Night Shift

The employee cannot be assigned Leave on the day immediately following the four-day night-shift rotation.

math
NS[n,j] + LV[q(n)+4,j] \leq 1

8.3 No Morning or Evening Shifts Immediately After a Night Shift

For the three days following the four-day night-shift rotation, the employee cannot be assigned Morning or Evening Shifts.

math
NS[n,j] + MS[k,j] + ES[k,j] \leq 1


For:

math
k \in \{q(n)+4, q(n)+5, q(n)+6\}


These constraints ensure that employees receive an appropriate recovery period following a night-shift rotation.

Constraint 9: Historical Shift Preservation

Historical assignments are fixed and cannot be changed by the optimizer.

Let:

H[i,j] represent the historical assignment of employee j on day i.
X_H[i,j] represent the decision variable corresponding to that assignment.

For each non-empty historical assignment:

math
X_H[i,j] = 1


More explicitly:

math
H[i,j] = MS \Rightarrow MS[i,j] = 1

math
H[i,j] = ES \Rightarrow ES[i,j] = 1

math
H[i,j] = SB \Rightarrow SB[i,j] = 1

math
H[i,j] = LV \Rightarrow LV[i,j] = 1

math
H[i,j] = NS \Rightarrow NS[n(i),j] = 1


The implementation aggregates all historical assignments into a single equality constraint:

math
\sum_{(i,j)\in H} X_H[i,j] = |H|


where |H| is the number of non-empty historical assignments.

Because all variables are binary, this equality forces every historical assignment to be preserved.

Constraint 10: Employee Requests and Availability

The Canvas defines employee requests and availability.

The optimizer interprets each non-empty cell as a restriction on the assignments that can be made.

Let C[i,j] represent the content of the Canvas cell for employee j on day i.

The following rules apply.

10.1 Empty Cell

An empty cell imposes no restriction on the assignment, except that Leave is not allowed unless explicitly requested.

math
LV[i,j] = 0

10.2 Shift Break Request

If an employee requests a Shift Break:

math
C[i,j] = SB


then the employee cannot be assigned a working shift:

math
MS[i,j] + ES[i,j] + NS[n(i),j] = 0

10.3 Morning Shift Request

If an employee requests a Morning Shift:

math
C[i,j] = MS


then Evening and Night Shifts are forbidden:

math
ES[i,j] + NS[n(i),j] = 0

10.4 Evening Shift Request

If an employee requests an Evening Shift:

math
C[i,j] = ES


then Morning and Night Shifts are forbidden:

math
MS[i,j] + NS[n(i),j] = 0

10.5 Leave Request

If an employee requests Leave:

math
C[i,j] = LV


then the employee must be assigned Leave:

math
LV[i,j] = 1


Working shifts are forbidden:

math
MS[i,j] + ES[i,j] + NS[n(i),j] = 0


Additionally, if the previous day is not a Night Shift, a Shift Break is forbidden:

math
SB[i,j] = 0


This additional condition prevents a Leave request from being interpreted as an ordinary day off.

10.6 Explicit Night Shift Assignments

Night shifts are also fixed when explicitly present in the Canvas.

For every night-shift assignment in the Canvas:

math
NS[n(i),j] = 1


The night-shift assignments are aggregated into an equality constraint to ensure that all explicitly specified night shifts are preserved.

Constraint 11: Morning and Evening Shift Balance

The number of employees assigned to Morning Shifts must be greater than or equal to the number assigned to Evening Shifts on every day.

math
\sum_{j \in E} ES[i,j]
\leq
\sum_{j \in E} MS[i,j]


This ensures that Evening Shift staffing never exceeds Morning Shift staffing.

Constraint 12: Avoid Shifts Composed Exclusively of New Employees

Every shift must include at least one sufficiently experienced employee.

Let E_senior be the set of employees excluding the noobs least senior employees.

For Morning Shifts:

math
\sum_{j \in E_{\text{senior}}} MS[i,j] \geq 1


For Evening Shifts:

math
\sum_{j \in E_{\text{senior}}} ES[i,j] \geq 1


For Night Shifts:

math
\sum_{j \in E_{\text{senior}}} NS[n,j] \geq 1


These constraints ensure that no shift is staffed exclusively by newly hired employees.

The seniority ordering is determined by the employee column order in the Canvas.

Constraint 13: At Least One Night Shift per Employee

When night-shift relaxation is disabled, every employee considered available for night assignments must receive at least one night-shift assignment.

Let E_available be the set of employees identified as available for night assignments during preprocessing.

For every employee in this set:

math
\sum_{n \in N_{\text{new}}} NS[n,j] \geq 1


The implementation may exclude the final night-shift slot when the scheduling horizon exceeds 31 days.

This constraint is disabled when night-shift relaxation is enabled.

Constraint 14: Morning Shift Distribution Cap

This constraint aims to reduce disparities in the number of Morning Shifts assigned to different employees.

It is applied only to employees whose Canvas contains a sufficiently low proportion of predefined assignments.

Let:

S[j] be the number of non-empty Canvas cells for employee j.
T_new be the number of days in the new scheduling horizon.
C_SKIP be the configurable threshold (ms_cap_skip).

The constraint is applied only if:

math
\frac{S[j]}{T_{\text{new}}} < C_{\text{SKIP}}


Two alternative implementations are available.

14.1 Static Morning Shift Cap

The maximum number of Morning Shifts per employee is calculated using the upper bounds configured for each day.

Let U_MS[p_i] be the maximum Morning Shift staffing requirement for day i.

The static cap is:

math
C_{\text{MS}} =
\left\lfloor
\frac{
\sum_{i \in D_{\text{new}}} U_{MS}[p_i]
}{
|E|
}
\right\rfloor


For each employee to whom the constraint applies:

math
\sum_{i \in D_{\text{new}}} MS[i,j]
\leq C_{\text{MS}}


This prevents an employee from receiving more than the average maximum Morning Shift allocation.

14.2 Proportional Morning Shift Cap

The alternative implementation limits the number of Morning Shifts relative to Evening Shifts assigned to each employee.

For each employee to whom the constraint applies:

math
\sum_{i \in D_{\text{new}}} MS[i,j]
\leq
2
\sum_{i \in D_{\text{new}}} ES[i,j]


This ensures that the number of Morning Shifts assigned to an employee cannot exceed twice the number of Evening Shifts assigned to that employee.

Only one of these two implementations is enabled at a time, depending on the configuration parameter ms_cap.

6. Night-Shift Availability Preprocessing

Before constructing the optimization model, the optimizer performs a preprocessing step to identify employees who can receive new night-shift assignments.

This preprocessing does not introduce additional optimization variables or constraints directly. Instead, it determines which employees are eligible for the constraint requiring at least one night shift.

For each employee, the algorithm:

Searches the historical and current Canvas for the most recent night-shift assignment.
Determines the corresponding night-shift slot.
Checks whether enough night-shift slots have elapsed since the previous assignment.
Checks the availability of the employee around the candidate night-shift rotation.
Marks the employee as available if at least one eligible slot exists.

The minimum spacing requirement is based on the adaptive parameter:

math
S_{\text{NS}} =
\left\lfloor
\frac{|E_{\text{available}}|}{2}
\right\rfloor


where E_available initially contains the employees identified as available for night assignments.

The algorithm also excludes the final night-shift slot from certain availability checks when the scheduling horizon exceeds 31 days.

This preprocessing step reduces the risk of imposing impossible night-shift requirements on employees who cannot receive any new night assignments.

7. Model Summary

The optimization model can be summarized as follows:

math
\begin{aligned}
\max \quad & Z_0 \text{ or } Z_1 \\
\text{subject to:} \\
& \text{Exactly one assignment per day} \\
& \text{No Evening-to-Morning transitions} \\
& \text{Morning and Evening staffing bounds} \\
& \text{Night-shift staffing bounds} \\
& \text{Consecutive days-off requirements} \\
& \text{Maximum working ratio} \\
& \text{Night-shift spacing} \\
& \text{Recovery days around night shifts} \\
& \text{Historical shift preservation} \\
& \text{Employee requests and availability} \\
& \text{Morning/Evening staffing balance} \\
& \text{Experienced employee requirements} \\
& \text{Minimum night-shift allocation} \\
& \text{Morning Shift distribution cap} \\
& MS[i,j], ES[i,j], SB[i,j], LV[i,j] \in \{0,1\} \\
& NS[n,j] \in \{0,1\}
\end{aligned}


The final schedule is therefore a feasible assignment of binary decision variables that maximizes the selected objective function while satisfying all enabled constraints.

The model is solved using the CBC Mixed-Integer Linear Programming solver through PuLP.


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
