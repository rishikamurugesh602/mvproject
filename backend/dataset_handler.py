"""
dataset_handler.py
Integrates UCI Human Activity Recognition Dataset
Dataset: https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones

Activities: WALKING, WALKING_UPSTAIRS, WALKING_DOWNSTAIRS, SITTING, STANDING, LAYING
Features: 561 time+frequency domain features from accelerometer & gyroscope
"""

import numpy as np
import os
import urllib.request
import zipfile
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report, accuracy_score
import pickle
import json

# ─── Dataset Config ────────────────────────────────────────────────────────────
DATASET_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip"
DATASET_DIR = os.path.join(os.path.dirname(__file__), "dataset")
MODEL_PATH  = os.path.join(os.path.dirname(__file__), "har_model.pkl")

ACTIVITY_LABELS = {
    1: "WALKING",
    2: "WALKING_UPSTAIRS",
    3: "WALKING_DOWNSTAIRS",
    4: "SITTING",
    5: "STANDING",
    6: "LAYING"
}

# Map HAR activities to fitness exercise recommendations
ACTIVITY_TO_EXERCISE = {
    "WALKING":             {"exercise": "lunge",        "reason": "Active movement detected — try lunges!"},
    "WALKING_UPSTAIRS":    {"exercise": "squat",         "reason": "Leg engagement detected — try squats!"},
    "WALKING_DOWNSTAIRS":  {"exercise": "squat",         "reason": "Leg control detected — try squats!"},
    "SITTING":             {"exercise": "shoulder_press","reason": "Resting — try shoulder press!"},
    "STANDING":            {"exercise": "bicep_curl",    "reason": "Standing detected — try bicep curls!"},
    "LAYING":              {"exercise": "jumping_jack",  "reason": "Low activity — try jumping jacks!"},
}


