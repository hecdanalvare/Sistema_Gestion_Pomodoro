# Archivo: RelojFisico.py (Wokwi - ESP32)
# Los elementos que se controlan desde la interfaz de Tkinter (por MQTT):
#  - pantalla OLED: muestra el reloj de la app y los mensajes que se le mandan
#  - LED rojo / LED verde: luz de "no molestar" (rojo = estudiando, verde = descanso)
#  - buzzer: alarma cuando se acaba un bloque o cuando se le da "Probar alarma"

from machine import Pin, I2C, PWM
import utime
import ssd1306


class RelojFisico:
    def __init__(self, pin_rojo, pin_verde, pin_buzzer, pin_scl=22, pin_sda=21):
        self.__led_rojo = Pin(pin_rojo, Pin.OUT)
        self.__led_verde = Pin(pin_verde, Pin.OUT)
        self.__led_rojo.off()
        self.__led_verde.off()

        self.__buzzer = PWM(Pin(pin_buzzer))
        self.__buzzer.freq(1000)
        self.__buzzer.duty_u16(0)

        # lo que se muestra en la pantalla
        self.__modo = "Esperando app"
        self.__tiempo = "--:--"
        self.__materia = "-"
        self.__marcha = ""
        self.__mensaje = ""

        # igual que en el parcial 2: se revisa que la pantalla este conectada
        try:
            i2c = I2C(0, scl=Pin(pin_scl), sda=Pin(pin_sda))
            if 0x3C not in i2c.scan():
                raise OSError("Pantalla OLED no detectada")
            self.__oled = ssd1306.SSD1306_I2C(128, 64, i2c)
            self.__oled_disponible = True
        except OSError as e:
            self.__oled_disponible = False
            print("Alerta:", e)
        self.actualizar_pantalla()

    def actualizar_pantalla(self):
        if not self.__oled_disponible:
            return
        self.__oled.fill(0)
        self.__oled.text("RELOJ POMODORO", 8, 0)
        self.__oled.text(self.__modo[:16], 0, 13)
        self.__oled.text(self.__tiempo + "  " + self.__marcha[:9], 0, 24)
        self.__oled.text(self.__materia[:16], 0, 35)
        self.__oled.hline(0, 47, 128, 1)
        self.__oled.text(self.__mensaje[:16], 0, 54)
        self.__oled.show()

    def cambiar_luz(self, modo):
        if modo == "ESTUDIO":
            self.__led_rojo.on()
            self.__led_verde.off()
            return "LED rojo encendido (no molestar)"
        elif modo == "DESCANSO":
            self.__led_rojo.off()
            self.__led_verde.on()
            return "LED verde encendido (descanso)"
        elif modo == "OFF":
            self.__led_rojo.off()
            self.__led_verde.off()
            return "Luces apagadas"
        raise ValueError("modo de luz desconocido")

    def sonar_alarma(self, veces):
        if veces < 1 or veces > 5:
            raise ValueError("la alarma suena de 1 a 5 veces")
        for i in range(veces):
            self.__buzzer.duty_u16(32768)
            utime.sleep_ms(150)
            self.__buzzer.duty_u16(0)
            utime.sleep_ms(100)
        return "Alarma sono " + str(veces) + " veces"

    def mostrar_reloj(self, datos):
        # datos = "Estudio;24:59;Fisica;EN MARCHA"
        partes = datos.split(";")
        if len(partes) != 4:
            raise ValueError("datos de pantalla incompletos")
        self.__modo, self.__tiempo, self.__materia, self.__marcha = partes
        self.actualizar_pantalla()

    def mostrar_mensaje(self, texto):
        self.__mensaje = texto
        self.actualizar_pantalla()
        return "Mensaje en pantalla: " + texto

    def procesar_comando(self, texto):
        # los comandos llegan como "COMANDO:datos". Devuelve lo que se le responde a la app
        try:
            if texto == "PING":
                return "Reloj fisico listo"
            comando, datos = texto.split(":", 1)
            if comando == "LED":
                return self.cambiar_luz(datos)
            elif comando == "ALARMA":
                return self.sonar_alarma(int(datos))
            elif comando == "PANTALLA":
                self.mostrar_reloj(datos)
                return None  # llega cada segundo, no hace falta responder
            elif comando == "MENSAJE":
                return self.mostrar_mensaje(datos)
            return "Comando desconocido: " + comando
        except ValueError as e:
            return "Error: " + str(e)
