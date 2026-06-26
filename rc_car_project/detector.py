import cv2
import mediapipe as mp
import numpy as np
from tensorflow.keras.models import load_model
from tensorflow.keras.layers import Dense
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
from collections import deque


class SafeDense(Dense):
    def __init__(self, **kwargs):
        kwargs.pop('quantization_config', None)
        super().__init__(**kwargs)


def nothing(x):
    pass


class DrowsinessDetector:
    def __init__(self):
        print("[SYSTEM] Loading AI Models safely... Please wait.")
        self.eye_model = load_model('drowsiness_eye_model.h5',
                                    custom_objects={'Dense': SafeDense},
                                    compile=False)

        self.mp_face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            min_detection_confidence=0.4
        )


        self.LEFT_EYE  = [33, 160, 158, 133, 153, 144]
        self.RIGHT_EYE = [362, 385, 387, 263, 373, 380]

        self.WINDOW_SIZE = 10
        self.eye_states  = deque(maxlen=self.WINDOW_SIZE)

        # Settings window — properly sized
        cv2.namedWindow("Settings", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Settings", 400, 80)
        cv2.createTrackbar("Closed Threshold", "Settings", 35, 100, nothing)
        cv2.createTrackbar("PERCLOS %",        "Settings", 100, 100, nothing)
        # No padding trackbar anymore — it's automatic now

    def reset_perclos(self):
        """Clears the rolling window history to reset PERCLOS to 0%"""
        self.eye_states.clear()
    def _get_adaptive_padding(self, landmarks, h, w):
        # Measure the actual width of the left eye
        # Landmark 33 is the outer corner, 133 is the inner corner
        eye_outer = landmarks.landmark[33]
        eye_inner = landmarks.landmark[133]

        # Calculate eye width in pixels
        eye_width = abs(eye_inner.x - eye_outer.x) * w

        # Scale padding proportionally (e.g., 60% of the eye's width)
        # If eye is 30px wide, padding is 18px. If teammate's eye is 15px wide, padding is 9px.
        padding = int(eye_width * 0.60)

        # Clamp to reasonable physical limits
        return max(5, min(40, padding))

    def _crop_region(self, frame, landmarks, indices, h, w, padding):
        x_coords = [landmarks.landmark[i].x * w for i in indices]
        y_coords = [landmarks.landmark[i].y * h for i in indices]
        x_min = max(0, int(min(x_coords)) - padding)
        x_max = min(w, int(max(x_coords)) + padding)
        y_min = max(0, int(min(y_coords)) - padding)
        y_max = min(h, int(max(y_coords)) + padding)
        return frame[y_min:y_max, x_min:x_max], (x_min, y_min, x_max, y_max)

    def _prepare_input(self, crop):
        crop_resized  = cv2.resize(crop, (224, 224))
        crop_rgb      = cv2.cvtColor(crop_resized, cv2.COLOR_BGR2RGB)
        crop_expanded = np.expand_dims(crop_rgb, axis=0)
        return preprocess_input(crop_expanded)

    def process_frame(self, frame):
        closed_threshold  = cv2.getTrackbarPos("Closed Threshold", "Settings")
        perclos_threshold = cv2.getTrackbarPos("PERCLOS %",        "Settings") / 100.0

        h, w, _ = frame.shape
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results   = self.mp_face_mesh.process(frame_rgb)

        drowsy  = False
        perclos = 0.0

        if results.multi_face_landmarks:
            landmarks = results.multi_face_landmarks[0]

            # Automatic padding based on face size
            padding = self._get_adaptive_padding(landmarks, h, w)

            left_eye_crop,  left_box  = self._crop_region(frame, landmarks, self.LEFT_EYE,  h, w, padding)
            right_eye_crop, right_box = self._crop_region(frame, landmarks, self.RIGHT_EYE, h, w, padding)

            if left_eye_crop.size > 0 and right_eye_crop.size > 0:
                l_probs = self.eye_model(self._prepare_input(left_eye_crop),  training=False).numpy()[0]
                r_probs = self.eye_model(self._prepare_input(right_eye_crop), training=False).numpy()[0]

                l_open   = float(l_probs[0]) * 100
                l_closed = float(l_probs[1]) * 100
                r_open   = float(r_probs[0]) * 100
                r_closed = float(r_probs[1]) * 100

                eyes_closed = (l_closed > closed_threshold and r_closed > closed_threshold)
                eye_label   = "Closed" if eyes_closed else "Open"
                self.eye_states.append(1 if eyes_closed else 0)

                cv2.rectangle(frame, (left_box[0],  left_box[1]),  (left_box[2],  left_box[3]),  (255, 0, 0), 1)
                cv2.rectangle(frame, (right_box[0], right_box[1]), (right_box[2], right_box[3]), (255, 0, 0), 1)

                cv2.putText(frame, f"L: Open {l_open:.0f}% | Closed {l_closed:.0f}%",
                            (10, 30),  cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                cv2.putText(frame, f"R: Open {r_open:.0f}% | Closed {r_closed:.0f}%",
                            (10, 60),  cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                cv2.putText(frame, f"State: {eye_label}",
                            (10, 90),  cv2.FONT_HERSHEY_SIMPLEX, 0.7, (155, 0, 200), 2)
                cv2.putText(frame, f"Auto Padding: {padding}",
                            (10, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            perclos = sum(self.eye_states) / self.WINDOW_SIZE if len(self.eye_states) == self.WINDOW_SIZE else 0.0
            if perclos >= perclos_threshold:
                drowsy = True

        if len(self.eye_states) == self.WINDOW_SIZE:
            cv2.putText(frame, f"PERCLOS: {perclos:.0%}",
                        (10, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (155, 0, 200), 2)


        return frame, drowsy