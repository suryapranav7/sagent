"""
Hospital Scheduling System - Streamlit UI

Simple UI for all scheduling functionalities.
Run with: streamlit run ui.py
"""
import streamlit as st
import requests
from datetime import datetime
import json

# Backend API URL
API_URL = "http://127.0.0.1:8000"

# Page config
st.set_page_config(
    page_title="Hospital Scheduling System",
    page_icon="🏥",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
    }
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
    }
    .info-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 15px;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<h1 class="main-header">🏥 Hospital Scheduling System</h1>', unsafe_allow_html=True)

# Sidebar navigation
st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Select Page",
    ["💬 Chat Booking", "📋 Check Availability", "❌ Cancel Appointment", "🔄 Reschedule", "👨‍⚕️ View Doctors", "🏠 View Rooms", "⚙️ Doctor Admin"]
)

# Session state for chat history
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "last_appointment" not in st.session_state:
    st.session_state.last_appointment = None

if "user_id" not in st.session_state:
    import uuid
    st.session_state.user_id = str(uuid.uuid4())


def call_api(endpoint: str, method: str = "GET", data: dict = None):
    """Make API call to backend."""
    try:
        url = f"{API_URL}{endpoint}"
        if method == "GET":
            response = requests.get(url, timeout=30)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=30)
        elif method == "PUT":
            response = requests.put(url, json=data, timeout=30)
        elif method == "DELETE":
            response = requests.delete(url, timeout=30)
        else:
            return {"error": "Method not supported"}, 400
        return response.json(), response.status_code
    except requests.exceptions.ConnectionError:
        return {"error": "Cannot connect to backend. Is the server running?"}, 500
    except Exception as e:
        return {"error": str(e)}, 500


# ============================================================================
# Chat Booking Page
# ============================================================================
if page == "💬 Chat Booking":
    st.header("💬 Book Appointment via Chat")
    st.write("Type your booking request in natural language!")
    
    # Chat input
    user_input = st.text_input(
        "Your message:",
        placeholder="e.g., I need to see a cardiologist tomorrow morning",
        key="chat_input"
    )
    
    col1, col2 = st.columns([1, 4])
    with col1:
        dry_run = st.checkbox("Preview Only", value=False, help="Check to preview without booking")
    
    if st.button("📤 Send", type="primary"):
        if user_input:
            with st.spinner("Processing your request..."):
                import uuid
                data = {
                    "request_id": str(uuid.uuid4()),
                    "user_id": st.session_state.user_id,
                    "text": user_input,
                    "dry_run": dry_run
                }
                result, status = call_api("/chat", "POST", data)
            
            if status == 200 and result.get("success"):
                st.success("✅ " + result.get("message", "Request processed!"))
                if result.get("appointment"):
                    appt = result["appointment"]
                    st.session_state.last_appointment = appt
                    
                    st.markdown("### 📅 Appointment Details")
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Doctor", appt.get("doctor_name", "N/A"))
                    with col2:
                        st.metric("Room", appt.get("room_id", "N/A"))
                    with col3:
                        start = appt.get("start_time", "")
                        if start:
                            dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
                            st.metric("Time", dt.strftime("%I:%M %p"))
            else:
                message = result.get("message") or result.get("error") or "Something went wrong"
                if result.get("needs_clarification"):
                    st.warning("🤔 " + message)
                else:
                    st.error("❌ " + message)
    
    # Show last appointment if exists
    if st.session_state.last_appointment:
        st.divider()
        st.write("**Last Booked Appointment:**")
        st.json(st.session_state.last_appointment)


