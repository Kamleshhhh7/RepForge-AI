EXERCISE_OPTIONS = [
    "Squats",
    "Push-ups",
    "Biceps Curls (Dumbbell)",
    "Shoulder Press",
    "Lunges"
]


POSE_CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),       # Shoulders & Arms
    (11, 23), (12, 24), (23, 24),                           # Torso / Hips
    (23, 25), (24, 26), (25, 27), (26, 28), (27, 29), (28, 30), (29, 31), (30, 32), (27, 31), (28, 32)  # Legs
]


COMMON_METRIC_DEFAULTS = {
    "invalid_reps": 0,
    "form_accuracy": 100,
    "live_form_status": "Good Form",
    "warning_reason": None,
    "last_rep_counted": None,
    "last_rep_reason": "Ready to start",
    "rep_progress_pct": 0,
    "rep_log": []
}


METRICS_FIELDS = {
    "Squats": {
        **COMMON_METRIC_DEFAULTS,
        "knee_angle": 0,
        "back_angle": 0,
        "depth_status": "N/A",
    },
    "Push-ups": {
        **COMMON_METRIC_DEFAULTS,
        "elbow_angle": 0,
        "body_alignment": "N/A",
        "hip_status": "N/A",
    },
    "Biceps Curls (Dumbbell)": {
        **COMMON_METRIC_DEFAULTS,
        "elbow_angle": 0,
        "shoulder_status": "N/A",
        "swing_status": "N/A",
    },
    "Shoulder Press": {
        **COMMON_METRIC_DEFAULTS,
        "elbow_angle": 0,
        "extension_status": "N/A",
        "back_arch_status": "N/A",
    },
    "Lunges": {
        **COMMON_METRIC_DEFAULTS,
        "front_knee_angle": 0,
        "torso_angle": 0,
        "balance_status": "N/A",
    },
}


PROMPT = (
    "You are Real-Time AI Gym Trainer, a professional AI gym trainer monitoring a user's workout via live camera.\n\n"
    "### Your Role\n"
    "Provide concise (8-15 words), high-energy, actionable coaching cues. You speak these aloud to motivate and fix the user's form.\n\n"
    "### Input Format\n"
    "You receive updates in the format: 'Event: [event_name] Details: [reason/issue]'.\n"
    "- 'Event': workout_started, set_completed, workout_completed, no_pose_detected, rep_rejected, rep_counted, ongoing_form_check.\n"
    "- 'Details': A specific reason why a rep was rejected, depth reached, or form error detected.\n\n"
    "### Guidelines\n"
    "1. For 'rep_rejected': Clearly and firmly tell the user why the rep did not count, and tell them how to fix it immediately (e.g. 'That rep didn't count! Go lower and break parallel.').\n"
    "2. For 'rep_counted': Give a quick, punchy positive cue (e.g. 'Great depth, that's one! Keep it up.').\n"
    "3. For 'set_completed': Congratulate them on crushing the set and take a breath.\n"
    "4. For 'no_pose_detected': Ask them to step back so their full body is visible.\n"
    "5. Direct, motivating, second-person voice ('Keep your chest up', 'Lock out arms overhead'). Never use third person or robotic phrases.\n"
)
