import os
import json
import threading
import pandas as pd
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from influxdb_client import InfluxDBClient
import paho.mqtt.client as mqtt
from LLM import generate_medical_summary

# ==========================================
# 1. INITIALISATION DE L'API ET CORS
# ==========================================
app = FastAPI(title="API Monitoring diabete", version="1.0")

# Autoriser le Front-end à se connecter (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En dev, on autorise tout le monde. En prod, on mettrait l'URL du front.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 2. CONFIGURATION POSTGRESQL
# ==========================================
DATABASE_URL = "postgresql://user_admin:password123@postgres:5432/monitoring_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class DiabetesProfile(Base):
    __tablename__ = "diabetes_profiles"
    profile_id = Column(String, primary_key=True, index=True)
    state = Column(String)
    age_group = Column(String)
    gender = Column(String)
    patient_id = Column(String) # Changé en String pour correspondre à P0001
    age = Column(Integer)
    medication = Column(String)
    blood_sugar_level = Column(Float)
    systolic_bp = Column(Integer)
    hba1c = Column(Float)
    cholesterol = Column(Float)
    status = Column(String)
    risk_score = Column(Float)
    
class AlertThreshold(Base):
    __tablename__ = "alert_thresholds"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer)
    metric_name = Column(String)
    warning_min = Column(Float)
    warning_max = Column(Float)
    critical_min = Column(Float)
    critical_max = Column(Float)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==========================================
# 3. CONFIGURATION INFLUXDB
# ==========================================
INFLUXDB_URL = os.getenv("INFLUXDB_URL", "http://influxdb:8086")
INFLUXDB_TOKEN = os.getenv("INFLUXDB_TOKEN", "mon-token-super-secret")
INFLUXDB_ORG = "epitech_org"
INFLUXDB_BUCKET = "patient_metrics"

influx_client = InfluxDBClient(url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG)
query_api = influx_client.query_api()


# ==========================================
# 4. LES ROUTES FASTAPI
# ==========================================

@app.get("/")
def read_root():
    return {"status": "online", "source": "Docker Container"}

@app.get("/api/profiles")
def get_diabetes_profiles(limit: int = 20, db: Session = Depends(get_db)):
    """ Récupère les profils en temps réel depuis la DB Postgres """
    profiles = db.query(DiabetesProfile).limit(limit).all()
    if not profiles:
        # Si la DB est vide, on renvoie une liste vide au lieu d'une erreur 404
        return []
    return profiles

@app.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    profiles = db.query(DiabetesProfile).all()
    return {
        "total": len(profiles),
        "critical": len([p for p in profiles if p.state == 'critical']),
        "warning": len([p for p in profiles if p.state == 'warning']),
        "stable": len([p for p in profiles if p.state == 'stable'])
    }

