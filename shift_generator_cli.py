import argparse
from shift_optimizer import Optimizer, OptimizerConfig, OptimizerInput, parse_inputs, store_result
import pandas as pd


def parse_args():
	parser = argparse.ArgumentParser(description="Shift Generator CLI")
	parser.add_argument("--canvas", "-c", type=str, required=True, help="Canvas file path")
	parser.add_argument("--past", "-p", type=str, required=True, help="Past file path")
	parser.add_argument("--output", "-o", type=str, default="shifts_output.csv", help="Output file path")
	parser.add_argument("--time-limit", "-t", type=int, default=120, help="Time limit for the optimization process (in seconds). Default is 120 seconds.")
	parser.add_argument(
		"--mode",
		"-m",
		type=int,
		default=1,
		choices=[0, 1],
		help=
		'''
			There are 2 objective functions available:
				0 - Maximize number of days off;
				1 - Maximize employees in working days (i.e. days with priority level != 0). This is the default mode;
		'''
	)
	parser.add_argument(
		"--ms-cap",
		type=int,
		default=2,
		choices=[0, 1, 2],
		help=
		'''
			This bound is introduced in order to reduce disparity among employees but, in some short-staff conditions, it leads to infeasible problems.
				0 - remove the upper bound to the number of ms shifts an employee can do;
				1 - fixed bound;
				2 - each employee cannot work more ms shifts than double the amount of es shifts (Default);
		'''
	)
	parser.add_argument(
		"--relax-nights",
		action="store_true",
		help=
		'''
			Enable the model to assign less fair night shifts and especially to place a single employee in a night shift.
			Useful for debug purposes.
			WARNING! Use with Caution!
		'''
	)
	parser.add_argument(
		"--night-supply",
		action="store_false",
		help=
		'''
			Enable night supply analysis to check the employee availability for night shifts.
			This is a preprocessing step used to prevent infeasible scenarios on the night shifts allocation.
		'''
	)
	parser.add_argument("--verbose", action="store_true", help="Enable verbose output")

	return parser.parse_args()


def main():
	args = parse_args()
	config = OptimizerConfig(
		time_limit=args.time_limit,
		mode=args.mode,
		ms_cap=args.ms_cap,
		relax_nights=args.relax_nights,
		nsupply=args.night_supply
	)
	canvas_df = pd.read_csv(args.canvas)
	past_df = pd.read_csv(args.past)
	canvas, priorities, past, employees, dates = parse_inputs(canvas_df, past_df, config)
	optimizer = Optimizer(config)
	optimizer_input = OptimizerInput(canvas=canvas, priorities=priorities, past_shifts=past)
	result = optimizer.solve(optimizer_input, verbose=args.verbose)
	print('''
	   Model returned with status: {}\n
	   Time elapsed: {:.2f} seconds\n
	   Obtained solution with score: {:.2f}\n
	'''.format(result.status, result.runtime_sec, result.score))
	output_file = open(args.output, 'w')
	store_result(result, employees, dates, output_file)


if __name__ == "__main__":
	main()