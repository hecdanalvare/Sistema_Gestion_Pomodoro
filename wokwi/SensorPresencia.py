# Archivo: SensorPresencia.py (Wokwi - ESP32)
# Elemento LOCAL (no usa MQTT): un sensor de movimiento PIR detecta si el estudiante
# esta en el escritorio y lo muestra con un LED amarillo

from machine import Pin


class SensorPresencia:
    def __init__(self, pin_sensor, pin_led):
        self.__sensor = Pin(pin_sensor, Pin.IN)
        self.__led = Pin(pin_led, Pin.OUT)
        self.__led.off()
        self.__hay_alguien = False

    def hay_alguien(self):
        return self.__hay_alguien

    def revisar(self):
        movimiento = self.__sensor.value() == 1
        if movimiento != self.__hay_alguien:
            self.__hay_alguien = movimiento
            self.__led.value(1 if movimiento else 0)
            if movimiento:
                print("Movimiento: hay alguien en el escritorio")
            else:
                print("Sin movimiento")