# ============================================================================
# Check Availability Page
# ============================================================================
elif page == "📋 Check Availability":
    st.header("📋 Check Doctor Availability")
    
    col1, col2 = st.columns(2)
    
    with col1:
        specialty = st.selectbox(
            "Specialty",
            ["CARDIOLOGY", "DERMATOLOGY", "ORTHOPEDICS", "GENERAL"]
        )
    
    with col2:
        date_option = st.selectbox(
            "Date",
            ["today", "tomorrow", "day after tomorrow"]
        )
    
    time_option = st.selectbox(
        "Time Preference",
        ["morning", "afternoon", "evening"]
    )
    
    if st.button("🔍 Check Availability", type="primary"):
        with st.spinner("Checking availability..."):
            import uuid
            data = {
                "request_id": str(uuid.uuid4()),
                "user_id": st.session_state.user_id,
                "text": f"Check availability for {specialty.lower()} {date_option} {time_option}",
                "dry_run": True
            }
            result, status = call_api("/chat", "POST", data)
        
        if status == 200 and result.get("success"):
            st.success("✅ Availability found!")
            if result.get("appointment"):
                appt = result["appointment"]
                st.markdown(f"""
                ### ✅ Available Slot
                - **Doctor:** {appt.get('doctor_name', 'N/A')}
                - **Room:** {appt.get('room_id', 'N/A')}
                - **Start:** {appt.get('start_time', 'N/A')}
                - **End:** {appt.get('end_time', 'N/A')}
                """)
        else:
            st.warning("❌ " + result.get("message", "No availability found"))


# ============================================================================
# Cancel Appointment Page
# ============================================================================
elif page == "❌ Cancel Appointment":
    st.header("❌ Cancel Appointment")
    
    appointment_id = st.text_input(
        "Appointment ID",
        placeholder="Enter the appointment ID to cancel"
    )
    
    if st.button("🗑️ Cancel Appointment", type="primary"):
        if not appointment_id:
            st.error("Please enter an appointment ID")
        else:
            with st.spinner("Cancelling appointment..."):
                import uuid
                data = {
                    "request_id": str(uuid.uuid4()),
                    "appointment_id": appointment_id
                }
                result, status = call_api("/appointments/cancel", "POST", data)
            
            if status == 200:
                st.success("✅ " + result.get("message", "Appointment cancelled!"))
            else:
                st.error("❌ " + result.get("detail", result.get("error", "Failed to cancel")))


# ============================================================================
# Reschedule Page
# ============================================================================
elif page == "🔄 Reschedule":
    st.header("🔄 Reschedule Appointment")
    
    appointment_id = st.text_input(
        "Appointment ID",
        placeholder="Enter the appointment ID to reschedule"
    )
    
    col1, col2 = st.columns(2)
    with col1:
        new_date = st.selectbox("New Date", ["tomorrow", "day after tomorrow"])
    with col2:
        new_time = st.selectbox("New Time", ["morning", "afternoon", "evening"])
    
    dry_run = st.checkbox("Preview Only", value=False)
    
    if st.button("🔄 Reschedule", type="primary"):
        if not appointment_id:
            st.error("Please enter an appointment ID")
        else:
            with st.spinner("Rescheduling appointment..."):
                import uuid
                data = {
                    "request_id": str(uuid.uuid4()),
                    "appointment_id": appointment_id,
                    "new_date_expression": new_date,
                    "new_time_expression": new_time,
                    "dry_run": dry_run
                }
                result, status = call_api("/appointments/reschedule", "POST", data)
            
            if status == 200:
                st.success("✅ Appointment rescheduled!")
                if result.get("appointment"):
                    st.json(result["appointment"])
            else:
                st.error("❌ " + result.get("detail", result.get("error", "Failed to reschedule")))


# ============================================================================
# View Doctors Page
# ============================================================================
elif page == "👨‍⚕️ View Doctors":
    st.header("👨‍⚕️ Doctors")
    
    specialty_filter = st.selectbox(
        "Filter by Specialty",
        ["All", "CARDIOLOGY", "DERMATOLOGY", "ORTHOPEDICS", "GENERAL"]
    )
    
    with st.spinner("Loading doctors..."):
        if specialty_filter == "All":
            result, status = call_api("/doctors")
        else:
            result, status = call_api(f"/doctors?specialty={specialty_filter}")
    
    if status == 200 and isinstance(result, list):
        if result:
            for doc in result:
                with st.container():
                    col1, col2, col3 = st.columns([2, 2, 1])
                    with col1:
                        st.write(f"**{doc.get('name', 'Unknown')}**")
                    with col2:
                        st.write(f"🏥 {doc.get('specialty', 'N/A')}")
                    with col3:
                        st.write(f"ID: `{doc.get('id', 'N/A')}`")
                    st.divider()
        else:
            st.info("No doctors found for this specialty")
    else:
        st.error("Failed to load doctors: " + str(result.get("error", result)))


