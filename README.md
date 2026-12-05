# Sistema de Gestion de Tiempo Pomodoro

<img src="icono_pomodoro.png" width="96" alt="Icono de la aplicacion">

Proyecto de Programacion II (Python) - Ingenieria Electronica, UTP  
Hector Danilo Alvarez Arenas

Aplicacion de escritorio para estudiar con la tecnica Pomodoro: bloques de 25 minutos de estudio
y 5 de descanso, con un descanso largo cada 4 pomodoros. Cada sesion se guarda en un archivo de
Excel junto con la materia que se estaba estudiando, para despues ver cuanto se estudio de cada una.

En el parcial final la aplicacion controla un **reloj fisico** hecho con una ESP32 en Wokwi, por MQTT.

![Captura del programa](captura_programa.png)

## Como ejecutarlo

1. Python 3 con tkinter (viene con Python) y las librerias openpyxl y paho-mqtt:
   ```
   pip install openpyxl paho-mqtt
   ```
2. Abrir el circuito de Wokwi y darle play: https://wokwi.com/projects/482597223244399617
3. Ejecutar `main.py`. Si no existe `Registro_Pomodoro.xlsx`, el programa lo crea solo.
   Cuando se conecta, la ventana muestra "MQTT: conectado" y la respuesta del reloj fisico.

La version de consola del parcial 2 se conserva en `MenuPomodoro.py` (se ejecuta ese archivo directamente).

## Reloj fisico en Wokwi (parcial final)

![Circuito en Wokwi](captura_wokwi.png)

La app y la ESP32 se comunican por el broker publico `broker.hivemq.com` (puerto 1883) con dos topics:
`utp_pomodoro_hecdanalvare/control` (app -> ESP32) y `utp_pomodoro_hecdanalvare/estado` (ESP32 -> app).

| Elemento | Pin | Como funciona |
|---|---|---|
| Pantalla OLED SSD1306 | SCL 22 / SDA 21 | **MQTT**: muestra el reloj de la app (modo, tiempo, materia) y el mensaje que se escribe en la interfaz |
| LED rojo + LED verde | 25 / 26 | **MQTT**: boton "Luz no molestar"; tambien se prende solo (rojo estudiando, verde en descanso) |
| Buzzer | 27 | **MQTT**: boton "Probar alarma" y suena solo cuando se acaba un bloque |
| Fotoresistencia + LED blanco | 34 / 4 | **Local**: si el cuarto esta oscuro se prende la lampara de escritorio |
| Sensor PIR + LED amarillo | 13 / 14 | **Local**: muestra si hay alguien en el escritorio |

El codigo de la ESP32 (MicroPython) esta en la carpeta [`wokwi/`](wokwi): `main.py`, `RelojFisico.py`,
`ConexionMQTT.py`, `LamparaAutomatica.py`, `SensorPresencia.py`, `ssd1306.py` y `diagram.json`.

## Clases de la aplicacion (una por archivo)

| Clase | Que hace |
|---|---|
| `MedidorTiempo` | Clase padre: duracion, en marcha, formato del tiempo |
| `Temporizador` | Hija 1: cuenta regresiva de los bloques (polimorfismo en `avanzar_segundo()`) |
| `Cronometro` | Hija 2: cuenta hacia arriba para estudio libre |
| `ConfiguracionPomodoro` | Tiempos de estudio y descanso con validacion, modo demo |
| `HistorialSesiones` | Lista de diccionarios con todas las sesiones |
| `SesionPomodoro` | Ciclo Estudio -> Descanso -> Descanso largo |
| `MenuPomodoro` | Menu de consola del parcial 2 |
| `Materia` | Materia con meta diaria de minutos |
| `Estadisticas` | Minutos por materia, pomodoros de hoy, totales |
| `GestorExcel` | **Backend**: crear, leer, escribir, actualizar y eliminar en Excel (openpyxl) |
| `ConexionWokwi` | Conexion MQTT con el reloj fisico (paho-mqtt) |
| `InterfazPomodoro` | **Frontend**: toda la ventana en tkinter |

## Interfaz

Label, Entry, Button, Frame, Combobox (materias), Radiobutton (modo), Checkbutton (modo demo, sonido y
sincronizar con Wokwi), Treeview (historial), Toplevel (configurar tiempos, editar sesion, estadisticas),
Menu, messagebox, filedialog (abrir otro Excel y guardar copia), `.bind()` (atajos de teclado) y try/except.

Elemento extra: **ttk.Progressbar**, muestra cuanto va del bloque actual y el avance de la meta diaria
de cada materia.

Icono propio (`icono_pomodoro.png` y `icono_pomodoro.ico`): un tomate con las manecillas de un reloj, en estilo
minimalista. Se pone con `iconphoto` en la ventana principal y en las ventanas secundarias.

### Atajos

- Barra espaciadora: iniciar / pausar
- Enter en "Nueva materia": agregar
- Enter en el mensaje de Wokwi: enviarlo a la pantalla
- Doble clic en una sesion: editarla
- Suprimir: eliminar la sesion seleccionada
- Escape: cerrar una ventana secundaria

## Excel

`Registro_Pomodoro.xlsx` tiene 3 hojas: **Sesiones**, **Materias** y **Configuracion**.
Los datos quedan guardados al cerrar el programa y se cargan otra vez al abrirlo.
