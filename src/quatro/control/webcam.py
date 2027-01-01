"""Try out the motion control: display the camera feed with the detected keypoints (q to quit)."""

import cv2

from quatro.control.camera import create_camera_controller

if __name__ == "__main__":
    controller = create_camera_controller(webcam_show=True)
    try:
        while cv2.waitKey(1) & 0xFF != ord("q"):
            controller.process_webcam()
    finally:
        controller.release_resources()
