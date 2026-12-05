# Archivo: ConexionMQTT.py (Wokwi - ESP32)
# La plantilla de la clase 18 pasada a una clase: WiFi de Wokwi + broker MQTT.
# El broker, el puerto y los topics tienen que ser los mismos de ConexionWokwi.py en PyCharm

import network
import time
import machine
import ubinascii
from umqtt.simple import MQTTClient


class ConexionMQTT:
    def __init__(self, prefijo_topics, reloj, wifi="Wokwi-GUEST", clave="",
                 broker="broker.hivemq.com", puerto=1883):
        self.__topic_control = (prefijo_topics + "/control").encode()   # lo que manda la app
        self.__topic_estado = (prefijo_topics + "/estado").encode()     # lo que le respondemos
        self.__reloj = reloj
        self.__wifi = wifi
        self.__clave = clave
        self.__broker = broker
        self.__puerto = puerto
        self.__cliente = None
        self.__conectado = False

    def conectar_wifi(self, espera_maxima=60):
        wifi = network.WLAN(network.STA_IF)
        wifi.active(True)
        wifi.connect(self.__wifi, self.__clave)
        print("Conectando a WiFi...")
        inicio = time.time()
        while not wifi.isconnected():
            if time.time() - inicio > espera_maxima:
                raise OSError("No se pudo conectar al WiFi")
            print(".", end="")
            time.sleep(0.5)
        print("\nWiFi conectado", wifi.ifconfig())

    def conectar_broker(self):
        print("Conectando al broker MQTT...")
        id_cliente = b"wokwi-" + ubinascii.hexlify(machine.unique_id())
        self.__cliente = MQTTClient(id_cliente, self.__broker, port=self.__puerto)
        self.__cliente.set_callback(self.recibir)
        self.__cliente.connect()
        self.__cliente.subscribe(self.__topic_control)
        self.__conectado = True
        print("MQTT conectado, esperando comandos de la app...")
        self.publicar_estado("Reloj fisico listo")

    def consultar_conectado(self):
        return self.__conectado

    def recibir(self, topic, mensaje):
        texto = mensaje.decode()
        if not texto.startswith("PANTALLA:"):  # la pantalla llega cada segundo, no se imprime
            print("Mensaje recibido:", texto)
        respuesta = self.__reloj.procesar_comando(texto)
        if respuesta is not None:
            self.publicar_estado(respuesta)

    def publicar_estado(self, texto):
        self.__cliente.publish(self.__topic_estado, texto.encode())

    def revisar(self):
        # revisa si llego algo (como cliente.check_msg() de la plantilla)
        if not self.__conectado:
            return
        try:
            self.__cliente.check_msg()
        except OSError as error:
            print("Se perdio la conexion MQTT:", error)
            self.__conectado = False
            self.__reloj.mostrar_mensaje("Sin conexion")
