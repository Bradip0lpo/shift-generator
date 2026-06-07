from dataclasses import dataclass
from typing import Tuple

@dataclass
class OptimizerConfig:
	# Operational parameters
	time_limit: int = 120
	mode: int = 1
	relax_nights: bool = False
	ms_cap: int = 2 # Constraint 14
	nsupply: bool = True
	# Optimization Parameters
	max_working_ratio: Tuple[int, int]  = (5,7) # each employee should not work more than 5 out of 7 days
	noobs: int = 3 # every shift should not be composed by only the last n hired.
	night_multiplier: int = 10 # This works as a penalty for placing a single employee in a night shift. The higher the value, the higher the penalty.
	ms_cap_skip: float = 0.5 # Constraint 14
	past_shift_days: int = 28 # must be greater or equal than max_working_ratio[1]
	days_off_bound: Tuple[int, int] = (11,12)
	ns_bounds: Tuple[int, int] = (2,2)
	# Priority bounds for MS and ES shifts. The first element of the tuple is the minimum priority, and the second element is the maximum priority.
	ms_priority_bounds: Tuple[Tuple[int, int], ...] = (
		(3, 3), # Priority 0. It does NOT contribute in the object function. Recommended for holidays and weekends.
		(2, 5), # Priority 1.
		(3, 5), # Priority 2. Default priority level.
		(4, 5), # Priority 3.
	)
	es_priority_bounds: Tuple[Tuple[int, int], ...] = (
		(2, 3), # Priority 0. It does NOT contribute in the object function. Recommended for holidays and weekends.
		(2, 5), # Priority 1.
		(3, 5), # Priority 2. Default priority level.
		(3, 5), # Priority 3.
	)
	# Shift Labels definitions
	SB: str = "SB"
	MS: str = "MS"
	ES: str = "ES"
	NS: str = "NS"
	LEAVE: str = "LV"
	EMPTY: str = ""