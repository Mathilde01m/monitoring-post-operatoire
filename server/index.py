import json
import paho.mqtt.client as mqtt

from ML_service import (
    append_data_row,
    train_model,
    predict_probability,
    retrain_from_feedback_if_needed,
    get_model_info,
    ensure_data_file,
    ensure_feedback_file,
)

MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883
MQTT_INPUT_TOPIC = "diabetes/patient/data"
MQTT_OUTPUT_TOPIC = "diabetes/patient/prediction"


def on_connect(client, userdata, flags, rc):
    print(f"[MQTT] Connecté au broker avec le code : {rc}")
    client.subscribe(MQTT_INPUT_TOPIC)
    print(f"[MQTT] Abonné au topic : {MQTT_INPUT_TOPIC}")


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))

        print("\n=== MESSAGE MQTT RECU ===")
        print(payload)

        append_data_row(payload)

        trained_now = train_model()
        retrained = retrain_from_feedback_if_needed()

        probability = predict_probability(payload)
        model_info = get_model_info()

        result = {
            "patient_id": payload.get("patient_id"),
            "profile_id": payload.get("profile_id"),
            "time_step": payload.get("time_step"),
            "state": payload.get("state"),
            "probability": probability,
            "model_trained": model_info.get("trained", False),
            "training_rows": model_info.get("training_rows", 0),
            "trained_now": trained_now,
            "retrained_from_feedback": retrained,
            "timestamp": payload.get("timestamp"),
        }

        print("[ML] Résultat :", result)

        client.publish(MQTT_OUTPUT_TOPIC, json.dumps(result))
        print(f"[MQTT] Prédiction publiée sur : {MQTT_OUTPUT_TOPIC}")

    except Exception as e:
        print(f"[ERROR] Erreur lors du traitement du message : {e}")


def main():
    ensure_data_file()
    ensure_feedback_file()

    print("[INIT] Service ML prêt.")
    print(f"[INIT] Broker MQTT : {MQTT_BROKER}:{MQTT_PORT}")
    print(f"[INIT] Topic entrée : {MQTT_INPUT_TOPIC}")
    print(f"[INIT] Topic sortie : {MQTT_OUTPUT_TOPIC}")

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_forever()


if __name__ == "__main__":
    main()