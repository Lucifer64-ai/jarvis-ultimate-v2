"""
Weather Module - Получение текущей погоды и прогноза.
OpenWeather (если задан ключ) или бесплатный Open-Meteo без API-ключа.
"""

import requests
from typing import Dict, Optional


WMO_DESCRIPTIONS = {
    0: "ясно", 1: "преимущественно ясно", 2: "переменная облачность", 3: "пасмурно",
    45: "туман", 48: "изморозь",
    51: "слабая морось", 53: "морось", 55: "сильная морось",
    56: "ледяная морось", 57: "сильная ледяная морось",
    61: "небольшой дождь", 63: "дождь", 65: "сильный дождь",
    66: "ледяной дождь", 67: "сильный ледяной дождь",
    71: "небольшой снег", 73: "снег", 75: "сильный снег", 77: "снежная крупа",
    80: "небольшие ливни", 81: "ливни", 82: "сильные ливни",
    85: "снегопад", 86: "сильный снегопад",
    95: "гроза", 96: "гроза с градом", 99: "сильная гроза с градом",
}


class WeatherModule:
    """Модуль для получения текущей погоды и прогноза."""

    GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
    OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        self.api_key = brain.config.get_env("OPENWEATHER_API_KEY")
        self.base_url = "https://api.openweathermap.org/data/2.5"
        self.cache = {}
        self.cache_timeout = 600

    @property
    def api_key(self) -> str:
        try:
            env_val = self.brain.config.get_env("OPENWEATHER_API_KEY")
        except Exception:
            env_val = None
        if isinstance(env_val, str):
            return env_val.strip()
        return str(getattr(self, "_api_key", "") or "").strip()

    @api_key.setter
    def api_key(self, value):
        self._api_key = str(value or "").strip()

    def _cache_get(self, key: str):
        import time
        if key in self.cache and time.time() - self.cache[key]["time"] < self.cache_timeout:
            return self.cache[key]["data"]
        return None

    def _cache_put(self, key: str, data: Dict):
        import time
        self.cache[key] = {"data": data, "time": time.time()}

    # ---------------- Open-Meteo (без ключа) ----------------
    def _geocode(self, city: str) -> Optional[Dict]:
        resp = requests.get(
            self.GEO_URL,
            params={"name": city, "count": 1, "language": "ru", "format": "json"},
            timeout=8,
        )
        resp.raise_for_status()
        results = (resp.json() or {}).get("results") or []
        return results[0] if results else None

    def _weather_open_meteo(self, city: str) -> Dict:
        geo = self._geocode(city)
        if not geo:
            return {"status": "error", "message": f"Город «{city}» не найден"}
        lat = geo.get("latitude")
        lon = geo.get("longitude")
        name = geo.get("name") or city
        resp = requests.get(
            self.OPEN_METEO_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,surface_pressure,wind_speed_10m",
                "timezone": "auto",
            },
            timeout=8,
        )
        resp.raise_for_status()
        cur = (resp.json() or {}).get("current") or {}
        if "temperature_2m" not in cur:
            return {"status": "error", "message": "Open-Meteo не вернул текущую погоду"}
        code = int(cur.get("weather_code", -1) or -1)
        return {
            "status": "ok",
            "city": name,
            "temperature": round(float(cur.get("temperature_2m", 0))),
            "feels_like": round(float(cur.get("apparent_temperature", cur.get("temperature_2m", 0)))),
            "description": WMO_DESCRIPTIONS.get(code, "облачно"),
            "humidity": int(cur.get("relative_humidity_2m", 0) or 0),
            "wind_speed": round(float(cur.get("wind_speed_10m", 0) or 0), 1),
            "pressure": round(float(cur.get("surface_pressure", 0) or 0)),
            "source": "open-meteo",
        }

    def _forecast_open_meteo(self, city: str, days: int) -> Dict:
        geo = self._geocode(city)
        if not geo:
            return {"status": "error", "message": f"Город «{city}» не найден"}
        lat = geo.get("latitude")
        lon = geo.get("longitude")
        name = geo.get("name") or city
        resp = requests.get(
            self.OPEN_METEO_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "temperature_2m_max,temperature_2m_min,weather_code",
                "forecast_days": max(1, min(int(days), 7)),
                "timezone": "auto",
            },
            timeout=8,
        )
        resp.raise_for_status()
        daily = (resp.json() or {}).get("daily") or {}
        dates = daily.get("time") or []
        tmax = daily.get("temperature_2m_max") or []
        tmin = daily.get("temperature_2m_min") or []
        codes = daily.get("weather_code") or []
        forecast = []
        for i, date in enumerate(dates[:days]):
            code = int(codes[i]) if i < len(codes) and codes[i] is not None else -1
            forecast.append({
                "date": date,
                "temp_min": round(float(tmin[i])) if i < len(tmin) and tmin[i] is not None else 0,
                "temp_max": round(float(tmax[i])) if i < len(tmax) and tmax[i] is not None else 0,
                "description": WMO_DESCRIPTIONS.get(code, "облачно"),
            })
        return {"status": "ok", "city": name, "forecast": forecast, "source": "open-meteo"}

    # ---------------- Публичный API ----------------
    def get_weather(self, city: str = "Москва") -> Dict:
        """Получить текущую погоду: OpenWeather при наличии ключа, иначе Open-Meteo."""
        cache_key = f"weather_{city.lower()}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        if self.api_key:
            try:
                response = requests.get(
                    f"{self.base_url}/weather",
                    params={"q": city, "appid": self.api_key, "units": "metric", "lang": "ru"},
                    timeout=10,
                )
                response.raise_for_status()
                data = response.json()
                weather_info = {
                    "status": "ok",
                    "city": city,
                    "temperature": round(data["main"]["temp"]),
                    "feels_like": round(data["main"]["feels_like"]),
                    "description": data["weather"][0]["description"],
                    "humidity": data["main"]["humidity"],
                    "wind_speed": data["wind"]["speed"],
                    "pressure": data["main"]["pressure"],
                    "source": "openweathermap",
                }
                self._cache_put(cache_key, weather_info)
                return weather_info
            except Exception as e:
                self.logger.warning(f"OpenWeather недоступен ({e}), пробую Open-Meteo")
        try:
            weather_info = self._weather_open_meteo(city)
            if weather_info.get("status") == "ok":
                self._cache_put(cache_key, weather_info)
            return weather_info
        except Exception as e:
            self.logger.error(f"Ошибка получения погоды: {e}")
            return {"status": "error", "message": f"Не удалось получить погоду (нужен интернет): {e}"}

    def get_forecast(self, city: str = "Москва", days: int = 5) -> Dict:
        """Получить прогноз погоды: OpenWeather при наличии ключа, иначе Open-Meteo."""
        cache_key = f"forecast_{city.lower()}_{days}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        if self.api_key:
            try:
                response = requests.get(
                    f"{self.base_url}/forecast",
                    params={
                        "q": city, "appid": self.api_key, "units": "metric",
                        "lang": "ru", "cnt": days * 8,
                    },
                    timeout=10,
                )
                response.raise_for_status()
                data = response.json()
                forecast = []
                for i in range(0, len(data["list"]), 8):
                    day_data = data["list"][i:i + 8]
                    if day_data:
                        temps = [d["main"]["temp"] for d in day_data]
                        forecast.append({
                            "date": day_data[0]["dt_txt"].split()[0],
                            "temp_min": round(min(temps)),
                            "temp_max": round(max(temps)),
                            "description": day_data[4]["weather"]["description"] if len(day_data) > 4 else day_data[0]["weather"]["description"],
                        })
                result = {"status": "ok", "city": city, "forecast": forecast[:days], "source": "openweathermap"}
                self._cache_put(cache_key, result)
                return result
            except Exception as e:
                self.logger.warning(f"OpenWeather forecast недоступен ({e}), пробую Open-Meteo")
        try:
            result = self._forecast_open_meteo(city, days)
            if result.get("status") == "ok":
                self._cache_put(cache_key, result)
            return result
        except Exception as e:
            self.logger.error(f"Ошибка получения прогноза: {e}")
            return {"status": "error", "message": f"Не удалось получить прогноз (нужен интернет): {e}"}

    def format_weather_message(self, weather: Dict) -> str:
        if weather.get("status") != "ok":
            return weather.get("message", "Погода недоступна")
        return (
            f"В городе {weather['city']} сейчас {weather['temperature']}°C, "
            f"{weather['description']}. "
            f"Ощущается как {weather['feels_like']}°C. "
            f"Влажность {weather['humidity']}%, ветер {weather['wind_speed']} м/с."
        )

    def format_forecast_message(self, forecast: Dict) -> str:
        if forecast.get("status") != "ok":
            return forecast.get("message", "Прогноз недоступен")
        message = f"Прогноз для {forecast['city']}:\n"
        for day in forecast["forecast"]:
            message += f"{day['date']}: от {day['temp_min']}°C до {day['temp_max']}°C, {day['description']}\n"
        return message
