# 🏋️ FormAI — AI-Powered Interactive Fitness Trainer

> **Real-time pose estimation, rep counting, and form correction using MediaPipe + OpenCV**

![Python](https://img.shields.io/badge/Python-3.9+-blue) ![MediaPipe](https://img.shields.io/badge/MediaPipe-0.10.9-green) ![Flask](https://img.shields.io/badge/Flask-3.0-orange) ![OpenCV](https://img.shields.io/badge/OpenCV-4.9-red)

---

## 🎯 Project Overview

FormAI is a machine vision fitness coaching application that uses your webcam to:
- **Detect body pose** in real time using Google MediaPipe's 33-landmark model
- **Count exercise repetitions** automatically via joint angle thresholds
- **Analyze form quality** and provide real-time corrective feedback
- **Track session stats**: reps, calories burned, form score, session timer
- **Visualize pose skeleton** with a live overlay on the video feed

---

## 🏗️ Project Structure

```
fitness_trainer/
│
├── backend/
│   ├── app.py                  # Flask + SocketIO server
│   └── requirements.txt        # Python dependencies
│
├── frontend/
│   ├── index.html              # Main UI page
│   └── static/
│       ├── css/
│       │   └── style.css       # Dark futuristic UI styles
│       └── js/
│           ├── app.js          # App logic, socket, camera
│           └── pose_renderer.js # Canvas drawing (skeleton, gauge, trace)
│
├── setup.sh                    # One-command setup
└── README.md                   # This file
```

---

## 🧠 Machine Vision Pipeline

```
Webcam Frame (640×360)
       │
       ▼
  Base64 Encode
       │
       ▼ (WebSocket @ ~12fps)
  Flask-SocketIO
       │
       ▼
  OpenCV Decode → RGB Convert
       │
       ▼
  MediaPipe Pose
  (33 body landmarks, visibility scores)
       │
       ├─→ Joint Angle Calculation (numpy arctan2)
       │         Knee, Hip, Elbow, Shoulder angles
       │
       ├─→ Rep Counter
       │         Up/Down threshold crossing detection
       │         Smoothed via rolling 10-frame average
       │
       ├─→ Form Analyzer (per exercise)
       │         Knee alignment, back angle, elbow flare,
       │         body planarity, range of motion checks
       │
       └─→ Emit pose_data back to frontend
                 Landmarks, angle, reps, form score, feedback
```

---

## 🏃 Supported Exercises

| Exercise | Detection Method | Key Joints |
|---|---|---|
| **Squat** | Knee angle threshold | Hip, Knee, Ankle |
| **Push-Up** | Elbow angle + body alignment | Shoulder, Elbow, Wrist, Hip, Ankle |
| **Bicep Curl** | Elbow flexion angle | Shoulder, Elbow, Wrist |
| **Shoulder Press** | Elbow + wrist elevation | Shoulder, Elbow, Wrist |
| **Lunge** | Front knee angle | Hip, Knee, Ankle |
| **Jumping Jack** | Arm abduction angle + feet spread | Shoulder, Hip, Ankle |

---

## 📊 Form Correction Features

Each exercise has specific biomechanical checks:

### Squat
- ✅ Knee tracking over toes (not caving inward)
- ✅ Back angle (forward lean detection)
- ✅ Squat depth feedback (parallel threshold)

### Push-Up
- ✅ Body alignment (hip sag / pike detection)
- ✅ Elbow flare angle
- ✅ Range of motion check

### Bicep Curl
- ✅ Elbow stability (no swinging)
- ✅ Full contraction detection at peak

### Shoulder Press
- ✅ Full overhead extension check
- ✅ Wrist-elbow-shoulder alignment

---

## 🖥️ UI Features

- **Live Video Feed** with pose skeleton overlay (color-coded by form quality)
- **Form Quality Meter** — sliding bar with gradient (red → amber → green)
- **Joint Angle Gauge** — animated semicircle gauge
- **Angle Trace Graph** — scrolling real-time angle chart
- **Skeleton Panel** — clean stick-figure visualization
- **Coaching Feed** — live text feedback per rep
- **Session Stats** — reps, calories, form score, session phase
- **Personal Bests** — tracked per exercise
- **Rep Flash Animation** — dramatic "+1" on every rep
- **Session Timer** — elapsed time in HH:MM

---

## ⚙️ Installation

### Prerequisites
- Python 3.9+
- Webcam
- Modern browser (Chrome/Firefox recommended)

### Quick Start

```bash
# Clone and enter project
cd fitness_trainer

# Run setup (creates venv + installs deps + starts server)
chmod +x setup.sh
./setup.sh
```

### Manual Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt

# Start server
python backend/app.py
```

Open **http://localhost:5000** in your browser, allow camera access, and start training!

---

## 🔧 Tech Stack

| Component | Technology |
|---|---|
| **Pose Estimation** | MediaPipe Pose (33 landmarks) |
| **Computer Vision** | OpenCV |
| **Backend** | Flask + Flask-SocketIO |
| **Real-time Comms** | WebSocket (Socket.IO) |
| **Frontend** | Vanilla HTML/CSS/JS |
| **Canvas Rendering** | HTML5 Canvas API |
| **Angle Math** | NumPy arctan2 |

---

## 📡 WebSocket Events

| Event | Direction | Payload |
|---|---|---|
| `frame` | Client → Server | `{image: base64}` |
| `pose_data` | Server → Client | landmarks, reps, angle, form_score, feedback |
| `set_exercise` | Client → Server | `{exercise: string}` |
| `reset_session` | Client → Server | `{}` |
| `connected` | Server → Client | exercises list, personal bests |

---

## 📈 Calorie Estimation

Calories per rep (approximate MET-based values):

| Exercise | Cal/Rep |
|---|---|
| Squat | 0.32 |
| Push-Up | 0.29 |
| Shoulder Press | 0.25 |
| Lunge | 0.28 |
| Jumping Jack | 0.20 |
| Bicep Curl | 0.15 |

---

## 🎓 Academic Context

This project demonstrates:
1. **Real-time machine vision** pipeline (capture → process → render < 100ms)
2. **Human pose estimation** using deep learning (MediaPipe BlazePose)
3. **Biomechanical analysis** via geometric angle computation
4. **Finite state machine** for rep counting (stage transitions)
5. **Full-stack web architecture** with WebSocket streaming
6. **Interactive data visualization** (canvas, gauges, traces)

---

*Built with MediaPipe, OpenCV, Flask, and a passion for fitness technology.*