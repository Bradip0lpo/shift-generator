from shift_generator_app import init_session_state
import streamlit as st

st.set_page_config(layout="centered")
st.title("Optimizer Configuration")
init_session_state()

modes = {
    "Maximize Days Off": 0,
    "Maximize Employees in working days": 1,
}

with st.form("config_form"):
	time_limit = st.number_input("Time Limit", value=st.session_state.config.time_limit)
	noobs = st.number_input("Noobs", value=st.session_state.config.noobs)
	history_days = st.number_input("History Days", value=st.session_state.config.past_shift_days)

	mode_label = st.selectbox("Objective Function", list(modes.keys()), index=st.session_state.config.mode)

	relax_nights = st.toggle("Enable more permissive Night Constraints", value=st.session_state.config.relax_nights)

	col1, col2, col3, col4, col5 = st.columns([4, 1, 1, 1, 2])
	with col1:
		st.write("An employee should not work more than")
	with col2:
		max_days = st.number_input(
			"max",
			min_value=1,
			value = st.session_state.config.max_working_ratio[0],
			label_visibility="collapsed",
		)
	with col3:
		st.write("out of")
	with col4:
		period_days = st.number_input(
			"period",
			min_value=1,
			value = st.session_state.config.max_working_ratio[1],
			label_visibility="collapsed",
		)
	with col5:
		st.write("days")



	st.subheader("Labels:")
	ms_label = st.text_input("Morning Shift Label", value=st.session_state.config.MS)
	es_label = st.text_input("Evening Shift Label", value=st.session_state.config.ES)
	ns_label = st.text_input("Night Shift Label", value=st.session_state.config.NS)
	sb_label = st.text_input("Days Off Label", value=st.session_state.config.SB)
	leave_label = st.text_input("Leave Label", value=st.session_state.config.LEAVE)

	save = st.form_submit_button("Save")

if save:
	st.session_state.config.mode = modes[mode_label]
	st.session_state.config.time_limit = time_limit
	st.session_state.config.noobs = noobs
	st.session_state.config.past_shift_days = history_days
	st.session_state.config.relax_nights = relax_nights
	st.session_state.config.max_working_ratio = (max_days, period_days)
	st.session_state.config.MS = ms_label
	st.session_state.config.ES = es_label
	st.session_state.config.NS = ns_label
	st.session_state.config.SB = sb_label
	st.session_state.config.LEAVE = leave_label

	st.success("Configuration saved!")