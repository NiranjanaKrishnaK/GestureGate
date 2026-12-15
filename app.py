import atexit
import os

from flask import Flask, Response, jsonify, render_template, request

from services.camera_service import CameraService


def _confidence_threshold() -> float:
    try:
        threshold = float(os.environ.get("GESTURE_CONFIDENCE_THRESHOLD", "0.65"))
    except ValueError as error:
        raise ValueError("GESTURE_CONFIDENCE_THRESHOLD must be a number from 0 to 1.") from error
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("GESTURE_CONFIDENCE_THRESHOLD must be between 0 and 1.")
    return threshold


app = Flask(__name__)
camera_service = CameraService(confidence_threshold=_confidence_threshold())
atexit.register(camera_service.shutdown)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/learning")
def learning():
    return render_template("learning.html")


@app.get("/chatbot")
def chatbot():
    return render_template("chatbot.html")


@app.get("/video_feed")
def video_feed():
    try:
        session_id = int(request.args["session"])
    except (KeyError, ValueError):
        return jsonify({"error": "A valid camera session is required."}), 400
    if not camera_service.stream_is_current(session_id):
        return jsonify({"error": "This camera stream session has expired. Reopen the scanner to reconnect."}), 409
    return Response(
        camera_service.stream(session_id),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.post("/api/camera/start")
def start_camera():
    try:
        session_id = camera_service.start()
    except RuntimeError as error:
        return jsonify({"error": str(error)}), 503
    return jsonify({"session": session_id, **camera_service.status()})


@app.get("/api/status")
def scanner_status():
    return jsonify(camera_service.status())


@app.post("/api/camera/stop")
def stop_camera():
    stopped = camera_service.stop()
    return jsonify(
        {
            "camera_status": "Stopped" if stopped else camera_service.status()["camera_status"],
            "stopped": stopped,
            "active_streams": camera_service.active_stream_count,
            "message": (
                "Camera stopped."
                if stopped
                else "Camera remains active because another video stream is still connected."
            ),
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
