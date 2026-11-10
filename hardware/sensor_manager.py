import logging
import random
import time
from typing import Dict

logger = logging.getLogger("SensorManager")


class SensorManager:
    """Xona harorati va namlik datchiklarini boshqaruvchi (BME280 / DHT22).

    Datchik jismonan ulanmagan bo'lsa ham tizim to'xtamasligi uchun avtomatik
    xavfsiz simulyatsiya qiymatlari (masalan, 23.5°C, 45%) beradi.
    """

    def __init__(self, i2c_address: str = "0x76"):
        self.sensor = None
        self._init_sensor(i2c_address)

    def _init_sensor(self, i2c_address: str):
        try:
            import board
            import busio
            from adafruit_bme280 import basic as adafruit_bme280

            i2c = busio.I2C(board.SCL, board.SDA)
            addr = int(i2c_address, 16)
            self.sensor = adafruit_bme280.Adafruit_BME280_I2C(i2c, address=addr)
            logger.info(
                f"BME280 harorat/namlik datchigiga ulandi (Manzil: {i2c_address})"
            )
        except Exception:
            logger.info(
                "BME280 apparat datchigi topilmadi. Virtual datchik ma'lumotlariga o'tildi."
            )
            self.sensor = None

    def read_data(self) -> Dict[str, float]:
        """Harorat va namlik ko'rsatkichlarini qaytaradi."""
        if self.sensor is not None:
            try:
                temp = round(self.sensor.temperature, 1)
                humidity = round(self.sensor.humidity, 1)
                pressure = round(self.sensor.pressure, 1)
                return {
                    "temperature": temp,
                    "humidity": humidity,
                    "pressure": pressure,
                    "is_simulated": False,
                }
            except Exception as e:
                logger.error(f"Datchikdan o'qishda xato: {e}")

        # Simulyatsiya / Default qiymatlar
        base_temp = 23.0 + random.uniform(-0.5, 0.8)
        base_hum = 45.0 + random.uniform(-1.0, 1.5)
        return {
            "temperature": round(base_temp, 1),
            "humidity": round(base_hum, 1),
            "pressure": 1013.2,
            "is_simulated": True,
        }

