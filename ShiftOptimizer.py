import pandas as pd
import pulp
import sys
import os

'''
	---- README ----
- How to use?
	install required dependencies using: "python -m pip install -r dependencies.txt"
	usage: "python ShiftOptimizer.py --mode 1 --canvas path/to/canvas.xlsx -o path/to/output.csv"
	examples:
		- "python ShiftOptimizer.py --canvas april_canvas.xlsx -o april_shifts.csv"

- Flags:
	--canvas: set your custom canvas file path
	-o: set your custom output file path
	--mode [0,1]: Thera are 2 objective functions available.
		- 0: Maximize number of days off
		- 1: Maximize analysts in working days (i.e. priority level != 0). This is the default mode.
	--time-limit: set time limit for the solver in seconds. Default value is 120 (2 min)
	--relax-nights: enable the model to assign less fair night shifts and especially to place a single analyst in a night shift. WARNING! Use with Caution!
	--ms-cap [0,1,2]: This bound is introduced in order to reduce disparity among analyst but, in some short-staff conditions, it leads to infeasible problems.
		- 0: remove the upper bound to the number of ms shifts an analyst can do.
		- 1: fixed bound
		- 2: each analyst cannot work more ms shifts than double the amount of es shifts (Default)
	--night-supply [0,1]: the night availability check is an analysis performed on the canvas before the model creation. It is used to prevent infeasible scenarios on the night shifts allocation.
		- 0: Disabled
		- 1: Enabled (Default)


	---- TODO ----
- add new output format: .xlsx
- add custom shift labels
- new ms cap idea: maximum number of consecutive ms

'''

# Configuration
max_working_ratio = (5,7) # each analyst should not work more than 5 out of 7 days
noobs = 3 # every shift should not be composed by only the last n hired.
night_multiplier = 10 # This works as a penalty for placing a single analyst in a night shift. The higher the value, the higher the penalty.
ms_cap_skip = 0.5
last_month_days = 28 # must be greater or equal than max_working_ratio[1]
cpath = os.path.dirname(os.path.abspath(sys.argv[0]))+"\\canvas.xlsx"
opath = "output_shifts.csv"
# Define the labels used for each shift, in order: shift break, morning, evening, night, leave, empty
shift_labels = [['sb','r','sns'],['ms','ss'],['es','ps'],['ns'],['leave','ferie'],['x','']]
SB = shift_labels[0][0]
MS = shift_labels[1][0]
ES = shift_labels[2][0]
NS = shift_labels[3][0]
LEAVE = shift_labels[4][0]
EMPTY = shift_labels[5][0]
# Minimum and maximum resource allocation (min,max)
days_off_bound = (11,12)
priority_bounds = [(3,2,3),(2,2,5),(3,3,5),(4,3,5)] # (lower bound ms, lower bound es, upper bound)
bound_ns = (2,2)


def printCSV(names, canvas, output_path):
	with open(output_path, 'w') as f:
		f.write(names[0])
		for n in range(1,len(names)):
			f.write(','+names[n])
		f.write('\n')
		for i in range(last_month_days, len(canvas)):
			f.write(canvas[i][0])
			for j in range(1,len(names)):
				f.write(',')
				f.write(canvas[i][j])
			f.write('\n')

def get_canvas(offset, canvas_path):
	try:
		data = pd.read_excel(canvas_path)
	except Exception as e:
		print("Cannot read canvas file: "+str(e))
		sys.exit()
	names = []
	for n in data.keys()[3:]:
		names.append(n)
	plevels = []
	for i in range(offset, len(data['Priority'])):
		pl = 2
		try:
			pl = int(data['Priority'][i])
			if not (pl >= 0 and pl < len(priority_bounds)):
				pl = 2
		except Exception as e:
			pl = 2
		plevels.append(pl)
	canvas = []
	for i in range(len(data['Priority'])):
		row = []
		for n in names:
			s = str(data[n][i]).lower()
			if any(label in s for label in shift_labels[4]):
				row.append(LEAVE)
			elif any(label == s for label in shift_labels[0]):
				row.append(SB)
			elif any(label in s for label in shift_labels[1]):
				row.append(MS)
			elif any(label in s for label in shift_labels[2]):
				row.append(ES)
			elif any(label in s for label in shift_labels[3]):
				row.append(NS)
			else:
				row.append(EMPTY)
		canvas.append(row)
	return names, plevels, canvas

def day2night(index, offset):
	slot = (index - offset) // 4
	return slot + 1