# ============================================================================
# View Rooms Page
# ============================================================================
elif page == "🏠 View Rooms":
    st.header("🏠 Rooms")
    
    with st.spinner("Loading rooms..."):
        result, status = call_api("/rooms")
    
    if status == 200 and isinstance(result, list):
        if result:
            for room in result:
                with st.container():
                    col1, col2, col3 = st.columns([2, 2, 1])
                    with col1:
                        st.write(f"**{room.get('name', 'Unknown')}**")
                    with col2:
                        st.write(f"📍 {room.get('type', 'N/A')}")
                    with col3:
                        st.write(f"ID: `{room.get('id', 'N/A')}`")
                    st.divider()
        else:
            st.info("No rooms found")
    else:
        st.error("Failed to load rooms: " + str(result.get("error", result)))


# ============================================================================
# Doctor Admin Page
# ============================================================================
elif page == "⚙️ Doctor Admin":
    st.header("⚙️ Doctor Administration")
    
    tab1, tab2, tab3, tab4 = st.tabs(["➕ Add Doctor", "✏️ Edit Doctor", "📅 Manage Availability", "📅 View Schedule"])
    
    # ---- Add Doctor Tab ----
    with tab1:
        st.subheader("Add New Doctor")
        
        new_name = st.text_input("Doctor Name", placeholder="Dr. Sharma")
        new_specialty = st.selectbox(
            "Specialty",
            ["CARDIOLOGY", "DERMATOLOGY", "ORTHOPEDICS", "GENERAL"],
            key="new_doc_specialty"
        )
        
        if st.button("➕ Add Doctor", type="primary"):
            if new_name:
                with st.spinner("Creating doctor..."):
                    result, status = call_api(
                        f"/doctors?name={new_name}&specialty={new_specialty}",
                        "POST"
                    )
                
                if status == 200:
                    st.success(f"✅ Created {result.get('name')} (ID: {result.get('id')})")
                else:
                    st.error("❌ " + result.get("detail", "Failed to create doctor"))
            else:
                st.error("Please enter a doctor name")
    
    # ---- Edit Doctor Tab ----
    with tab2:
        st.subheader("Edit / Delete Doctor")
        
        # Load doctors for selection
        doctors_result, doctors_status = call_api("/doctors")
        
        if doctors_status == 200 and isinstance(doctors_result, list) and doctors_result:
            doctor_options = {f"{d['name']} ({d['id']})": d for d in doctors_result}
            selected_doc = st.selectbox("Select Doctor", list(doctor_options.keys()))
            
            if selected_doc:
                doc = doctor_options[selected_doc]
                
                col1, col2 = st.columns(2)
                with col1:
                    edit_name = st.text_input("New Name", value=doc["name"])
                with col2:
                    specialties = ["CARDIOLOGY", "DERMATOLOGY", "ORTHOPEDICS", "GENERAL"]
                    current_idx = specialties.index(doc["specialty"]) if doc["specialty"] in specialties else 0
                    edit_specialty = st.selectbox("New Specialty", specialties, index=current_idx)
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("💾 Update Doctor"):
                        with st.spinner("Updating..."):
                            result, status = call_api(
                                f"/doctors/{doc['id']}?name={edit_name}&specialty={edit_specialty}",
                                "PUT",
                                {}
                            )
                        
                        if status == 200:
                            st.success("✅ Doctor updated!")
                            st.rerun()
                        else:
                            st.error("❌ " + result.get("detail", "Failed to update"))
                
                with col2:
                    if st.button("🗑️ Delete Doctor", type="secondary"):
                        with st.spinner("Deleting..."):
                            result, status = call_api(f"/doctors/{doc['id']}", "DELETE", {})
                        
                        if status == 200:
                            st.success("✅ Doctor deleted!")
                            st.rerun()
                        else:
                            st.error("❌ " + result.get("detail", "Failed to delete"))
        else:
            st.info("No doctors found. Add one first!")
    
    # ---- Manage Availability Tab ----
    with tab3:
        st.subheader("Doctor Availability")
        
        # Load doctors for selection
        doctors_result, doctors_status = call_api("/doctors")
        
        if doctors_status == 200 and isinstance(doctors_result, list) and doctors_result:
            doctor_options = {f"{d['name']} ({d['id']})": d for d in doctors_result}
            selected_doc = st.selectbox("Select Doctor", list(doctor_options.keys()), key="avail_doc")
            
            if selected_doc:
                doc = doctor_options[selected_doc]
                
                # Show existing availability
                st.markdown("**Current Availability:**")
                avail_result, avail_status = call_api(f"/doctors/{doc['id']}/availability")
                
                if avail_status == 200 and isinstance(avail_result, list):
                    if avail_result:
                        for a in avail_result:
                            col1, col2, col3 = st.columns([2, 2, 1])
                            with col1:
                                st.write(f"📅 {a.get('date', 'N/A')}")
                            with col2:
                                st.write(f"🕐 {a.get('start_time', '')} - {a.get('end_time', '')}")
                            with col3:
                                if st.button("🗑️", key=f"del_{a.get('id')}"):
                                    result, status = call_api(
                                        f"/doctors/{doc['id']}/availability/{a['id']}",
                                        "DELETE",
                                        {}
                                    )
                                    if status == 200:
                                        st.rerun()
                    else:
                        st.info("No availability set for this doctor")
                
                # Add new availability
                st.markdown("**Add Availability:**")
                col1, col2, col3 = st.columns(3)
                with col1:
                    avail_date = st.date_input("Date")
                with col2:
                    start_time = st.time_input("Start Time", value=None)
                with col3:
                    end_time = st.time_input("End Time", value=None)
                
                if st.button("➕ Add Availability", type="primary"):
                    if avail_date and start_time and end_time:
                        date_str = avail_date.strftime("%Y-%m-%d")
                        start_str = start_time.strftime("%H:%M")
                        end_str = end_time.strftime("%H:%M")
                        
                        with st.spinner("Adding availability..."):
                            result, status = call_api(
                                f"/doctors/{doc['id']}/availability?date={date_str}&start_time={start_str}&end_time={end_str}",
                                "POST"
                            )
                        
                        if status == 200:
                            st.success("✅ Availability added!")
                            st.rerun()
                        else:
                            st.error("❌ " + result.get("detail", "Failed to add availability"))
                    else:
                        st.error("Please fill in all fields")
        else:
            st.info("No doctors found. Add one first!")

    # ---- View Schedule Tab ----
    with tab4:
        st.subheader("Doctor Schedule")
        
        # Load doctors for selection
        doctors_result, doctors_status = call_api("/doctors")
        
        if doctors_status == 200 and isinstance(doctors_result, list) and doctors_result:
            doctor_options = {f"{d['name']} ({d['id']})": d for d in doctors_result}
            selected_doc = st.selectbox("Select Doctor", list(doctor_options.keys()), key="sched_doc")
            
            if selected_doc:
                doc = doctor_options[selected_doc]
                
                # Date selection
                sched_date = st.date_input("Select Date", key="sched_date")
                
                if st.button("📅 View Schedule", type="primary"):
                    date_str = sched_date.strftime("%Y-%m-%d")
                    with st.spinner("Loading schedule..."):
                        appt_result, appt_status = call_api(f"/doctors/{doc['id']}/appointments?date={date_str}")
                    
                    if appt_status == 200:
                        if appt_result:
                            st.write(f"**Appointments for {doc['name']} on {sched_date.strftime('%A, %b %d')}:**")
                            
                            schedule_data = []
                            for appt in appt_result:
                                start_dt = datetime.fromisoformat(appt["start_time"])
                                end_dt = datetime.fromisoformat(appt["end_time"])
                                schedule_data.append({
                                    "Time": f"{start_dt.strftime('%H:%M')} - {end_dt.strftime('%H:%M')}",
                                    "Patient ID": appt["patient_id"],
                                    "Room": appt["room_id"],
                                    "Status": appt["state"]
                                })
                            
                            st.table(schedule_data)
                        else:
                            st.info("No appointments scheduled for this date.")
                    else:
                        st.error("Failed to load schedule: " + str(appt_result.get("detail", appt_result)))
        else:
            st.info("No doctors found.")


# Footer
st.sidebar.divider()
st.sidebar.markdown("""
### 📖 Quick Guide
1. **Chat Booking**: Type natural language requests
2. **Check Availability**: See available slots
3. **Cancel**: Cancel existing appointments
4. **Reschedule**: Move appointments to new times
5. **View Doctors/Rooms**: Browse resources
6. **Doctor Admin**: Add/edit doctors & availability
""")

st.sidebar.markdown("---")
st.sidebar.markdown("🔗 API: `http://127.0.0.1:8000`")
