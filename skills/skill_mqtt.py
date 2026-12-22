import time
import os
from core.logger import get_logger

logger = get_logger("antigravity.skill_mqtt")

def handle(entities: dict, sio_client=None) -> dict:
    device = entities.get("device", "light")
    state = entities.get("state", "toggle")
    value = entities.get("value", None)

    logger.info(f"MQTT skill activated: device={device}, state={state}, value={value}")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "mqtt_publishing",
            "skill": "mqtt",
            "message": f"Communicating with {device} to set state to '{state}'...",
            "data": {"device": device, "state": state, "value": value}
        })

    # Simulate network delay to the MQTT broker
    time.sleep(1.0)

    # In a real environment, we'd do:
    # import paho.mqtt.client as mqtt
    # client = mqtt.Client()
    # client.connect("localhost", 1883, 60)
    # client.publish(f"home/{device}/set", state)
    # client.disconnect()
    logger.info(f"[MOCK MQTT] Published state='{state}' to home/{device}/set")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "mqtt_done",
            "skill": "mqtt",
            "message": f"{device.title()} has been updated successfully.",
            "data": {"device": device, "state": state}
        })

    return {
        "status": "completed",
        "message": f"I've updated the {device} status to {state}."
    }
