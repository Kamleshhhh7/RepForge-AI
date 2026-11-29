import streamlit as st
from services.persistence.exercise_repository import get_or_create_user


def render_login_wall():
    if st.session_state.get("user_id") is not None:
        return True
    
    st.markdown(
        """
        <div style="text-align: center; margin-top: 1.5rem; margin-bottom: 2rem;">
            <div style="
                display: inline-flex;
                align-items: center;
                gap: 8px;
                background: rgba(180, 245, 60, 0.12);
                border: 1px solid rgba(180, 245, 60, 0.35);
                border-radius: 9999px;
                padding: 6px 16px;
                margin-bottom: 1rem;
            ">
                <span style="color: #B4F53C; font-size: 0.92rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;">⚡ RepForge AI</span>
            </div>
            <h1 style="font-size: 2.85rem; font-weight: 800; color: #FFFFFF; margin: 0 0 0.5rem 0; letter-spacing: -0.03em;">
                RepForge AI
            </h1>
            <p style="font-size: 1.15rem; color: #B4F53C; font-weight: 700; margin: 0 0 0.5rem 0;">
                Forge Better Form. Build Stronger Results.
            </p>
            <p style="font-size: 0.98rem; color: #CBD5E1; margin: 0; font-weight: 400; line-height: 1.5;">
                Smart AI coaching for flawless form, perfect reps, and safer workouts.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    with st.form("login_form", clear_on_submit=False):
        st.markdown(
            """
            <div style="margin-bottom: 0.75rem;">
                <h3 style="margin: 0 0 6px 0; font-size: 1.2rem; color: #FFFFFF; font-weight: 700;">Sign In to Your Training Session</h3>
                <p style="margin: 0; font-size: 0.9rem; color: #CBD5E1;">Enter your athlete username to track your sets, reps, and form accuracy.</p>
            </div>
            """,
            unsafe_allow_html=True
        )
        username = st.text_input("Name (unique)", placeholder="unique name e.g. kamlesh")
        submit_button = st.form_submit_button("Start Session", width="stretch")

    if submit_button:
        if not username:
            st.error("Name cannot be empty.")
            return False
        
        user = get_or_create_user(username)
    
        st.session_state["user_id"] = user["id"]
        st.session_state["username"] = user["username"]

        st.rerun()

    return False