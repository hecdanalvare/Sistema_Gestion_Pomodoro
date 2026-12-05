# Archivo: InterfazPomodoro.py
# Frontend: toda la ventana del programa hecha con tkinter.
# Esta clase no toca el Excel directamente, para eso llama al GestorExcel (backend)

import os
import time
import queue
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from tkinter import filedialog
from Materia import Materia
from Cronometro import Cronometro


class InterfazPomodoro:
    colores = {"Estudio": "#c0392b", "Descanso": "#27ae60", "Descanso largo": "#16a085", "Libre": "#2c6fbb"}

    def __init__(self, ventana, sesion, configuracion, historial, gestor, estadisticas, conexion=None):
        self.ventana = ventana
        self.sesion = sesion
        self.configuracion = configuracion
        self.historial = historial
        self.gestor = gestor
        self.estadisticas = estadisticas
        self.conexion = conexion  # ConexionWokwi (MQTT), parcial final

        self.ventana.title("Sistema de Gestion de Tiempo Pomodoro")
        self.ventana.geometry("820x745")
        self.ventana.resizable(False, False)
        self.poner_icono()

        self.materias = []      # lista de objetos Materia
        self.medidor = None     # el Temporizador o Cronometro que se esta usando
        self.en_marcha = False
        self.id_after = None    # para poder cancelar el .after() cuando se pausa

        self.luz_encendida = False   # como esta el LED de "no molestar" en Wokwi
        self.ultimo_reloj = None     # lo ultimo que se mando a la pantalla de Wokwi
        self.ultimo_envio = 0
        self.avisos = queue.Queue()  # aqui quedan los mensajes que llegan de Wokwi

        self.crear_menu()
        self.crear_zona_reloj()
        self.crear_zona_wokwi()
        self.crear_zona_opciones()
        self.crear_zona_historial()

        # si cierran con la X tambien se pregunta si hay un bloque corriendo
        self.ventana.protocol("WM_DELETE_WINDOW", self.salir)
        self.crear_atajos()

        self.cargar_datos()
        self.cargar_tabla()
        self.actualizar_pantalla()
        self.iniciar_conexion()

    # ------------------------------------------------------------------
    # construccion de la ventana
    # ------------------------------------------------------------------

    def poner_icono(self):
        # icono propio: un tomate (pomodoro) con las manecillas de un reloj
        # se busca junto a este archivo para que funcione aunque se ejecute desde otra carpeta
        carpeta = os.path.dirname(os.path.abspath(__file__))
        try:
            if os.name == "nt":
                # en Windows el .ico trae varios tamanos y se ve mejor en la barra de tareas
                self.ventana.iconbitmap(default=os.path.join(carpeta, "icono_pomodoro.ico"))
            self.icono = tk.PhotoImage(file=os.path.join(carpeta, "icono_pomodoro.png"))
            self.ventana.iconphoto(True, self.icono)  # True: tambien para las ventanas secundarias
        except tk.TclError:
            print("No se encontro el icono, se deja el de tkinter")

    def crear_menu(self):
        # BARRA DE MENU
        self.barra_menu = tk.Menu(self.ventana)

        self.menu_archivo = tk.Menu(self.barra_menu, tearoff=0)
        self.menu_archivo.add_command(label="Abrir Excel...", command=self.abrir_archivo)
        self.menu_archivo.add_command(label="Guardar copia como...", command=self.guardar_como)
        self.menu_archivo.add_separator()
        self.menu_archivo.add_command(label="Salir", command=self.salir)
        self.barra_menu.add_cascade(label="Archivo", menu=self.menu_archivo)

        self.menu_herramientas = tk.Menu(self.barra_menu, tearoff=0)
        self.menu_herramientas.add_command(label="Configurar tiempos", command=self.abrir_configuracion)
        self.menu_herramientas.add_command(label="Estadisticas", command=self.abrir_estadisticas)
        self.menu_herramientas.add_separator()
        self.menu_herramientas.add_command(label="Eliminar materia seleccionada", command=self.eliminar_materia)
        self.menu_herramientas.add_command(label="Borrar todo el historial", command=self.borrar_historial)
        self.barra_menu.add_cascade(label="Herramientas", menu=self.menu_herramientas)

        self.menu_ayuda = tk.Menu(self.barra_menu, tearoff=0)
        self.menu_ayuda.add_command(label="Atajos de teclado", command=self.mostrar_atajos)
        self.menu_ayuda.add_command(label="Acerca de", command=self.acerca_de)
        self.barra_menu.add_cascade(label="Ayuda", menu=self.menu_ayuda)

        self.ventana.config(menu=self.barra_menu)

    def crear_zona_reloj(self):
        self.marco_reloj = tk.Frame(self.ventana, padx=20, pady=10)
        self.marco_reloj.grid(row=0, column=0, sticky="n")

        self.etiqueta_estado = tk.Label(self.marco_reloj, text="Estudio", font=("Arial", 18, "bold"))
        self.etiqueta_estado.pack(pady=(10, 0))

        self.etiqueta_reloj = tk.Label(self.marco_reloj, text="25:00", font=("Consolas", 64, "bold"))
        self.etiqueta_reloj.pack()

        # ELEMENTO EXTRA (no visto en clase): ttk.Progressbar
        # muestra cuanto va del bloque actual. mode="determinate" porque si se sabe cuanto falta,
        # y el valor va de 0 a maximum (100 = bloque terminado)
        self.barra_progreso = ttk.Progressbar(self.marco_reloj, orient="horizontal", length=380,
                                              mode="determinate", maximum=100)
        self.barra_progreso.pack(pady=(0, 2))
        self.etiqueta_progreso = tk.Label(self.marco_reloj, text="0 % del bloque", fg="gray")
        self.etiqueta_progreso.pack()

        self.etiqueta_info = tk.Label(self.marco_reloj, text="", font=("Arial", 11))
        self.etiqueta_info.pack(pady=5)

        # botones
        self.marco_botones = tk.Frame(self.marco_reloj)
        self.marco_botones.pack(pady=15)

        self.boton_iniciar = tk.Button(self.marco_botones, text="Iniciar", width=12, font=("Arial", 11, "bold"),
                                       command=self.iniciar_pausar)
        self.boton_iniciar.grid(row=0, column=0, padx=5)

        self.boton_saltar = tk.Button(self.marco_botones, text="Saltar", width=12, font=("Arial", 11),
                                      command=self.saltar)
        self.boton_saltar.grid(row=0, column=1, padx=5)

        self.boton_reiniciar = tk.Button(self.marco_botones, text="Reiniciar", width=12, font=("Arial", 11),
                                         command=self.reiniciar)
        self.boton_reiniciar.grid(row=0, column=2, padx=5)

    def crear_zona_wokwi(self):
        # PARCIAL FINAL: controles del reloj fisico que esta en Wokwi (se manda todo por MQTT)
        self.marco_wokwi = tk.Frame(self.marco_reloj, relief="groove", borderwidth=2, padx=10, pady=6)
        self.marco_wokwi.pack(fill="x", pady=(0, 5))

        tk.Label(self.marco_wokwi, text="Reloj fisico (Wokwi)", font=("Arial", 11, "bold")).grid(row=0, column=0,
                                                                                                 sticky="w")
        self.etiqueta_mqtt = tk.Label(self.marco_wokwi, text="MQTT: conectando...", fg="gray")
        self.etiqueta_mqtt.grid(row=0, column=1, columnspan=2, sticky="e")

        # boton 1: LED rojo de "no molestar"
        self.boton_luz = tk.Button(self.marco_wokwi, text="Luz no molestar: OFF", width=19,
                                   command=self.cambiar_luz_wokwi)
        self.boton_luz.grid(row=1, column=0, pady=4, sticky="w")
        # boton 2: buzzer
        tk.Button(self.marco_wokwi, text="Probar alarma", width=13,
                  command=self.probar_alarma_wokwi).grid(row=1, column=1, pady=4, padx=4)
        self.sincronizar = tk.BooleanVar(value=True)
        tk.Checkbutton(self.marco_wokwi, text="Sincronizar", variable=self.sincronizar,
                       command=self.cambio_sincronizar).grid(row=1, column=2, sticky="w")

        # boton 3: mensaje para la pantalla OLED
        self.entrada_mensaje = tk.Entry(self.marco_wokwi, width=25)
        self.entrada_mensaje.grid(row=2, column=0, sticky="w")
        tk.Button(self.marco_wokwi, text="Enviar a la pantalla", width=16,
                  command=self.enviar_mensaje_wokwi).grid(row=2, column=1, columnspan=2, padx=4, sticky="w")

        self.etiqueta_respuesta = tk.Label(self.marco_wokwi, text="Respuesta del reloj: -", fg="gray")
        self.etiqueta_respuesta.grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def crear_zona_opciones(self):
        self.marco_opciones = tk.Frame(self.ventana, padx=15, pady=15, relief="groove", borderwidth=2)
        self.marco_opciones.grid(row=0, column=1, sticky="n", pady=15)

        # Radiobutton para escoger el modo
        tk.Label(self.marco_opciones, text="Modo", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.modo = tk.StringVar(value="Pomodoro")
        tk.Radiobutton(self.marco_opciones, text="Pomodoro (estudio / descanso)", variable=self.modo,
                       value="Pomodoro", command=self.cambiar_modo).grid(row=1, column=0, columnspan=2, sticky="w")
        tk.Radiobutton(self.marco_opciones, text="Cronometro libre", variable=self.modo,
                       value="Libre", command=self.cambiar_modo).grid(row=2, column=0, columnspan=2, sticky="w")

        # Combobox con las materias
        tk.Label(self.marco_opciones, text="Materia", font=("Arial", 11, "bold")).grid(row=3, column=0, sticky="w",
                                                                                    pady=(15, 0))
        self.materia = tk.StringVar()
        self.lista_materias = ttk.Combobox(self.marco_opciones, textvariable=self.materia, state="readonly", width=27)
        self.lista_materias.grid(row=4, column=0, columnspan=2, sticky="w")

        # Entry para agregar una materia nueva
        tk.Label(self.marco_opciones, text="Nueva materia").grid(row=5, column=0, sticky="w", pady=(10, 0))
        self.entrada_materia = tk.Entry(self.marco_opciones, width=20)
        self.entrada_materia.grid(row=6, column=0, sticky="w")
        tk.Button(self.marco_opciones, text="Agregar", command=self.agregar_materia).grid(row=6, column=1, padx=5)

        # Checkbuttons
        self.modo_demo = tk.BooleanVar(value=False)
        tk.Checkbutton(self.marco_opciones, text="Modo demo (1 min = 1 seg)", variable=self.modo_demo,
                       command=self.cambiar_demo).grid(row=7, column=0, columnspan=2, sticky="w", pady=(15, 0))
        self.sonido = tk.BooleanVar(value=True)
        tk.Checkbutton(self.marco_opciones, text="Sonido al terminar un bloque",
                       variable=self.sonido).grid(row=8, column=0, columnspan=2, sticky="w")

        # botones que abren las ventanas secundarias
        tk.Button(self.marco_opciones, text="Configurar tiempos", width=24,
                  command=self.abrir_configuracion).grid(row=9, column=0, columnspan=2, pady=(15, 3))
        tk.Button(self.marco_opciones, text="Ver estadisticas", width=24,
                  command=self.abrir_estadisticas).grid(row=10, column=0, columnspan=2)

    def crear_zona_historial(self):
        self.marco_historial = tk.Frame(self.ventana, padx=15)
        self.marco_historial.grid(row=1, column=0, columnspan=2, sticky="we", pady=(5, 0))

        tk.Label(self.marco_historial, text="Historial de sesiones", font=("Arial", 12, "bold")).grid(row=0, column=0,
                                                                                                   sticky="w")
        # TREEVIEW
        columnas = ("id", "fecha", "hora", "materia", "tipo", "minutos", "estado", "nota")
        self.tabla = ttk.Treeview(self.marco_historial, columns=columnas, show="headings", height=9)

        self.tabla.heading("id", text="#")
        self.tabla.heading("fecha", text="Fecha")
        self.tabla.heading("hora", text="Hora")
        self.tabla.heading("materia", text="Materia")
        self.tabla.heading("tipo", text="Tipo")
        self.tabla.heading("minutos", text="Minutos")
        self.tabla.heading("estado", text="Estado")
        self.tabla.heading("nota", text="Nota")

        self.tabla.column("id", width=40, anchor="center")
        self.tabla.column("fecha", width=90, anchor="center")
        self.tabla.column("hora", width=55, anchor="center")
        self.tabla.column("materia", width=120)
        self.tabla.column("tipo", width=105)
        self.tabla.column("minutos", width=65, anchor="center")
        self.tabla.column("estado", width=85, anchor="center")
        self.tabla.column("nota", width=190)

        # colores por tipo de bloque
        self.tabla.tag_configure("Estudio", background="#fbe3e0")
        self.tabla.tag_configure("Descanso", background="#e2f5e9")
        self.tabla.tag_configure("Descanso largo", background="#d9f2ee")
        self.tabla.tag_configure("Libre", background="#e1ecf8")

        self.tabla.grid(row=1, column=0, columnspan=3)

        barra = ttk.Scrollbar(self.marco_historial, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        barra.grid(row=1, column=3, sticky="ns")

        self.etiqueta_total = tk.Label(self.marco_historial, text="", font=("Arial", 10))
        self.etiqueta_total.grid(row=2, column=0, sticky="w", pady=8)

        self.boton_editar = tk.Button(self.marco_historial, text="Editar sesion", width=15,
                                      command=self.abrir_edicion)
        self.boton_editar.grid(row=2, column=1, sticky="e", pady=8)

        self.boton_eliminar = tk.Button(self.marco_historial, text="Eliminar sesion", width=15,
                                        command=self.eliminar_sesion)
        self.boton_eliminar.grid(row=2, column=2, sticky="e", pady=8, padx=(8, 0))

    # ------------------------------------------------------------------
    # atajos con .bind()
    # ------------------------------------------------------------------

    def crear_atajos(self):
        self.ventana.bind("<space>", self.atajo_iniciar)
        self.entrada_materia.bind("<Return>", self.atajo_agregar_materia)
        self.tabla.bind("<Double-1>", self.atajo_editar)
        self.tabla.bind("<Delete>", self.atajo_eliminar)
        self.lista_materias.bind("<<ComboboxSelected>>", self.materia_cambiada)
        self.entrada_mensaje.bind("<Return>", self.atajo_enviar_mensaje)

    def atajo_iniciar(self, evento):
        # si esta escribiendo en un Entry, el espacio es para el texto, no para el reloj
        # (y en botones, radio y check el espacio ya hace su propia accion)
        if evento.widget.winfo_class() in ("Entry", "TEntry", "TCombobox", "Button", "Radiobutton", "Checkbutton"):
            return
        self.iniciar_pausar()

    def atajo_agregar_materia(self, evento):
        self.agregar_materia()

    def atajo_enviar_mensaje(self, evento):
        self.enviar_mensaje_wokwi()

    def atajo_editar(self, evento):
        # solo si el doble clic fue sobre una fila (no sobre el encabezado)
        if self.tabla.identify_row(evento.y):
            self.abrir_edicion()

    def atajo_eliminar(self, evento):
        self.eliminar_sesion()

    def materia_cambiada(self, evento):
        # si cambia la materia con el bloque andando, el bloque queda con la nueva
        self.sesion.cambiar_materia(self.materia.get())
        self.actualizar_pantalla()

    def mostrar_atajos(self):
        messagebox.showinfo("Atajos de teclado", "Barra espaciadora: iniciar / pausar\n"
                                                 "Enter (en Nueva materia): agregar materia\n"
                                                 "Enter (en el mensaje de Wokwi): enviarlo a la pantalla\n"
                                                 "Doble clic en una sesion: editarla\n"
                                                 "Suprimir (con una sesion seleccionada): eliminarla\n"
                                                 "Escape: cerrar una ventana secundaria")

    # ------------------------------------------------------------------
    # datos (se piden al backend)
    # ------------------------------------------------------------------

    def cargar_datos(self):
        try:
            self.gestor.preparar_archivo()

            estudio, descanso = self.gestor.leer_configuracion()
            try:
                self.configuracion.establecer_tiempos(estudio, descanso)
            except ValueError:
                messagebox.showwarning("Configuracion", "Los tiempos guardados en el Excel no son validos, "
                                                        "se usan 25 y 5 minutos")
                self.configuracion.restablecer_por_defecto()

            self.materias.clear()
            for nombre, meta in self.gestor.leer_materias():
                try:
                    self.materias.append(Materia(nombre, meta))
                except ValueError:
                    print("Materia invalida en el Excel:", nombre)

            self.historial.cargar_sesiones(self.gestor.leer_sesiones())
        except (ValueError, PermissionError) as error:
            messagebox.showerror("Error con el archivo", str(error))

        self.actualizar_lista_materias()
        nombre = os.path.basename(self.gestor.consultar_archivo())
        self.ventana.title(f"Sistema de Gestion de Tiempo Pomodoro - {nombre}")

    def actualizar_lista_materias(self):
        nombres = []
        for materia in self.materias:
            nombres.append(materia.consultar_nombre())
        if len(nombres) == 0:
            nombres.append("General")
        self.lista_materias["values"] = nombres
        if self.materia.get() not in nombres:
            self.lista_materias.current(0)

    def agregar_materia(self):
        try:
            nueva = Materia(self.entrada_materia.get())
        except ValueError as error:
            messagebox.showerror("Materia no valida", str(error))
            return

        for materia in self.materias:
            if materia.consultar_nombre().lower() == nueva.consultar_nombre().lower():
                messagebox.showwarning("Materia repetida", "Esa materia ya esta en la lista")
                return

        try:
            self.gestor.guardar_materia(nueva.consultar_nombre(), nueva.consultar_meta())
        except (ValueError, PermissionError) as error:
            messagebox.showerror("Error", str(error))
            return

        self.materias.append(nueva)
        self.actualizar_lista_materias()
        self.materia.set(nueva.consultar_nombre())
        self.entrada_materia.delete(0, tk.END)

    def eliminar_materia(self):
        nombre = self.materia.get()
        if nombre == "General":
            messagebox.showwarning("Materia", "La materia General no se puede eliminar")
            return
        if not messagebox.askyesno("Eliminar materia", f"Eliminar la materia '{nombre}'?\n"
                                                       "Las sesiones que ya tiene no se borran"):
            return
        try:
            self.gestor.eliminar_materia(nombre)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("Error", str(error))
            return
        for materia in self.materias:
            if materia.consultar_nombre() == nombre:
                self.materias.remove(materia)
                break
        self.actualizar_lista_materias()

    def guardar_en_excel(self, sesion):
        try:
            self.gestor.guardar_sesion(sesion)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("No se pudo guardar", str(error))
        self.agregar_a_tabla(sesion)
        self.actualizar_total()

    # ------------------------------------------------------------------
    # tabla del historial
    # ------------------------------------------------------------------

    def valores_de_sesion(self, sesion):
        if sesion["completada"]:
            estado = "Completa"
        else:
            estado = "Incompleta"
        return (sesion["id"], sesion["fecha"], sesion["hora"], sesion["materia"], sesion["tipo"],
                sesion["duracion"], estado, sesion["nota"])

    def agregar_a_tabla(self, sesion):
        # el iid de cada fila es el id de la sesion, asi es facil encontrarla despues
        self.tabla.insert("", tk.END, iid=str(sesion["id"]), values=self.valores_de_sesion(sesion),
                          tags=(sesion["tipo"],))
        self.tabla.see(str(sesion["id"]))

    def cargar_tabla(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        for sesion in self.historial.consultar_historial():
            self.agregar_a_tabla(sesion)
        self.actualizar_total()

    def actualizar_total(self):
        resumen = self.estadisticas.resumen_general()
        self.etiqueta_total.config(text=f"Sesiones: {resumen['sesiones']}   |   "
                                        f"Estudio total: {resumen['minutos_estudio']} min   |   "
                                        f"Pomodoros completos: {resumen['pomodoros']}")

    def sesion_seleccionada(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            messagebox.showerror("Error", "Primero seleccione una sesion de la tabla")
            return None
        return int(seleccion[0])

    def eliminar_sesion(self):
        id_sesion = self.sesion_seleccionada()
        if id_sesion is None:
            return
        if not messagebox.askyesno("Eliminar", f"Seguro que quiere eliminar la sesion #{id_sesion}?"):
            return
        try:
            self.gestor.eliminar_sesion(id_sesion)
            self.historial.eliminar_sesion(id_sesion)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("No se pudo eliminar", str(error))
            return
        self.tabla.delete(str(id_sesion))
        self.actualizar_total()
        self.actualizar_pantalla()

    def borrar_historial(self):
        if self.en_marcha:
            messagebox.showwarning("Historial", "Pause o reinicie el bloque primero")
            return
        if not messagebox.askyesno("Borrar historial", "Se van a borrar TODAS las sesiones del Excel.\n"
                                                       "Esto no se puede deshacer. Continuar?"):
            return
        try:
            self.gestor.eliminar_todas_las_sesiones()
        except (ValueError, PermissionError) as error:
            messagebox.showerror("Error", str(error))
            return
        self.historial.limpiar_historial()
        self.sesion.reiniciar_sesion()
        self.cargar_tabla()
        self.detener()
        self.boton_iniciar.config(text="Iniciar")
        self.actualizar_pantalla()

    # ------------------------------------------------------------------
    # menu archivo (filedialog)
    # ------------------------------------------------------------------

    def abrir_archivo(self):
        if self.en_marcha:
            messagebox.showwarning("Abrir", "Pause o reinicie el bloque antes de cambiar de archivo")
            return
        ruta = filedialog.askopenfilename(title="Abrir un registro de Pomodoro",
                                          filetypes=[("Archivos de Excel", "*.xlsx")])
        if not ruta:
            return  # el usuario cancelo
        try:
            self.gestor.cambiar_archivo(ruta)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("No se pudo abrir", str(error))
            return

        # se carga todo lo del archivo nuevo y la sesion empieza de cero
        self.sesion.reiniciar_sesion()
        self.medidor = None
        self.boton_iniciar.config(text="Iniciar")
        self.cargar_datos()
        self.cargar_tabla()
        self.actualizar_pantalla()
        messagebox.showinfo("Archivo abierto", "Se cargo el archivo " + os.path.basename(ruta))

    def guardar_como(self):
        ruta = filedialog.asksaveasfilename(title="Guardar copia del registro", defaultextension=".xlsx",
                                            filetypes=[("Archivos de Excel", "*.xlsx")])
        if not ruta:
            return
        try:
            self.gestor.guardar_copia(ruta)
            self.gestor.cambiar_archivo(ruta)  # se sigue trabajando sobre la copia, como en clase
        except (ValueError, PermissionError) as error:
            messagebox.showerror("No se pudo guardar", str(error))
            return
        self.ventana.title(f"Sistema de Gestion de Tiempo Pomodoro - {os.path.basename(ruta)}")
        messagebox.showinfo("Archivo guardado", "Se guardo la copia y ahora se trabaja sobre ella")

    def acerca_de(self):
        messagebox.showinfo("Acerca de", "Sistema de Gestion de Tiempo Pomodoro\n"
                                         "Programacion II - Parcial final\n"
                                         "Hector Danilo Alvarez Arenas\n\n"
                                         "Bloques de 25 min de estudio y 5 de descanso.\n"
                                         "Cada 4 pomodoros hay un descanso largo.\n"
                                         "El reloj fisico (ESP32 en Wokwi) se controla por MQTT.")

    def salir(self):
        if self.en_marcha:
            if not messagebox.askyesno("Salir", "Hay un bloque corriendo y no se va a guardar. Salir igual?"):
                return
            self.pausar()  # se cancela el .after() pendiente antes de cerrar
        if self.conexion is not None:
            self.enviar_a_wokwi(self.conexion.cambiar_luz, "OFF", mostrar_error=False)
            self.conexion.desconectar()
        self.ventana.destroy()

    # ------------------------------------------------------------------
    # ventanas secundarias (Toplevel)
    # ------------------------------------------------------------------

    def nueva_ventana(self, titulo, tamano):
        ventana2 = tk.Toplevel(self.ventana)
        ventana2.title(titulo)
        if tamano is not None:
            ventana2.geometry(tamano)  # si no se le da tamano, se acomoda sola al contenido
        ventana2.resizable(False, False)
        ventana2.transient(self.ventana)  # que quede encima de la principal
        ventana2.grab_set()               # y que no se pueda tocar la principal mientras este abierta
        ventana2.bind("<Escape>", lambda evento: ventana2.destroy())
        return ventana2

    def abrir_configuracion(self):
        self.ventana_config = self.nueva_ventana("Configurar tiempos", "300x175")
        marco = tk.Frame(self.ventana_config, padx=20, pady=15)
        marco.pack()

        tk.Label(marco, text="Minutos de estudio:").grid(row=0, column=0, sticky="w", pady=5)
        self.entrada_estudio = tk.Entry(marco, width=8)
        self.entrada_estudio.insert(0, str(self.configuracion.consultar_tiempo_estudio()))
        self.entrada_estudio.grid(row=0, column=1, pady=5)

        tk.Label(marco, text="Minutos de descanso:").grid(row=1, column=0, sticky="w", pady=5)
        self.entrada_descanso = tk.Entry(marco, width=8)
        self.entrada_descanso.insert(0, str(self.configuracion.consultar_tiempo_descanso()))
        self.entrada_descanso.grid(row=1, column=1, pady=5)

        tk.Label(marco, text="(entre 1 y 120, el descanso mas corto)", fg="gray").grid(row=2, column=0, columnspan=2)
        tk.Button(marco, text="Guardar", width=12, command=self.guardar_configuracion).grid(row=3, column=0,
                                                                                         columnspan=2, pady=12)
        self.ventana_config.bind("<Return>", lambda evento: self.guardar_configuracion())
        self.entrada_estudio.focus_set()

    def guardar_configuracion(self):
        try:
            estudio = int(self.entrada_estudio.get().strip())
            descanso = int(self.entrada_descanso.get().strip())
        except ValueError:
            messagebox.showerror("Dato no valido", "Escriba los minutos como numeros enteros", parent=self.ventana_config)
            return

        try:
            self.configuracion.establecer_tiempos(estudio, descanso)
            self.gestor.guardar_configuracion(estudio, descanso)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("Dato no valido", str(error), parent=self.ventana_config)
            return

        self.ventana_config.destroy()
        if self.modo.get() == "Pomodoro" and self.sesion.hay_bloque_pausado():
            messagebox.showinfo("Configuracion", "Tiempos guardados. Se aplican desde el siguiente bloque")
        else:
            messagebox.showinfo("Configuracion", "Tiempos guardados")
        self.actualizar_pantalla()

    def abrir_edicion(self):
        id_sesion = self.sesion_seleccionada()
        if id_sesion is None:
            return
        sesion = self.historial.buscar_sesion(id_sesion)
        self.id_editando = id_sesion

        self.ventana_edicion = self.nueva_ventana(f"Editar sesion #{id_sesion}", "340x260")
        marco = tk.Frame(self.ventana_edicion, padx=20, pady=15)
        marco.pack()

        tk.Label(marco, text=f"{sesion['tipo']} de {sesion['duracion']} min",
                 font=("Arial", 11, "bold")).grid(row=0, column=0, columnspan=2)
        tk.Label(marco, text=f"{sesion['fecha']} a las {sesion['hora']}", fg="gray").grid(row=1, column=0,
                                                                                          columnspan=2, pady=(0, 10))

        tk.Label(marco, text="Materia:").grid(row=2, column=0, sticky="w")
        nombres = ["-"]
        for materia in self.materias:
            nombres.append(materia.consultar_nombre())
        self.materia_edicion = tk.StringVar(value=sesion["materia"])
        ttk.Combobox(marco, textvariable=self.materia_edicion, values=nombres, state="readonly",
                     width=20).grid(row=2, column=1, pady=4)

        tk.Label(marco, text="Nota:").grid(row=3, column=0, sticky="w")
        self.entrada_nota = tk.Entry(marco, width=23)
        self.entrada_nota.insert(0, sesion["nota"])
        self.entrada_nota.grid(row=3, column=1, pady=4)

        self.completada_edicion = tk.BooleanVar(value=sesion["completada"])
        tk.Checkbutton(marco, text="Sesion completa", variable=self.completada_edicion).grid(row=4, column=0,
                                                                                            columnspan=2, pady=4)

        tk.Button(marco, text="Guardar cambios", width=15, command=self.guardar_edicion).grid(row=5, column=0,
                                                                                            columnspan=2, pady=10)

    def guardar_edicion(self):
        nota = self.entrada_nota.get().strip()
        try:
            sesion = self.historial.actualizar_sesion(self.id_editando, self.materia_edicion.get(), nota,
                                                      self.completada_edicion.get())
            self.gestor.actualizar_sesion(sesion)
        except (ValueError, PermissionError) as error:
            messagebox.showerror("No se pudo guardar", str(error), parent=self.ventana_edicion)
            return

        self.tabla.item(str(self.id_editando), values=self.valores_de_sesion(sesion))
        self.ventana_edicion.destroy()
        self.actualizar_total()
        self.actualizar_pantalla()

    def abrir_estadisticas(self):
        ventana_est = self.nueva_ventana("Estadisticas", None)
        marco = tk.Frame(ventana_est, padx=20, pady=15)
        marco.pack(fill="both")

        resumen = self.estadisticas.resumen_general()
        tk.Label(marco, text="Resumen general", font=("Arial", 12, "bold")).grid(row=0, column=0, columnspan=5,
                                                                                sticky="w")
        datos = [
            ("Sesiones guardadas:", resumen["sesiones"]),
            ("Minutos de estudio:", resumen["minutos_estudio"]),
            ("Minutos de descanso:", resumen["minutos_descanso"]),
            ("Pomodoros completos:", resumen["pomodoros"]),
            ("Materia mas estudiada:", resumen["materia_top"]),
        ]
        fila = 1
        for texto, valor in datos:
            tk.Label(marco, text=texto).grid(row=fila, column=0, columnspan=2, sticky="w")
            tk.Label(marco, text=str(valor), font=("Arial", 10, "bold")).grid(row=fila, column=2, columnspan=2,
                                                                             sticky="w")
            fila += 1

        tk.Label(marco, text="Hoy por materia (meta diaria)", font=("Arial", 12, "bold")).grid(row=fila, column=0,
                                                                                            columnspan=5, sticky="w",
                                                                                            pady=(15, 5))
        fila += 1
        for i, titulo in enumerate(["Materia", "Hoy", "Meta", "Avance"]):
            tk.Label(marco, text=titulo, fg="gray").grid(row=fila, column=i, sticky="w", padx=(0, 15))
        fila += 1

        hoy = self.estadisticas.minutos_por_materia(solo_hoy=True)
        for materia in self.materias:
            minutos = hoy.get(materia.consultar_nombre(), 0)
            tk.Label(marco, text=materia.consultar_nombre()).grid(row=fila, column=0, sticky="w")
            tk.Label(marco, text=f"{minutos} min").grid(row=fila, column=1, sticky="w")
            tk.Label(marco, text=f"{materia.consultar_meta()} min").grid(row=fila, column=2, sticky="w")
            # aqui tambien se usa la Progressbar para ver el avance de la meta
            avance = materia.porcentaje_meta(minutos)
            barra = ttk.Progressbar(marco, length=90, mode="determinate", maximum=100)
            barra["value"] = avance
            barra.grid(row=fila, column=3, sticky="w", pady=2)
            tk.Label(marco, text=f"{avance} %").grid(row=fila, column=4, sticky="w")
            fila += 1

        tk.Button(marco, text="Cerrar", width=10, command=ventana_est.destroy).grid(row=fila, column=0, columnspan=5,
                                                                                   pady=15)

    # ------------------------------------------------------------------
    # temporizador
    # ------------------------------------------------------------------

    def obtener_medidor(self):
        # polimorfismo: puede ser un Temporizador o un Cronometro,
        # los dos se manejan igual con avanzar_segundo()
        if self.modo.get() == "Pomodoro":
            return self.sesion.preparar_bloque()
        if self.medidor is None:
            self.medidor = Cronometro(120 * 60)  # el cronometro libre llega maximo a 2 horas
        return self.medidor

    def iniciar_pausar(self):
        if self.en_marcha:
            self.pausar()
            return

        try:
            self.sesion.cambiar_materia(self.materia.get())
        except ValueError as error:
            messagebox.showerror("Falta la materia", str(error))
            return

        self.medidor = self.obtener_medidor()
        self.en_marcha = True
        self.boton_iniciar.config(text="Pausar")
        self.luz_automatica()
        self.sincronizar_wokwi(forzar=True)
        self.id_after = self.ventana.after(self.configuracion.consultar_espera_ms(), self.contar)

    def contar(self):
        # se llama solita cada segundo (o mas rapido en modo demo)
        if not self.en_marcha:
            return
        termino = self.medidor.avanzar_segundo()
        self.actualizar_pantalla()
        if termino:
            self.finalizar_bloque()
        else:
            self.id_after = self.ventana.after(self.configuracion.consultar_espera_ms(), self.contar)

    def pausar(self):
        self.en_marcha = False
        if self.id_after is not None:
            self.ventana.after_cancel(self.id_after)
            self.id_after = None
        self.boton_iniciar.config(text="Continuar")
        self.luz_automatica()
        self.sincronizar_wokwi(forzar=True)

    def detener(self):
        self.pausar()
        self.boton_iniciar.config(text="Iniciar")

    def avisar(self, titulo, mensaje):
        if self.sonido.get():
            self.ventana.bell()
        messagebox.showinfo(titulo, mensaje)

    def finalizar_bloque(self):
        self.detener()
        if self.sincronizar.get():
            # el buzzer de Wokwi avisa que se acabo el bloque
            self.enviar_a_wokwi(self.conexion.sonar_alarma if self.conexion else None, 3, mostrar_error=False)
        if self.modo.get() == "Pomodoro":
            sesion = self.sesion.terminar_bloque()
            self.guardar_en_excel(sesion)
            self.actualizar_pantalla()
            self.avisar("Bloque terminado", f"Termino el bloque de {sesion['tipo']}.\n"
                                            f"Sigue: {self.sesion.consultar_estado_actual()}")
        else:
            self.terminar_libre()
            self.avisar("Cronometro", "Se llego al limite de 2 horas del cronometro")

    def terminar_libre(self):
        minutos = self.medidor.consultar_tiempo_transcurrido() // 60
        if minutos > 0:
            sesion = self.historial.registrar_sesion("Libre", minutos, True, self.materia.get())
            self.guardar_en_excel(sesion)
        else:
            messagebox.showinfo("Cronometro", "No alcanzo ni un minuto, no se guarda")
        self.medidor = None
        self.actualizar_pantalla()

    def saltar(self):
        if self.modo.get() == "Libre":
            if self.medidor is None:
                return
            self.detener()
            self.terminar_libre()
            return

        self.detener()
        sesion = self.sesion.saltar_bloque()
        if sesion is not None:
            self.guardar_en_excel(sesion)
        self.actualizar_pantalla()

    def reiniciar(self):
        self.detener()
        if self.modo.get() == "Pomodoro":
            self.sesion.reiniciar_bloque()
        else:
            self.medidor = None
        self.actualizar_pantalla()

    def cambiar_modo(self):
        if self.en_marcha:
            messagebox.showwarning("Modo", "Pause o reinicie el bloque antes de cambiar de modo")
            if self.modo.get() == "Pomodoro":
                self.modo.set("Libre")
            else:
                self.modo.set("Pomodoro")
            return
        self.medidor = None
        self.boton_iniciar.config(text="Iniciar")
        if self.modo.get() == "Libre":
            self.boton_saltar.config(text="Terminar")
        else:
            self.boton_saltar.config(text="Saltar")
        self.actualizar_pantalla()

    def cambiar_demo(self):
        self.configuracion.establecer_modo_demo(self.modo_demo.get())

    def actualizar_pantalla(self):
        if self.modo.get() == "Pomodoro":
            estado = self.sesion.consultar_estado_actual()
            if self.sesion.hay_bloque_pausado():
                bloque = self.sesion.preparar_bloque()
                tiempo = bloque.tiempo_en_pantalla()
                avance = bloque.porcentaje_avance()
            else:
                tiempo = self.sesion.crear_bloque().tiempo_en_pantalla()
                avance = 0
            color = InterfazPomodoro.colores[estado]
            texto_avance = f"{int(avance)} % del bloque"
        else:
            estado = "Cronometro libre"
            if self.medidor is None:
                tiempo = "00:00"
                avance = 0
            else:
                tiempo = self.medidor.tiempo_en_pantalla()
                avance = self.medidor.porcentaje_avance()
            color = InterfazPomodoro.colores["Libre"]
            texto_avance = f"{int(avance)} % del limite de 2 horas"

        self.etiqueta_estado.config(text=estado, fg=color)
        self.etiqueta_reloj.config(text=tiempo, fg=color)
        self.barra_progreso["value"] = avance
        self.etiqueta_progreso.config(text=texto_avance)
        self.etiqueta_info.config(text=f"Materia: {self.materia.get()}   |   "
                                       f"Pomodoros hoy: {self.estadisticas.pomodoros_de_hoy()}   |   "
                                       f"Estudio hoy: {self.estadisticas.minutos_de_hoy()} min")
        self.sincronizar_wokwi()

    # ------------------------------------------------------------------
    # PARCIAL FINAL: reloj fisico en Wokwi (MQTT)
    # ------------------------------------------------------------------

    def iniciar_conexion(self):
        if self.conexion is None:
            self.etiqueta_mqtt.config(text="MQTT: sin conexion", fg="gray")
            return
        self.conexion.configurar_avisos(self.aviso_mqtt)
        self.conexion.conectar()
        self.revisar_avisos()

    def aviso_mqtt(self, tipo, texto):
        # esto llega desde el hilo de MQTT, no desde la ventana. tkinter no se debe tocar
        # desde otro hilo, entonces el aviso se guarda en una cola y la ventana lo saca despues
        self.avisos.put((tipo, texto))

    def revisar_avisos(self):
        # cada 200 ms la ventana revisa si llego algo de Wokwi (con .after, como el reloj)
        while not self.avisos.empty():
            tipo, texto = self.avisos.get()
            self.mostrar_aviso_mqtt(tipo, texto)
        self.ventana.after(200, self.revisar_avisos)

    def mostrar_aviso_mqtt(self, tipo, texto):
        if tipo == "conexion":
            if self.conexion.consultar_conectado():
                self.etiqueta_mqtt.config(text="MQTT: conectado", fg="#27ae60")
                self.sincronizar_wokwi(forzar=True)
            else:
                self.etiqueta_mqtt.config(text="MQTT: " + texto, fg="#c0392b")
        else:
            self.etiqueta_respuesta.config(text="Respuesta del reloj: " + texto, fg="black")

    def enviar_a_wokwi(self, accion, *datos, mostrar_error=True):
        # devuelve True si el comando salio para el broker
        if accion is None:
            if mostrar_error:
                messagebox.showwarning("Reloj fisico", "El programa se abrio sin la conexion con Wokwi")
            return False
        try:
            accion(*datos)
            return True
        except ConnectionError as error:
            if mostrar_error:
                messagebox.showwarning("Reloj fisico", f"{error}.\nRevise el internet y que la simulacion "
                                                       "de Wokwi este corriendo")
        except ValueError as error:
            if mostrar_error:
                messagebox.showerror("Dato no valido", str(error))
        return False

    def cambiar_luz_wokwi(self):
        nueva = not self.luz_encendida
        if nueva:
            modo = "ESTUDIO"
        else:
            modo = "OFF"
        if self.enviar_a_wokwi(self.conexion.cambiar_luz if self.conexion else None, modo):
            self.mostrar_luz(nueva)

    def mostrar_luz(self, encendida):
        self.luz_encendida = encendida
        if encendida:
            self.boton_luz.config(text="Luz no molestar: ON", fg="#c0392b")
        else:
            self.boton_luz.config(text="Luz no molestar: OFF", fg="black")

    def luz_automatica(self):
        # mientras se estudia: rojo (no molestar); en descanso: verde; en pausa: apagada
        if self.conexion is None or not self.sincronizar.get():
            return
        if not self.en_marcha:
            modo = "OFF"
        elif self.modo.get() == "Pomodoro" and self.sesion.consultar_estado_actual() != "Estudio":
            modo = "DESCANSO"
        else:
            modo = "ESTUDIO"
        if self.enviar_a_wokwi(self.conexion.cambiar_luz, modo, mostrar_error=False):
            self.mostrar_luz(modo == "ESTUDIO")

    def probar_alarma_wokwi(self):
        self.enviar_a_wokwi(self.conexion.sonar_alarma if self.conexion else None, 3)

    def enviar_mensaje_wokwi(self):
        if self.enviar_a_wokwi(self.conexion.enviar_mensaje if self.conexion else None,
                               self.entrada_mensaje.get()):
            self.entrada_mensaje.delete(0, tk.END)

    def cambio_sincronizar(self):
        if self.sincronizar.get():
            self.luz_automatica()
            self.sincronizar_wokwi(forzar=True)

    def sincronizar_wokwi(self, forzar=False):
        # manda el reloj a la pantalla OLED, maximo una vez por segundo (en modo demo el reloj
        # cambia 60 veces por segundo y no tiene sentido llenar el broker de mensajes)
        if self.conexion is None or not self.sincronizar.get() or not self.conexion.consultar_conectado():
            return
        datos = (self.etiqueta_estado.cget("text"), self.etiqueta_reloj.cget("text"), self.materia.get(),
                 self.en_marcha)
        ahora = time.monotonic()
        if not forzar and (datos == self.ultimo_reloj or ahora - self.ultimo_envio < 1):
            return
        if self.enviar_a_wokwi(self.conexion.mostrar_reloj, *datos, mostrar_error=False):
            self.ultimo_reloj = datos
            self.ultimo_envio = ahora
