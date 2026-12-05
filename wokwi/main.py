# Wokwi - Parcial final: reloj fisico del Sistema de Gestion de Tiempo Pomodoro
# Se controla desde la interfaz de Tkinter por MQTT (pantalla, luces y alarma)
# y tiene dos elementos locales que funcionan solos (lampara y sensor de presencia)

import time
from RelojFisico import RelojFisico
from ConexionMQTT import ConexionMQTT
from LamparaAutomatica import LamparaAutomatica
from SensorPresencia import SensorPresencia

reloj = RelojFisico(pin_rojo=25, pin_verde=26, pin_buzzer=27, pin_scl=22, pin_sda=21)
lampara = LamparaAutomatica(pin_sensor=34, pin_led=4)
presencia = SensorPresencia(pin_sensor=13, pin_led=14)
conexion = ConexionMQTT("utp_pomodoro_hecdanalvare", reloj)

try:
    conexion.conectar_wifi()
    conexion.conectar_broker()
    reloj.mostrar_mensaje("App conectada")
except OSError as error:
    # sin internet los elementos locales siguen funcionando igual
    print("Sin conexion MQTT:", error)
    reloj.mostrar_mensaje("Sin conexion")

while True:
    conexion.revisar()
    lampara.revisar()
    presencia.revisar()
    time.sleep(0.1)
