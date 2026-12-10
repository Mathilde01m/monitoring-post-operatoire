from pathlib import Path
from datetime import datetime
import json
import time
import random

import pandas as pd
import paho.mqtt.client as mqtt


BASE_DIR = Path(__file__).resolve().parent

# Mets ici ton CSV "clean" de base : 1 ligne par patient de préférence
DATA_FILE = BASE_DIR / "data" / "diabetes_profiles_18.csv"

MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883
MQTT_TOPIC = "diabetes/patient/data"

PUBLISH_INTERVAL_SECONDS = 2
SIMULATION_STEPS = 8
RANDOM_SEED = 42


def clamp(value, min_value, max_value):
    return max(min_value, min(value, max_value))


def load_profiles() -> pd.DataFrame:
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Fichier introuvable : {DATA_FILE}")

    df = pd.read_csv(DATA_FILE)

    required_columns = [
        "profile_id",
        "patient_id",
        "age_group",
        "gender",
        "age",
        "medication",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
    ]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le CSV simulateur : {missing}")

    numeric_cols = [
        "age",
        "blood_sugar_level",
        "systolic_bp",
        "hba1c",
        "cholesterol",
    ]

    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required_columns).copy()

    # Si le CSV contient déjà plusieurs time_step par patient,
    # on garde uniquement la première ligne comme état de base.
    if "time_step" in df.columns:
        df = df.sort_values(by=["profile_id", "time_step"]).groupby("profile_id", as_index=False).first()

    df = df.sort_values(by=["profile_id"]).reset_index(drop=True)
    return df


def compute_risk_score(blood_sugar_level: float, systolic_bp: float, hba1c: float, cholesterol: float, age: float) -> float:
    sugar_component = clamp((blood_sugar_level - 100) / 180, 0, 1)
    bp_component = clamp((systolic_bp - 110) / 70, 0, 1)
    hba1c_component = clamp((hba1c - 5.2) / 4.0, 0, 1)
    chol_component = clamp((cholesterol - 150) / 130, 0, 1)
    age_component = clamp((age - 35) / 45, 0, 1)

    score = (
        0.35 * sugar_component
        + 0.20 * bp_component
        + 0.25 * hba1c_component
        + 0.10 * chol_component
        + 0.10 * age_component
    )
    return round(clamp(score, 0, 1), 4)


def compute_state(blood_sugar_level: float, systolic_bp: float, hba1c: float, risk_score: float) -> str:
    if blood_sugar_level >= 220 or systolic_bp >= 180 or hba1c >= 9.0 or risk_score >= 0.80:
        return "critical"
    if blood_sugar_level >= 170 or systolic_bp >= 150 or hba1c >= 7.2 or risk_score >= 0.45:
        return "unstable"
    return "stable"


def choose_evolution_plan(row: pd.Series) -> str:
    medication = str(row.get("medication", "")).strip().lower()
    base_risk = compute_risk_score(
        float(row["blood_sugar_level"]),
        float(row["systolic_bp"]),
        float(row["hba1c"]),
        float(row["cholesterol"]),
        float(row["age"]),
    )

    if "insulin" in medication and base_risk < 0.45:
        return "slow_deterioration"

    if base_risk >= 0.65:
        return random.choice(["moderate_deterioration", "rapid_deterioration"])

    return random.choice(["slow_deterioration", "moderate_deterioration"])


def get_step_label(step: int) -> str:
    return f"T{step}"


