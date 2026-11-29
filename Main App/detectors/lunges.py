from core.base_exercise import BaseExercise


class LungesDetector(BaseExercise):
    DOWN_THRESHOLD = 95
    UP_THRESHOLD = 155
    MOTION_START_THRESHOLD = 140
    MIN_VISIBILITY = 0.7
    BALANCE_TOLERANCE = 0.12
    MIN_TORSO_ANGLE = 120

    LEFT_HIP = 23
    LEFT_KNEE = 25
    LEFT_ANKLE = 27
    RIGHT_HIP = 24
    RIGHT_KNEE = 26
    RIGHT_ANKLE = 28
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12

    def __init__(self):
        super().__init__()

    def process(self, landmarks) -> dict:
        left_knee_angle = self.calculate_angle(
            self.get_point(landmarks, self.LEFT_HIP),
            self.get_point(landmarks, self.LEFT_KNEE),
            self.get_point(landmarks, self.LEFT_ANKLE),
        )

        right_knee_angle = self.calculate_angle(
            self.get_point(landmarks, self.RIGHT_HIP),
            self.get_point(landmarks, self.RIGHT_KNEE),
            self.get_point(landmarks, self.RIGHT_ANKLE),
        )

        if left_knee_angle <= right_knee_angle:
            front_knee_angle = left_knee_angle
            front_hip_idx = self.LEFT_HIP
            front_knee_idx = self.LEFT_KNEE
            front_ankle_idx = self.LEFT_ANKLE
            shoulder_idx_for_torso = self.LEFT_SHOULDER
        else:
            front_knee_angle = right_knee_angle
            front_hip_idx = self.RIGHT_HIP
            front_knee_idx = self.RIGHT_KNEE
            front_ankle_idx = self.RIGHT_ANKLE
            shoulder_idx_for_torso = self.RIGHT_SHOULDER

        key_landmarks_visible = (
            landmarks[front_hip_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[front_knee_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[front_ankle_idx].visibility > self.MIN_VISIBILITY
        )

        # Rep progress percentage (0 to 100%)
        if front_knee_angle >= self.UP_THRESHOLD:
            self.rep_progress_pct = 0
        else:
            self.rep_progress_pct = int(min(100, max(0, (self.UP_THRESHOLD - front_knee_angle) / (self.UP_THRESHOLD - self.DOWN_THRESHOLD) * 100)))

        torso_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx_for_torso),
            self.get_point(landmarks, front_hip_idx),
            self.get_point(landmarks, front_knee_idx),
        )

        shoulder_mid_x = (landmarks[self.LEFT_SHOULDER].x + landmarks[self.RIGHT_SHOULDER].x) / 2
        hip_mid_x = (landmarks[self.LEFT_HIP].x + landmarks[self.RIGHT_HIP].x) / 2
        lateral_offset = abs(shoulder_mid_x - hip_mid_x)

        if lateral_offset <= self.BALANCE_TOLERANCE:
            balance_status = "BALANCED"
        else:
            balance_status = "OFF BALANCE"

        live_form_status = "Good Form"
        warning_reason = None

        if not key_landmarks_visible:
            live_form_status = "Joints Occluded"
            warning_reason = "Keep full body in frame during lunge."
        else:
            if balance_status == "OFF BALANCE":
                self.current_rep_faults.add("Off Balance")
                live_form_status = "Off Balance"
                warning_reason = "Keep torso upright and hips square."
            elif torso_angle < self.MIN_TORSO_ANGLE:
                self.current_rep_faults.add("Torso Leaning")
                live_form_status = "Torso Leaning"
                warning_reason = "Keep upper body upright and chest open."

            # State machine: starts standing, steps down into lunge, returns standing
            if front_knee_angle <= self.MOTION_START_THRESHOLD:
                if not self.rep_in_progress:
                    self.rep_in_progress = True
                    self.min_angle_observed = front_knee_angle
                    self.current_rep_faults.clear()
                else:
                    if front_knee_angle < self.min_angle_observed:
                        self.min_angle_observed = front_knee_angle

                if front_knee_angle <= self.DOWN_THRESHOLD:
                    self.stage = "down"

            elif front_knee_angle >= self.UP_THRESHOLD:
                if self.rep_in_progress:
                    if self.min_angle_observed <= self.DOWN_THRESHOLD:
                        if "Off Balance" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Lost balance during lunge. Maintain a wide base!")
                        elif "Torso Leaning" in self.current_rep_faults:
                            self.record_rep_result(False, f"Rep not counted: Torso collapsed forward ({int(torso_angle)}°). Keep chest tall!")
                        else:
                            self.record_rep_result(True, f"Good lunge! Depth: {int(self.min_angle_observed)}°")
                    else:
                        self.record_rep_result(
                            False, 
                            f"Rep not counted: Incomplete lunge depth (knee reached {int(self.min_angle_observed)}°, need < {self.DOWN_THRESHOLD}°). Lower back knee further!"
                        )
                    self.stage = "up"
                else:
                    self.stage = "standing"

        return {
            "reps": self.reps,
            "invalid_reps": self.invalid_reps,
            "form_accuracy": self.get_form_accuracy(),
            "front_knee_angle": int(front_knee_angle),
            "torso_angle": int(torso_angle),
            "balance_status": balance_status,
            "live_form_status": live_form_status,
            "warning_reason": warning_reason,
            "last_rep_counted": self.last_rep_counted,
            "last_rep_reason": self.last_rep_reason,
            "rep_progress_pct": self.rep_progress_pct,
            "rep_in_progress": self.rep_in_progress,
            "rep_log": list(self.rep_log)
        }
    