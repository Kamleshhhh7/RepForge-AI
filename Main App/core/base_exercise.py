import math 
import time
from abc import ABC, abstractmethod


class BaseExercise(ABC):
    def __init__(self):
        self.reps = 0
        self.invalid_reps = 0
        self.stage = None
        self.rep_in_progress = False
        self.rep_start_time = 0.0
        
        # Diagnostic tracking
        self.min_angle_observed = 999.0
        self.max_angle_observed = 0.0
        self.current_rep_faults = set()
        
        # Last rep feedback
        self.last_rep_counted = None
        self.last_rep_reason = "Ready to start"
        self.last_rep_time = 0.0
        self.rep_progress_pct = 0
        
        # History log
        self.rep_log = []

    def calculate_angle(self, a, b, c):
        ax, ay = a[0] - b[0], a[1] - b[1]
        cx, cy = c[0] - b[0], c[1] - b[1]

        dot = ax * cx + ay * cy

        mag_a = math.sqrt(ax ** 2 + ay ** 2)
        mag_c = math.sqrt(cx ** 2 + cy ** 2)

        if mag_a * mag_c == 0:
            return 0.0

        cos_angle = max(-1.0, min(1.0, dot / (mag_a * mag_c)))

        return math.degrees(math.acos(cos_angle))

    def get_point(self, landmarks, idx):
        p = landmarks[idx]

        return (p.x, p.y)

    def record_rep_result(self, counted: bool, reason: str):
        self.last_rep_counted = counted
        self.last_rep_reason = reason
        self.last_rep_time = time.time()
        
        if counted:
            self.reps += 1
            status = "VALID"
        else:
            self.invalid_reps += 1
            status = "NOT COUNTED"
            
        total_attempts = self.reps + self.invalid_reps
        self.rep_log.append({
            "attempt": total_attempts,
            "status": status,
            "reason": reason,
            "time": time.strftime("%H:%M:%S")
        })
        
        # Reset current attempt tracking
        self.rep_in_progress = False
        self.min_angle_observed = 999.0
        self.max_angle_observed = 0.0
        self.current_rep_faults.clear()

    def get_form_accuracy(self) -> int:
        total = self.reps + self.invalid_reps
        if total == 0:
            return 100
        return int((self.reps / total) * 100)

    def reset(self):
        self.reps = 0
        self.invalid_reps = 0
        self.stage = None
        self.rep_in_progress = False
        self.rep_start_time = 0.0
        self.min_angle_observed = 999.0
        self.max_angle_observed = 0.0
        self.current_rep_faults.clear()
        self.last_rep_counted = None
        self.last_rep_reason = "Ready to start"
        self.last_rep_time = 0.0
        self.rep_progress_pct = 0
        self.rep_log = []

    @abstractmethod
    def process(self, landmarks):
        pass
