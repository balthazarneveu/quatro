"""Factory module for camera controllers."""

from quatro.control.camera.base import CameraController


def create_camera_controller(
    webcam_show: bool = False,
    allow_hand_control: bool = False,
    allow_body_control: bool = True,
    force_mediapipe: bool = False,
    track_marker: bool = False,
) -> CameraController:
    """Create a camera controller based on available hardware and dependencies.

    Args:
        webcam_show (bool): Whether to show the webcam feed
        allow_hand_control (bool): Whether to enable hand control
        allow_body_control (bool): Whether to enable body control
        force_mediapipe (bool): Whether to force using MediaPipe even if Pi Camera is available
        track_marker (bool): Whether to look for an ArUco marker, used as a wheel

    Returns:
        CameraController: The appropriate camera controller instance

    Raises:
        RuntimeError: If no suitable camera controller is available
    """
    options = dict(
        webcam_show=webcam_show,
        allow_hand_control=allow_hand_control,
        allow_body_control=allow_body_control,
        track_marker=track_marker,
    )
    # Lazy imports: these dependencies are slow to load and not available on all systems
    if not force_mediapipe:
        try:
            from quatro.control.camera.picamera_controller import PiCameraController
        except ImportError:
            pass
        else:
            return PiCameraController(**options)
    try:
        from quatro.control.camera.mediapipe_controller import MediaPipeController
    except ImportError as error:
        raise RuntimeError(
            "No suitable camera controller available. Please ensure either MediaPipe "
            "or Pi Camera with IMX500 support is installed."
        ) from error
    return MediaPipeController(**options)