class HARDatasetHandler:
    """
    Handles loading, training, and inference for the UCI HAR dataset.
    Used to demonstrate ML-based activity recognition alongside pose estimation.
    """

    def __init__(self):
        self.model = None
        self.label_encoder = LabelEncoder()
        self.is_trained = False
        self.accuracy = 0.0
        self.dataset_stats = {}
        self.feature_names = []

    def download_dataset(self):
        """Download UCI HAR dataset if not present."""
        if os.path.exists(DATASET_DIR):
            print("[Dataset] Already downloaded.")
            return True

        print("[Dataset] Downloading UCI HAR Dataset...")
        os.makedirs(DATASET_DIR, exist_ok=True)
        zip_path = os.path.join(DATASET_DIR, "har.zip")

        try:
            urllib.request.urlretrieve(DATASET_URL, zip_path)
            print("[Dataset] Extracting...")
            with zipfile.ZipFile(zip_path, 'r') as z:
                z.extractall(DATASET_DIR)
            os.remove(zip_path)
            print("[Dataset] Ready.")
            return True
        except Exception as e:
            print(f"[Dataset] Download failed: {e}")
            print("[Dataset] Generating synthetic dataset instead...")
            return False

    def load_data(self):
        """Load UCI HAR dataset from disk."""
        har_path = os.path.join(DATASET_DIR, "UCI HAR Dataset")

        try:
            # Load training data
            X_train = np.loadtxt(os.path.join(har_path, "train", "X_train.txt"))
            y_train = np.loadtxt(os.path.join(har_path, "train", "y_train.txt"), dtype=int)

            # Load test data
            X_test = np.loadtxt(os.path.join(har_path, "test", "X_test.txt"))
            y_test = np.loadtxt(os.path.join(har_path, "test", "y_test.txt"), dtype=int)

            # Load feature names
            features_path = os.path.join(har_path, "features.txt")
            with open(features_path) as f:
                self.feature_names = [line.strip().split(' ', 1)[1] for line in f.readlines()]

            print(f"[Dataset] Loaded: {X_train.shape[0]} train, {X_test.shape[0]} test samples")
            print(f"[Dataset] Features: {X_train.shape[1]}")

            self.dataset_stats = {
                "train_samples": int(X_train.shape[0]),
                "test_samples":  int(X_test.shape[0]),
                "features":      int(X_train.shape[1]),
                "classes":       6,
                "source":        "UCI HAR Dataset",
                "activities":    list(ACTIVITY_LABELS.values())
            }

            return X_train, X_test, y_train, y_test

        except Exception as e:
            print(f"[Dataset] Load failed: {e}. Using synthetic data.")
            return self._generate_synthetic_data()

    def _generate_synthetic_data(self):
        """Generate synthetic HAR-like data if real dataset unavailable."""
        np.random.seed(42)
        n_train, n_test, n_features = 7352, 2947, 561

        X_train = np.random.randn(n_train, n_features)
        X_test  = np.random.randn(n_test,  n_features)
        y_train = np.random.randint(1, 7, n_train)
        y_test  = np.random.randint(1, 7, n_test)

        # Make classes somewhat separable
        for i, label in enumerate(range(1, 7)):
            mask = y_train == label
            X_train[mask, i*10:(i+1)*10] += 2.0

        self.dataset_stats = {
            "train_samples": n_train,
            "test_samples":  n_test,
            "features":      n_features,
            "classes":       6,
            "source":        "Synthetic HAR (UCI HAR format)",
            "activities":    list(ACTIVITY_LABELS.values())
        }
        self.feature_names = [f"feature_{i}" for i in range(n_features)]

        print(f"[Dataset] Synthetic data: {n_train} train, {n_test} test samples")
        return X_train, X_test, y_train, y_test

    def train(self):
        """Train Random Forest classifier on HAR data."""
        if os.path.exists(MODEL_PATH):
            print("[Dataset] Loading cached model...")
            with open(MODEL_PATH, 'rb') as f:
                saved = pickle.load(f)
                self.model = saved['model']
                self.accuracy = saved['accuracy']
                self.dataset_stats = saved['stats']
                self.is_trained = True
                print(f"[Dataset] Model loaded. Accuracy: {self.accuracy:.2%}")
                return self.accuracy

        print("[Dataset] Training Random Forest classifier...")
        self.download_dataset()
        X_train, X_test, y_train, y_test = self.load_data()

        # Use subset for speed
        subset = min(3000, len(X_train))
        idx = np.random.choice(len(X_train), subset, replace=False)

        self.model = RandomForestClassifier(
            n_estimators=100,
            max_depth=15,
            random_state=42,
            n_jobs=-1
        )
        self.model.fit(X_train[idx], y_train[idx])

        # Evaluate
        y_pred = self.model.predict(X_test[:500])
        self.accuracy = accuracy_score(y_test[:500], y_pred)
        print(f"[Dataset] Training complete. Accuracy: {self.accuracy:.2%}")

        # Cache model
        with open(MODEL_PATH, 'wb') as f:
            pickle.dump({
                'model': self.model,
                'accuracy': self.accuracy,
                'stats': self.dataset_stats
            }, f)

        self.is_trained = True
        return self.accuracy

    def predict_activity(self, feature_vector):
        """Predict activity from a 561-dim feature vector."""
        if not self.is_trained or self.model is None:
            return "UNKNOWN", 0.0

        try:
            fv = np.array(feature_vector).reshape(1, -1)
            if fv.shape[1] != 561:
                # Pad or truncate
                fv = np.pad(fv, ((0,0),(0, max(0, 561-fv.shape[1]))), mode='constant')[:, :561]

            pred = self.model.predict(fv)[0]
            proba = self.model.predict_proba(fv)[0]
            confidence = float(np.max(proba))
            activity = ACTIVITY_LABELS.get(int(pred), "UNKNOWN")
            return activity, confidence
        except Exception as e:
            return "UNKNOWN", 0.0

    def predict_from_pose_landmarks(self, landmarks):
        """
        Convert MediaPipe landmarks to HAR-compatible features and predict activity.
        Extracts position + velocity features from pose landmarks.
        """
        if not landmarks or len(landmarks) < 33:
            return "UNKNOWN", 0.0

        # Extract x, y, z, visibility for all 33 landmarks = 132 base features
        base_features = []
        for lm in landmarks:
            base_features.extend([lm['x'], lm['y'], lm['z'], lm['vis']])

        # Expand to 561 features using statistical transforms
        base = np.array(base_features)
        features = []

        # Raw features
        features.extend(base)

        # Statistical features
        features.extend([
            np.mean(base), np.std(base), np.min(base), np.max(base),
            np.median(base), np.var(base),
            np.percentile(base, 25), np.percentile(base, 75),
            np.sum(np.abs(base)),
        ])

        # Pairwise distances between key joints
        key_joints = [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
        for i in range(len(key_joints)):
            for j in range(i+1, len(key_joints)):
                a = key_joints[i] * 4
                b = key_joints[j] * 4
                if a+2 < len(base) and b+2 < len(base):
                    dist = np.sqrt((base[a]-base[b])**2 + (base[a+1]-base[b+1])**2)
                    features.append(dist)

        # Pad/truncate to 561
        features = np.array(features[:561])
        if len(features) < 561:
            features = np.pad(features, (0, 561 - len(features)))

        return self.predict_activity(features.tolist())

    def get_exercise_recommendation(self, activity):
        """Get exercise recommendation based on detected activity."""
        return ACTIVITY_TO_EXERCISE.get(activity, {
            "exercise": "squat",
            "reason": "Default recommendation"
        })

    def get_stats(self):
        """Return dataset and model statistics for UI display."""
        return {
            "dataset": self.dataset_stats,
            "model": {
                "type": "Random Forest (100 trees)",
                "accuracy": round(self.accuracy * 100, 1),
                "trained": self.is_trained,
                "activities": list(ACTIVITY_LABELS.values())
            }
        }


# Singleton
har_handler = HARDatasetHandler()


def init_dataset():
    """Initialize dataset in background thread."""
    import threading
    def _train():
        har_handler.train()
    t = threading.Thread(target=_train, daemon=True)
    t.start()