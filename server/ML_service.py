from pathlib import Path
import json
from typing import Optional

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

DATA_FILE = DATA_DIR / "data.csv"
FEEDBACK_FILE = DATA_DIR / "feedback.csv"
MODEL_FILE = DATA_DIR / "model.pkl"
MODEL_INFO_FILE = DATA_DIR / "model_info.json"

MIN_TRAINING_ROWS = 50
MIN_FEEDBACK_RETRAIN_ROWS = 20

FEATURE_COLUMNS = [
    "age",
    "gender",
    "blood_sugar_level",
    "systolic_bp",
    "hba1c",
    "cholesterol",
]

TARGET_COLUMN = "label"


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def state_to_label(state: str) -> int:
    state = str(state).strip().lower()
    return 0 if state == "stable" else 1


def ensure_data_file() -> None:
    ensure_data_dir()

    if not DATA_FILE.exists():
        df = pd.DataFrame(columns=[
            "timestamp",
            "profile_id",
            "patient_id",
            "time_step",
            "time_label",
            "evolution_plan",
            "initial_state",
            "state",
            "age_group",
            "gender",
            "age",
            "medication",
            "blood_sugar_level",
            "systolic_bp",
            "hba1c",
            "cholesterol",
            "risk_score",
            "label",
        ])
        df.to_csv(DATA_FILE, index=False)


def ensure_feedback_file() -> None:
    ensure_data_dir()

    if not FEEDBACK_FILE.exists():
        df = pd.DataFrame(columns=[
            "timestamp",
            "profile_id",
            "patient_id",
            "time_step",
            "time_label",
            "evolution_plan",
            "initial_state",
            "state",
            "age_group",
            "gender",
            "age",
            "medication",
            "blood_sugar_level",
            "systolic_bp",
            "hba1c",
            "cholesterol",
            "risk_score",
            "predicted_probability",
            "predicted_label",
            "validated_label",
        ])
        df.to_csv(FEEDBACK_FILE, index=False)


def load_data() -> pd.DataFrame:
    ensure_data_file()
    df = pd.read_csv(DATA_FILE)

    if df.empty:
        return df

    numeric_cols = [
        "age",
        "time_step",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
        "risk_score",
        "label",
    ]

    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "gender" in df.columns:
        df["gender"] = df["gender"].astype(str).str.strip().str.lower()

    if "state" in df.columns:
        df["state"] = df["state"].astype(str).str.strip().str.lower()

    return df


def load_feedback() -> pd.DataFrame:
    ensure_feedback_file()
    df = pd.read_csv(FEEDBACK_FILE)

    if df.empty:
        return df

    numeric_cols = [
        "age",
        "time_step",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
        "risk_score",
        "predicted_probability",
        "predicted_label",
        "validated_label",
    ]

    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "gender" in df.columns:
        df["gender"] = df["gender"].astype(str).str.strip().str.lower()

    if "state" in df.columns:
        df["state"] = df["state"].astype(str).str.strip().str.lower()

    return df


def append_data_row(payload: dict) -> None:
    ensure_data_file()

    row = {
        "timestamp": payload.get("timestamp"),
        "profile_id": payload.get("profile_id"),
        "patient_id": payload.get("patient_id"),
        "time_step": payload.get("time_step"),
        "time_label": payload.get("time_label"),
        "evolution_plan": payload.get("evolution_plan"),
        "initial_state": payload.get("initial_state"),
        "state": payload.get("state"),
        "age_group": payload.get("age_group"),
        "gender": str(payload.get("gender", "")).strip().lower(),
        "age": payload.get("age"),
        "medication": payload.get("medication"),
        "blood_sugar_level": payload.get("blood_sugar_level"),
        "systolic_bp": payload.get("systolic_bp"),
        "hba1c": payload.get("hba1c"),
        "cholesterol": payload.get("cholesterol"),
        "risk_score": payload.get("risk_score"),
        "label": state_to_label(payload.get("state", "stable")),
    }

    df_row = pd.DataFrame([row])

    if DATA_FILE.exists():
        df_row.to_csv(DATA_FILE, mode="a", header=False, index=False)
    else:
        df_row.to_csv(DATA_FILE, index=False)


def build_pipeline() -> Pipeline:
    numeric_features = [
        "age",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
    ]
    categorical_features = ["gender"]

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_features),
            ("cat", categorical_transformer, categorical_features),
        ]
    )

    model = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
    ])

    return model


def has_enough_data(df: pd.DataFrame) -> bool:
    if df.empty:
        return False

    required_cols = FEATURE_COLUMNS + [TARGET_COLUMN]
    if any(col not in df.columns for col in required_cols):
        return False

    clean_df = df.dropna(subset=required_cols).copy()

    if len(clean_df) < MIN_TRAINING_ROWS:
        return False

    if clean_df[TARGET_COLUMN].nunique() < 2:
        return False

    return True


