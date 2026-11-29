from core.base_exercise import BaseExercise


class PushUpDetector(BaseExercise):
    DOWN_THRESHOLD = 90
    UP_THRESHOLD = 155
    MOTION_START_THRESHOLD = 140
    MIN_VISIBILITY = 0.7
    HIP_SAG_TOLERANCE = 0.08
    MIN_BODY_ANGLE = 145

    LEFT_SHOULDER = 11
    LEFT_ELBOW = 13
    LEFT_WRIST = 15
    RIGHT_SHOULDER = 12
    RIGHT_ELBOW = 14
    RIGHT_WRIST = 16
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28

    def __init__(self):
        super().__init__()

    def process(self, landmarks) -> dict:
        left_vis = landmarks[self.LEFT_ELBOW].visibility
        right_vis = landmarks[self.RIGHT_ELBOW].visibility

        if left_vis >= right_vis:
            shoulder_idx = self.LEFT_SHOULDER
            elbow_idx = self.LEFT_ELBOW
            wrist_idx = self.LEFT_WRIST
            hip_idx = self.LEFT_HIP
            ankle_idx = self.LEFT_ANKLE
        else:
            shoulder_idx = self.RIGHT_SHOULDER
            elbow_idx = self.RIGHT_ELBOW
            wrist_idx = self.RIGHT_WRIST
            hip_idx = self.RIGHT_HIP
            ankle_idx = self.RIGHT_ANKLE

        elbow_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, elbow_idx),
            self.get_point(landmarks, wrist_idx),
        )

        body_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, ankle_idx),
        )

        shoulder_y = landmarks[shoulder_idx].y
        ankle_y = landmarks[ankle_idx].y
        hip_y = landmarks[hip_idx].y

        expected_hip_y = (shoulder_y + ankle_y) / 2
        hip_deviation = hip_y - expected_hip_y

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[elbow_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[wrist_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[hip_idx].visibility > self.MIN_VISIBILITY
        )

        # Rep progress
        if elbow_angle >= self.UP_THRESHOLD:
            self.rep_progress_pct = 0
        else:
            self.rep_progress_pct = int(min(100, max(0, (self.UP_THRESHOLD - elbow_angle) / (self.UP_THRESHOLD - self.DOWN_THRESHOLD) * 100)))

        # Form analysis
        if body_angle > 160:
            body_alignment = "Straight"
        elif body_angle > 140:
            body_alignment = "Slight Bend"
        else:
            body_alignment = "Poor Form"

        if abs(hip_deviation) <= self.HIP_SAG_TOLERANCE:
            hip_status = "LEVEL"
        elif hip_deviation > self.HIP_SAG_TOLERANCE:
            hip_status = "SAGGING"
        else:
            hip_status = "PIKED UP"

        live_form_status = "Good Form"
        warning_reason = None

        if not key_landmarks_visible:
            live_form_status = "Joints Occluded"
            warning_reason = "Keep entire body in camera view."
        else:
            if hip_status == "SAGGING":
                self.current_rep_faults.add("Hips Sagging")
                live_form_status = "Hips Sagging"
                warning_reason = "Engage your core — hips are dropping."
            elif hip_status == "PIKED UP":
                self.current_rep_faults.add("Hips Piked")
                live_form_status = "Hips Piked Up"
                warning_reason = "Lower hips to form a straight plank."
            elif body_angle < self.MIN_BODY_ANGLE:
                self.current_rep_faults.add("Poor Body Alignment")
                live_form_status = "Body Bent"
                warning_reason = "Maintain a rigid plank posture."

            # Rep State Machine
            if elbow_angle <= self.MOTION_START_THRESHOLD:
                if not self.rep_in_progress:
                    self.rep_in_progress = True
                    self.min_angle_observed = elbow_angle
                    self.current_rep_faults.clear()
                else:
                    if elbow_angle < self.min_angle_observed:
                        self.min_angle_observed = elbow_angle

                if elbow_angle <= self.DOWN_THRESHOLD:
                    self.stage = "down"

            elif elbow_angle >= self.UP_THRESHOLD:
                if self.rep_in_progress:
                    if self.min_angle_observed <= self.DOWN_THRESHOLD:
                        if "Hips Sagging" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Hips were sagging down. Keep your body straight!")
                        elif "Hips Piked" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Hips were piked up too high. Lower hips!")
                        elif "Poor Body Alignment" in self.current_rep_faults:
                            self.record_rep_result(False, f"Rep not counted: Body was bent ({int(body_angle)}°). Form a straight line!")
                        else:
                            self.record_rep_result(True, f"Good push-up! Chest depth: {int(self.min_angle_observed)}°")
                    else:
                        self.record_rep_result(
                            False, 
                            f"Rep not counted: Incomplete depth (elbows reached {int(self.min_angle_observed)}°, need < {self.DOWN_THRESHOLD}°). Lower chest further!"
                        )
                    self.stage = "up"
                else:
                    self.stage = "plank"

        return {
            "reps": self.reps,
            "invalid_reps": self.invalid_reps,
            "form_accuracy": self.get_form_accuracy(),
            "elbow_angle": int(elbow_angle),
            "body_alignment": body_alignment,
            "hip_status": hip_status,
            "live_form_status": live_form_status,
            "warning_reason": warning_reason,
            "last_rep_counted": self.last_rep_counted,
            "last_rep_reason": self.last_rep_reason,
            "rep_progress_pct": self.rep_progress_pct,
            "rep_in_progress": self.rep_in_progress,
            "rep_log": list(self.rep_log)
        }
    