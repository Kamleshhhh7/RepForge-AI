import time
import streamlit as st


class VoicePipeline:
    def __init__(self, llm=None, tts=None):
        self.llm = llm
        self.tts = tts
        self.last_spoken_at = 0
        self.min_cooldown = 4.0  # seconds between routine cues

    def _get_fallback_cue(self, event, issue_or_details):
        if event == "workout_started":
            return "Workout started! Get into position and let's go."
        elif event == "set_completed":
            return "Set completed! Great work. Take a quick breath."
        elif event == "workout_completed":
            return "Workout complete! Fantastic effort today."
        elif event == "no_pose_detected":
            return "Step back so your full body is in the camera view."
        elif event == "rep_rejected":
            if issue_or_details:
                return f"{issue_or_details}"
            return "Rep not counted. Check your form and full range of motion."
        elif event == "rep_counted":
            return "Good rep! Keep that tempo going."
        elif event == "ongoing_form_check":
            if issue_or_details:
                return f"Form alert: {issue_or_details}"
            return "Keep your core tight and maintain good form."
        return issue_or_details or "Keep pushing!"

    def _find_form_issue(self, exercise, metrics=None):
        metrics = metrics or {}
        if "issue" in metrics:
            return metrics["issue"]
        if "warning_reason" in metrics and metrics["warning_reason"]:
            return metrics["warning_reason"]

        if exercise == "Squats":
            depth = metrics.get("depth_status", "")
            back_angle = metrics.get("back_angle", 180)
            if depth == "DESCENDING (GO LOWER)":
                return "Squat lower until your hips break parallel."
            if isinstance(back_angle, (int, float)) and back_angle < 125:
                return "Torso leaning too far forward. Chest up!"

        elif exercise == "Push-ups":
            hip_status = metrics.get("hip_status", "")
            if hip_status == "SAGGING":
                return "Hips are sagging down. Engage your abs!"
            elif hip_status == "PIKED UP":
                return "Hips are too high. Lower into a straight plank."

        elif exercise == "Biceps Curls (Dumbbell)":
            swing = metrics.get("swing_status", "")
            shoulder = metrics.get("shoulder_status", "")
            if swing == "SWINGING":
                return "Don't swing your torso. Isolate your biceps!"
            elif shoulder == "ELBOW DRIFTING":
                return "Keep your elbows pinned to your sides."

        elif exercise == "Shoulder Press":
            back_arch = metrics.get("back_arch_status", "")
            if back_arch == "Excessive Arch":
                return "Brace your core to prevent lower back arching."

        elif exercise == "Lunges":
            balance = metrics.get("balance_status", "")
            if balance == "OFF BALANCE":
                return "Keep your feet hip-width for balance."

        return None

    def process_event(self, event, exercise, metrics=None):
        metrics = metrics or {}
        now = time.time()
        
        # Determine details or issue
        details = None
        if event == "rep_rejected":
            details = metrics.get("reason") or metrics.get("last_rep_reason") or "Incomplete range of motion"
        elif event == "rep_counted":
            details = metrics.get("reason") or metrics.get("last_rep_reason") or "Good repetition"
        else:
            details = self._find_form_issue(exercise, metrics)

        is_priority_event = event in ["workout_started", "set_completed", "workout_completed", "rep_rejected"]

        if not is_priority_event:
            if not details:
                return None
            if now - self.last_spoken_at < self.min_cooldown:
                return None
        else:
            # Short cooldown even for priority events to prevent audio overlap
            if now - self.last_spoken_at < 2.0:
                return None

        # Generate text via LLM or fallback
        text = None
        if self.llm is not None and hasattr(self.llm, "give_feedback"):
            try:
                text = self.llm.give_feedback(event, details)
            except Exception:
                text = None

        if not text:
            text = self._get_fallback_cue(event, details)

        voice = None
        if self.tts is not None and hasattr(self.tts, "speak"):
            try:
                voice = self.tts.speak(text)
            except Exception:
                voice = None

        self.last_spoken_at = now
        return voice, text


def autoplay_audio(audio_bytes):
    if not audio_bytes:
        return
    st.markdown("<style>[data-testid='stAudio'] {display: none;}</style>", unsafe_allow_html=True)
    st.audio(audio_bytes, format="audio/mp3", autoplay=True)
