"""iECG Agent Local — interfaz Tkinter de simulación administrativa."""
from concurrent.futures import ThreadPoolExecutor
import json
import tkinter as tk
from tkinter import ttk, messagebox

from src.ui_iecg import PRESETS, TEMAS, ServicioUI, entrada_formulario, puede_decidir

BG = "#eef2f7"
NAVY = "#142c43"
INK = "#172b40"
MUTED = "#52677b"
ACCENT = "#087e89"

class Aplicacion:
    def __init__(self, root):
        self.root = root
        self.servicio = ServicioUI()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="iecg")
        self.futuro = None
        self.resultado = {}
        self.controles = []
        self.preset = tk.StringVar(value="Alta administrativa")
        self.dispositivo = tk.StringVar(value="1045")
        self.usuarios = tk.StringVar(value="2")
        self.longitud = tk.StringVar(value="12")
        self.red = tk.BooleanVar(value=True)
        self.tema = tk.StringVar(value="Sin tema externo")
        self.autorizacion = tk.BooleanVar(value=False)
        self.hilo = tk.StringVar()
        self.estado = tk.StringVar(value="LISTO PARA RECIBIR SOLICITUD")
        self.resumen = tk.StringVar(value="Selecciona un escenario o captura una solicitud sintética.")
        self.status = tk.StringVar(value="Listo · inferencia local · servicios externos desactivados")
        root.title("BIOMEDIXT | iECG Agent Local — Simulación administrativa")
        root.minsize(940, 700)
        root.geometry("1120x750")
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.estilo()
        self.construir()
        self.cargar_preset()
        self.actualizar_controles()

    def estilo(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", font=("Segoe UI", 10))
        s.configure("TFrame", background=BG)
        s.configure("TLabel", background=BG, foreground=INK)
        s.configure("TCheckbutton", background=BG, foreground=INK)
        s.configure("TLabelframe", background=BG, bordercolor="#c4cfdb")
        s.configure("TLabelframe.Label", background=BG, foreground=INK, font=("Segoe UI", 10, "bold"))
        s.configure("TButton", padding=(10, 7))
        s.configure("Accent.TButton", background=ACCENT, foreground="white", font=("Segoe UI", 10, "bold"))
        s.map("Accent.TButton", background=[("disabled", "#a0b9be"), ("active", "#066671")])
        s.configure("Heading.TLabel", font=("Segoe UI", 15, "bold"), foreground=NAVY)
        s.configure("Muted.TLabel", foreground=MUTED)
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", padding=(14, 8))
        s.map("TNotebook.Tab", background=[("selected", "white")], foreground=[("selected", ACCENT)])

    def boton(self, padre, texto, funcion, estilo=None, **pack):
        b = ttk.Button(padre, text=texto, command=funcion, **({"style": estilo} if estilo else {}))
        b.pack(**pack)
        self.controles.append((b, "normal"))
        return b

    def campo(self, padre, etiqueta, variable, fila, ancho=20):
        ttk.Label(padre, text=etiqueta).grid(row=fila, column=0, sticky="w", pady=(4, 4))
        e = ttk.Entry(padre, textvariable=variable, width=ancho)
        e.grid(row=fila, column=1, sticky="ew", pady=4, padx=(8, 0))
        self.controles.append((e, "normal"))

    def panel_json(self, padre):
        f = ttk.Frame(padre)
        f.pack(fill="both", expand=True)
        t = tk.Text(f, wrap="word", font=("Consolas", 10), bg="white", fg=INK,
                    insertbackground=INK, relief="flat", padx=12, pady=12, state="disabled")
        scroll = ttk.Scrollbar(f, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return t

    def construir(self):
        cab = tk.Frame(self.root, bg=NAVY, padx=22, pady=14)
        cab.pack(fill="x")
        tk.Label(cab, text="BIOMEDIXT  /  iECG Agent Local", fg="white", bg=NAVY,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(cab, text="CPFIA Intel  ·  Etapa 3.7.1  ·  PILOTO ADMINISTRATIVO SIMULADO",
                 fg="#b8d9df", bg=NAVY, font=("Segoe UI", 10)).pack(anchor="w")

        cuerpo = ttk.Frame(self.root, padding=(16, 12))
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=0, minsize=340)
        cuerpo.columnconfigure(1, weight=1)
        cuerpo.rowconfigure(0, weight=1)

        izquierda = ttk.Frame(cuerpo, padding=(0, 0, 14, 0))
        izquierda.grid(row=0, column=0, sticky="nsew")
        ttk.Label(izquierda, text="Nueva solicitud", style="Heading.TLabel").pack(anchor="w", pady=(0, 7))
        f = ttk.LabelFrame(izquierda, text="Datos de demostración", padding=10)
        f.pack(fill="x")
        f.columnconfigure(1, weight=1)
        ttk.Label(f, text="Escenario").grid(row=0, column=0, sticky="w")
        cb = ttk.Combobox(f, textvariable=self.preset, values=list(PRESETS), state="readonly", width=22)
        cb.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        cb.bind("<<ComboboxSelected>>", self.cargar_preset)
        self.controles.append((cb, "readonly"))
        self.campo(f, "ID sintético", self.dispositivo, 1)
        self.campo(f, "Número de perfiles", self.usuarios, 2)
        self.campo(f, "Longitud de clave", self.longitud, 3)
        chk = ttk.Checkbutton(f, text="Red configurada (declarada)", variable=self.red)
        chk.grid(row=4, column=0, columnspan=2, sticky="w", pady=(5, 0))
        self.controles.append((chk, "normal"))
        ttk.Label(izquierda, text="Descripción sintética (máx. 240 caracteres)").pack(anchor="w", pady=(10, 4))
        self.comentario = tk.Text(izquierda, height=4, width=38, wrap="word",
                                  font=("Segoe UI", 10), bg="white", fg=INK,
                                  relief="solid", bd=1, padx=7, pady=6)
        self.comentario.pack(fill="x")
        self.controles.append((self.comentario, "normal"))
        ttk.Label(izquierda, text="No introduzcas contraseñas ni datos clínicos/personales.",
                  style="Muted.TLabel", wraplength=315).pack(anchor="w", pady=(4, 7))
        ttk.Label(izquierda, text="Tema de soporte público").pack(anchor="w")
        tc = ttk.Combobox(izquierda, textvariable=self.tema, values=list(TEMAS), state="readonly")
        tc.pack(fill="x", pady=(3, 4))
        tc.bind("<<ComboboxSelected>>", lambda _: self.autorizacion.set(False))
        self.controles.append((tc, "readonly"))
        permiso = ttk.Checkbutton(izquierda, text="Autorizar servicios externos para esta solicitud", variable=self.autorizacion)
        permiso.pack(anchor="w", pady=(3, 8))
        self.controles.append((permiso, "normal"))
        self.boton(izquierda, "Procesar solicitud", self.procesar, "Accent.TButton", fill="x")
        ttk.Label(izquierda, text="No activa equipos reales. Solo registra resultados simulados.",
                  style="Muted.TLabel", wraplength=315).pack(anchor="w", pady=(7, 0))

        derecha = ttk.Frame(cuerpo)
        derecha.grid(row=0, column=1, sticky="nsew")
        ttk.Label(derecha, text="Resultado y trazabilidad", style="Heading.TLabel").pack(anchor="w", pady=(0, 7))
        tarjeta = tk.Frame(derecha, bg="white", padx=12, pady=10, highlightbackground="#c4cfdb", highlightthickness=1)
        tarjeta.pack(fill="x")
        tk.Label(tarjeta, textvariable=self.estado, bg="white", fg=ACCENT, anchor="w",
                 font=("Segoe UI", 12, "bold"), wraplength=470, justify="left").pack(fill="x")
        tk.Label(tarjeta, textvariable=self.resumen, bg="white", fg=INK, anchor="w", justify="left",
                 wraplength=480, font=("Segoe UI", 10)).pack(fill="x", pady=(4, 0))
        h = ttk.Frame(derecha)
        h.pack(fill="x", pady=(9, 5))
        ttk.Label(h, text="Hilo").pack(side="left", padx=(0, 6))
        he = ttk.Entry(h, textvariable=self.hilo, width=35)
        he.pack(side="left", fill="x", expand=True)
        self.controles.append((he, "normal"))
        self.boton(h, "Recuperar", self.recuperar, side="left", padx=(6, 0))
        fila = ttk.Frame(derecha)
        fila.pack(fill="x", pady=(0, 8))
        self.aprobar_btn = ttk.Button(fila, text="Aprobar (simulado)", command=lambda: self.decidir("APROBAR"))
        self.rechazar_btn = ttk.Button(fila, text="Rechazar (simulado)", command=lambda: self.decidir("RECHAZAR"))
        self.aprobar_btn.pack(side="left", padx=(0, 6))
        self.rechazar_btn.pack(side="left")
        self.boton(fila, "Consultar Store por ID", self.consultar_store, side="right")
        self.tabs = ttk.Notebook(derecha)
        self.tabs.pack(fill="both", expand=True)
        self.paginas = {}
        self.textos = {}
        for nombre in ("Resultado", "Historial", "Store"):
            p = ttk.Frame(self.tabs, padding=4)
            self.tabs.add(p, text=nombre)
            self.paginas[nombre] = p
            self.textos[nombre] = self.panel_json(p)
        self.escribir("Resultado", "Aquí aparecerá el resultado estructurado del agente.")
        self.escribir("Historial", "Recupera un hilo para consultar sus checkpoints sin volver a ejecutar el modelo.")
        self.escribir("Store", "Consulta el historial operativo del ID indicado en el formulario.")
        pie = ttk.Frame(self.root, padding=(16, 7))
        pie.pack(fill="x")
        self.progreso = ttk.Progressbar(pie, mode="indeterminate", length=90)
        self.progreso.pack(side="right")
        ttk.Label(pie, textvariable=self.status, style="Muted.TLabel").pack(side="left")

    def cargar_preset(self, _=None):
        usuarios, clave, texto, tema = PRESETS[self.preset.get()]
        self.dispositivo.set("1045")
        self.usuarios.set(str(usuarios))
        self.longitud.set(str(clave))
        self.red.set(True)
        self.tema.set(tema)
        self.autorizacion.set(False)
        self.comentario.delete("1.0", "end")
        self.comentario.insert("1.0", texto)

    def escribir(self, pagina, datos):
        t = self.textos[pagina]
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", datos if isinstance(datos, str) else json.dumps(datos, ensure_ascii=False, indent=2))
        t.configure(state="disabled")

    def actualizar_controles(self):
        ocupado = self.futuro is not None
        for control, estado in self.controles:
            control.configure(state="disabled" if ocupado else estado)
        habilitado = not ocupado and puede_decidir(self.resultado)
        self.aprobar_btn.configure(state="normal" if habilitado else "disabled")
        self.rechazar_btn.configure(state="normal" if habilitado else "disabled")

    def ejecutar(self, accion, funcion, *args):
        if self.futuro is not None:
            return
        self.status.set("En ejecución: " + accion + " · espera a que termine")
        self.progreso.start(12)
        self.futuro = self.executor.submit(funcion, *args)
        self.actualizar_controles()
        self.root.after(80, lambda: self.comprobar(accion))

    def comprobar(self, accion):
        if not self.futuro.done():
            self.root.after(80, lambda: self.comprobar(accion))
            return
        try:
            resultado = self.futuro.result()
            if accion == "Store":
                self.escribir("Store", resultado)
                self.tabs.select(self.paginas["Store"])
                self.status.set("Consulta Store finalizada · sin inferencia")
            else:
                self.mostrar_resultado(resultado)
                self.status.set("Operación finalizada" + (" · aviso: evidencia no escrita" if resultado.get("aviso_evidencia") else ""))
        except Exception:
            # No volcar excepciones o entradas libres; conservar hilo visible para recuperación.
            self.resultado = {}
            self.estado.set("OPERACIÓN NO VERIFICADA")
            self.resumen.set("Consulta el hilo guardado antes de repetir una decisión. Verifica las bases y el entorno.")
            self.status.set("Error: no se confirmó la operación. No hay autorización real.")
            messagebox.showwarning("Operación no verificada",
                                   "No se pudo confirmar la operación. Si existe un hilo, recupéralo antes de repetirla.",
                                   parent=self.root)
        finally:
            self.futuro = None
            self.progreso.stop()
            self.actualizar_controles()

    def mostrar_resultado(self, r):
        self.resultado = r
        if r.get("thread_id"):
            self.hilo.set(r["thread_id"])
        self.estado.set(r.get("estado", "ESTADO_NO_DISPONIBLE"))
        herramientas = len(r.get("herramientas_llamadas", []))
        self.resumen.set(f"Categoría: {r.get('categoria', 'NO APLICA')}  |  Herramientas: {herramientas}\n"
                         f"Checkpoints: {r.get('checkpoints_guardados', 0)}  |  Alta real: NO  |  "
                         f"Servicios: {r.get('estado_servicios_externos', 'NO_APLICA')}")
        detalles = {k: v for k, v in r.items() if k != "historial"}
        self.escribir("Resultado", detalles)
        self.escribir("Historial", r["historial"] if "historial" in r else "Pulsa Recuperar para ver los checkpoints del hilo.")
        self.tabs.select(self.paginas["Historial" if "historial" in r else "Resultado"])

    def procesar(self):
        if puede_decidir(self.resultado):
            if not messagebox.askyesno("Solicitud pendiente", "El hilo actual seguirá pendiente. Puedes recuperarlo por su ID. ¿Crear otro hilo?", parent=self.root):
                return
        entrada = entrada_formulario(self.dispositivo.get(), self.usuarios.get(), self.red.get(),
                                     self.longitud.get(), self.comentario.get("1.0", "end-1c"), self.tema.get())
        permiso = self.autorizacion.get()
        self.autorizacion.set(False)  # autorización de un solo uso
        self.resultado = {}
        self.hilo.set("")
        self.escribir("Historial", "Pendiente de consultar un hilo.")
        self.ejecutar("procesar solicitud", self.servicio.procesar, entrada, permiso)

    def recuperar(self):
        hilo = self.hilo.get().strip()
        self.resultado = {}
        self.ejecutar("recuperar memoria", self.servicio.recuperar, hilo)

    def consultar_store(self):
        self.ejecutar("Store", self.servicio.consultar_store, self.dispositivo.get())

    def decidir(self, decision):
        if not puede_decidir(self.resultado):
            return
        hilo = self.resultado["thread_id"]
        dispositivo = self.resultado["id_dispositivo"]
        if self.hilo.get().strip() != hilo:
            messagebox.showwarning("Hilo distinto", "Recupera el hilo escrito antes de registrar una decisión.", parent=self.root)
            return
        if messagebox.askyesno("Decisión humana simulada",
                               f"{decision} el trámite simulado del ID {dispositivo}?\nHilo: {hilo}\nNo activa ningún equipo real.",
                               parent=self.root):
            self.resultado = {}
            self.ejecutar("decisión humana simulada", self.servicio.decidir, hilo, decision)

    def cerrar(self):
        if self.futuro is not None:
            messagebox.showinfo("Operación en curso", "Espera a que finalice la ejecución antes de cerrar.", parent=self.root)
            return
        self.executor.shutdown(wait=True)
        self.root.destroy()

def main():
    root = tk.Tk()
    Aplicacion(root)
    root.mainloop()

if __name__ == "__main__":
    main()
