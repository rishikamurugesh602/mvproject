"""
AI Fitness Trainer - Backend Server
Uses MediaPipe for real-time pose estimation + UCI HAR Dataset for activity recognition
"""

import os
import cv2
import mediapipe as mp
import numpy as np
import base64
import time
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from collections import deque
from dataset_handler import har_handler, init_dataset, ACTIVITY_LABELS, ACTIVITY_TO_EXERCISE

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, '..', 'frontend')

app = Flask(__name__, template_folder=FRONTEND_DIR, static_folder=os.path.join(FRONTEND_DIR, 'static'))
app.config['SECRET_KEY'] = 'fitness_ai_secret'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', logger=False, engineio_logger=False)

mp_pose = mp.solutions.pose
pose = mp_pose.Pose(
    static_image_mode=False,
    model_complexity=1,
    smooth_landmarks=True,
    enable_segmentation=False,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

EXERCISES = {
    "squat":          {"name":"Squat",          "muscles":["Quads","Glutes","Hamstrings"], "icon":"🏋️","down_threshold":90, "up_threshold":160},
    "pushup":         {"name":"Push-Up",         "muscles":["Chest","Triceps","Shoulders"],"icon":"💪","down_threshold":90, "up_threshold":160},
    "bicep_curl":     {"name":"Bicep Curl",      "muscles":["Biceps","Forearms"],           "icon":"🦾","down_threshold":160,"up_threshold":50},
    "shoulder_press": {"name":"Shoulder Press",  "muscles":["Deltoids","Triceps","Traps"],  "icon":"🏆","down_threshold":90, "up_threshold":160},
    "lunge":          {"name":"Lunge",           "muscles":["Quads","Glutes","Calves"],     "icon":"🦵","down_threshold":90, "up_threshold":160},
    "jumping_jack":   {"name":"Jumping Jacks",   "muscles":["Full Body","Cardio"],          "icon":"⚡","down_threshold":30, "up_threshold":120},
}

CALORIE_MAP = {"squat":0.32,"pushup":0.29,"bicep_curl":0.15,"shoulder_press":0.25,"lunge":0.28,"jumping_jack":0.20}

class FitnessSession:
    def __init__(self):
        self.exercise="squat"; self.reps=0; self.stage="up"
        self.form_score=0; self.calories=0.0
        self.start_time=time.time(); self.angle_history=deque(maxlen=10)
        self.personal_bests={k:0 for k in EXERCISES}
        self.detected_activity="UNKNOWN"; self.activity_confidence=0.0

session = FitnessSession()

def calculate_angle(a,b,c):
    a,b,c=np.array(a),np.array(b),np.array(c)
    r=np.arctan2(c[1]-b[1],c[0]-b[0])-np.arctan2(a[1]-b[1],a[0]-b[0])
    ang=np.abs(r*180/np.pi)
    return 360-ang if ang>180 else ang

def get_lm(lms,part):
    l=lms[part.value]; return [l.x,l.y]

def analyze_squat(lms):
    try:
        hip=get_lm(lms,mp_pose.PoseLandmark.LEFT_HIP)
        knee=get_lm(lms,mp_pose.PoseLandmark.LEFT_KNEE)
        ankle=get_lm(lms,mp_pose.PoseLandmark.LEFT_ANKLE)
        shoulder=get_lm(lms,mp_pose.PoseLandmark.LEFT_SHOULDER)
        ka=calculate_angle(hip,knee,ankle); ha=calculate_angle(shoulder,hip,knee)
        fb,sc=[],100
        if knee[0]>ankle[0]+0.05: fb.append({"type":"warning","msg":"Knees too far forward","tip":"Push knees over toes"}); sc-=15
        if ha<45: fb.append({"type":"error","msg":"Back leaning forward","tip":"Keep chest up"}); sc-=20
        if ka>110 and session.stage=="down": fb.append({"type":"warning","msg":"Go deeper","tip":"Thighs parallel to floor"}); sc-=10
        if sc>=90: fb.append({"type":"success","msg":"Great squat form!","tip":"Keep it up!"})
        return ka,max(0,sc),fb
    except: return 90,80,[{"type":"info","msg":"Show full body","tip":"Step back so full body is visible"}]

def analyze_pushup(lms):
    try:
        sh=get_lm(lms,mp_pose.PoseLandmark.LEFT_SHOULDER)
        el=get_lm(lms,mp_pose.PoseLandmark.LEFT_ELBOW)
        wr=get_lm(lms,mp_pose.PoseLandmark.LEFT_WRIST)
        hi=get_lm(lms,mp_pose.PoseLandmark.LEFT_HIP)
        an=get_lm(lms,mp_pose.PoseLandmark.LEFT_ANKLE)
        ea=calculate_angle(sh,el,wr); ba=calculate_angle(sh,hi,an)
        fb,sc=[],100
        if ba<160: fb.append({"type":"error","msg":"Hips sagging","tip":"Engage core — straight line"}); sc-=25
        if abs(el[0]-sh[0])>0.15: fb.append({"type":"warning","msg":"Elbows flaring","tip":"45° from body"}); sc-=10
        if sc>=90: fb.append({"type":"success","msg":"Excellent form!","tip":"Keep going!"})
        return ea,max(0,sc),fb
    except: return 90,80,[{"type":"info","msg":"Get into push-up position","tip":"Camera sees you from side"}]

def analyze_bicep_curl(lms):
    try:
        sh=get_lm(lms,mp_pose.PoseLandmark.RIGHT_SHOULDER)
        el=get_lm(lms,mp_pose.PoseLandmark.RIGHT_ELBOW)
        wr=get_lm(lms,mp_pose.PoseLandmark.RIGHT_WRIST)
        hi=get_lm(lms,mp_pose.PoseLandmark.RIGHT_HIP)
        ang=calculate_angle(sh,el,wr); fb,sc=[],100
        if abs(el[0]-hi[0])>0.2: fb.append({"type":"warning","msg":"Elbow swinging","tip":"Keep upper arm still"}); sc-=20
        if ang<40: fb.append({"type":"success","msg":"Full contraction!","tip":"Squeeze the bicep"})
        return ang,max(0,sc),fb
    except: return 160,80,[{"type":"info","msg":"Stand sideways","tip":"Right arm visible"}]

def analyze_shoulder_press(lms):
    try:
        sh=get_lm(lms,mp_pose.PoseLandmark.LEFT_SHOULDER)
        el=get_lm(lms,mp_pose.PoseLandmark.LEFT_ELBOW)
        wr=get_lm(lms,mp_pose.PoseLandmark.LEFT_WRIST)
        ang=calculate_angle(sh,el,wr); fb,sc=[],100
        if wr[1]>el[1] and session.stage=="up": fb.append({"type":"error","msg":"Not fully extended","tip":"Press all the way up"}); sc-=15
        if sc>=90: fb.append({"type":"success","msg":"Great press!","tip":"Full range!"})
        return ang,max(0,sc),fb
    except: return 90,80,[{"type":"info","msg":"Face camera","tip":"Raise arms overhead"}]

def analyze_lunge(lms):
    try:
        hi=get_lm(lms,mp_pose.PoseLandmark.LEFT_HIP)
        kn=get_lm(lms,mp_pose.PoseLandmark.LEFT_KNEE)
        an=get_lm(lms,mp_pose.PoseLandmark.LEFT_ANKLE)
        ang=calculate_angle(hi,kn,an); fb,sc=[],100
        if kn[0]>an[0]+0.08: fb.append({"type":"error","msg":"Knee past toes","tip":"Wider step forward"}); sc-=20
        if sc>=90: fb.append({"type":"success","msg":"Good lunge!","tip":"Back straight"})
        return ang,max(0,sc),fb
    except: return 160,80,[{"type":"info","msg":"Stand sideways","tip":"Step into lunge"}]

def analyze_jumping_jack(lms):
    try:
        ls=get_lm(lms,mp_pose.PoseLandmark.LEFT_SHOULDER)
        le=get_lm(lms,mp_pose.PoseLandmark.LEFT_ELBOW)
        lh=get_lm(lms,mp_pose.PoseLandmark.LEFT_HIP)
        la=get_lm(lms,mp_pose.PoseLandmark.LEFT_ANKLE)
        ra=get_lm(lms,mp_pose.PoseLandmark.RIGHT_ANKLE)
        ang=calculate_angle(lh,ls,le); fs=abs(la[0]-ra[0]); fb,sc=[],100
        if ang>90 and fs<0.15: fb.append({"type":"warning","msg":"Spread feet wider","tip":"Arms and legs together"}); sc-=10
        if ang>120: fb.append({"type":"success","msg":"Great range!","tip":"Keep the rhythm!"})
        return ang,max(0,sc),fb
    except: return 30,80,[{"type":"info","msg":"Step back — full body needed","tip":"Arms and legs visible"}]

ANALYZERS={"squat":analyze_squat,"pushup":analyze_pushup,"bicep_curl":analyze_bicep_curl,
           "shoulder_press":analyze_shoulder_press,"lunge":analyze_lunge,"jumping_jack":analyze_jumping_jack}

def process_frame(frame_data):
    try:
        img_bytes=base64.b64decode(frame_data.split(',')[1])
        np_arr=np.frombuffer(img_bytes,np.uint8)
        frame=cv2.imdecode(np_arr,cv2.IMREAD_COLOR)
        if frame is None: return None
        rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        results=pose.process(rgb)
        response={"detected":False,"reps":session.reps,"stage":session.stage,
                  "form_score":session.form_score,"calories":round(session.calories,1),
                  "feedback":[],"landmarks":[],"primary_angle":0,
                  "exercise":session.exercise,"duration":int(time.time()-session.start_time),
                  "har_activity":session.detected_activity,"har_confidence":round(session.activity_confidence*100,1)}
        if results.pose_landmarks:
            response["detected"]=True
            lm_list=[{"x":l.x,"y":l.y,"z":l.z,"vis":l.visibility} for l in results.pose_landmarks.landmark]
            response["landmarks"]=lm_list
            if har_handler.is_trained:
                act,conf=har_handler.predict_from_pose_landmarks(lm_list)
                session.detected_activity=act; session.activity_confidence=conf
                response["har_activity"]=act; response["har_confidence"]=round(conf*100,1)
            analyzer=ANALYZERS.get(session.exercise,analyze_squat)
            primary_angle,form_score,feedback=analyzer(results.pose_landmarks.landmark)
            session.form_score=max(0,min(100,form_score))
            session.angle_history.append(primary_angle)
            smooth=float(np.mean(session.angle_history))
            ex=EXERCISES[session.exercise]; dt,ut=ex["down_threshold"],ex["up_threshold"]
            if session.exercise in ["bicep_curl","jumping_jack"]:
                if smooth>dt and session.stage=="up": session.stage="down"
                elif smooth<ut and session.stage=="down":
                    session.stage="up"; session.reps+=1; session.calories+=CALORIE_MAP.get(session.exercise,0.2)
                    if session.reps>session.personal_bests[session.exercise]: session.personal_bests[session.exercise]=session.reps
            else:
                if smooth<dt and session.stage=="up": session.stage="down"
                elif smooth>ut and session.stage=="down":
                    session.stage="up"; session.reps+=1; session.calories+=CALORIE_MAP.get(session.exercise,0.2)
                    if session.reps>session.personal_bests[session.exercise]: session.personal_bests[session.exercise]=session.reps
            response.update({"reps":session.reps,"stage":session.stage,"form_score":session.form_score,
                             "calories":round(session.calories,1),"feedback":feedback,"primary_angle":round(smooth,1)})
        return response
    except Exception as e:
        print(f"[Frame error] {e}"); return None

@socketio.on('frame')
def handle_frame(data):
    result=process_frame(data['image'])
    if result: emit('pose_data',result)

@socketio.on('set_exercise')
def handle_set_exercise(data):
    ex=data.get('exercise','squat')
    if ex in EXERCISES:
        session.exercise=ex; session.reps=0; session.stage="up"; session.angle_history.clear()
        emit('exercise_changed',{"exercise":ex,"info":EXERCISES[ex]})

@socketio.on('reset_session')
def handle_reset(data):
    session.reps=0; session.stage="up"; session.calories=0.0
    session.start_time=time.time(); session.angle_history.clear()
    emit('session_reset',{"status":"ok"})

@socketio.on('connect')
def handle_connect():
    emit('connected',{"exercises":EXERCISES,"current":session.exercise,"personal_bests":session.personal_bests})

@app.route('/')
def index(): return render_template('index.html')

@app.route('/api/exercises')
def get_exercises(): return jsonify(EXERCISES)

@app.route('/api/session')
def get_session():
    return jsonify({"exercise":session.exercise,"reps":session.reps,"calories":round(session.calories,1),
                    "duration":int(time.time()-session.start_time),"form_score":session.form_score,
                    "personal_bests":session.personal_bests})

@app.route('/api/dataset')
def get_dataset_info(): return jsonify(har_handler.get_stats())

@app.route('/api/dataset/predict', methods=['POST'])
def predict_activity():
    data=request.json or {}; features=data.get('features',[])
    if not features: return jsonify({"error":"No features"}),400
    activity,confidence=har_handler.predict_activity(features)
    rec=har_handler.get_exercise_recommendation(activity)
    return jsonify({"activity":activity,"confidence":round(confidence*100,1),"recommendation":rec})

if __name__=='__main__':
    print("🏋️  AI Fitness Trainer starting on http://localhost:5000")
    print("📊  Loading UCI HAR Dataset in background...")
    init_dataset()
    socketio.run(app, debug=False, host='::', port=5000, use_reloader=False)
    print("FRONTEND_DIR:", FRONTEND_DIR)
    print("index exists:", os.path.exists(os.path.join(FRONTEND_DIR, "index.html")))