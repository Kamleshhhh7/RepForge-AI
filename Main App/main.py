import sys
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import streamlit as st
import time
import pandas as pd
from services.auth.login_wall import render_login_wall
from services.state.session_defaults import initial_session_defaults
from services.config.workout_config import EXERCISE_OPTIONS
from services.ui.style_loader import load_css, inject_local_font, inject_webrtc_styles
from services.persistence.exercise_repository import init_db
from streamlit_webrtc import webrtc_streamer, WebRtcMode
from services.vision.exercise_video_processor import VideoProcessorClass
from services.tracking.metrics import sync_metrics_update
from services.persistence.exercise_repository import get_users_exercises
from groq import Groq
from services.coaching.llm import LLMCoach
from services.coaching.tts import TextToSpeech
from services.coaching.voice_pipeline import VoicePipeline, autoplay_audio

  
def main():
    st.set_page_config(
        page_icon="⚡",
        page_title="RepForge AI — Forge Better Form. Build Stronger Results.",
        initial_sidebar_state="expanded",
        layout="centered"
    )

    css_path = os.path.join(os.getcwd(), "static", "style.css")
    if not os.path.exists(css_path):
        css_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "style.css")
    load_css(css_path)

    font_path = os.path.join(os.getcwd(), "static", "AdobeClean.otf")
    if not os.path.exists(font_path):
        font_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "AdobeClean.otf")
    inject_local_font(font_path, "AdobeClean")

    init_db()

    if not render_login_wall():
        return 

    initial_session_defaults()

    # Initialize Voice Coach pipeline (with offline fallback support)
    if (
        "voice_pipeline" not in st.session_state 
        or st.session_state.voice_pipeline is None
        or not isinstance(st.session_state.voice_pipeline, VoicePipeline)
    ):
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            try:
                if "GROQ_API_KEY" in st.secrets:
                    api_key = st.secrets["GROQ_API_KEY"]
            except Exception:
                pass

        if not api_key and st.session_state.get("groq_api_key"):
            api_key = st.session_state.groq_api_key

        groq_client = None
        if api_key:
            try:
                groq_client = Groq(api_key=api_key)
            except Exception:
                groq_client = None

        llm_coach = LLMCoach(groq_client) if groq_client else None
        tts = TextToSpeech()
        st.session_state.voice_pipeline = VoicePipeline(llm_coach, tts)

    workout_started = st.session_state.get("workout_started", False)
    
    with st.sidebar:
        st.markdown(
            """
            <div style="margin-bottom: 1.25rem;">
                <div style="
                    display: inline-flex;
                    align-items: center;
                    gap: 6px;
                    background: rgba(180, 245, 60, 0.12);
                    border: 1px solid rgba(180, 245, 60, 0.35);
                    border-radius: 9999px;
                    padding: 3px 10px;
                    margin-bottom: 0.5rem;
                ">
                    <span style="color: #B4F53C; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;">⚡ REPFORGE AI</span>
                </div>
                <h2 style="font-size: 1.6rem; font-weight: 800; color: #FFFFFF; margin: 0; letter-spacing: -0.02em;">
                    RepForge AI
                </h2>
                <p style="font-size: 0.84rem; color: #E2E8F0; margin: 4px 0 0 0; line-height: 1.4; font-weight: 500;">
                    Forge Better Form. <span style="color: #B4F53C; font-weight: 700;">Build Stronger Results.</span>
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        if st.session_state.username:
            st.markdown(
                f"""
                <div style="
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    background: #151B24;
                    border: 1px solid #232D3D;
                    border-radius: 8px;
                    padding: 7px 12px;
                    margin-bottom: 0.75rem;
                ">
                    <span style="font-size: 0.85rem;">👤</span>
                    <span style="font-size: 0.82rem; color: #94A3B8;">Athlete:</span>
                    <span style="font-size: 0.85rem; color: #B4F53C; font-weight: 800;">{st.session_state.username}</span>
                </div>
                """,
                unsafe_allow_html=True
            )

        st.divider()

        st.subheader("Workout Plan")

        if not workout_started:
            plan_exercise = st.selectbox("Exercise", options=EXERCISE_OPTIONS, key="plan_exercise")
            plan_sets = st.number_input("Sets", min_value=1, max_value=50, value=3, key="plan_sets", step=1)
            plan_reps = st.number_input("Reps per Set", min_value=1, max_value=50, value=10, key="plan_reps", step=1)

            st.markdown("")
            start_session_button = st.button("🚀 Start Workout", width="stretch", key="start_session_button")

            if start_session_button:
                st.session_state.exercise_type = plan_exercise
                st.session_state.target_sets = int(plan_sets)
                st.session_state.reps_per_set = int(plan_reps)
                st.session_state.reps = 0
                st.session_state.invalid_reps = 0
                st.session_state.form_accuracy = 100
                st.session_state.last_handled_rep_count = 0
                st.session_state.last_handled_invalid_count = 0
                st.session_state.workout_started = True
                st.session_state.set_cycle_started_at = time.time()
                st.session_state.last_saved_sets_completed = 0
                st.session_state.rep_log = []
                st.session_state.last_rep_reason = "Ready to start"
                st.session_state.last_rep_counted = None

                if st.session_state.voice_pipeline:
                    result = st.session_state.voice_pipeline.process_event(
                        event="workout_started",
                        exercise=plan_exercise,
                        metrics={}
                    )
                    if result:
                        st.session_state.audio_to_play, st.session_state.coach_feedback = result

                st.session_state.last_notified_sets_completed = 0
                st.session_state.last_notified_workout_complete = False
                st.rerun()
        else:
            exercise = st.session_state.get("exercise_type")
            sets = st.session_state.get("target_sets")
            reps = st.session_state.get("reps_per_set")

            st.info(f"**{exercise}** — {sets} Sets × {reps} Reps")

            end_session_button = st.button("⏹️ End Workout", key="end_session_button", width="stretch")

            if end_session_button:
                st.session_state.workout_started = False
                if st.session_state.voice_pipeline:
                    result = st.session_state.voice_pipeline.process_event(
                        event="workout_completed",
                        exercise=exercise,
                        metrics={}
                    )
                    if result:
                        st.session_state.audio_to_play, st.session_state.coach_feedback = result
                st.rerun()

        if workout_started:
            st.divider()

            exercise = st.session_state.get("exercise_type")
            total_reps = st.session_state.get("reps", 0)
            invalid_reps = st.session_state.get("invalid_reps", 0)
            current_set_reps = st.session_state.get("current_set_reps", 0)
            reps_per_set = st.session_state.get("reps_per_set", 0)
            sets_completed = st.session_state.get("sets_completed", 0)
            target_sets = st.session_state.get("target_sets", 0)
            form_accuracy = st.session_state.get("form_accuracy", 100)

            st.subheader("📊 Session Progress")
            c1, c2 = st.columns(2)
            with c1:
                st.metric("Valid Reps", f"{total_reps}")
                st.metric("Set Progress", f"{current_set_reps} / {reps_per_set}")
            with c2:
                st.metric("Uncounted", f"{invalid_reps}", delta=f"-{invalid_reps}" if invalid_reps > 0 else None, delta_color="inverse")
                st.metric("Sets Done", f"{sets_completed} / {target_sets}")

            st.metric("Form Accuracy", f"{form_accuracy}%")

            st.divider()

            # Exercise Specific Biomechanics Metrics
            if exercise == "Squats":
                st.subheader("Squat Telemetry")
                st.metric("Knee Angle", f"{st.session_state.knee_angle}°")
                st.metric("Back Angle", f"{st.session_state.back_angle}°")
                st.metric("Depth Status", st.session_state.depth_status)

            elif exercise == "Push-ups":
                st.subheader("Push-up Telemetry")
                st.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
                st.metric("Body Alignment", st.session_state.body_alignment)
                st.metric("Hip Position", st.session_state.hip_status)

            elif exercise == "Biceps Curls (Dumbbell)":
                st.subheader("Curl Telemetry")
                st.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
                st.metric("Shoulder Stability", st.session_state.shoulder_status)
                st.metric("Swing Status", st.session_state.swing_status)

            elif exercise == "Shoulder Press":
                st.subheader("Shoulder Press Telemetry")
                st.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
                st.metric("Arm Extension", st.session_state.extension_status)
                st.metric("Back Arch", st.session_state.back_arch_status)

            elif exercise == "Lunges":
                st.subheader("Lunge Telemetry")
                st.metric("Front Knee Angle", f"{st.session_state.front_knee_angle}°")
                st.metric("Torso Angle", f"{st.session_state.torso_angle}°")
                st.metric("Balance Status", st.session_state.balance_status)

        # AI Voice Settings
        with st.expander("⚙️ AI Voice & Groq Settings", expanded=False):
            input_key = st.text_input(
                "Groq API Key (Optional)",
                type="password",
                value=st.session_state.get("groq_api_key", ""),
                help="Add your Groq API key for customized LLM coaching cues. If left empty, built-in intelligent instant voice coaching is used automatically."
            )
            if input_key != st.session_state.get("groq_api_key"):
                st.session_state.groq_api_key = input_key
                st.session_state.voice_pipeline = None  # Force re-init on next loop
                st.rerun()

    # Main Center View
    st.markdown(
        """
        <div style="
            background: linear-gradient(160deg, #161D27 0%, #0E1219 100%);
            border: 1px solid #232D3D;
            border-radius: 16px;
            padding: 26px 30px;
            margin-bottom: 22px;
            box-shadow: 0 10px 32px rgba(0, 0, 0, 0.4);
        ">
            <div style="
                display: inline-flex;
                align-items: center;
                gap: 8px;
                background: rgba(180, 245, 60, 0.12);
                border: 1px solid rgba(180, 245, 60, 0.35);
                border-radius: 9999px;
                padding: 4px 14px;
                margin-bottom: 12px;
            ">
                <span style="color: #B4F53C; font-size: 0.8rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;">⚡ RepForge AI</span>
            </div>
            <h1 style="font-size: 2.45rem; font-weight: 800; color: #FFFFFF; margin: 0 0 6px 0; letter-spacing: -0.03em;">
                RepForge AI
            </h1>
            <p style="font-size: 1.1rem; color: #B4F53C; font-weight: 700; margin: 0 0 6px 0;">
                Forge Better Form. Build Stronger Results.
            </p>
            <p style="font-size: 0.95rem; color: #CBD5E1; margin: 0; line-height: 1.5; font-weight: 400;">
                Smart AI coaching for flawless form, perfect reps, and safer workouts.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )
 
    if st.session_state.get("audio_to_play"):
        autoplay_audio(st.session_state.audio_to_play)

    if st.session_state.get("coach_feedback"):
        st.success(f"🤖 **AI Coach:** {st.session_state.coach_feedback}")

    if not workout_started:
        st.markdown(
            """
            <div style="
                border: 1px solid #232D3D;
                border-radius: 16px;
                padding: 32px 28px;
                background: linear-gradient(160deg, #151B24 0%, #10141D 100%);
                box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35);
                margin: 18px 0 24px 0;
            ">
                <div style="display: flex; align-items: center; gap: 14px; margin-bottom: 18px;">
                    <div style="
                        width: 42px;
                        height: 42px;
                        border-radius: 10px;
                        background: rgba(180, 245, 60, 0.15);
                        border: 1px solid rgba(180, 245, 60, 0.35);
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        font-size: 1.25rem;
                    ">🎯</div>
                    <div>
                        <h3 style="color: #FFFFFF; margin: 0; font-size: 1.25rem; font-weight: 700;">Configure Workout & Press Start</h3>
                        <p style="color: #94A3B8; margin: 3px 0 0 0; font-size: 0.88rem;">Follow these steps in the sidebar to begin your training session</p>
                    </div>
                </div>
                <div style="display: flex; flex-direction: column; gap: 12px; margin-top: 18px;">
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 14px;
                        background: #0E1219;
                        border: 1px solid #1E2634;
                        border-radius: 10px;
                        padding: 13px 16px;
                    ">
                        <span style="
                            background: rgba(180, 245, 60, 0.15);
                            color: #B4F53C;
                            font-weight: 800;
                            font-size: 0.85rem;
                            border-radius: 6px;
                            padding: 3px 9px;
                            min-width: 24px;
                            text-align: center;
                        ">1</span>
                        <div style="color: #FFFFFF; font-size: 0.95rem;">
                            Select your target <strong>exercise</strong>, <strong>sets</strong>, and <strong>reps</strong> in the sidebar.
                        </div>
                    </div>
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 14px;
                        background: #0E1219;
                        border: 1px solid #1E2634;
                        border-radius: 10px;
                        padding: 13px 16px;
                    ">
                        <span style="
                            background: rgba(180, 245, 60, 0.15);
                            color: #B4F53C;
                            font-weight: 800;
                            font-size: 0.85rem;
                            border-radius: 6px;
                            padding: 3px 9px;
                            min-width: 24px;
                            text-align: center;
                        ">2</span>
                        <div style="color: #FFFFFF; font-size: 0.95rem;">
                            Click <strong style="color: #B4F53C;">Start Workout</strong> to activate camera tracking with real-time rep validation.
                        </div>
                    </div>
                    <div style="
                        display: flex;
                        align-items: center;
                        gap: 14px;
                        background: #0E1219;
                        border: 1px solid #1E2634;
                        border-radius: 10px;
                        padding: 13px 16px;
                    ">
                        <span style="
                            background: rgba(180, 245, 60, 0.15);
                            color: #B4F53C;
                            font-weight: 800;
                            font-size: 0.85rem;
                            border-radius: 6px;
                            padding: 3px 9px;
                            min-width: 24px;
                            text-align: center;
                        ">3</span>
                        <div style="color: #FFFFFF; font-size: 0.95rem;">
                            The trainer will count valid reps and explain the exact reason if any rep is not counted!
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        # Rep Feedback & Form Correction Card
        last_counted = st.session_state.get("last_rep_counted")
        last_reason = st.session_state.get("last_rep_reason", "Ready to start")
        warning_reason = st.session_state.get("warning_reason")
        live_form_status = st.session_state.get("live_form_status", "Good Form")

        if last_counted is False:
            st.error(f"❌ **Rep Not Counted:** {last_reason}")
        elif last_counted is True:
            st.success(f"✅ **Rep Counted:** {last_reason}")
        elif warning_reason:
            st.warning(f"⚠️ **Form Alert:** {warning_reason}")

        # WebRTC Camera Feed
        context = webrtc_streamer(
            key="exercise-analysis",
            mode=WebRtcMode.SENDRECV,
            video_processor_factory=VideoProcessorClass,
            rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
            media_stream_constraints={
                "video": True,
                "audio": False
            },
            async_processing=True
        )

        sync_metrics_update(context)

        # Rep Attempt Breakdown Expander
        rep_log = st.session_state.get("rep_log", [])
        if rep_log:
            with st.expander(f"📋 Live Rep Attempt Log ({len(rep_log)} total attempts)", expanded=True):
                log_df = pd.DataFrame(rep_log)
                st.dataframe(
                    log_df,
                    column_config={
                        "attempt": "Attempt #",
                        "status": "Status",
                        "reason": "Detailed Reason / Explanation",
                        "time": "Timestamp"
                    },
                    use_container_width=True,
                    hide_index=True
                )

        if context.state.playing:
            time.sleep(0.2)
            st.rerun()

        inject_webrtc_styles()

    st.divider()

    st.markdown("#### 📈 Lifetime Workout History")

    user_id = st.session_state.get("user_id", 0)

    if isinstance(user_id, int):
        history_rows = get_users_exercises(user_id)

        arr = [
            {
                "Exercise": row['exercise_name'],
                "Reps": row['reps'],
                "Sets": row['sets'],
                "Time (sec)": row['time'],
                "Date": row['created_at']
            }
            for row in history_rows
        ]

        df = pd.DataFrame(arr)

        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"]).dt.date
            agg_df = df.groupby(["Exercise", "Date"]).agg({
                "Reps": 'sum',
                "Sets": "sum",
                "Time (sec)": "sum"
            }).reset_index()
            agg_df.index += 1
            st.dataframe(agg_df, use_container_width=True)
        else:
            st.info("No lifetime workout history found yet. Complete a workout set to record your stats!")


from http.server import BaseHTTPRequestHandler


class handler(BaseHTTPRequestHandler):
    """Top-level HTTP entrypoint for serverless platforms (e.g. Vercel)."""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        body = (
            "<!DOCTYPE html><html><head><title>RepForge AI</title></head>"
            "<body style='background:#080A0F;color:#FFFFFF;font-family:sans-serif;text-align:center;padding:48px;'>"
            "<h1 style='color:#B4F53C;'>RepForge AI</h1>"
            "<p>Forge Better Form. Build Stronger Results.</p>"
            "<p style='color:#94A3B8;'>Run with: <code>streamlit run \"Main App/main.py\"</code></p>"
            "</body></html>"
        )
        self.wfile.write(body.encode("utf-8"))


if __name__ == "__main__":
    main()
    