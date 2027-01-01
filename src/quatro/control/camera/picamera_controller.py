import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from picamera2 import Picamera2
from picamera2.devices.imx500 import IMX500, NetworkIntrinsics
from picamera2.devices.imx500.postprocess_highernet import postprocess_higherhrnet

from quatro.control.camera.base import CameraController
from quatro.control.camera.lean import compute_hands_tilt, compute_lean
from quatro.control.camera.player_selection import PlayerSelector

MODEL_PATH = Path("/usr/share/imx500-models/imx500_network_higherhrnet_coco.rpk")
WINDOW_SIZE_H_W = (480, 640)
DETECTION_THRESHOLD = 0.3
MIN_TOTAL_WEIGHT = 0.2
NUM_KEYPOINTS = 17
MARKER_IMAGE_SIZE = (1280, 960)  # More details, to see the marker from far away
MAX_KEYPOINTS_AGE = 1.0  # seconds. Stop steering when the player has left
MOTION_AMPLIFICATION = 4.0  # Small moves are enough to cross the screen


def average_x(keypoints: np.ndarray) -> float:
    """Average lateral position in pixels, weighted by the confidence of the keypoints"""
    return float(np.average(keypoints[:, 0], weights=keypoints[:, 2]))


class PiCameraController(CameraController):
    """Controller implementation using Pi Camera with IMX500 AI capabilities.

    The pose is estimated by the sensor itself and received in a callback.
    """

    def __init__(
        self,
        webcam_show: bool = False,
        allow_hand_control: bool = False,
        allow_body_control: bool = True,
        track_marker: bool = False,
    ):
        super().__init__(
            webcam_show, allow_hand_control, allow_body_control, track_marker
        )
        assert MODEL_PATH.exists(), f"Model path {MODEL_PATH} does not exist."
        # (17, 3) array: x, y, confidence. Set by the callback, which may run as soon as
        # the camera is started
        self.last_keypoints: Optional[np.ndarray] = None
        self.last_people = []  # Everybody, for the games with several players
        self.player_selector = PlayerSelector()

        self.imx500 = IMX500(MODEL_PATH)
        intrinsics = self.imx500.network_intrinsics
        if not intrinsics:
            intrinsics = NetworkIntrinsics()
            intrinsics.task = "pose estimation"
        elif intrinsics.task != "pose estimation":
            raise ValueError("Network is not a pose estimation task")

        self.picam2 = Picamera2(self.imx500.camera_num)
        streams = {}
        if track_marker:
            # The first plane of YUV images is the grayscale image
            streams["lores"] = {"size": MARKER_IMAGE_SIZE, "format": "YUV420"}
            streams["main"] = {"size": MARKER_IMAGE_SIZE}
        config = self.picam2.create_preview_configuration(
            **streams,
            controls={"FrameRate": intrinsics.inference_rate},
            buffer_count=12,
        )
        self.imx500.show_network_fw_progress_bar()
        self.picam2.pre_callback = self._update_keypoints
        self.picam2.start(config, show_preview=False)
        self.imx500.set_auto_aspect_ratio()

    def _update_keypoints(self, request) -> None:
        """Camera callback: decode the output of the network, keep the keypoints of the player."""
        if self.marker_tracker is not None:
            image = request.make_array("lores")
            width, height = MARKER_IMAGE_SIZE
            self.marker_tracker.update(image[:height, :width])
        outputs = self.imx500.get_outputs(
            metadata=request.get_metadata(), add_batch=True
        )
        if outputs is None:
            return
        keypoints, scores, _boxes = postprocess_higherhrnet(
            outputs=outputs,
            img_size=WINDOW_SIZE_H_W,
            img_w_pad=(0, 0),
            img_h_pad=(0, 0),
            detection_threshold=DETECTION_THRESHOLD,
            network_postprocess=True,
        )
        if scores is not None and len(scores) > 0:
            self._select_player(np.reshape(keypoints, (-1, NUM_KEYPOINTS, 3)))

    def _select_player(self, people: np.ndarray) -> None:
        """Ignore the spectators. people: (number of people, 17, 3) array"""
        people = [p for p in people if p[:, 2].sum() > MIN_TOTAL_WEIGHT]
        positions = [average_x(person) / WINDOW_SIZE_H_W[1] for person in people]
        index = self.player_selector.select(positions, time.monotonic())
        if index is not None:
            self.last_keypoints = people[index]
        self.last_people = people  # After last_keypoints, which is one of them

    def get_frame(self) -> Optional[np.ndarray]:
        """Frames are only needed for display."""
        if not self.webcam_show:
            return None
        return cv2.cvtColor(self.picam2.capture_array(), cv2.COLOR_BGR2RGB)

    def detect_position(self, frame: Optional[np.ndarray]) -> Optional[float]:
        """Position of the player, from the last keypoints."""
        keypoints = self.last_keypoints
        if keypoints is None:
            return None
        width = WINDOW_SIZE_H_W[1]
        if frame is not None:
            for x, y, confidence in keypoints:
                if confidence > DETECTION_THRESHOLD:
                    center = (int(width - x), int(y))
                    cv2.circle(frame, center, 5, (0, 0, 255), -1)
        self.current_lean = self.current_hands = None
        if time.monotonic() - self.player_selector.last_seen < MAX_KEYPOINTS_AGE:
            mirrored = [(width - x, y, confidence) for x, y, confidence in keypoints]
            self.current_lean = compute_lean(mirrored)
            self.current_hands = compute_hands_tilt(mirrored)
        mirrored_position = (width - average_x(keypoints)) / width
        return float(0.5 + MOTION_AMPLIFICATION * (mirrored_position - 0.5))

    def release_resources(self) -> None:
        """Release the camera, so that it can be opened again by the next game."""
        self.picam2.stop()
        self.picam2.close()
        if self.webcam_show:
            cv2.destroyAllWindows()
