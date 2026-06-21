from .config import OptimizerConfig
from dataclasses import dataclass
import numpy as np
import pulp
import time


@dataclass
class OptimizerInput:
	canvas: np.ndarray
	priorities: np.ndarray
	past_shifts: np.ndarray

@dataclass
class OptimizerResult:
	status: str
	solution: np.ndarray
	score: float
	runtime_sec: int


class Optimizer:
	config: OptimizerConfig
	canvas: np.ndarray
	priorities: np.ndarray
	# Model variables
	model: pulp.LpProblem
	vMS: pulp.LpVariable.dicts
	vES: pulp.LpVariable.dicts
	vSB: pulp.LpVariable.dicts
	vNS: pulp.LpVariable.dicts
	vLV: pulp.LpVariable.dicts
	# General variables
	offset: int
	employees: int
	past_days: int
	tot_days: int
	first_night: int
	night_slots: int
	night_offset: int
	night_skip: int
	night_available: list


	def __init__(self, config: OptimizerConfig):
		self.config = config


	def _day2night(self, index):
		slot = (index - self.night_offset) // 4
		return slot + 1
	
	def _nights_preprocessing(self):
		# find Night Shift Offset
		self.night_offset = 0
		for j in range(self.employees):
			if self.canvas[0][j] == self.config.NS:
				for i in range(self.past_days):
					if self.canvas[i][j] != self.config.NS:
						self.night_offset = i
						break
				break
		# find number of night shifts required
		self.night_slots = (self.tot_days - self.night_offset) // 4 + ((self.tot_days - self.night_offset) % 4 > 0) # round up
		self.night_slots += 1
		# find first empty night
		self.first_night = (self.past_days - self.night_offset) // 4 + ((self.past_days - self.night_offset) % 4 > 0)
		self.first_night += 1
		# check night availability
		self.night_skip = ((self.employees - self.config.noobs) // 2) # adaptive night skip
		self.night_available = [True for a in range(self.employees)]
		if self.config.nsupply:
			for j in range(self.employees):
				last_night = 0
				for i in range(self.tot_days - self.night_offset):
					ix = self.tot_days - i - 1
					if self.canvas[ix][j] == self.config.NS:
						last_night = self._day2night(ix)
						break
				end_slot = self.night_slots
				if self.tot_days - self.past_days > 31:
					end_slot -= 1
				for n in range(self.first_night, end_slot):
					if n >= last_night + self.night_skip:
						self.night_available[j] = True
						index = self.night_offset + (n-1)*4
						for k in range(5):
							if index+k < self.tot_days and self.canvas[index+k][j] != self.config.NS and self.canvas[index+k][j] != self.config.EMPTY:
								self.night_available[j] = False
						if self.night_available[j]:
							break
			# recompute night skip
			av = 0
			for j in range(self.employees - self.config.noobs):
				if self.night_available[j]: av += 1
			self.night_skip = av // 2


	# Constraint 1: one shift per day
	def _one_shift_per_day(self):
		for i in range(self.past_days, self.tot_days):
			for j in range(self.employees):
				self.model += self.vMS[i][j] + self.vES[i][j] + self.vNS[self._day2night(i)][j] + self.vSB[i][j] + self.vLV[i][j] == 1

	# Constraint 2: ES cannot be followed by MS
	def _no_ms_after_es(self):
		for i in range(self.past_days, self.tot_days - 1):
			for j in range(self.employees):
				self.model += self.vES[i][j] + self.vMS[i + 1][j] <= 1

	# Constraint 3: each shift should satisfy resource allocation constraints
	def _resource_allocation(self):
		for i in range(self.past_days, self.tot_days):
			vm = None
			ve = None
			for j in range(self.employees):
				vm += self.vMS[i][j]
				ve += self.vES[i][j]
			p = self.priorities[i - self.past_days]
			# lower bound
			self.model += vm >= self.config.ms_priority_bounds[p][0]
			self.model += ve >= self.config.es_priority_bounds[p][0]
			# upper bound
			self.model += vm <= self.config.ms_priority_bounds[p][1]
			self.model += ve <= self.config.es_priority_bounds[p][1]
		# night bounds
		for i in range(self.first_night, self.night_slots):
			vn = None
			for j in range(self.employees):
				vn += self.vNS[i][j]
			if self.config.relax_nights:
				self.model += vn >= 1
			else:
				self.model += vn >= self.config.ns_bounds[0]
			self.model += vn <= self.config.ns_bounds[1]

	# Constraint 4: set days off bounds
	def _days_off_bounds(self):
		for j in range(self.employees):
			sumSBu = None
			sumSBl = None
			for i in range(self.past_days, min(self.tot_days, self.past_days+30)):
				sumSBu += self.vSB[i][j]
				sumSBl += self.vSB[i][j] + self.vLV[i][j] # lower bound counts even Leaves as days off
			self.model += sumSBu <= self.config.days_off_bound[1]
			self.model += sumSBl >= self.config.days_off_bound[0]

	# Constraint 5: days off should come in pairs
	def _consecutive_days_off(self):
		for j in range(self.employees):
			for i in range(self.past_days-1, self.tot_days-1):
				self.model += self.vSB[i][j] - self.vSB[i-1][j] - self.vSB[i+1][j] - self.vLV[i-1][j] - self.vLV[i+1][j] <= 0
				self.model += self.vSB[i][j] + self.vSB[i-1][j] + self.vSB[i+1][j]  + self.vSB[i-2][j] <= 3 # at most n consecutive days off
	def _consecutive_days_off_v2(self):
		window = 8
		# initialize auxiliary matrix to identify Consecutive Days Off
		self.vCD = pulp.LpVariable.dicts('ConsecutiveDaysOff', (range(self.offset+1, self.tot_days), range(self.employees)), 0, 1, 'Binary')
		for j in range(self.employees):
			for i in range(self.offset+1, self.tot_days):
				self.model += self.vCD[i][j] <= self.vSB[i][j] + self.vLV[i][j]
				self.model += self.vCD[i][j] <= self.vSB[i-1][j] + self.vLV[i-1][j]
				self.model += self.vCD[i][j] >= self.vSB[i][j] + self.vSB[i-1][j] + self.vLV[i][j] + self.vLV[i-1][j] - 1
		# apply constraints on Consecutive Days Off frequency
		for j in range(self.employees):
			for i in range(self.offset+1 + window, self.tot_days):
				v = None
				for k in range(window):
					v += self.vCD[i-k][j]
				self.model += v >= 1

	# Constraint 6: the working ratio should be respected for each employee
	def _working_ratio(self):
		for j in range(self.employees):
			for i in range(self.past_days, self.tot_days):
				v = None
				for k in range(self.config.max_working_ratio[1]):
					v += self.vMS[i-k][j] + self.vES[i-k][j] + self.vNS[self._day2night(i-k)][j]
				self.model += v <= self.config.max_working_ratio[0]

	# Constraint 7: avoid 2 night shifts too close to each other
	def _night_shifts_spacing(self):
		for i in range(self.first_night, self.night_slots):
			for j in range(self.employees):
				v = None
				for k in range(self.night_skip):
					v += self.vNS[i-k][j]
				self.model += v <= 1

	# Constraint 8: set days off before and after night shift
	def _days_off_around_night_shifts(self):
		for i in range(self.first_night-2, self.night_slots):
			for j in range(self.employees):
				index = self.night_offset + (i-1)*4
				if index-2 >= self.offset: self.model += self.vSB[index-1][j] + self.vSB[index-2][j] + self.vLV[index-1][j] + self.vLV[index-2][j] >= 2*self.vNS[i][j]
				if index+4 < self.tot_days: self.model += self.vNS[i][j] + self.vLV[index+4][j] <= 1 # the day after a night shift cannot be a leave
				for k in range(index+4,index+7):
					if k >= self.tot_days:
						break
					self.model += self.vNS[i][j] + self.vMS[k][j] + self.vES[k][j] <= 1

	# Constraint 9: place past shifts
	def _past_shifts(self):
		set_past = None
		past_counter = 0
		for i in range(self.offset, self.past_days):
			for j in range(self.employees):
				s = self.canvas[i][j]
				if s != self.config.EMPTY:
					past_counter += 1
				if s == self.config.SB:
					set_past += self.vSB[i][j]
				if s == self.config.MS:
					set_past += self.vMS[i][j]
				if s == self.config.ES:
					set_past += self.vES[i][j]
				if s == self.config.NS:
					set_past += self.vNS[self._day2night(i)][j]
				if s == self.config.LEAVE:
					set_past += self.vLV[i][j]
		self.model += set_past == past_counter

	# Constraint 10: place employees requests
	def _shift_requests(self):
		set_requests = None
		for j in range(self.employees):
			for i in range(self.past_days, self.tot_days):
				s = self.canvas[i][j]
				if s != self.config.LEAVE:
					set_requests += self.vLV[i][j] # needed to prevent fake leaves
				if s == self.config.SB:
					set_requests += self.vMS[i][j] + self.vES[i][j] + self.vNS[self._day2night(i)][j]
				if s == self.config.MS:
					set_requests += self.vES[i][j] + self.vNS[self._day2night(i)][j]
				if s == self.config.ES:
					set_requests += self.vMS[i][j] + self.vNS[self._day2night(i)][j]
				if s == self.config.LEAVE:
					set_requests += self.vMS[i][j] + self.vES[i][j] + self.vNS[self._day2night(i)][j]
					if self.canvas[i-1][j] != self.config.NS: # this prevents common errors in the canvas
						set_requests += self.vSB[i][j]
		self.model += set_requests == 0
		# set nights
		set_nights = None
		night_counter = 0
		for i in range(self.night_offset, self.tot_days):
			for j in range(self.employees):
				s = self.canvas[i][j]
				if s == self.config.NS:
					set_nights += self.vNS[self._day2night(i)][j]
					night_counter += 1
		self.model += set_nights == night_counter

	# Constraint 11: every day more employees in MS than ES
	def _ms_es_balance(self):
		for i in range(self.past_days, self.tot_days):
			vm = None
			ve = None
			for j in range(self.employees):
				vm += self.vMS[i][j]
				ve += self.vES[i][j]
			self.model += ve <= vm

	# Constraint 12: avoid shifts composed by only noobs
	def _avoid_noobs_shifts(self):
		for i in range(self.first_night, self.night_slots):
			v = None
			for j in range(self.employees - self.config.noobs):
				v += self.vNS[i][j]
			self.model += v >= 1
		for i in range(self.past_days, self.tot_days):
			vm = None
			ve = None
			for j in range(self.employees - self.config.noobs):
				vm += self.vMS[i][j]
				ve += self.vES[i][j]
			self.model += vm >= 1
			self.model += ve >= 1

	# Constraint 13: at least one night shift for each employee
	def _everyone_has_night_shift(self):
		end_slot = self.night_slots
		if self.tot_days - self.past_days > 31:
			end_slot -= 1
		for j in range(self.employees):
			v = None
			if self.night_available[j]:
				for i in range(self.first_night, end_slot):
					v += self.vNS[i][j]
				self.model += v >= 1

	# Constraint 14: set morning shifts cap. This aims to balance the disparities across employees
	# Constraint 14a: static cap
	def _static_morning_shifts_cap(self):
		maxMS = 0
		for p in self.priorities:
			maxMS += self.config.ms_priority_bounds[p][1]
		maxMS = maxMS // self.employees
		for j in range(self.employees):
			settled = 0
			for i in range(self.past_days, self.tot_days):
				settled += self.canvas[i][j] != self.config.EMPTY
			if settled/(self.tot_days - self.past_days) < self.config.ms_cap_skip:
				sumMS = None
				for i in range(self.past_days, self.tot_days):
					sumMS += self.vMS[i][j]
				self.model += sumMS <= maxMS
	# Constraint 14b: proportional cap
	def _proportional_morning_shifts_cap(self):
		for j in range(self.employees):
			settled = 0
			for i in range(self.past_days, self.tot_days):
				settled += self.canvas[i][j] != self.config.EMPTY
			if settled/(self.tot_days - self.past_days) < self.config.ms_cap_skip:
				sumMS = None
				sumES = None
				for i in range(self.past_days, self.tot_days):
					sumMS += self.vMS[i][j]
					sumES += self.vES[i][j]
				self.model += sumMS <= 2*sumES


	def _objective_function(self, mode):
		obj_func = None
		# Maximize number of days off
		if mode == 0:
			for i in range(self.past_days, self.tot_days):
				for j in range(self.employees):
					obj_func += self.vSB[i][j] # equivalent to pulp.LpMinimize the sum vMS[i][j] + vES[i][j] + vNS[i][j]
		# Maximize employees in working days (i.e. priority level != 0)
		elif mode == 1:
			for i in range(self.past_days, self.tot_days):
				if self.priorities[i - self.past_days] > 0:
					for j in range(self.employees):
						obj_func += self.vMS[i][j] + self.vES[i][j]
			if self.config.relax_nights:
				for i in range(self.first_night, self.night_slots):
					for j in range(self.employees):
						obj_func += self.config.night_multiplier * self.vNS[i][j]
		# Add Objective Function to Model
		self.model += obj_func


	def _define_model(self, problem: OptimizerInput):
		# Analyze the input
		self.past_days = self.config.past_shift_days
		self.canvas = np.concatenate((problem.past_shifts[-self.past_days:], problem.canvas), axis=0)
		self.offset = self.past_days - self.config.max_working_ratio[1]
		self.employees = self.canvas.shape[1]
		self.tot_days = self.canvas.shape[0]
		self.priorities = problem.priorities
		self._nights_preprocessing()
		# Initialize the model
		self.model = pulp.LpProblem("Shift", pulp.LpMaximize)
		# Define variables: a matrix for each shift type
		self.vMS = pulp.LpVariable.dicts('MorningShifts', (range(self.offset, self.tot_days), range(self.employees)), 0, 1, 'Binary')
		self.vES = pulp.LpVariable.dicts('EveningShifts', (range(self.offset, self.tot_days), range(self.employees)), 0, 1, 'Binary')
		self.vSB = pulp.LpVariable.dicts('ShiftBreak', (range(self.offset, self.tot_days), range(self.employees)), 0, 1, 'Binary')
		self.vNS = pulp.LpVariable.dicts('NightShifts', (range(self.night_slots), range(self.employees)), 0, 1, 'Binary')
		self.vLV = pulp.LpVariable.dicts('Leave', (range(self.offset, self.tot_days), range(self.employees)), 0, 1, 'Binary')
		# Define the Objective Function
		self._objective_function(self.config.mode)
		# Apply Constraints
		# Contraint 1
		self._one_shift_per_day()
		# Contraint 2
		self._no_ms_after_es()
		# Contraint 3
		self._resource_allocation()
		# Contraint 4
		#self._days_off_bounds()
		# Contraint 5
		self._consecutive_days_off_v2()
		# Contraint 6
		self._working_ratio()
		# Contraint 7
		self._night_shifts_spacing()
		# Contraint 8
		self._days_off_around_night_shifts()
		# Contraint 9
		self._past_shifts()
		# Contraint 10
		self._shift_requests()
		# Contraint 11
		self._ms_es_balance()
		# Contraint 12
		self._avoid_noobs_shifts()
		# Contraint 13
		if not self.config.relax_nights:
			self._everyone_has_night_shift()
		# Contraint 14
		if self.config.ms_cap == 1:
			self._static_morning_shifts_cap()
		elif self.config.ms_cap == 2:
			self._proportional_morning_shifts_cap()
	

	def _write_solution(self):
		solution = np.full((self.tot_days - self.past_days, self.employees), self.config.EMPTY, dtype=object)
		for i in range(self.past_days, self.tot_days):
			ii = i - self.past_days
			for j in range(self.employees):
				s = solution[ii][j]
				if self.vNS[self._day2night(i)][j].varValue == 1:
					s += self.config.NS
				if self.vMS[i][j].varValue == 1:
					s += self.config.MS
				if self.vES[i][j].varValue == 1:
					s += self.config.ES
				if self.vSB[i][j].varValue == 1:
					s += self.config.SB
				if self.vLV[i][j].varValue == 1:
					s += self.config.LEAVE
				solution[ii][j] = s
		return solution


	def solve(self, problem: OptimizerInput, verbose=False):
		start = time.perf_counter()
		# Define the model using the problem representation
		self._define_model(problem)
		# Initialize the solver. CBC is the only available solver (for now)
		solver = pulp.getSolver('PULP_CBC_CMD', timeLimit=self.config.time_limit, msg=verbose)
		# Run Solver
		status = self.model.solve(solver)
		# Print verbose information
		if verbose:
			print('Computed Night Skip: {}'.format(self.night_skip))
			print('Night Availability: {}'.format(self.night_available))
			print('MS Cap Disabled for: I NEED TO ADD THIS INFO')
		# Extract the solution and return it
		result = OptimizerResult(
			status = pulp.LpStatus[status],
			solution = self._write_solution(),
			score = pulp.value(self.model.objective),
			runtime_sec = time.perf_counter() - start
		)
		return result