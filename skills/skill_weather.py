import time
import os
import requests
from core.logger import get_logger

logger = get_logger("antigravity.skill_weather")

def handle(entities: dict, sio_client=None) -> dict:
    location = entities.get("location")
    if not location:
        try:
            ip_resp = requests.get("https://ipinfo.io/json", timeout=3)
            if ip_resp.status_code == 200:
                location = ip_resp.json().get("city", "London")
                logger.info(f"Auto-location detected: {location}")
            else:
                location = "London"
        except Exception as e:
            logger.warning(f"Failed to auto-detect location: {e}. Defaulting to London.")
            location = "London"
            
    logger.info(f"Weather skill activated for location: {location}")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "weather_fetching",
            "skill": "weather",
            "message": f"Fetching weather forecast for {location.title()}...",
            "data": {"location": location}
        })

    # Simulate network delay
    time.sleep(1.0)

    use_mock = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
    api_key = os.getenv("OPENWEATHER_API_KEY", "mock")

    if use_mock or api_key == "mock":
        # Return mock weather forecast
        logger.info(f"[MOCK WEATHER] Returning weather for {location}")
        temp = "21°C"
        condition = "Partly Cloudy with minor antigravity turbulence"
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "weather_loaded",
                "skill": "weather",
                "message": f"Weather in {location.title()}: {temp}, {condition}.",
                "data": {
                    "location": location.title(),
                    "temp": temp,
                    "condition": condition,
                    "icon": "cloud"
                }
            })
            
        return {
            "status": "completed",
            "message": f"The weather in {location.title()} is currently {temp} and {condition}."
        }

    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={location}&appid={api_key}&units=metric"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            temp = f"{int(data['main']['temp'])}°C"
            condition = data['weather'][0]['description']
            
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "weather_loaded",
                    "skill": "weather",
                    "message": f"Weather in {location.title()}: {temp}, {condition}.",
                    "data": {
                        "location": location.title(),
                        "temp": temp,
                        "condition": condition,
                        "icon": "cloud-sun"
                    }
                })
            
            return {
                "status": "completed",
                "message": f"In {location.title()}, it is currently {temp} with {condition}."
            }
        else:
            logger.error(f"Weather API returned status code {response.status_code}")
            return {
                "status": "error",
                "message": f"I couldn't fetch the weather for {location}. Please check the city name."
            }
    except Exception as e:
        logger.error(f"Failed to fetch weather: {e}")
        return {
            "status": "error",
            "message": f"I ran into an error retrieving the weather data: {str(e)}."
        }
