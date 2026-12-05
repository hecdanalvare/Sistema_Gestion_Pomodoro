# Archivo: ConexionWokwi.py
# Conexion MQTT entre la interfaz (Tkinter) y el reloj fisico hecho en Wokwi (ESP32).
# Basado en la plantilla de la clase 18: mismo broker, mismo puerto y los mismos topics
# tienen que estar en el codigo de Wokwi, si no nunca se encuentran.
#
# Esta clase no toca la ventana: cuando llega algo de Wokwi llama una funcion que le
# pasa la interfaz (configurar_avisos), y la interfaz se encarga de mostrarlo.

import paho.mqtt.client as mqtt


class ConexionWokwi:
    BROKER = "broker.hivemq.com"
    PUERTO = 1883

    def __init__(self, prefijo_topics="utp_pomodoro_hecdanalvare"):
        # un prefijo propio para no recibir los mensajes de otros proyectos del mismo broker
        self.__topic_control = prefijo_topics + "/control"   # app -> Wokwi
        self.__topic_estado = prefijo_topics + "/estado"     # Wokwi -> app
        self.__conectado = False
        self.__al_recibir = None

        self.__cliente = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        self.__cliente.on_connect = self.conectado
        self.__cliente.on_disconnect = self.desconectado
        self.__cliente.on_message = self.mensaje_recibido

    # ---------------- conexion ----------------

    def configurar_avisos(self, funcion):
        # funcion(tipo, texto) -> tipo es "conexion" o "wokwi"
        self.__al_recibir = funcion

    def avisar(self, tipo, texto):
        print(f"[MQTT] {tipo}: {texto}")
        if self.__al_recibir is not None:
            self.__al_recibir(tipo, texto)

    def conectar(self):
        # connect_async no se queda esperando: si no hay internet la ventana igual abre
        try:
            self.__cliente.connect_async(ConexionWokwi.BROKER, ConexionWokwi.PUERTO, 60)
            self.__cliente.loop_start()
        except Exception as error:
            self.avisar("conexion", "Error: " + str(error))

    def conectado(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            self.__conectado = True
            client.subscribe(self.__topic_estado)
            self.avisar("conexion", "Conectado al broker")
            client.publish(self.__topic_control, "PING")  # para saber si el ESP32 esta prendido
        else:
            self.avisar("conexion", f"Error de conexion: {reason_code}")

    def desconectado(self, client, userdata, flags, reason_code, properties):
        self.__conectado = False
        self.avisar("conexion", "Desconectado del broker")

    def mensaje_recibido(self, client, userdata, mensaje):
        self.avisar("wokwi", mensaje.payload.decode())

    def consultar_conectado(self):
        return self.__conectado

    def consultar_topics(self):
        return self.__topic_control, self.__topic_estado

    def desconectar(self):
        self.__cliente.loop_stop()
        self.__cliente.disconnect()
        self.__conectado = False

    # ---------------- comandos para el reloj fisico ----------------

    def publicar(self, comando):
        if not self.__conectado:
            raise ConnectionError("No hay conexion con el broker MQTT")
        self.__cliente.publish(self.__topic_control, comando)

    def cambiar_luz(self, modo):
        # ESTUDIO = LED rojo (no molestar), DESCANSO = LED verde, OFF = apagados
        if modo not in ("ESTUDIO", "DESCANSO", "OFF"):
            raise ValueError("Modo de luz no valido: " + str(modo))
        self.publicar("LED:" + modo)

    def sonar_alarma(self, veces=3):
        if type(veces) != int or veces < 1 or veces > 5:
            raise ValueError("La alarma suena entre 1 y 5 veces")
        self.publicar("ALARMA:" + str(veces))

    def mostrar_reloj(self, estado, tiempo, materia, en_marcha):
        if en_marcha:
            marcha = "EN MARCHA"
        else:
            marcha = "PAUSA"
        self.publicar(f"PANTALLA:{estado};{tiempo};{materia};{marcha}")

    def enviar_mensaje(self, texto):
        texto = texto.strip()
        # la pantalla OLED tiene 16 letras por linea
        if len(texto) == 0 or len(texto) > 16:
            raise ValueError("El mensaje debe tener entre 1 y 16 caracteres")
        if ";" in texto or ":" in texto:
            raise ValueError("El mensaje no puede tener ':' ni ';'")
        self.publicar("MENSAJE:" + texto)


# prueba rapida: se conecta, se escucha a si misma en el topic de control y manda un comando
if __name__ == "__main__":
    import time

    conexion = ConexionWokwi("utp_pomodoro_prueba")
    conexion.conectar()
    # el primer saludo con el broker puede tardar varios segundos
    for i in range(200):
        if conexion.consultar_conectado():
            break
        time.sleep(0.1)
    print("Conectado:", conexion.consultar_conectado())

    for prueba in ["", "un mensaje demasiado largo", "hola:mundo"]:
        try:
            conexion.enviar_mensaje(prueba)
        except ValueError as e:
            print("Error:", e)
    try:
        conexion.sonar_alarma(10)
    except ValueError as e:
        print("Error:", e)

    conexion.enviar_mensaje("A estudiar!")
    time.sleep(1)
    conexion.desconectar()
    try:
        conexion.cambiar_luz("ESTUDIO")
    except ConnectionError as e:
        print("Error:", e)
