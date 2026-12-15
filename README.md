# GestureGate

GestureGate is a Flask application that keeps its existing dark, responsive scanner, Learning Hub, and local demonstration chatbot while moving webcam capture and gesture recognition to Python.

## What changed

- The existing HTML is now rendered from `templates/`, and the existing CSS and page-interaction scripts are served from `static/`. Their design, cards, lessons, quizzes, search, and chatbot interactions are retained.
- Flask serves `/`, `/learning`, and `/chatbot`. The scanner receives processed MJPEG frames from `/video_feed` and scanner status from `/api/status`.
- Each scanner page load explicitly starts the shared camera worker through `POST /api/camera/start` and receives a session ID for its MJPEG URL. Leaving the scanner stops it through `POST /api/camera/stop`; the service waits for the page's MJPEG stream to disconnect and will not release the camera while another scanner stream is active. A disconnected or stale stream cannot start another worker. Returning through browser history also requests a fresh session if the page was restored from the back-forward cache.
- One background camera worker opens camera index `0`, mirrors frames, runs MediaPipe Hands, draws the detected hand landmarks, classifies the landmarks, and JPEG-encodes each processed frame. The browser does not open its own camera or run Teachable Machine.
- `model/` and `new model/` are left untouched. The extra root-level model files are also preserved.

## Teachable Machine model compatibility

The preserved `model/metadata.json` labels, in order, are `closed fist`, `open palm`, and `no gesture`. Its `model.json` describes a three-output TensorFlow.js Teachable Machine **Pose** model with a dense input shape of 14,739 features. The Pose package builds those features from PoseNet's full-body pose output. MediaPipe Hands instead returns 21 hand landmarks (x, y, z per landmark); those 63 values are not the PoseNet feature representation and cannot be passed to this model. There is no compatible Python model or conversion in this project, so the exported model is not loaded or presented as active.

As a working alternative, `services/gesture_recognition.py` evaluates the four non-thumb finger joint angles and palm orientation from MediaPipe Hands:

- `Open_Palm`: at least three fingers are extended, the palm faces the camera, and the thumb is spread from the index finger.
- `Closed_Fist`: at least three fingers are curled and the palm faces the camera.
- `No_Gesture`: no hand, an incomplete/multiple-hand input, or an ambiguous finger shape.

The displayed class scores are geometric heuristic support scores, **not calibrated probabilities and not Teachable Machine predictions**. The recognizer resets on `No_Gesture` and on scores below the configured threshold. It requires ten consecutive qualifying frames, then retains the original 1.2-second stability check, resets on a class change, and applies a three-second navigation cooldown. The default threshold is `0.65`.

For trained-machine-learning predictions, train or export a classifier using the exact same MediaPipe landmark representation (including landmark normalization and hand orientation) used at inference, or train/export a Python-compatible model using the same input pipeline. A Teachable Machine Pose export requires its compatible PoseNet preprocessing/backbone; converting only its final dense weights does not make MediaPipe Hands inputs compatible.

## Requirements

Recommended environment: 64-bit Windows with Python 3.10–3.12. Dependencies are pinned to mutually compatible versions in `requirements.txt`: Flask 3.1.1, MediaPipe 0.10.21, NumPy 1.26.4, and OpenCV contrib 4.11.0.86. MediaPipe Hands includes the drawing utilities used by the scanner.

### Install on Windows PowerShell

From the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, allow it for the current terminal with:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Run GestureGate

With the virtual environment active:

```powershell
python app.py
```

Open <http://127.0.0.1:5000>. Allow camera access to the operating system if prompted and ensure another application is not holding the webcam. `Ctrl+C` stops the server; the camera worker releases its capture during shutdown.

To adjust the rule confidence threshold, set the environment variable before launching Flask. For example:

```powershell
$env:GESTURE_CONFIDENCE_THRESHOLD = "0.70"
python app.py
```

The value must be between `0` and `1`. The frame requirement, 1.2-second stability check, and cooldown are kept at ten frames, 1.2 seconds, and three seconds in `services/gesture_recognition.py`.

## Tests

Run the automated geometry/gating tests with:

```powershell
python -m unittest discover -s tests -v
```

The tests cover open-palm/fist geometry, `No_Gesture`, ten-frame confirmation, resets, low confidence, and cooldown. Flask routes can also be exercised with its test client after installing the requirements. Automated tests do not verify physical camera availability, actual hand tracking under room lighting, or recognition accuracy for a particular person's gestures. Verify those manually on the target webcam; do not treat the heuristic scores as trained-model accuracy.

## Troubleshooting

- **Camera unavailable:** check OS camera permissions, connect a camera, and close other applications using it.
- **Camera feed missing:** check the scanner's camera status and the Flask terminal output. Browser pages must be opened through the Flask URL, not `file://`.
- **Gesture not recognized:** show one complete hand in frame with good lighting. Adjust `GESTURE_CONFIDENCE_THRESHOLD` cautiously. The geometric rules are a functional fallback, not your Teachable Machine model and not a substitute for testing.
- **Want your Teachable Machine model to classify these gestures:** retrain/export a model based on the MediaPipe Hands landmarks and use a Python-compatible format/inference runtime. The current PoseNet export must not be fed hand landmarks directly.
