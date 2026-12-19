"""
MEDICARE — Health Profile Page (Phase 3)
Allows authenticated users to view and update their personal health profile.
Persists updates to the existing SQLite database via update_user_profile().
"""

import streamlit as st
from database.db_manager import get_user_by_id, update_user_profile
from ui.components.header import render_top_header


def render_profile_page(current_user: dict | None) -> None:
    user_id = st.session_state.get("medicare_user_id") or (current_user.get("id") if current_user else None)
    if not user_id:
        st.warning("Please sign in to view your profile.")
        return

    # Fetch latest user row from DB
    user = get_user_by_id(user_id) or (current_user or {})

    full_name_val = user.get("full_name") or st.session_state.get("medicare_full_name") or ""
    username_val  = user.get("username") or st.session_state.get("medicare_username") or ""

    render_top_header(
        title="Health Profile",
        description="Manage your profile and relevant clinical information securely.",
        user_name=full_name_val or username_val,
        show_profile_shortcut=False,
    )

    st.markdown(
        """
        <div style="margin-bottom: 1.5rem;">
            <p style="color: var(--text-muted); font-size: 0.92rem; margin: 0;">
                ℹ️ <em>Your health profile is stored securely in your local SQLite database and is never shared across user accounts.</em>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("health_profile_form"):
        st.markdown("<h4 style='color: var(--white); margin-bottom: 1rem;'>👤 Basic Information</h4>", unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full Name", value=full_name_val, placeholder="e.g. John Doe")
            dob = st.text_input("Date of Birth", value=user.get("date_of_birth") or "", placeholder="YYYY-MM-DD")
        with col2:
            email = st.text_input("Email Address", value=user.get("email") or "", placeholder="name@example.com")
            gender_options = ["Not Specified", "Male", "Female", "Other", "Prefer not to say"]
            curr_gender = user.get("gender") or "Not Specified"
            gender_idx = gender_options.index(curr_gender) if curr_gender in gender_options else 0
            gender = st.selectbox("Gender", gender_options, index=gender_idx)

        st.markdown("<hr style='border: none; border-top: 1px solid var(--border-card); margin: 1.5rem 0;'>", unsafe_allow_html=True)
        st.markdown("<h4 style='color: var(--white); margin-bottom: 1rem;'>🩺 Clinical & Biometric Baseline</h4>", unsafe_allow_html=True)

        col3, col4, col5 = st.columns(3)
        with col3:
            blood_options = ["Unknown", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
            curr_blood = user.get("blood_group") or "Unknown"
            blood_idx = blood_options.index(curr_blood) if curr_blood in blood_options else 0
            blood_group = st.selectbox("Blood Group", blood_options, index=blood_idx)
        with col4:
            weight_val = float(user.get("weight_kg") or 0.0)
            weight_kg = st.number_input("Weight (kg)", min_value=0.0, max_value=300.0, value=weight_val, step=0.5)
        with col5:
            height_val = float(user.get("height_cm") or 0.0)
            height_cm = st.number_input("Height (cm)", min_value=0.0, max_value=260.0, value=height_val, step=0.5)

        st.markdown("<hr style='border: none; border-top: 1px solid var(--border-card); margin: 1.5rem 0;'>", unsafe_allow_html=True)
        st.markdown("<h4 style='color: var(--white); margin-bottom: 1rem;'>⚠️ Allergies & Medical Conditions</h4>", unsafe_allow_html=True)

        allergies = st.text_area(
            "Known Allergies (Food, Medication, Environmental)",
            value=user.get("allergies") or "",
            placeholder="e.g. Penicillin, Peanuts, Pollen",
            help="Used to check contraindications during home remedy assessments.",
        )

        conditions = st.text_area(
            "Existing Diagnosed Conditions",
            value=user.get("medical_conditions") or "",
            placeholder="e.g. Asthma, Hypertension, Type 2 Diabetes",
            help="Provides clinical context for symptom assessments.",
        )

        submitted = st.form_submit_button("💾 Save Profile Changes", use_container_width=True)

    if submitted:
        ok = update_user_profile(
            user_id=user_id,
            full_name=full_name.strip(),
            email=email.strip(),
            date_of_birth=dob.strip(),
            gender=gender,
            blood_group=blood_group,
            weight_kg=weight_kg if weight_kg > 0 else None,
            height_cm=height_cm if height_cm > 0 else None,
            allergies=allergies.strip(),
            medical_conditions=conditions.strip(),
        )
        if ok:
            st.session_state["medicare_full_name"] = full_name.strip()
            st.success("✅ Profile updated successfully!")
            st.rerun()
        else:
            st.error("❌ Failed to update profile. Please try again.")
