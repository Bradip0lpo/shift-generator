from shift_generator_app import color_shifts, blue_gradient, init_session_state
from shift_optimizer import days_stats, employees_stats
import streamlit as st


st.set_page_config(layout="wide")
st.title("Shifts Analyzer")
init_session_state()


if st.session_state.result is not None:
	col1, col2 = st.columns([6,1])
	with col1:
		row_height = 35  # approximate
		height = (len(st.session_state.result) + 1) * row_height
		st.dataframe(st.session_state.result.style.map(color_shifts), width='stretch', height=height)

		estats = employees_stats(st.session_state.result, st.session_state.config)
		max_len = st.session_state.result.index.astype(str).str.len().max()
		estats.index.name = "_" * max_len
		vmax = estats.max().max()
		st.dataframe(estats.style.map(lambda x: blue_gradient(x, 0, vmax)), width='stretch')
	
	with col2:
		dstats = days_stats(st.session_state.result, st.session_state.config).T
		vmax = dstats.max().max()
		st.dataframe(dstats.style.map(lambda x: blue_gradient(x, 1, vmax)), width='stretch', height=height)
	