from .config import OptimizerConfig
import pandas as pd
import numpy as np


def parse_inputs(canvas, past):
	canvas = canvas.astype("string")
	canvas.fillna(OptimizerConfig.EMPTY, inplace=True)
	past = past.astype("string")
	past.fillna(OptimizerConfig.EMPTY, inplace=True)
	dates = canvas.pop("Date").tolist() if "Date" in canvas.columns else ['' for _ in range(canvas.shape[0])]
	priorities = canvas.pop("Priority").astype(int).tolist() if "Priority" in canvas.columns else [2 for _ in range(canvas.shape[0])]
	employees = list(canvas.columns)
	past = past.reindex(columns=employees, fill_value=OptimizerConfig.EMPTY)
	return canvas.values.tolist(), priorities, past.values.tolist(), employees, dates

def parse_output(result, employees, dates):
	df = pd.DataFrame(result.solution, columns=employees, index=dates)
	return df

def store_result(result, employees, dates, output_file): #TODO: change this to work with the output of parse_output
	output_file.write('Date')
	for employee in employees:
		output_file.write(','+employee)
	output_file.write('\n')
	for i in range(result.solution.shape[0]):
		output_file.write(dates[i])
		for j in range(result.solution.shape[1]):
			output_file.write(','+result.solution[i][j])
		output_file.write('\n')


def days_stats(data):
	rows = (OptimizerConfig.MS, OptimizerConfig.ES, OptimizerConfig.NS)
	cols = data.index
	stats = pd.DataFrame(np.zeros((len(rows), len(cols)), dtype=int), index=rows, columns=cols)
	for day in data.index:
		for j in data.columns:
			for shift in rows:
				if data.loc[day, j] == shift:
					stats.loc[shift, day] += 1
	return stats


def employees_stats(data):
	rows = (OptimizerConfig.SB, OptimizerConfig.MS, OptimizerConfig.ES, OptimizerConfig.NS, OptimizerConfig.LEAVE)
	cols = data.columns
	stats = pd.DataFrame(np.zeros((len(rows), len(cols)), dtype=int), index=rows, columns=cols)
	for employee in data.columns:
		for day in data.index:
			for shift in rows:
				if data.loc[day, employee] == shift:
					stats.loc[shift, employee] += 1
	return stats