def train_model(force: bool = False) -> bool:
    df = load_data()

    if not force and not has_enough_data(df):
        print("[ML] Pas assez de données pour entraîner le modèle.")
        return False

    required_cols = FEATURE_COLUMNS + [TARGET_COLUMN]
    df = df.dropna(subset=required_cols).copy()

    if len(df) < 2:
        print("[ML] Dataset trop petit.")
        return False

    if df[TARGET_COLUMN].nunique() < 2:
        print("[ML] Il faut au moins 2 classes pour entraîner le modèle.")
        return False

    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN].astype(int)

    model = build_pipeline()

    try:
        if len(df) >= 10 and y.nunique() == 2:
            X_train, X_test, y_train, y_test = train_test_split(
                X,
                y,
                test_size=0.2,
                random_state=42,
                stratify=y
            )
            model.fit(X_train, y_train)
            y_pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
        else:
            model.fit(X, y)
            accuracy = None

        ensure_data_dir()
        joblib.dump(model, MODEL_FILE)

        model_info = {
            "trained": True,
            "training_rows": int(len(df)),
            "features": FEATURE_COLUMNS,
            "target": TARGET_COLUMN,
            "accuracy": None if accuracy is None else round(float(accuracy), 4),
            "model_file": str(MODEL_FILE),
        }

        with open(MODEL_INFO_FILE, "w", encoding="utf-8") as f:
            json.dump(model_info, f, indent=2)

        print(f"[ML] Modèle entraîné et sauvegardé dans : {MODEL_FILE}")
        return True

    except Exception as e:
        print(f"[ML] Erreur pendant l'entraînement : {e}")
        return False


def load_model() -> Optional[Pipeline]:
    if not MODEL_FILE.exists():
        return None

    try:
        return joblib.load(MODEL_FILE)
    except Exception as e:
        print(f"[ML] Impossible de charger le modèle : {e}")
        return None


def predict_probability(payload: dict) -> float:
    model = load_model()

    if model is None:
        print("[ML] Aucun modèle entraîné disponible.")
        return 0.0

    try:
        row = {
            "age": payload.get("age"),
            "gender": str(payload.get("gender", "")).strip().lower(),
            "blood_sugar_level": payload.get("blood_sugar_level"),
            "systolic_bp": payload.get("systolic_bp"),
            "hba1c": payload.get("hba1c"),
            "cholesterol": payload.get("cholesterol"),
        }

        X = pd.DataFrame([row])
        proba = model.predict_proba(X)[0][1]
        return round(float(proba), 4)

    except Exception as e:
        print(f"[ML] Erreur de prédiction : {e}")
        return 0.0


def probability_to_label(probability: float, threshold: float = 0.5) -> int:
    return 1 if probability >= threshold else 0


def save_feedback(payload: dict, predicted_probability: float, validated_label: int) -> None:
    ensure_feedback_file()

    predicted_label = probability_to_label(predicted_probability)

    row = {
        "timestamp": payload.get("timestamp"),
        "profile_id": payload.get("profile_id"),
        "patient_id": payload.get("patient_id"),
        "time_step": payload.get("time_step"),
        "time_label": payload.get("time_label"),
        "evolution_plan": payload.get("evolution_plan"),
        "initial_state": payload.get("initial_state"),
        "state": payload.get("state"),
        "age_group": payload.get("age_group"),
        "gender": str(payload.get("gender", "")).strip().lower(),
        "age": payload.get("age"),
        "medication": payload.get("medication"),
        "blood_sugar_level": payload.get("blood_sugar_level"),
        "systolic_bp": payload.get("systolic_bp"),
        "hba1c": payload.get("hba1c"),
        "cholesterol": payload.get("cholesterol"),
        "risk_score": payload.get("risk_score"),
        "predicted_probability": predicted_probability,
        "predicted_label": predicted_label,
        "validated_label": int(validated_label),
    }

    df_row = pd.DataFrame([row])

    if FEEDBACK_FILE.exists():
        df_row.to_csv(FEEDBACK_FILE, mode="a", header=False, index=False)
    else:
        df_row.to_csv(FEEDBACK_FILE, index=False)


def merge_feedback_into_training_data() -> int:
    data_df = load_data()
    feedback_df = load_feedback()

    if feedback_df.empty:
        return 0

    required_feedback_cols = FEATURE_COLUMNS + ["validated_label"]
    feedback_df = feedback_df.dropna(subset=required_feedback_cols).copy()

    if feedback_df.empty:
        return 0

    training_feedback = feedback_df[[
        "timestamp",
        "profile_id",
        "patient_id",
        "time_step",
        "time_label",
        "evolution_plan",
        "initial_state",
        "state",
        "age_group",
        "gender",
        "age",
        "medication",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
        "risk_score",
    ]].copy()

    training_feedback["label"] = feedback_df["validated_label"].astype(int)

    merged_df = pd.concat([data_df, training_feedback], ignore_index=True)
    merged_df.to_csv(DATA_FILE, index=False)

    FEEDBACK_FILE.unlink(missing_ok=True)
    ensure_feedback_file()

    return len(training_feedback)


def retrain_from_feedback_if_needed() -> bool:
    feedback_df = load_feedback()

    if len(feedback_df) < MIN_FEEDBACK_RETRAIN_ROWS:
        return False

    added_rows = merge_feedback_into_training_data()
    if added_rows == 0:
        return False

    return train_model(force=True)


def get_model_info() -> dict:
    if not MODEL_INFO_FILE.exists():
        return {
            "trained": False,
            "training_rows": 0,
            "features": FEATURE_COLUMNS,
            "target": TARGET_COLUMN,
            "accuracy": None,
            "model_file": str(MODEL_FILE),
        }

    try:
        with open(MODEL_INFO_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {
            "trained": False,
            "training_rows": 0,
            "features": FEATURE_COLUMNS,
            "target": TARGET_COLUMN,
            "accuracy": None,
            "model_file": str(MODEL_FILE),
        }