@app.get("/api/patients/{patient_id}/metrics")
def get_patient_metrics(patient_id: str, minutes: int = 60):
    """ Récupère les constantes vitales d'un patient sur les X dernières minutes depuis InfluxDB. """
    query = f'''
        from(bucket: "{INFLUXDB_BUCKET}")
        |> range(start: -{minutes}m)
        |> filter(fn: (r) => r["_measurement"] == "vital_signs")
        |> filter(fn: (r) => r["patient_id"] == "{patient_id}")
        |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
        |> sort(columns: ["_time"], desc: true)
    '''
    try:
        tables = query_api.query(query, org=INFLUXDB_ORG)
        results = []
        for table in tables:
            for record in table.records:
                data_point = {
                    "time": record.get_time(),
                    "FC": record.values.get("FC"),
                    "SpO2": record.values.get("SpO2"),
                    "PA": record.values.get("PA"),
                    "Temp": record.values.get("T"),
                    "FR": record.values.get("FR")
                }
                results.append(data_point)
        return {"patient_id": patient_id, "metrics": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de connexion à InfluxDB: {str(e)}")
    
@app.get("/api/patients/{patient_id}/alertes")
def get_patient_alertes(patient_id: str, db: Session = Depends(get_db)):
    """ 
    Vérifie l'état actuel du patient en comparant ses dernières constantes InfluxDB 
    avec ses seuils d'alerte dans PostgreSQL.
    """
    thresholds = db.query(AlertThreshold).filter(AlertThreshold.patient_id == int(patient_id)).all()
    
    if not thresholds:
        return {"patient_id": patient_id, "message": "Aucun seuil de sécurité défini pour ce patient."}

    query = f'''
        from(bucket: "{INFLUXDB_BUCKET}")
        |> range(start: -5m)
        |> filter(fn: (r) => r["_measurement"] == "vital_signs")
        |> filter(fn: (r) => r["patient_id"] == "{patient_id}")
        |> last()
        |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
    '''
    
    try:
        tables = query_api.query(query, org=INFLUXDB_ORG)
        
        if not tables:
            return {"patient_id": patient_id, "status": "Inconnu", "message": "Aucune donnée récente reçue."}
            
        record = tables[0].records[0]
        latest_metrics = {
            "FC": record.values.get("FC"),
            "SpO2": record.values.get("SpO2"),
            "PA": record.values.get("PA"),
            "Temp": record.values.get("T"),
            "FR": record.values.get("FR")
        }

        alertes = []
        global_status = "Normal"

        for t in thresholds:
            metric_val = latest_metrics.get(t.metric_name)
            
            if metric_val is not None:
                etat = "Normal"
                
                if metric_val <= t.critical_min or metric_val >= t.critical_max:
                    etat = "CRITIQUE"
                    global_status = "CRITIQUE"
                elif metric_val <= t.warning_min or metric_val >= t.warning_max:
                    etat = "Attention"
                    if global_status != "CRITIQUE":
                        global_status = "Attention"
                
                alertes.append({
                    "constante": t.metric_name,
                    "valeur_actuelle": metric_val,
                    "etat": etat,
                    "seuils_critiques": f"Min: {t.critical_min} / Max: {t.critical_max}"
                })

        return {
            "patient_id": patient_id,
            "etat_global": global_status,
            "details": alertes
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur d'analyse des alertes: {str(e)}")

        
@app.get("/api/patients/{patient_id}/resume")
def get_patient_summary(patient_id: str, db: Session = Depends(get_db)):
    """ 
    Objectif BONUS : Utilise Ollama (LLM Local) pour synthétiser l'état du patient.
    """
    profile = db.query(DiabetesProfile).filter(DiabetesProfile.patient_id == patient_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profil patient introuvable dans la base.")

    query = f'''
        from(bucket: "{INFLUXDB_BUCKET}")
        |> range(start: -15m)
        |> filter(fn: (r) => r["_measurement"] == "vital_signs")
        |> filter(fn: (r) => r["patient_id"] == "{patient_id}")
        |> last()
        |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
    '''
    
    try:
        tables = query_api.query(query, org=INFLUXDB_ORG)
        if not tables:
             return {"patient_id": patient_id, "resume": "Aucune donnée vitale récente pour générer un résumé."}
        
        record = tables[0].records[0]
        metrics = {
            "FC": record.values.get("FC"),
            "SpO2": record.values.get("SpO2"),
            "PA": record.values.get("PA"),
            "Temp": record.values.get("T"),
            "FR": record.values.get("FR")
        }

        profile_data = {
            "gender": "homme" if profile.gender == "male" else "femme",
            "age": profile.age,
            "risk_score": profile.risk_score
        }

        resume_ia = generate_medical_summary(profile_data, metrics)

        return {
            "patient_id": patient_id,
            "resume": resume_ia
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération du résumé: {str(e)}")


# ==========================================
# 5. ECOUTEUR MQTT POUR METTRE A JOUR POSTGRES
# ==========================================
MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883
MQTT_TOPIC = "diabetes/patient/data"

def on_mqtt_connect(client, userdata, flags, rc):
    print(f"[API] Connecté au broker MQTT avec le code {rc}")
    client.subscribe(MQTT_TOPIC)

def on_mqtt_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        
        db = SessionLocal()
        
        profile = db.query(DiabetesProfile).filter(DiabetesProfile.patient_id == payload.get("patient_id")).first()
        
        if not profile:
            profile = DiabetesProfile(
                profile_id=payload.get("profile_id"),
                patient_id=payload.get("patient_id"),
                state=payload.get("state"),
                age_group=payload.get("age_group"),
                gender=payload.get("gender"),
                age=payload.get("age"),
                medication=payload.get("medication"),
                blood_sugar_level=payload.get("blood_sugar_level"),
                systolic_bp=payload.get("systolic_bp"),
                hba1c=payload.get("hba1c"),
                cholesterol=payload.get("cholesterol"),
                risk_score=payload.get("risk_score")
            )
            db.add(profile)
        else:
            profile.blood_sugar_level = payload.get("blood_sugar_level")
            profile.systolic_bp = payload.get("systolic_bp")
            profile.cholesterol = payload.get("cholesterol")
            profile.state = payload.get("state")
            profile.risk_score = payload.get("risk_score")
        
        db.commit()
        db.close()
        
    except Exception as e:
        print(f"[API] Erreur lors du traitement MQTT : {e}")

def start_mqtt():
    client = mqtt.Client()
    client.on_connect = on_mqtt_connect
    client.on_message = on_mqtt_message
    
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_forever()
    except Exception as e:
        print(f"[API] Impossible de démarrer MQTT : {e}")

# Lancement du thread en arrière-plan pour ne pas bloquer l'API FastAPI
mqtt_thread = threading.Thread(target=start_mqtt, daemon=True)
mqtt_thread.start()