def night_supply(canvas, analysts, night_offset, night_slots, first_night, night_skip):
	night_available = [True for a in range(analysts)]
	for j in range(analysts):
		last_night = 0
		for i in range(len(canvas) - night_offset):
			ix = len(canvas) - i - 1
			if canvas[ix][j] == NS:
				last_night = day2night(ix, night_offset)
				break
		end_slot = night_slots
		if len(canvas) - last_month_days > 31:
			end_slot -= 1
		for n in range(first_night, end_slot):
			if n >= last_night + night_skip:
				night_available[j] = True
				index = night_offset + (n-1)*4
				for k in range(5):
					if index+k < len(canvas) and canvas[index + k][j] != EMPTY:
						night_available[j] = False
				if night_available[j]:
					break
	return night_available

def main(canvas_path=cpath, output_path=opath, mode=1, relax_nights=False, ms_cap=2, nsupply=True, time_limit=120):
	# Read canvas
	offset = last_month_days - max_working_ratio[1]
	names, plevels, canvas = get_canvas(last_month_days, canvas_path)
	analysts = len(names)
	tot_days = len(canvas)
	# Analyze Nights
	# find Night Shift Offset
	night_offset = 0
	for j in range(analysts):
		if canvas[0][j] == NS:
			for i in range(last_month_days):
				if canvas[i][j] != NS:
					night_offset = i
					break
			break
	# find number of night shifts required
	night_slots = (tot_days - night_offset) // 4 + ((tot_days - night_offset) % 4 > 0) # round up
	night_slots += 1
	# find first empty night
	first_night = (last_month_days - night_offset) // 4 + ((last_month_days - night_offset) % 4 > 0)
	first_night += 1
	# check night availability
	night_skip = ((analysts - noobs) // 2) # adaptive night skip
	night_available = [True for a in range(analysts)]
	if nsupply:
		night_available = night_supply(canvas, analysts, night_offset, night_slots, first_night, night_skip)
		# recompute night skip
		av = 0
		for j in range(analysts - noobs):
			if night_available[j]: av += 1
		night_skip = av // 2
	# Define Model
	solver = pulp.getSolver('PULP_CBC_CMD', timeLimit=time_limit) # The only available solver (for now)
	model = pulp.LpProblem("Shift", pulp.LpMaximize)
	# Define variables: a matrix for each shift
	vMS = pulp.LpVariable.dicts('MorningShifts', (range(offset, tot_days), range(analysts)), 0, 1, 'Binary')
	vES = pulp.LpVariable.dicts('EveningShifts', (range(offset, tot_days), range(analysts)), 0, 1, 'Binary')
	vSB = pulp.LpVariable.dicts('ShiftBreak', (range(offset, tot_days), range(analysts)), 0, 1, 'Binary')
	vNS = pulp.LpVariable.dicts('NightShifts', (range(night_slots), range(analysts)), 0, 1, 'Binary')
	vL = pulp.LpVariable.dicts('Leave', (range(offset, tot_days), range(analysts)), 0, 1, 'Binary')
	# Define Objective Function:
	obj_func = None
	# Maximize number of days off
	if mode == 0:
		for i in range(last_month_days, tot_days):
			for j in range(analysts):
				obj_func += vSB[i][j] # equivalent to pulp.LpMinimize the sum vMS[i][j] + vES[i][j] + vNS[i][j]
	# Maximize analysts in working days (i.e. priority level != 0)
	elif mode == 1:
		for i in range(last_month_days, tot_days):
			if plevels[i - last_month_days] > 0:
				for j in range(analysts):
					obj_func += vMS[i][j] + vES[i][j]
		if relax_nights:
			for i in range(first_night, night_slots):
				for j in range(analysts):
					obj_func += night_multiplier * vNS[i][j]
	# Add Objective Function to Model
	model += obj_func

	# Constraints Definition
	# Constraint 1: one shift per day
	for i in range(last_month_days, tot_days):
		for j in range(analysts):
			model += vMS[i][j] + vES[i][j] + vNS[day2night(i,night_offset)][j] + vSB[i][j] + vL[i][j] == 1
	# Constraint 2: ES cannot be followed by MS
	for i in range(last_month_days,tot_days-1):
		for j in range(analysts):
			model += vES[i][j] + vMS[i+1][j] <= 1
	# Constraint 3: each shift should satisfy resource allocation constraints
	for i in range(last_month_days, tot_days):
		vm = None
		ve = None
		for j in range(analysts):
			vm += vMS[i][j]
			ve += vES[i][j]
		p = i - last_month_days
		# lower bound
		model += vm >= priority_bounds[plevels[p]][0]
		model += ve >= priority_bounds[plevels[p]][1]
		# upper bound
		model += vm <= priority_bounds[plevels[p]][2]
		model += ve <= priority_bounds[plevels[p]][2]
	# night bounds
	for i in range(first_night, night_slots):
		vn = None
		for j in range(analysts):
			vn += vNS[i][j]
		if relax_nights:
			model += vn >= 1
		else:
			model += vn >= bound_ns[0]
		model += vn <= bound_ns[1]
	# Constraint 4: the max_working_ratio should be satisfied for each analyst
	for j in range(analysts):
		for i in range(last_month_days, tot_days):
			v = None
			for k in range(max_working_ratio[1]):
				v += vMS[i-k][j] + vES[i-k][j] + vNS[day2night(i-k, night_offset)][j]
			model += v <= max_working_ratio[0]
	# Constraint 5: at least 2 consecutive days off
	for j in range(analysts):
		for i in range(last_month_days-1, tot_days-1):
			model += vSB[i][j] - vSB[i-1][j] - vSB[i+1][j] - vL[i-1][j] - vL[i+1][j] <= 0
			model += vSB[i][j] + vSB[i-1][j] + vSB[i+1][j]  + vSB[i-2][j] <= 3 # at most n consecutive days off
	# Constraint 6: Fix Vacations and the past
	# fix past
	fixPast = None
	past_counter = 0
	for i in range(offset, last_month_days):
		for j in range(analysts):
			s = canvas[i][j]
			if s != EMPTY:
				past_counter += 1
			if s == SB:
				fixPast += vSB[i][j]
			if s == MS:
				fixPast += vMS[i][j]
			if s == ES:
				fixPast += vES[i][j]
			if s == NS:
				fixPast += vNS[day2night(i, night_offset)][j]
			if s == LEAVE:
				fixPast += vL[i][j]
	model += fixPast == past_counter
	# fix nights
	fixNights = None
	night_counter = 0
	for i in range(night_offset, tot_days):
		for j in range(analysts):
			s = canvas[i][j]
			if s == NS:
				fixNights += vNS[day2night(i, night_offset)][j]
				night_counter += 1
	model += fixNights == night_counter
	# fix requests
	fixRequests = None
	fixedShifts = [] # this counts the number of fixed shifts for each analyst, it is used in contraint 7
	for j in range(analysts):
		rc = 0
		for i in range(last_month_days, tot_days):
			s = canvas[i][j]
			if s != LEAVE:
				fixRequests += vL[i][j] # needed to prevent fake leaves
			if s != EMPTY:
				rc += 1
			if s == SB:
				fixRequests += vMS[i][j] + vES[i][j] + vNS[day2night(i, night_offset)][j]
			if s == MS:
				fixRequests += vES[i][j] + vNS[day2night(i, night_offset)][j]
			if s == ES:
				fixRequests += vMS[i][j] + vNS[day2night(i, night_offset)][j]
			if s == LEAVE:
				fixRequests += vSB[i][j] + vMS[i][j] + vES[i][j] + vNS[day2night(i, night_offset)][j]
		fixedShifts.append(rc)
	model += fixRequests == 0
	# Contraint 7: set morning shifts cap. This aims to balance the disparities across analysts
	if ms_cap == 1:
		maxMS = 0
		for p in plevels:
			maxMS += priority_bounds[p][2]
		maxMS = maxMS // analysts
		for j in range(analysts):
			if fixedShifts[j]/(tot_days - last_month_days) < ms_cap_skip:
				sumMS = None
				for i in range(last_month_days, tot_days):
					sumMS += vMS[i][j]
				model += sumMS <= maxMS
	elif ms_cap == 2:
		for j in range(analysts):
			if fixedShifts[j]/(tot_days - last_month_days) < ms_cap_skip:
				sumMS = None
				sumES = None
				for i in range(last_month_days, tot_days):
					sumMS += vMS[i][j]
					sumES += vES[i][j]
				model += sumMS <= 2*sumES
	# Constraint 8: set days off bounds
	for j in range(analysts):
		sumSBu = None
		sumSBl = None
		for i in range(last_month_days, min(tot_days, last_month_days+30)):
			sumSBu += vSB[i][j]
			sumSBl += vSB[i][j] + vL[i][j]
		model += sumSBu <= days_off_bound[1]
		model += sumSBl >= days_off_bound[0]
	# Constraint 9: every day more analysts in MS than ES
	for i in range(last_month_days, tot_days):
		vm = None
		ve = None
		for j in range(analysts):
			vm += vMS[i][j]
			ve += vES[i][j]
		model += ve <= vm
	# Constrain 10: avoid shifts composed by only noobs
	for i in range(first_night, night_slots):
		v = None
		for j in range(analysts - noobs):
			v += vNS[i][j]
		model += v >= 1
	for i in range(last_month_days, tot_days):
		vm = None
		ve = None
		for j in range(analysts - noobs):
			vm += vMS[i][j]
			ve += vES[i][j]
		model += vm >= 1
		model += ve >= 1
	# Constraint 11: avoid 2 night shifts close to each other
	for i in range(first_night, night_slots):
		for j in range(analysts):
			v = None
			for k in range(night_skip):
				v += vNS[i-k][j]
			model += v <= 1
	# Constraint 12: set days off before and after night shift
	for i in range(first_night-2, night_slots):
		for j in range(analysts):
			index = night_offset + (i-1)*4
			if index-2 >= offset: model += vSB[index-1][j] + vSB[index-2][j] + vL[index-1][j] + vL[index-2][j] >= 2*vNS[i][j]
			if index+4 < tot_days: model += vNS[i][j] + vL[index+4][j] <= 1 # the day after a night shift cannot be a leave
			for k in range(index+4,index+7):
				if k >= tot_days:
					break
				model += vNS[i][j] + vMS[k][j] + vES[k][j] <= 1
	# Constraint 13: at least one night shift for each analyst
	if not relax_nights:
		end_slot = night_slots
		if tot_days - last_month_days > 31:
			end_slot -= 1
		for j in range(analysts):
			v = None
			if night_available[j]:
				for i in range(first_night, end_slot):
					v += vNS[i][j]
				model += v >= 1

	# Run Solver
	status = model.solve(solver)
	# write to canvas
	for i in range(first_night-1,night_slots):
		for j in range(analysts):
			if vNS[i][j].varValue == 1:
				index = night_offset + (i-1)*4
				if index < len(canvas): canvas[index][j] = NS
				if index+1 < len(canvas): canvas[index+1][j] = NS
				if index+2 < len(canvas): canvas[index+2][j] = NS
				if index+3 < len(canvas): canvas[index+3][j] = NS
	for i in range(last_month_days,tot_days):
		for j in range(analysts):
			s = ''
			if vMS[i][j].varValue == 1:
				s += MS
			if vES[i][j].varValue == 1:
				s += ES
			if vSB[i][j].varValue == 1:
				s += SB
			if vL[i][j].varValue == 1:
				s += LEAVE
			if s != '': canvas[i][j] = s
	# print result
	printCSV(names,canvas,output_path)
	# print logs
	print('----------\n')
	print('Solver Terminated with Status: ' + pulp.LpStatus[status])
	print('Computed Night Skip: '+str(night_skip))
	print('Night Contraint Disabled for:')
	for j in range(analysts):
		if not night_available[j]:
			print(names[j])
	print('MS Cap Disabled for:')
	for j in range(analysts):
		if fixedShifts[j]/(tot_days - last_month_days) > ms_cap_skip:
			print(names[j])



if __name__ == "__main__":
	# command line arguments
	mode = 1
	canvas_path = cpath
	output_path = opath
	relax_nights = False
	ms_cap = 2
	nsupply = True
	time_limit = 120
	for i in range(1,len(sys.argv)):
		if sys.argv[i] == "--mode":
			mode = int(sys.argv[i+1])
		if sys.argv[i] == "--canvas":
			canvas_path = sys.argv[i+1]
		if sys.argv[i] == "-o":
			output_path = sys.argv[i+1]
		if sys.argv[i] == "--time-limit":
			if sys.argv[i+1].isnumeric():
				time_limit = int(sys.argv[i+1])
		if sys.argv[i] == "--relax-nights":
			relax_nights = True
		if sys.argv[i] == "--ms-cap":
			ms_cap = int(sys.argv[i+1])
		if sys.argv[i] == "--night-supply":
			if int(sys.argv[i+1]) == 0:
				nsupply = False
	# start main
	main(canvas_path, output_path, mode, relax_nights, ms_cap, nsupply, time_limit)