def evolve_patient(row: pd.Series, step: int, evolution_plan: str) -> dict:
    base_sugar = float(row["blood_sugar_level"])
    base_bp = float(row["systolic_bp"])
    base_hba1c = float(row["hba1c"])
    base_chol = float(row["cholesterol"])
    age = int(row["age"])

    if evolution_plan == "slow_deterioration":
        sugar_drift = step * random.uniform(3, 7)
        bp_drift = step * random.uniform(1, 3)
        hba1c_drift = step * random.uniform(0.03, 0.08)
        chol_drift = step * random.uniform(0.5, 1.8)

    elif evolution_plan == "moderate_deterioration":
        sugar_drift = step * random.uniform(7, 14)
        bp_drift = step * random.uniform(2, 5)
        hba1c_drift = step * random.uniform(0.06, 0.15)
        chol_drift = step * random.uniform(1.0, 2.8)

    else:  # rapid_deterioration
        sugar_drift = step * random.uniform(12, 22)
        bp_drift = step * random.uniform(4, 8)
        hba1c_drift = step * random.uniform(0.10, 0.22)
        chol_drift = step * random.uniform(1.8, 4.0)

    # Petites variations aléatoires à chaque step
    sugar_noise = random.uniform(-4, 4)
    bp_noise = random.uniform(-2, 2)
    hba1c_noise = random.uniform(-0.05, 0.05)
    chol_noise = random.uniform(-2, 2)

    blood_sugar_level = clamp(base_sugar + sugar_drift + sugar_noise, 70, 380)
    systolic_bp = clamp(base_bp + bp_drift + bp_noise, 90, 230)
    hba1c = clamp(base_hba1c + hba1c_drift + hba1c_noise, 4.5, 14.0)
    cholesterol = clamp(base_chol + chol_drift + chol_noise, 100, 360)

    risk_score = compute_risk_score(
        blood_sugar_level=blood_sugar_level,
        systolic_bp=systolic_bp,
        hba1c=hba1c,
        cholesterol=cholesterol,
        age=age,
    )

    state = compute_state(
        blood_sugar_level=blood_sugar_level,
        systolic_bp=systolic_bp,
        hba1c=hba1c,
        risk_score=risk_score,
    )

    return {
        "timestamp": datetime.utcnow().isoformat(),
        "profile_id": row["profile_id"],
        "patient_id": row["patient_id"],
        "time_step": step,
        "time_label": get_step_label(step),
        "evolution_plan": evolution_plan,
        "initial_state": row.get("initial_state", "stable"),
        "state": state,
        "age_group": row["age_group"],
        "gender": row["gender"],
        "age": age,
        "medication": row["medication"],
        "blood_sugar_level": round(blood_sugar_level, 2),
        "systolic_bp": int(round(systolic_bp)),
        "hba1c": round(hba1c, 2),
        "cholesterol": round(cholesterol, 2),
        "risk_score": round(risk_score, 4),
    }


def build_simulation_events(df: pd.DataFrame) -> list[dict]:
    events = []

    for _, row in df.iterrows():
        evolution_plan = choose_evolution_plan(row)

        initial_risk = compute_risk_score(
            float(row["blood_sugar_level"]),
            float(row["systolic_bp"]),
            float(row["hba1c"]),
            float(row["cholesterol"]),
            float(row["age"]),
        )
        initial_state = compute_state(
            float(row["blood_sugar_level"]),
            float(row["systolic_bp"]),
            float(row["hba1c"]),
            initial_risk,
        )

        for step in range(SIMULATION_STEPS):
            enriched_row = row.copy()
            enriched_row["initial_state"] = initial_state
            event = evolve_patient(enriched_row, step, evolution_plan)
            events.append(event)

    events.sort(key=lambda x: (x["time_step"], str(x["profile_id"])))
    return events


def publish_profiles(events: list[dict]) -> None:
    client = mqtt.Client()
    client.connect(MQTT_BROKER, MQTT_PORT, 60)

    print(f"[SIM] Connecté à MQTT : {MQTT_BROKER}:{MQTT_PORT}")
    print(f"[SIM] Publication sur le topic : {MQTT_TOPIC}")
    print(f"[SIM] Nombre d'événements à publier : {len(events)}")

    for payload in events:
        client.publish(MQTT_TOPIC, json.dumps(payload))
        print(
            f"[SIM] Envoyé -> profile_id={payload['profile_id']} "
            f"time_step={payload['time_step']} "
            f"plan={payload['evolution_plan']} "
            f"state={payload['state']} "
            f"glycemie={payload['blood_sugar_level']} "
            f"risk={payload['risk_score']}"
        )
        time.sleep(PUBLISH_INTERVAL_SECONDS)

    print("[SIM] Fin de publication.")


def main():
    random.seed(RANDOM_SEED)

    print(f"[SIM] Lecture du fichier de base : {DATA_FILE}")
    df = load_profiles()
    print(f"[SIM] Patients de base chargés : {len(df)}")

    events = build_simulation_events(df)
    publish_profiles(events)


if __name__ == "__main__":
    main()