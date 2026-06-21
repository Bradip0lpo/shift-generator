import streamlit as st
import pandas as pd
from shift_optimizer import Optimizer, OptimizerConfig, OptimizerInput, parse_inputs, parse_output


def init_session_state():
	if "edit_mode" not in st.session_state:
		st.session_state.edit_mode = False
	if "canvas_df" not in st.session_state:
		st.session_state.canvas_df = None
	if "past_df" not in st.session_state:
		st.session_state.past_df = None
	if "config" not in st.session_state:
		st.session_state.config = OptimizerConfig()
	if "result" not in st.session_state:
		st.session_state.result = None



def run_optimizer(canvas_df, past_df):
	canvas, priorities, past, employees, dates = parse_inputs(canvas_df, past_df, st.session_state.config)
	optimizer = Optimizer(st.session_state.config)
	optimizer_input = OptimizerInput(canvas=canvas, priorities=priorities, past_shifts=past)
	output = optimizer.solve(optimizer_input)
	result = parse_output(output, employees, dates)
	return result, output


def color_shifts(val):
	colors = {
		st.session_state.config.NS: "#3340CF",
		st.session_state.config.MS: "#FFA429",
		st.session_state.config.ES: "#B74621",
		st.session_state.config.SB: "#1C8B55",
		st.session_state.config.LEAVE: "#AA6AAE"
	}
	color = colors.get(str(val), "#000000")
	return (
		f"background-color: {color}; "
		f"color: white; "
		f"font-weight: bold;"
	)

def blue_gradient(val, vmin, vmax):
	if pd.isna(val):
		return ""
	t = (val - vmin) / (vmax - vmin) if vmax > vmin else 0.5
	# Dark navy palette
	blue = int(20 + 180 * t)
	return (f"background-color: rgb(0, 10, {blue}); color: white")


# ----------------------------
# UI
# ----------------------------
st.set_page_config(layout="wide")
st.title("Employee Scheduling Optimizer")
init_session_state()


if st.button("Toggle Edit Mode", key="toggle_edit"):
	st.session_state.edit_mode = not st.session_state.edit_mode

left, right = st.columns(2)

with left:
	past_csv = st.file_uploader(
		"Upload Past Shifts CSV",
		type="csv",
		key="past"
	)

	if past_csv is None:
		st.session_state.past_df = None

	if past_csv is not None and st.session_state.past_df is None:
		st.session_state.past_df = pd.read_csv(past_csv)

	if st.session_state.past_df is not None:

		st.subheader("Past Shifts Data")

		if st.session_state.edit_mode:
			edited_past = st.data_editor(
				st.session_state.past_df,
				num_rows="dynamic",
				key="past_editor"
			)
			st.session_state.past_df = edited_past
		else:
			st.dataframe(st.session_state.past_df.style.map(color_shifts))


with right:
	canvas_csv = st.file_uploader(
		"Upload Canvas CSV",
		type="csv",
		key="canvas"
	)

	if canvas_csv is None:
		st.session_state.canvas_df = None

	if canvas_csv is not None and st.session_state.canvas_df is None:
		st.session_state.canvas_df = pd.read_csv(canvas_csv)

	if st.session_state.canvas_df is not None:

		st.subheader("Canvas Data")

		if st.session_state.edit_mode:
			edited_canvas = st.data_editor(
				st.session_state.canvas_df,
				num_rows="dynamic",
				key="canvas_editor"
			)
			st.session_state.canvas_df = edited_canvas
		else:
			st.dataframe(st.session_state.canvas_df.style.map(color_shifts))


if st.session_state.past_df is not None and st.session_state.canvas_df is not None:

	if st.button("Run Optimizer", type="primary"):

		with st.spinner("Optimizing..."):

			st.session_state.result, output = run_optimizer(st.session_state.canvas_df, st.session_state.past_df)

		if output.status == "Optimal":
			st.success("Optimization Completed")
		else:
			st.error(f"Optimization Failed with Status: {output.status}")
		st.write(f"Model returned with status: {output.status}")
		st.write(f"Time elapsed: {output.runtime_sec:.2f} seconds")
		st.write(f"Obtained solution with score: {output.score:.2f}")

if st.session_state.result is not None:
	st.subheader("Optimized Schedule")
	styled = st.session_state.result.style.map(color_shifts)
	st.dataframe(styled, width='stretch')