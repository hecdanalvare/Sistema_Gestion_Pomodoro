# Archivo: LamparaAutomatica.py (Wokwi - ESP32)
# Elemento LOCAL (no usa MQTT): una fotoresistencia mide la luz del cuarto y si esta
# oscuro prende la lampara de escritorio (LED blanco) para poder seguir estudiando

from machine import Pin, ADC


class LamparaAutomatica:
    def __init__(self, pin_sensor, pin_led, umbral=2000):
        self.__sensor = ADC(Pin(pin_sensor))
        self.__sensor.atten(ADC.ATTN_11DB)   # para leer de 0 a 3.3 V
        self.__led = Pin(pin_led, Pin.OUT)
        self.__umbral = umbral
        self.__encendida = False

    def leer_luz(self):
        # 0 a 4095; con este modulo el valor SUBE cuando hay menos luz
        return self.__sensor.read()

    def esta_encendida(self):
        return self.__encendida

    def revisar(self):
        oscuro = self.leer_luz() > self.__umbral
        if oscuro != self.__encendida:
            self.__encendida = oscuro
            self.__led.value(1 if oscuro else 0)
            if oscuro:
                print("Esta oscuro: lampara encendida")
            else:
                print("Hay luz: lampara apagada")
