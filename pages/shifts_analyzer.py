from shift_generator_app import color_shifts, init_session_state
from shift_optimizer import days_stats, employees_stats
import streamlit as st


st.set_page_config(layout="wide")
st.title("Shifts Analyzer")
init_session_state()


if st.session_state.result is not None:
	col1, col2 = st.columns([6,1])
	with col1:
		st.table(st.session_state.result.style.map(color_shifts), width='stretch')
		st.table(employees_stats(st.session_state.result))
	
	with col2:
		st.table(days_stats(st.session_state.result).T, width='stretch')
	