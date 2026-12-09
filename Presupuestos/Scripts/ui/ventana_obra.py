"""ventana_obra.py"""
import tkinter as tk

from tkinter import ttk, messagebox
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.obra import Obra, CARPETA_DATA, CARPETA_PRECIOS, cargar_maestro_desde_db
from core.maestro import cargar_precios, igualar_precios, SUMAR_EN_MATERIALES
from ui.tab_ejecucion import TabEjecucion


class _PreciosFila:
    """Precio unitario manual guardado dentro de cada ítem ("precio_manual"),
    para que viaje con la tarea al insertar, borrar o reordenar filas.
    Se accede por índice de fila, igual que el viejo dict por posición."""
    def __init__(self, get_items):
        self._get_items = get_items
    def _it(self, idx):
        items = self._get_items()
        if 0 <= idx < len(items) and not items[idx].get("es_rubro"):
            return items[idx]
        return None
    def get(self, idx, default=None):
        it = self._it(idx)
        v = it.get("precio_manual") if it else None
        return v if v else default
    def __contains__(self, idx):
        return self.get(idx) is not None
    def __setitem__(self, idx, valor):
        it = self._it(idx)
        if it is not None:
            it["precio_manual"] = valor
    def pop(self, idx, default=None):
        it = self._it(idx)
        if it is None or not it.get("precio_manual"):
            return default
        return it.pop("precio_manual")

COLOR_HDR   = "#1a3a5c"
COLOR_SEC   = "#2a6099"
COLOR_VERDE = "#1d7a4a"
COLOR_ROJO  = "#b03030"
COLOR_BG    = "#f5f5f5"
FUENTE      = ("Segoe UI", 10)
FUENTE_B    = ("Segoe UI", 10, "bold")
FUENTE_S    = ("Segoe UI", 9)


class VentanaObra(tk.Toplevel):
    def __init__(self, parent, obra: Obra):
        super().__init__(parent)
        self.obra = obra
        # Etapa abierta como obra (core/obra_etapa.py): sin pestaña Ejecución,
        # se guarda en etapaNN.json.
        self.es_etapa = getattr(obra, "es_etapa", False)
        self.title(f"Obra {obra.titulo}")
        self.geometry("1020x660")
        self.minsize(820, 480)
        try:
            self.maestro = cargar_maestro_desde_db(obra.carpeta_data)
        except FileNotFoundError as e:
            messagebox.showerror("Error", str(e), parent=self)
            self.destroy()
            return
        self._precios = igualar_precios(dict(getattr(obra, "precios", {}) or {}))
        # Migración: precios manuales viejos guardados por posición de fila
        raw_pt = getattr(obra, "precios_tarea", {}) or {}
        items_mig = getattr(obra, "items_presupuesto", []) or []
        for k, v in raw_pt.items():
            try:
                i = int(k)
            except (TypeError, ValueError):
                continue
            if v and 0 <= i < len(items_mig) and not items_mig[i].get("es_rubro"):
                items_mig[i].setdefault("precio_manual", v)
        obra.precios_tarea = {}
        self._precios_tarea = _PreciosFila(
            lambda: getattr(self.obra, "items_presupuesto", []))
        self._nombre_precios = getattr(obra, "archivo_precios", "") or ""
        # Archivo de precios vinculado a la obra (se busca en <obra>/Precios)
        self._ruta_precios = None
        if self._nombre_precios:
            cand = obra.carpeta_precios / self._nombre_precios
            if cand.exists():
                self._ruta_precios = cand
        self._build_ui()
        if self.es_etapa and getattr(obra, "diferencias_precio", None):
            self.after(200, self._avisar_precios_distintos)
    def _texto_titulo(self) -> str:
        """Encabezado: en una etapa, solo su nombre (sin obra ni ubicación)."""
        if self.es_etapa:
            return f"  {self.obra.nombre_etapa}"
        return f"  Obra {self.obra.titulo}"
    def _build_ui(self):
        hdr = tk.Frame(self, bg=COLOR_HDR, height=50)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        self.lbl_titulo = tk.Label(hdr, text=self._texto_titulo(),
                 bg=COLOR_HDR, fg="white", font=("Segoe UI", 13, "bold"))
        self.lbl_titulo.pack(side="left", padx=12)
        if self.obra.ubicacion and not self.es_etapa:
            tk.Label(hdr, text=f"  |  {self.obra.ubicacion}",
                     bg=COLOR_HDR, fg="#aaccee", font=("Segoe UI", 11)
                     ).pack(side="left")
        # ── Barra de tabs personalizada ──────────────────────────────
        self._build_custom_tabbar()
        # Frame contenedor de tabs (reemplaza ttk.Notebook — sin barra nativa)
        self._nb_cont = tk.Frame(self, bg=COLOR_BG)
        self._nb_cont.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.tab_rubros  = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_tareas  = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_ins     = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_ppto    = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_rpt_ins = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_rpt_mat = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_rpt_mdo = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_rpt_det = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_ejec    = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self.tab_ppto_mdo = tk.Frame(self._nb_cont, bg=COLOR_BG)
        self._tab_frames = [
            self.tab_rubros, self.tab_tareas, self.tab_ins, self.tab_ppto,
            self.tab_rpt_ins, self.tab_rpt_mat, self.tab_rpt_mdo, self.tab_rpt_det,
            self.tab_ejec, self.tab_ppto_mdo,
        ]
        # Mostrar tab inicial (Rubros)
        self.tab_rubros.place(relx=0, rely=0, relwidth=1, relheight=1)
        self._build_rubros()
        self._build_tareas()
        self._build_ins()
        self._build_presupuesto()
        self._build_rpt_insumos()
        self._build_rpt_materiales()
        self._build_rpt_mdo()
        self._build_rpt_detalle()
        self._build_ppto_mdo()
        self._ejecucion = None if self.es_etapa else TabEjecucion(self.tab_ejec, self)
        bar = tk.Frame(self, bg="#e0e0e0", pady=6)
        bar.pack(fill="x")
        tk.Button(bar, text="Guardar etapa" if self.es_etapa else "Guardar obra",
                  bg=COLOR_VERDE, fg="white",
                  font=FUENTE_B, relief="flat", padx=14, pady=5,
                  cursor="hand2", command=self._guardar
                  ).pack(side="right", padx=12)
        if self.es_etapa:
            tk.Button(bar, text="Detalle de etapa…", bg=COLOR_SEC, fg="white",
                      font=FUENTE_B, relief="flat", padx=14, pady=5,
                      cursor="hand2", command=self._detalle_etapa
                      ).pack(side="right", padx=4)
            tk.Button(bar, text="Actualizar incidencias", bg="#555", fg="white",
                      font=FUENTE_S, relief="flat", padx=10, pady=5,
                      cursor="hand2", command=self._actualizar_incid_etapa
                      ).pack(side="right", padx=4)
            # Nombre de la etapa: se guarda con «Guardar etapa»
            tk.Label(bar, text="Nombre:", bg="#e0e0e0", font=FUENTE_B
                     ).pack(side="left", padx=(12, 2))
            self._nom_etapa_ini = self.obra.etapa.get("nombre", "") or ""
            self.var_nom_etapa = tk.StringVar(value=self._nom_etapa_ini)
            ttk.Entry(bar, textvariable=self.var_nom_etapa, width=40, font=FUENTE
                      ).pack(side="left")
        self.lbl_st = tk.Label(bar, text="", bg="#e0e0e0",
                               fg="#444", font=FUENTE_S, anchor="w")
        self.lbl_st.pack(side="left", padx=12)
    def _build_rubros(self):
        f = self.tab_rubros
        hdr = tk.Frame(f, bg=COLOR_HDR, height=36)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="Seleccioná los Rubros a presupuestar",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).place(relx=0.5, rely=0.5, anchor="center")
        outer = tk.Frame(f, bg=COLOR_BG)
        outer.pack(fill="both", expand=True, padx=16, pady=10)
        # Panel izquierdo: dos columnas de rubros
        frm_rubros = tk.Frame(outer, bg=COLOR_BG)
        frm_rubros.grid(row=0, column=0, sticky="nsew")
        ttk.Separator(outer, orient="vertical").grid(row=0, column=1, sticky="ns", padx=10)
        # Panel derecho: referencia de modalidades de subcontrato
        frm_modal = tk.Frame(outer, bg=COLOR_BG)
        frm_modal.grid(row=0, column=2, sticky="nsew", padx=(0, 4))
        outer.grid_columnconfigure(0, weight=3)
        outer.grid_columnconfigure(2, weight=1)
        # --- Rubros ---
        rubros = self.maestro["rubros"]
        mitad  = (len(rubros) + 1) // 2
        self.vars_rubros = {}
        def _hacer_columna(parent, rubros_lista, offset):
            tk.Label(parent, text="#",      bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR,
                     width=4, anchor="e").grid(row=0, column=0, padx=(8,4),  pady=(8,2))
            tk.Label(parent, text="Rubro",  bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR,
                     anchor="w").grid(row=0, column=1, sticky="w", padx=(0,8), pady=(8,2))
            tk.Label(parent, text="Tareas", bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR,
                     width=6, anchor="e").grid(row=0, column=2, padx=(0,8), pady=(8,2))
            ttk.Separator(parent, orient="horizontal").grid(
                row=1, column=0, columnspan=3, sticky="ew", padx=4, pady=(0,4))
            for j, rubro in enumerate(rubros_lista):
                fila = j + 2
                v = tk.BooleanVar(value=self._rubro_activo(rubro))
                self.vars_rubros[rubro] = v
                n_tar = len(self.maestro["tareas"].get(rubro, []))
                tk.Label(parent, text=f"{offset+j+1:02d}", bg=COLOR_BG, font=FUENTE,
                         fg="#666", width=4, anchor="e").grid(
                    row=fila, column=0, padx=(8,4), pady=2)
                tk.Checkbutton(parent, text=rubro, variable=v,
                               bg=COLOR_BG, font=FUENTE, activebackground=COLOR_BG,
                               command=lambda r=rubro: self._on_rubro(r)
                               ).grid(row=fila, column=1, sticky="w", padx=(0,8), pady=2)
                tk.Label(parent, text=str(n_tar), bg=COLOR_BG, font=FUENTE,
                         fg="#888", width=6, anchor="e").grid(
                    row=fila, column=2, padx=(0,8), pady=2)
        col_izq = tk.Frame(frm_rubros, bg=COLOR_BG)
        col_der = tk.Frame(frm_rubros, bg=COLOR_BG)
        sep_v2  = ttk.Separator(frm_rubros, orient="vertical")
        col_izq.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sep_v2 .grid(row=0, column=1, sticky="ns",   padx=4)
        col_der.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        frm_rubros.grid_columnconfigure(0, weight=1)
        frm_rubros.grid_columnconfigure(2, weight=1)
        _hacer_columna(col_izq, rubros[:mitad],  0)
        _hacer_columna(col_der, rubros[mitad:], mitad)
        # --- Modalidades de Subcontrato ---
        tk.Label(frm_modal, text="Modalidades de Subcontrato",
                 bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR,
                 anchor="w").pack(anchor="w", pady=(8, 4))
        ttk.Separator(frm_modal, orient="horizontal").pack(fill="x", pady=(0, 8))
        def _bloque(titulo, items):
            tk.Label(frm_modal, text=titulo, bg=COLOR_BG,
                     font=("Segoe UI", 9, "bold"), fg=COLOR_SEC,
                     anchor="w").pack(anchor="w", pady=(6, 2))
            for letra, desc in items:
                fila = tk.Frame(frm_modal, bg=COLOR_BG)
                fila.pack(anchor="w", padx=4, pady=1)
                tk.Label(fila, text=f"  {letra if letra else ' '}  ",
                         bg="#e8f0f8", font=("Segoe UI", 9, "bold"),
                         fg=COLOR_HDR, width=3, relief="flat").pack(side="left")
                tk.Label(fila, text=desc, bg=COLOR_BG,
                         font=FUENTE_S, fg="#333",
                         anchor="w").pack(side="left", padx=6)
        _bloque("Rubro 3 — Estructuras Resistentes:", [
            ("",  "MdeO propia con mezcla en obra"),
            ("S", "Subcontrato MdeO con mezcla en obra"),
            ("E", "Subcontrato MdeO con H° elaborado"),
            ("X", "MdeO sin elaboración manual"),
            ("W", "MdeO propia con H° elaborado"),
            ("T", "Subcontrato TOTAL (valor manual)"),
        ])
        _bloque("Todos los demás Rubros:", [
            ("",  "MdeO propia con mezcla en obra"),
            ("S", "Subcontrato MdeO con mezcla en obra"),
            ("M", "Subc. MdeO con premezclado (albañilería)"),
            ("T", "Subcontrato TOTAL (valor manual)"),
        ])
    def _rubro_activo(self, rubro):
        return any(
            it.get("rubro_std") == rubro
            for it in getattr(self.obra, "items_presupuesto", [])
            if not it.get("es_rubro") and it.get("cod_tar")
        )
    def _on_rubro(self, rubro):
        self._actualizar_st()
    def _build_tareas(self):
        f = self.tab_tareas
        if not hasattr(self.obra, "items_presupuesto"):
            self.obra.items_presupuesto = []
        self._item_sel_idx = None
        frm_btn = tk.Frame(f, bg=COLOR_BG)
        frm_btn.pack(side="bottom", fill="x", padx=12, pady=6)
        self.lbl_sin_vinculo = tk.Label(frm_btn,
            text="", bg=COLOR_BG, fg=COLOR_ROJO, font=FUENTE_S)
        self.lbl_sin_vinculo.pack(side="left", padx=4)
        paned = tk.PanedWindow(f, orient="horizontal", bg="#cccccc",
                               sashwidth=5, sashrelief="flat")
        paned.pack(fill="both", expand=True, padx=6, pady=(6, 0))
        izq = tk.Frame(paned, bg=COLOR_BG)
        paned.add(izq, minsize=380)
        frm_iz_top = tk.Frame(izq, bg=COLOR_HDR, height=32)
        frm_iz_top.pack(fill="x")
        frm_iz_top.pack_propagate(False)
        tk.Label(frm_iz_top,
                 text="  Tareas de la etapa" if self.es_etapa else "  Presupuesto de licitación",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).pack(side="left", padx=8)
        tk.Button(frm_iz_top, text="+ Fila", bg="#2a6099", fg="white",
                  font=FUENTE_S, relief="flat", padx=6, pady=1, cursor="hand2",
                  command=self._agregar_fila
                  ).pack(side="right", padx=6, pady=3)
        tk.Button(frm_iz_top, text="+ Rubro", bg="#2a6099", fg="white",
                  font=FUENTE_S, relief="flat", padx=6, pady=1, cursor="hand2",
                  command=self._agregar_rubro
                  ).pack(side="right", padx=2, pady=3)
        if not self.es_etapa:
            tk.Button(frm_iz_top, text="Importar", bg="#2a6099", fg="white",
                      font=FUENTE_S, relief="flat", padx=6, pady=1, cursor="hand2",
                      command=self._importar_presupuesto
                      ).pack(side="right", padx=2, pady=3)
        cols_iz = ("rubro", "item", "descripcion", "unidad", "cantidad")
        self.tbl_iz = ttk.Treeview(izq, columns=cols_iz,
                                   show="headings", selectmode="extended")
        anchos_iz = {"rubro": 38, "item": 38, "descripcion": 240,
                     "unidad": 58, "cantidad": 76}
        textos_iz = {"rubro": "Rubro", "item": "Ítem",
                     "descripcion": "Descripción", "unidad": "Unidad", "cantidad": "Cantidad"}
        for c in cols_iz:
            self.tbl_iz.heading(c, text=textos_iz[c])
            self.tbl_iz.column(c, width=anchos_iz[c], minwidth=30,
                               anchor="w" if c == "descripcion" else "e" if c == "cantidad" else "center")
        scr_iz = ttk.Scrollbar(izq, orient="vertical", command=self.tbl_iz.yview)
        self.tbl_iz.configure(yscrollcommand=scr_iz.set)
        scr_iz.pack(side="right", fill="y")
        self.tbl_iz.pack(side="left", fill="both", expand=True)
        self.tbl_iz.tag_configure("sel",        background="#cce0ff")
        self.tbl_iz.tag_configure("con_precio", background="#b3e5fc")
        self.tbl_iz.tag_configure("vinculada",  background="#d4edda")
        self.tbl_iz.tag_configure("sin_vnc",    background="#fde8e8")
        self.tbl_iz.tag_configure("rubro_hdr",  background="#ddeeff",
                                  font=("Segoe UI", 10, "bold"))
        self.tbl_iz.bind("<ButtonRelease-1>", self._clic_fila_iz)
        self.tbl_iz.bind("<Double-1>",        self._doble_clic_iz)
        self.tbl_iz.bind("<Button-3>",        self._menu_der_iz)
        der = tk.Frame(paned, bg=COLOR_BG)
        paned.add(der, minsize=340)
        frm_der_top = tk.Frame(der, bg=COLOR_HDR, height=32)
        frm_der_top.pack(fill="x")
        frm_der_top.pack_propagate(False)
        tk.Label(frm_der_top, text="  Tareas Standard",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).pack(side="left", padx=8)
        frm_bus = tk.Frame(der, bg=COLOR_BG)
        frm_bus.pack(fill="x", padx=8, pady=(4, 2))
        tk.Label(frm_bus, text="Buscar:", bg=COLOR_BG, font=FUENTE_S).pack(side="left")
        self.var_bus = tk.StringVar()
        self.var_bus.trace_add("write",
            lambda *_: self._cargar_tareas() if hasattr(self, "tbl_der") else None)
        ttk.Entry(frm_bus, textvariable=self.var_bus,
                  font=FUENTE, width=22).pack(side="left", padx=4)
        tk.Button(frm_bus, text="✕", font=FUENTE_S, relief="flat",
                  bg="#ccc", padx=4, cursor="hand2",
                  command=lambda: self.var_bus.set("")
                  ).pack(side="left")
        cols_der = ("subcont", "nombre", "unidad")
        self.tbl_der = ttk.Treeview(der, columns=cols_der,
                                    show="headings", selectmode="browse")
        anchos_der = {"subcont": 38, "nombre": 300, "unidad": 58}
        textos_der = {"subcont": "Subc.", "nombre": "Tarea", "unidad": "Unidad"}
        for c in cols_der:
            self.tbl_der.heading(c, text=textos_der[c])
            self.tbl_der.column(c, width=anchos_der[c], minwidth=28,
                               anchor="center" if c != "nombre" else "w")
        scr_der = ttk.Scrollbar(der, orient="vertical", command=self.tbl_der.yview)
        self.tbl_der.configure(yscrollcommand=scr_der.set)
        scr_der.pack(side="right", fill="y")
        self.tbl_der.pack(side="left", fill="both", expand=True)
        self.tbl_der.tag_configure("sel",     background="#cce0ff")
        self.tbl_der.tag_configure("par",     background="#ffffff")
        self.tbl_der.tag_configure("impar",   background="#f0f4fa")
        self.tbl_der.tag_configure("rub_hdr", background="#ddeeff",
                                   font=("Segoe UI", 10, "bold"))
        self.tbl_der.bind("<Double-1>", self._doble_clic_der)
        self.tbl_der.bind("<ButtonRelease-1>", self._clic_der_subc)
        self.tbl_der.bind("<Button-3>", self._menu_der_der)
        self._SUBC_DESC_R3 = {
            "":  "   MdeO propia con mezcla en obra",
            "S": "S  Subcontrato MdeO con mezcla en obra",
            "E": "E  Subcontrato MdeO con H° elaborado",
            "X": "X  MdeO (sin elabor. manual)",
            "W": "W  MdeO propia con H° elaborado",
            "T": "T  Subcontrato TOTAL (valor manual)",
        }
        self._subc_opts = {}  # desc → letra, rebuilt per combo open
        self._subc_var = tk.StringVar()
        self._subc_combo = ttk.Combobox(der, textvariable=self._subc_var,
                                        font=FUENTE, width=46, state="readonly")
        self._subc_combo.bind("<<ComboboxSelected>>", self._confirmar_subc)
        self._subc_combo.bind("<Escape>",  lambda e: self._subc_combo.place_forget())
        self._subc_iid   = None
        self._subc_cache = {}   # cod_tar → letra confirmada
        if getattr(self.obra, "items_presupuesto", []):
            self._poblar_iz()
    def _auto_variante(self, cod: str) -> str:
        """Detecta la variante de subcontrato por defecto para una tarea.
        Rubro 3: prefiere X (sin elaboracion manual). Demas rubros: prefiere S."""
        tareas_por_cod     = self.maestro.get("tareas_por_cod", {})
        incidencias_master = self.maestro.get("incidencias", {})
        if (cod + "X") in tareas_por_cod or (cod + "X") in incidencias_master:
            return "X"
        if (cod + "S") in tareas_por_cod or (cod + "S") in incidencias_master:
            return "S"
        return ""

    def _clic_der_subc(self, event=None):
        region = self.tbl_der.identify_region(event.x, event.y)
        col    = self.tbl_der.identify_column(event.x)
        iid    = self.tbl_der.identify_row(event.y)
        if region != "cell" or not iid or iid.startswith("__rub_"):
            return
        # Clic simple: mostrar combo de subcontrato (sin asignar).
        # La asignación ocurre en doble clic (_doble_clic_der).
        if hasattr(self, "_subc_combo"):
            self._subc_combo.place_forget()
        # El combo solo se abre al clicar la columna Subc.: si se abriera sobre
        # toda la fila, taparía el segundo clic y el doble clic nunca asignaría.
        if col != "#1":
            return
        bbox = self.tbl_der.bbox(iid, "#1")
        if not bbox:
            return
        x, y, w, h = bbox
        tareas_por_cod     = self.maestro.get("tareas_por_cod", {})
        incidencias_master = self.maestro.get("incidencias", {})
        t      = tareas_por_cod.get(iid, {})
        nombre = t.get("nombre", iid)
        # Rubro 3 (Estructuras Resistentes) tiene variantes E y X; los demás no
        es_r3 = any(
            (iid + l) in tareas_por_cod or (iid + l) in incidencias_master
            for l in ("E", "X")
        )
        if es_r3:
            desc_map          = self._SUBC_DESC_R3
            letras_a_chequear = ("S", "E", "X", "W", "T")
        else:
            desc_map = {
                "":  "   MdeO propia con mezcla en obra",
                "S": "S  Subcontrato MdeO con mezcla en obra",
                "M": "M  M. de Obra con premezclado",
                "W": "W  MdeO propia con H° elaborado",   # pisos de H°A° (Pavimentos)
                "T": "T  Subcontrato TOTAL (valor manual)",
            }
            letras_a_chequear = ("S", "M", "W", "T")
        letras_opciones = [""]
        for letra in letras_a_chequear:
            if (iid + letra) in tareas_por_cod or (iid + letra) in incidencias_master:
                letras_opciones.append(letra)
        opciones = [desc_map[l] for l in letras_opciones]
        self._subc_opts = {desc_map[l]: l for l in letras_opciones}
        self._subc_combo["values"] = opciones
        vals = self.tbl_der.item(iid, "values")
        letra_actual = (vals[0] if vals else "").strip().upper()
        desc_actual  = desc_map.get(letra_actual, desc_map[""])
        self._subc_var.set(desc_actual)
        self._subc_iid = iid
        combo_w = max(w, 340)
        # Cerrar el dropdown anterior antes de reposicionar
        self._subc_combo.place_forget()
        self._subc_combo.update_idletasks()
        self._subc_combo.place(x=self.tbl_der.winfo_x() + x,
                               y=self.tbl_der.winfo_y() + y,
                               width=combo_w, height=h)
        self._subc_combo.focus_set()
        # Auto-abrir dropdown solo si el usuario clickeó directamente en la columna Subc.
        if col == "#1":
            self._subc_combo.after(50, lambda: self._subc_combo.event_generate("<Button-1>"))
    def _asignar_tarea_der(self, cod: str):
        """Vincula la tarea cod a la fila del pliego seleccionada, con variante automatica."""
        items = getattr(self.obra, "items_presupuesto", [])
        if self._item_sel_idx is None or self._item_sel_idx >= len(items):
            return
        it = items[self._item_sel_idx]
        t  = self.maestro["tareas_por_cod"].get(cod)
        if not t:
            return
        if it.get("cod_tar") and it["cod_tar"] != cod:
            desc_actual = self.maestro["tareas_por_cod"].get(it["cod_tar"], {}).get("nombre", "?")
            ok = messagebox.askyesno(
                "Cambiar vinculo",
                f"Esta fila ya esta vinculada a:\n{it['cod_tar']} - {desc_actual}\n\n"
                f"Cambiala por:\n{cod} - {t['nombre']}?",
                parent=self)
            if not ok:
                return
        subcont = self._auto_variante(cod)
        it["cod_tar"]     = cod
        it["unidad"]      = it.get("unidad") or t["unidad"]
        it["rubro_std"]   = t["rubro"]
        it["subcontrato"] = subcont
        self._proponer_saldo(it)
        if not hasattr(self, "_subc_cache"):
            self._subc_cache = {}
        self._subc_cache[cod] = subcont
        vals = list(self.tbl_der.item(cod, "values"))
        if vals:
            vals[0] = subcont
            self.tbl_der.item(cod, values=vals)
        self._refrescar_der_sel(cod)
        self._poblar_iz()
        self.tbl_iz.item(str(self._item_sel_idx), tags=("sel",))
        self.tbl_iz.see(str(self._item_sel_idx))
        self._actualizar_st()

    def _confirmar_subc(self, event=None):
        if not self._subc_iid:
            return
        desc = self._subc_var.get()
        val  = self._subc_opts.get(desc, "")
        iid  = self._subc_iid
        vals = list(self.tbl_der.item(iid, "values"))
        vals[0] = val
        self.tbl_der.item(iid, values=vals)
        items = getattr(self.obra, "items_presupuesto", [])
        for it in items:
            if it.get("cod_tar") == iid:
                it["subcontrato"] = val
        if not hasattr(self, "_subc_cache"):
            self._subc_cache = {}
        self._subc_cache[iid] = val
        if not hasattr(self, "_subc_cache"): self._subc_cache = {}
        self._subc_cache[iid] = val
        self._subc_combo.place_forget()
        self._subc_iid = None
    def _cargar_tareas(self):
        if not hasattr(self, "tbl_iz") or not hasattr(self, "tbl_der"):
            return
        if hasattr(self, "_subc_combo"):
            self._subc_combo.place_forget()
        self._subc_iid   = None
        self._subc_cache = {}
        self._poblar_iz()
        for item in self.tbl_der.get_children():
            self.tbl_der.delete(item)
        texto = self.var_bus.get().lower().strip()
        rubros_activos = {r for r, v in self.vars_rubros.items() if v.get()}
        if not rubros_activos:
            self.tbl_der.insert("", "end",
                values=("", "← Seleccioná rubros en la pestaña 1.", ""))
            return
        i = 0
        tareas_por_cod = self.maestro["tareas_por_cod"]
        for rubro in self.maestro["rubros"]:
            if rubro not in rubros_activos:
                continue
            # FIX: mostrar tareas base (sin sufijo) O tareas con sufijo que no tienen versión base
            tareas_rubro = [
                t for t in self.maestro["tareas"][rubro]
                if (t["variante"] == " " or t["base"] not in tareas_por_cod)
                and (not texto or texto in t["nombre"].lower())
            ]
            if not tareas_rubro:
                continue
            self.tbl_der.insert("", "end", iid=f"__rub_{rubro}",
                                tags=("rub_hdr",), values=("", rubro, ""))
            for t in sorted(tareas_rubro, key=lambda x: x["cod"]):
                tag = "par" if i % 2 == 0 else "impar"
                self.tbl_der.insert("", "end", iid=t["cod"], tags=(tag,),
                                    values=("", t["nombre"], t["unidad"]))
                i += 1
        self._actualizar_st()
    def _poblar_iz(self):
        for item in self.tbl_iz.get_children():
            self.tbl_iz.delete(item)
        items = getattr(self.obra, "items_presupuesto", [])
        sin_vnc = 0
        item_counter = 0
        cur_rubro_idx = None
        rubro_counts  = {}
        for idx, it in enumerate(items):
            es_rubro = it.get("es_rubro", False)
            if es_rubro:
                cur_rubro_idx = idx
                rubro_counts[cur_rubro_idx] = 0
                self.tbl_iz.insert("", "end", iid=str(idx), tags=("rubro_hdr",),
                    values=(it.get("rubro", ""), "",
                            it.get("descripcion", ""), "", ""))
                continue
            else:
                display_item = it.get("item", "")
                rub = it.get("rubro", "")
                vinculado = bool(it.get("cod_tar"))
                tiene_precio = idx in self._precios_tarea
                if tiene_precio:
                    tag = "con_precio"
                elif vinculado:
                    tag = "vinculada"
                else:
                    tag = "sin_vnc"
                    sin_vnc += 1
                cant = it.get("cantidad", "")
                cant_str = self._fmt_q(cant, 2) if isinstance(cant, (int, float)) else str(cant)
                self.tbl_iz.insert("", "end", iid=str(idx), tags=(tag,),
                    values=(rub, display_item,
                            it.get("descripcion", ""),
                            it.get("unidad", ""), cant_str))
        msg = f"⚠  {sin_vnc} tarea{'s' if sin_vnc!=1 else ''} sin equivalente." if sin_vnc else ""
        self.lbl_sin_vinculo.config(text=msg)
    def _clic_fila_iz(self, event=None):
        if hasattr(self, "_subc_combo"):
            self._subc_combo.place_forget()
        sel = self.tbl_iz.selection()
        if not sel:
            return
        idx = int(sel[0])
        items = getattr(self.obra, "items_presupuesto", [])
        if idx >= len(items):
            return
        it = items[idx]
        if it.get("es_rubro"):
            return
        self._item_sel_idx = idx
        self.tbl_iz.see(str(idx))
        rubro_it = it.get("rubro_std", "")
        if rubro_it:
            hdr_id = f"__rub_{rubro_it}"
            if self.tbl_der.exists(hdr_id):
                self.tbl_der.see(hdr_id)
    def _doble_clic_iz(self, event=None):
        sel = self.tbl_iz.selection()
        if not sel:
            return
        idx = int(sel[0])
        items = getattr(self.obra, "items_presupuesto", [])
        if idx >= len(items):
            return
        it = items[idx]
        if it.get("es_rubro"):
            self._editar_fila_rubro(idx, it)
        else:
            self._editar_fila_item(idx, it)
    def _doble_clic_der(self, event=None):
        if hasattr(self, "_subc_combo"):
            self._subc_combo.place_forget()
        sel_der = self.tbl_der.selection()
        if not sel_der:
            return
        cod = sel_der[0]
        if cod.startswith("__rub_"):
            return
        if self._item_sel_idx is None:
            messagebox.showinfo("Sin selección",
                "Primero hacé clic en una fila del presupuesto (izquierda).",
                parent=self)
            return
        items = getattr(self.obra, "items_presupuesto", [])
        it = items[self._item_sel_idx]
        t  = self.maestro["tareas_por_cod"].get(cod)
        if not t:
            return
        if it.get("cod_tar") and it["cod_tar"] != cod:
            ok = messagebox.askyesno(
                "Cambiar vínculo",
                f"Esta fila ya está vinculada a:\n{it['cod_tar']} — {self.maestro['tareas_por_cod'].get(it['cod_tar'],{}).get('nombre','?')}\n\n"
                f"¿La cambiás por:\n{cod} — {t['nombre']}?",
                parent=self)
            if not ok:
                return
        cache    = getattr(self, "_subc_cache", {})
        vals_der = self.tbl_der.item(cod, "values")
        if cod in cache:
            # El usuario eligió explícitamente (puede ser "" para MdeO propia)
            subcont = cache[cod].strip().upper()
        else:
            # Sin selección explícita: mantiene el subcontrato previo o MdeO propia ("")
            subcont = it.get("subcontrato", "")
        it["cod_tar"]     = cod
        it["unidad"]      = it.get("unidad") or t["unidad"]
        it["rubro_std"]   = t["rubro"]
        it["subcontrato"] = subcont
        self._proponer_saldo(it, variante_elegida=cod in cache)
        self._refrescar_der_sel(cod)
        self._poblar_iz()
        self.tbl_iz.item(str(self._item_sel_idx), tags=("sel",))
        self.tbl_iz.see(str(self._item_sel_idx))
        self._actualizar_st()
    def _proponer_saldo(self, it, variante_elegida=False):
        """Etapa: fila nueva vinculada a una tarea del Original →
        - toma la variante (S/E/T/M…) que tiene en el Original, salvo que se haya
          elegido a mano en la columna Subc. (si no, la etapa no se puede guardar);
        - sin cantidad: se propone el saldo de esa tarea."""
        if not self.es_etapa or it.get("clave"):
            return
        if not variante_elegida:
            sub = self.obra.subcontrato_original(it)
            if sub is not None:
                it["subcontrato"] = sub
        if not it.get("cantidad"):
            it["cantidad"] = self.obra.saldo_para(it)
    def _refrescar_der_sel(self, cod):
        for iid in self.tbl_der.get_children():
            if iid.startswith("__rub_"):
                continue
            tags = list(self.tbl_der.item(iid, "tags"))
            tags = [t for t in tags if t not in ("sel","par","impar")]
            i = self.tbl_der.index(iid)
            tags.append("sel" if iid == cod else ("par" if i % 2 == 0 else "impar"))
            self.tbl_der.item(iid, tags=tags)
    def _agregar_fila(self):
        items = getattr(self.obra, "items_presupuesto", [])
        rubro, next_item = self._rubro_vigente(items, len(items)), "00"
        items.append({
            "es_rubro":    False,
            "rubro":       rubro,
            "item":        next_item,
            "descripcion": "",
            "unidad":      "",
            "cantidad":    0.0,
            "cod_tar":     "",
            "subcontrato": "",
            "rubro_std":   "",
        })
        self.obra.items_presupuesto = items
        self._renumerar_items(items)
        self._poblar_iz()
        new_idx = len(items) - 1
        self._item_sel_idx = new_idx
        self.tbl_iz.selection_set(str(new_idx))
        self.tbl_iz.see(str(new_idx))
        self._editar_fila_item(new_idx, items[new_idx])
    def _importar_presupuesto(self):
        from tkinter import filedialog
        ruta = filedialog.askopenfilename(
            parent=self,
            title="Importar planilla de cotización",
            initialdir=str(self.obra.carpeta),
            filetypes=[("Excel", "*.xlsx *.XLSX"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        try:
            import openpyxl
            wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
            ws = wb.active
            items = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not any(row):
                    continue
                rub  = str(row[0]).strip() if row[0] is not None else ""
                ite  = str(row[1]).strip() if row[1] is not None else ""
                desc = str(row[2]).strip() if row[2] is not None else ""
                un   = str(row[3]).strip() if row[3] is not None else ""
                cant = row[4]
                try:
                    cant = float(cant) if cant is not None else 0.0
                except:
                    cant = 0.0
                es_rub = bool(rub and not ite and not un)
                items.append({
                    "es_rubro":    es_rub,
                    "rubro":       rub,
                    "item":        ite,
                    "descripcion": desc,
                    "unidad":      un,
                    "cantidad":    cant,
                    "cod_tar":     "",
                    "subcontrato": "",
                    "rubro_std":   "",
                })
            wb.close()
            self.obra.items_presupuesto = items
            self._poblar_iz()
            messagebox.showinfo("Importado",
                f"{len(items)} filas importadas.", parent=self)
        except Exception as e:
            messagebox.showerror("Error al importar", str(e), parent=self)
    def _editar_fila_item(self, idx, it):
        cod_tar = it.get("cod_tar", "")
        if cod_tar:
            t = self.maestro["tareas_por_cod"].get(cod_tar, {})
            subcont = (it.get("subcontrato") or "").strip().upper()
            cod_label = f"{cod_tar}{subcont}" if subcont else cod_tar
            nombre_tar = t.get("nombre", "")
            cod_tar_label = f"{cod_label}  —  {nombre_tar}" if nombre_tar else cod_label
        else:
            cod_tar_label = None
        dlg = _DlgEditarFila(self, it, cod_tar_label=cod_tar_label)
        self.wait_window(dlg)
        if dlg.resultado:
            it.update(dlg.resultado)
            self._poblar_iz()
            self.tbl_iz.item(str(idx), tags=("sel",))
            self.tbl_iz.see(str(idx))
    def _editar_fila_rubro(self, idx, it):
        dlg = _DlgEditarFila(self, it, es_rubro=True)
        self.wait_window(dlg)
        if dlg.resultado:
            it.update(dlg.resultado)
            self._renumerar_items(self.obra.items_presupuesto)
            self._poblar_iz()
    def _menu_der_iz(self, event):
        iid = self.tbl_iz.identify_row(event.y)
        if not iid:
            return
        idx = int(iid)
        items = getattr(self.obra, "items_presupuesto", [])
        if idx >= len(items):
            return
        it = items[idx]
        sel_actual = self.tbl_iz.selection()
        if str(idx) not in sel_actual:
            self.tbl_iz.selection_set(str(idx))
        n_sel = len(self.tbl_iz.selection())
        lbl_elim = f"🗑  Eliminar {n_sel} filas" if n_sel > 1 else "🗑  Eliminar fila"
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="✏  Editar",
                         command=lambda: self._doble_clic_iz())
        menu.add_separator()
        menu.add_command(label="⬆  Insertar fila arriba",
                         command=lambda: self._insertar_fila(idx, arriba=True))
        menu.add_command(label="⬇  Insertar fila abajo",
                         command=lambda: self._insertar_fila(idx, arriba=False))
        menu.add_command(label="⬆  Insertar rubro arriba",
                         command=lambda: self._crear_rubro(idx))
        menu.add_command(label="⬇  Insertar rubro abajo",
                         command=lambda: self._crear_rubro(idx + 1))
        menu.add_separator()
        menu.add_command(label=lbl_elim,
                         command=lambda: self._eliminar_fila_iz())
        menu.tk_popup(event.x_root, event.y_root)
    def _insertar_fila(self, idx: int, arriba: bool):
        items = getattr(self.obra, "items_presupuesto", [])
        pos = idx if arriba else idx + 1
        rubro = self._rubro_vigente(items, pos)
        nueva_fila = {
            "es_rubro":    False,
            "rubro":       rubro,
            "item":        "00",
            "descripcion": "",
            "unidad":      "",
            "cantidad":    0.0,
            "cod_tar":     "",
            "subcontrato": "",
            "rubro_std":   "",
        }
        items.insert(pos, nueva_fila)
        self._renumerar_items(items)
        self.obra.items_presupuesto = items
        self._poblar_iz()
        self._item_sel_idx = pos
        self.tbl_iz.selection_set(str(pos))
        self.tbl_iz.see(str(pos))
        self._editar_fila_item(pos, items[pos])
        self._actualizar_st()
    def _renumerar_items(self, items: list):
        """Los ítems toman el rubro del encabezado que los precede
        y se numeran desde 01 dentro de cada rubro."""
        contadores = {}
        rubro_actual = None
        for it in items:
            if it.get("es_rubro"):
                rubro_actual = it.get("rubro", "")
                contadores[rubro_actual] = 0
                continue
            if rubro_actual is not None:
                it["rubro"] = rubro_actual
            rubro = it.get("rubro", "")
            contadores[rubro] = contadores.get(rubro, 0) + 1
            it["item"] = f"{contadores[rubro]:02d}"
    def _renumerar_rubros(self, items: list):
        """Rubros numerados 01, 02, … en el orden en que están (al insertar o borrar
        un rubro, los siguientes corren su número). En una etapa no: sus rubros son
        los del Original."""
        if self.es_etapa:
            return
        n = 0
        for it in items:
            if it.get("es_rubro"):
                n += 1
                it["rubro"] = f"{n:02d}"
    def _rubro_vigente(self, items: list, pos: int) -> str:
        for it in reversed(items[:pos]):
            if it.get("rubro"):
                return it["rubro"]
        return "01"
    def _siguiente_rubro(self, items: list) -> str:
        nums = [int(it["rubro"]) for it in items
                if str(it.get("rubro", "")).isdigit()]
        return f"{(max(nums) + 1) if nums else 1:02d}"
    def _agregar_rubro(self):
        items = getattr(self.obra, "items_presupuesto", [])
        self._crear_rubro(len(items))
    def _crear_rubro(self, pos: int):
        items = getattr(self.obra, "items_presupuesto", [])
        nuevo = {"es_rubro": True, "rubro": self._siguiente_rubro(items),
                 "descripcion": ""}
        dlg = _DlgEditarFila(self, nuevo, es_rubro=True)
        self.wait_window(dlg)
        if not dlg.resultado:
            return
        nuevo.update(dlg.resultado)
        items.insert(pos, nuevo)
        self.obra.items_presupuesto = items
        self._renumerar_rubros(items)
        self._renumerar_items(items)
        self._item_sel_idx = None
        self._poblar_iz()
        self.tbl_iz.selection_set(str(pos))
        self.tbl_iz.see(str(pos))
        self._actualizar_st()
    def _eliminar_fila_iz(self, idx=None):
        items = getattr(self.obra, "items_presupuesto", [])
        sel = self.tbl_iz.selection()
        if sel:
            indices = sorted({int(iid) for iid in sel if iid.isdigit()}, reverse=True)
        elif idx is not None and idx < len(items):
            indices = [idx]
        else:
            return
        descs = [items[i].get("descripcion", "") or items[i].get("rubro", "")
                 for i in indices if i < len(items)]
        if not descs:
            return
        if len(descs) == 1:
            msg = f"¿Eliminás la fila:\n{descs[0]}?"
        else:
            lista = "\n".join(f"  • {d}" for d in descs[:8])
            if len(descs) > 8:
                lista += f"\n  ... y {len(descs)-8} más"
            msg = f"¿Eliminás las {len(descs)} filas seleccionadas?\n\n{lista}"
        ok = messagebox.askyesno("Eliminar filas", msg, parent=self)
        if ok:
            habia_rubro = any(i < len(items) and items[i].get("es_rubro") for i in indices)
            for i in indices:
                if i < len(items):
                    items.pop(i)
            if habia_rubro:
                self._renumerar_rubros(items)
            self._renumerar_items(items)
            self.obra.items_presupuesto = items
            self._item_sel_idx = None
            for iid in self.tbl_iz.get_children():
                self.tbl_iz.delete(iid)
            self._poblar_iz()
            self._actualizar_st()
    def _menu_der_der(self, event):
        iid = self.tbl_der.identify_row(event.y)
        if not iid or iid.startswith("__rub_"):
            return
        self.tbl_der.selection_set(iid)
        t = self.maestro["tareas_por_cod"].get(iid)
        if not t:
            return
        vals = self.tbl_der.item(iid, "values")
        subcont = vals[0].strip().upper() if vals else ""
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(
            label="📋  Ver insumos de esta tarea",
            command=lambda: self._ver_insumos_tarea(iid, subcont))
        menu.tk_popup(event.x_root, event.y_root)
    def _ver_insumos_tarea(self, cod_tar: str, subcont: str):
        incidencias = self.maestro["incidencias"]
        insumos_cat = self.maestro["insumos"]
        cod_buscar = cod_tar + subcont if subcont else cod_tar
        lista = incidencias.get(cod_buscar) or incidencias.get(cod_tar, [])
        t = self.maestro["tareas_por_cod"].get(cod_tar, {})
        titulo = t.get("nombre", cod_tar)
        if subcont:
            titulo += f"  [{subcont}]"
        dlg = _DlgInsumosTarea(self, titulo, lista, insumos_cat)
        dlg.grab_set()
    def _build_ins(self):
        f = self.tab_ins
        frm_top = tk.Frame(f, bg=COLOR_BG)
        frm_top.pack(side="top", fill="x", padx=16, pady=(10, 2))
        tk.Label(frm_top, text="Insumos de la obra:",
                 bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR).pack(side="left")
        frm_prc = tk.Frame(f, bg=COLOR_BG)
        frm_prc.pack(side="top", fill="x", padx=16, pady=(0, 6))
        tk.Label(frm_prc, text="Archivo de precios:",
                 bg=COLOR_BG, font=FUENTE_S, fg="#555").pack(side="left")
        self.var_arch_prc = tk.StringVar(value=self._nombre_precios or "Sin archivo seleccionado")
        tk.Label(frm_prc, textvariable=self.var_arch_prc,
                 bg=COLOR_BG, font=FUENTE_S, fg=COLOR_HDR).pack(side="left", padx=6)
        tk.Button(frm_prc, text="Seleccionar archivo...",
                  bg=COLOR_SEC, fg="white", font=FUENTE_S,
                  relief="flat", padx=8, pady=3, cursor="hand2",
                  command=self._elegir_precios).pack(side="left", padx=(8, 0))
        tk.Button(frm_prc, text="Generar Archivo",
                  bg=COLOR_VERDE, fg="white", font=FUENTE_S,
                  relief="flat", padx=8, pady=3, cursor="hand2",
                  command=self._generar_archivo_precios).pack(side="left", padx=(6, 0))
        tk.Button(frm_prc, text="Recalcular subcontratos S/E/M",
                  bg="#6a4c93", fg="white", font=FUENTE_S,
                  relief="flat", padx=8, pady=3, cursor="hand2",
                  command=self._recalcular_subcontratos).pack(side="left", padx=(6, 0))
        frm_btn = tk.Frame(f, bg=COLOR_BG)
        frm_btn.pack(side="bottom", fill="x", padx=16, pady=6)
        tk.Button(frm_btn, text="Exportar faltantes (.txt)",
                  bg="#b06000", fg="white", font=FUENTE_S,
                  relief="flat", padx=10, pady=4, cursor="hand2",
                  command=self._exportar_faltantes).pack(side="right")
        tk.Label(frm_btn,
                 text="Verde = con precio  |  Rojo = sin precio  |  Doble clic para cargar precio",
                 bg=COLOR_BG, fg="#777", font=FUENTE_S).pack(side="left")
        self.lbl_total = tk.Label(f, text="", bg="#e8f0f8",
                                  font=FUENTE_B, anchor="e", fg=COLOR_HDR,
                                  pady=4, padx=12)
        self.lbl_total.pack(side="bottom", fill="x", padx=16, pady=(0, 2))
        cols = ("cod", "nombre", "unidad", "cantidad", "precio", "subtotal", "estado")
        self.tbl_ins = ttk.Treeview(f, columns=cols, show="headings", selectmode="browse")
        anchos = {"cod": 72, "nombre": 285, "unidad": 56,
                  "cantidad": 88, "precio": 100, "subtotal": 110, "estado": 88}
        textos = {"cod": "Codigo", "nombre": "Insumo", "unidad": "Unidad",
                  "cantidad": "Cantidad", "precio": "P. Unit.",
                  "subtotal": "Subtotal", "estado": "Estado"}
        anclas = {"cod": "w", "nombre": "w", "unidad": "center",
                  "cantidad": "e", "precio": "e", "subtotal": "e", "estado": "center"}
        self._textos_ins = textos
        for c in cols:
            if c in ("cod", "nombre", "subtotal"):
                self.tbl_ins.heading(c, text=textos[c] + " ↕",
                                     command=lambda col=c: self._ordenar_ins(col))
            else:
                self.tbl_ins.heading(c, text=textos[c])
            self.tbl_ins.column(c, width=anchos[c], minwidth=28, anchor=anclas[c])
        scr = ttk.Scrollbar(f, orient="vertical", command=self.tbl_ins.yview)
        self.tbl_ins.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 16))
        self.tbl_ins.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self.tbl_ins.tag_configure("ok",       background="#d4edda")
        self.tbl_ins.tag_configure("faltante", background="#fde8e8")
        self.tbl_ins.bind("<Double-1>", lambda _: self._editar_precio())
        self.tbl_ins.bind("<F2>",       lambda _: self._editar_precio())
    def _elegir_precios(self):
        """Selecciona un Excel de precios y abre la pantalla de revisión/edición."""
        from tkinter import filedialog
        carpeta_precios_obra = self.obra.carpeta_precios
        initial = str(carpeta_precios_obra) if carpeta_precios_obra.exists() \
                  else (str(CARPETA_PRECIOS) if CARPETA_PRECIOS.exists() else str(CARPETA_DATA))
        ruta = filedialog.askopenfilename(
            parent=self,
            title="Seleccionar archivo de precios",
            initialdir=initial,
            filetypes=[("Excel", "*.xlsx *.XLSX"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        try:
            precios_archivo = cargar_precios(ruta)
        except Exception as e:
            messagebox.showerror("Error al leer precios", str(e), parent=self)
            return
        # Merge con precios en memoria y aplicarlos YA a la obra (insumos y
        # presupuesto), aunque después se cierre la pantalla sin guardar Excel.
        precios_merged = {**self._precios, **precios_archivo}
        self._precios        = igualar_precios(dict(precios_merged))
        self._nombre_precios = Path(ruta).name
        self._ruta_precios   = Path(ruta)
        self.var_arch_prc.set(self._nombre_precios)
        self._cargar_ins()
        self._cargar_presupuesto()
        # Pantalla de revisión para completar faltantes
        self._abrir_pantalla_precios(precios_merged,
                                     nombre_origen=Path(ruta).name,
                                     ruta_origen=Path(ruta))

    def _generar_archivo_precios(self):
        """Abre la pantalla de revisión/edición de precios con los ya cargados.
        Si la obra ya tiene un archivo vinculado, se sigue volcando en ese."""
        ruta = self._ruta_precios if (self._ruta_precios and
                                      Path(self._ruta_precios).exists()) else None
        self._abrir_pantalla_precios(self._precios,
                                     nombre_origen=ruta.name if ruta else "",
                                     ruta_origen=ruta)

    def _abrir_pantalla_precios(self, precios_iniciales: dict,
                                 nombre_origen: str = "", ruta_origen=None):
        """Punto de entrada único a _DlgGenerarPrecios."""
        # Se muestran los insumos que usa la obra + los que ya están en el
        # archivo de precios (nunca el catálogo completo).
        insumos_obra = dict(self.obra.calcular_insumos(self.maestro["incidencias"]))
        cat = self.maestro["insumos"]
        cods_archivo = self._codigos_archivo(ruta_origen) if ruta_origen else \
                       [(c, "") for c, p in precios_iniciales.items() if p]
        for cod, unidad in cods_archivo:
            if cod not in insumos_obra:
                insumos_obra[cod] = {
                    "unidad": unidad or cat.get(cod, {}).get("unidad", ""),
                    "cantidad_total": 0.0, "tareas_origen": []}
        if not insumos_obra:
            messagebox.showinfo("Sin insumos",
                "La obra no tiene tareas vinculadas y no hay precios cargados.\n"
                "Vinculá tareas en '2. Tareas' o seleccioná un archivo de precios.",
                parent=self)
            return
        dlg = _DlgGenerarPrecios(self, insumos_obra, self.maestro["insumos"],
                                  precios_iniciales, self.obra,
                                  ruta_archivo=ruta_origen)
        self.wait_window(dlg)
        if dlg.precios_guardados:
            self._precios        = igualar_precios(dlg.precios_guardados)
            self._nombre_precios = dlg.nombre_archivo
            self._ruta_precios   = dlg.ruta_archivo
            self.var_arch_prc.set(self._nombre_precios)
            self._cargar_ins()
            self._cargar_presupuesto()

    def _recalcular_subcontratos(self):
        """Recalcula los subcontratos S (MdeO de la tarea base) y E (80% de la S)
        con los precios básicos actuales y los guarda en el archivo vinculado."""
        from core.subcontratos import (calcular_subcontratos, volcar_en_archivo,
                                       FACTOR_E, HS_MEZCLA_M, FACTOR_X)
        ruta = self._ruta_precios
        if not ruta or not Path(ruta).exists():
            messagebox.showwarning("Sin archivo de precios",
                "Primero seleccioná el archivo de precios de la obra.", parent=self)
            return
        valores, detalle, avisos = calcular_subcontratos(
            self.maestro, getattr(self.obra, "items_presupuesto", []), self._precios)
        if not valores:
            messagebox.showinfo("Subcontratos",
                "No hay subcontratos S/E/M/X para recalcular."
                + ("\n\n" + "\n".join(avisos) if avisos else ""), parent=self)
            return
        lineas = []
        for tar, cod, _calc, v in detalle:
            ant = self._precios.get(cod)
            cambio = "" if ant == v else (f"   (antes $ {self._fmt_pu(ant)})" if ant else "   (nuevo)")
            lineas.append(f"{tar:7}{cod:8}$ {self._fmt_pu(v)}{cambio}")
        msg = (f"S = MdeO propia (sin precio fijo). E, solo si no tiene precio = W (Ayudante − 2 h por m³ de H°). M = MdeO propia con Ayudante − {HS_MEZCLA_M:g} h por m³ de mezcla. X de pisos = {FACTOR_X:.0%} de las "
               f"horas de Oficial y Ayudante de la tarea base (equipos al 100 %).\n"
               f"Se guardará en {Path(ruta).name}:\n\n"
               + "\n".join(lineas)
               + ("\n\nAvisos:\n" + "\n".join(avisos) if avisos else "")
               + "\n\n¿Continuar?")
        if not messagebox.askyesno("Recalcular subcontratos", msg, parent=self):
            return
        # También se guardan los precios básicos usados (oficial, ayudante,
        # equipos), por si se cambiaron en la app y todavía no están en el archivo.
        inc = self.maestro["incidencias"]
        basicos = {}
        for tar, _cod, _calc, _v in detalle:
            if tar.endswith("S"):
                cods_s = {x["cod_ins"] for x in inc.get(tar, [])}
                for x in inc.get(tar[:-1], []):
                    if x["cod_ins"] not in cods_s:
                        basicos[x["cod_ins"]] = self._precios[x["cod_ins"]]
        try:
            act, agr = volcar_en_archivo(ruta, {**basicos, **valores},
                                         self.maestro["insumos"])
        except PermissionError:
            messagebox.showerror("Archivo en uso",
                f"No se pudo guardar {Path(ruta).name}.\n"
                "Cerralo en Excel y volvé a intentar.", parent=self)
            return
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e), parent=self)
            return
        self._precios.update(valores)
        self._cargar_ins()
        self._cargar_presupuesto()
        messagebox.showinfo("Subcontratos",
            f"{Path(ruta).name}\n\nCambiados: {act}   Agregados: {agr}   "
            f"Sin cambios: {len(basicos) + len(valores) - act - agr}\n\n"
            "Recordá apretar 'Guardar obra'.", parent=self)

    @staticmethod
    def _codigos_archivo(ruta) -> list:
        """[(codigo, unidad), ...] de todas las filas de la hoja 'Insumos',
        tengan o no precio."""
        import openpyxl
        try:
            wb = openpyxl.load_workbook(str(ruta), read_only=True, data_only=True)
        except Exception:
            return []
        try:
            if "Insumos" not in wb.sheetnames:
                return []
            res = []
            for row in wb["Insumos"].iter_rows(min_row=2, values_only=True):
                if not row or row[0] is None:
                    continue
                unidad = row[2] if len(row) > 2 and row[2] is not None else ""
                res.append((str(row[0]).strip(), str(unidad)))
            return res
        finally:
            wb.close()

    def _ordenar_ins(self, col):
        """Clic en el encabezado Código / Insumo / Subtotal: ordena por esa columna;
        otro clic invierte el orden. El Subtotal arranca de mayor a menor."""
        actual, desc = getattr(self, "_orden_ins", ("cod", False))
        desc = (not desc) if col == actual else (col == "subtotal")
        self._orden_ins = (col, desc)
        for c in ("cod", "nombre", "subtotal"):
            flecha = (" ▼" if desc else " ▲") if c == col else " ↕"
            self.tbl_ins.heading(c, text=self._textos_ins[c] + flecha)
        sel = self.tbl_ins.selection()
        self._cargar_ins()
        if sel and self.tbl_ins.exists(sel[0]):
            self.tbl_ins.selection_set(sel[0])
            self.tbl_ins.see(sel[0])
    def _cargar_ins(self):
        for item in self.tbl_ins.get_children():
            self.tbl_ins.delete(item)
        insumos = self.obra.calcular_insumos(self.maestro["incidencias"])
        if not insumos:
            self.tbl_ins.insert("", "end", values=(
                "", "Sin tareas o sin cantidades cargadas.", "", "", "", "", ""))
            self.lbl_total.config(text="")
            return
        cat   = self.maestro["insumos"]
        total = 0.0
        falt  = 0
        # Orden elegido con los encabezados Código / Insumo / Subtotal
        col, desc = getattr(self, "_orden_ins", ("cod", False))
        def _sub(cod):
            p = self._precios.get(cod)
            return insumos[cod]["cantidad_total"] * p if p and p > 0 else None
        if col == "nombre":
            orden = sorted(insumos, key=lambda c: (cat.get(c, {}).get("nombre", c).lower(), c),
                           reverse=desc)
        elif col == "subtotal":         # los sin precio siempre al final
            con = sorted((c for c in insumos if _sub(c) is not None), key=_sub, reverse=desc)
            orden = con + sorted(c for c in insumos if _sub(c) is None)
        else:
            orden = sorted(insumos, reverse=desc)
        for cod_ins in orden:
            datos  = insumos[cod_ins]
            nombre = cat.get(cod_ins, {}).get("nombre", cod_ins)
            unidad = datos["unidad"] or cat.get(cod_ins, {}).get("unidad", "")
            cant   = datos["cantidad_total"]
            precio = self._precios.get(cod_ins)
            sub    = cant * precio if precio and precio > 0 else None
            # Se muestra en la unidad de compra (bolsa, panel, barra...), si la tiene
            unidad, cant, precio, _ = self._a_compra(cod_ins, unidad, cant, precio)
            if sub is not None:
                total += sub
                tag   = "ok"
                p_str = f"$ {self._fmt_pu(precio)}"
                s_str = f"$ {self._fmt_pt(sub)}"
                est   = "Con precio"
            else:
                falt += 1
                tag   = "faltante"
                p_str = "-"
                s_str = "-"
                est   = "Sin precio"
            self.tbl_ins.insert("", "end", iid=cod_ins, tags=(tag,),
                                values=(cod_ins, nombre, unidad,
                                        self._fmt_q(cant, 2), p_str, s_str, est))
        n_total = len(insumos)
        pct = int(100 * (n_total - falt) / n_total) if n_total else 0
        self.lbl_total.config(
            text=f"Total cotizado: $ {self._fmt_pt(total)}   |   "
                 f"Con precio: {n_total - falt}   |   "
                 f"Sin precio: {falt}   |   "
                 f"Cobertura: {pct}%")
    def _editar_precio(self):
        sel = self.tbl_ins.selection()
        if not sel:
            return
        cod = sel[0]
        ins    = self.maestro["insumos"].get(cod, {})
        nombre = ins.get("nombre", cod)
        # El precio se pide por unidad de compra (bolsa, panel, barra...) si el insumo
        # la tiene, y se guarda por unidad técnica (kg, m3...), que es lo que usan las
        # incidencias.
        f      = ins.get("factor_compra") or 0.0
        uc     = ins.get("unidad_compra") or ""
        if f <= 0 or not uc:
            f, uc = 1.0, ""
        actual = self._precios.get(cod, "")
        if actual != "":
            actual = actual * f
        titulo = f"Precio - {cod}" + (f"  (por {uc})" if uc else "")
        dlg = _DlgVal(self, titulo, nombre, "", actual, es_precio=True)
        self.wait_window(dlg)
        if dlg.resultado is None:
            return
        if dlg.resultado > 0:
            self._precios[cod] = dlg.resultado / f
        else:
            self._precios.pop(cod, None)
        igualar_precios(self._precios)
        self._cargar_ins()
        if self.tbl_ins.exists(cod):
            self.tbl_ins.selection_set(cod)
    def _exportar_faltantes(self):
        from tkinter import filedialog
        falt = self.obra.insumos_sin_precio(self.maestro["incidencias"], self._precios)
        if not falt:
            messagebox.showinfo("Sin faltantes", "Todos los insumos tienen precio.",
                                parent=self)
            return
        cat = self.maestro["insumos"]
        lineas = ["Codigo\tInsumo\tUnidad"] + [
            f"{c}\t{cat.get(c,{}).get('nombre','?')}\t{cat.get(c,{}).get('unidad','')}"
            for c in sorted(falt)
        ]
        ruta = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar insumos sin precio",
            initialdir=str(self.obra.carpeta_data),
            initialfile=f"pedir_precios_{self.obra.numero}.txt",
            defaultextension=".txt",
            filetypes=[("Texto", "*.txt"), ("Todos", "*.*")],
        )
        if ruta:
            Path(ruta).write_text("\n".join(lineas), encoding="utf-8")
            messagebox.showinfo("Exportado", f"{len(falt)} insumos exportados.",
                                parent=self)
    # Modalidad de cada ítem del presupuesto (letra de variante de la tarea)
    _MODALIDAD = {
        "":  "Propia c/mezcla en obra",
        "W": "Propia c/H°E°",
        "S": "S · Subc. MdeO",
        "E": "E · Subc. MdeO c/H°E°",
        "X": "X · Subc. sin elab. manual",
        "M": "M · Subc. c/premezcla",
        "T": "T · Subc. total",
    }
    _MODALIDAD_LEYENDA = [
        ("S", "subcontrato de MdeO"),
        ("E", "subcontrato de MdeO con H° elaborado"),
        ("M", "subcontrato de MdeO con premezcla"),
        ("T", "subcontrato total (materiales y MdeO)"),
    ]

    # Componentes de mezcla hecha en obra (el 1412, cemento para espolvorear, no cuenta)
    _INS_MEZCLA = {"1411", "2211", "2212", "2230", "1511", "2221", "2222"}

    def _texto_modalidad(self, cod_tar: str, letra: str) -> str:
        """Texto de la columna Modalidad. Sin letra: «Propia c/mezcla en obra» solo
        si la tarea lleva mezcla (cemento, cal o arena); si no, «Propia»."""
        if not cod_tar:
            return ""
        if not letra:
            lleva = any(x["cod_ins"] in self._INS_MEZCLA
                        for x in self.maestro["incidencias"].get(cod_tar, []))
            return self._MODALIDAD[""] if lleva else "Propia"
        return self._MODALIDAD.get(letra, letra)

    @staticmethod
    def _grupo_modalidad(letra: str) -> str:
        """'propia' (sin letra o W), 'subc' (S, E, X, M) o 'total' (T)."""
        return "propia" if letra in ("", "W") else "total" if letra == "T" else "subc"

    def _build_presupuesto(self):
        f = self.tab_ppto
        frm_top = tk.Frame(f, bg=COLOR_BG)
        frm_top.pack(side="top", fill="x", padx=12, pady=(8, 2))
        tk.Label(frm_top, text="Presupuesto valorizado",
                 bg=COLOR_BG, font=FUENTE_B, fg=COLOR_HDR).pack(side="left")
        tk.Button(frm_top, text="📄 Exportar Excel", bg=COLOR_VERDE, fg="white",
                  font=FUENTE_S, relief="flat", padx=8, pady=3, cursor="hand2",
                  command=self._exportar_presupuesto).pack(side="right")
        tk.Label(f, text="Modalidad:   " + "   ·   ".join(
                     f"{l} = {d}" for l, d in self._MODALIDAD_LEYENDA),
                 bg=COLOR_BG, font=FUENTE_S, fg="#555", anchor="w", justify="left",
                 wraplength=1100).pack(side="top", fill="x", padx=12, pady=(0, 2))
        # Tarea:  P. Parcial = precio unitario de la tarea; Total = P. Parcial × cantidad.
        # Insumo: Cantidad = incidencia; P. Insumo = precio del insumo;
        #         P. Parcial = incidencia × precio; Total = P. Parcial × cantidad de la tarea.
        cols = ("rubro", "item", "descripcion", "modalidad", "unidad", "cantidad",
                "precio", "parcial", "total")
        self.tbl_ppto = ttk.Treeview(f, columns=cols, show="headings",
                                     selectmode="browse")
        anchos = {"rubro": 42, "item": 42, "descripcion": 280, "modalidad": 150,
                  "unidad": 56, "cantidad": 80, "precio": 100, "parcial": 100,
                  "total": 110}
        textos = {"rubro": "Rubro", "item": "Ítem", "descripcion": "Descripción",
                  "modalidad": "Modalidad", "unidad": "Unidad", "cantidad": "Cantidad",
                  "precio": "P. Insumo", "parcial": "P. Parcial", "total": "Total"}
        anclas = {"rubro": "center", "item": "center", "descripcion": "w",
                  "modalidad": "w", "unidad": "center", "cantidad": "e", "precio": "e",
                  "parcial": "e", "total": "e"}
        for c in cols:
            self.tbl_ppto.heading(c, text=textos[c])
            self.tbl_ppto.column(c, width=anchos[c], minwidth=24, anchor=anclas[c])
        scr = ttk.Scrollbar(f, orient="vertical", command=self.tbl_ppto.yview)
        self.tbl_ppto.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 8))
        self.tbl_ppto.pack(fill="both", expand=True, padx=(8, 0), pady=(4, 0))
        self.tbl_ppto.tag_configure("rub_hdr",
            background="#1a3a5c", foreground="white",
            font=("Segoe UI", 10, "bold"))
        self.tbl_ppto.tag_configure("tarea_ok",        background="#ffffff")
        self.tbl_ppto.tag_configure("tarea_sinprecio", background="#fff3cd")
        self.tbl_ppto.tag_configure("tarea_alt",       background="#f5f5f5")
        self.tbl_ppto.tag_configure("solo_insumos",    background="#ede4f5",
                                    foreground="#5b2c83")
        self.tbl_ppto.tag_configure("insumo",
            background="#eef4fb", foreground="#1a3a5c", font=("Segoe UI", 9))
        self.tbl_ppto.tag_configure("insumo_alt",
            background="#e4ecf7", foreground="#1a3a5c", font=("Segoe UI", 9))
        self.tbl_ppto.tag_configure("total_general",
            background="#1a3a5c", foreground="white",
            font=("Segoe UI", 10, "bold"))
        self.tbl_ppto.tag_configure("mod_subc",  foreground="#a04000")
        self.tbl_ppto.tag_configure("mod_total", foreground="#0b6e4f")
        self.tbl_ppto.bind("<ButtonRelease-1>", self._toggle_ppto)
        self.tbl_ppto.bind("<Double-1>", self._editar_precio_tarea)
        self.lbl_total_ppto = tk.Label(f, text="", bg="#e8f0f8",
                                       font=FUENTE_B, anchor="e",
                                       fg=COLOR_HDR, pady=5, padx=12)
        self.lbl_total_ppto.pack(side="bottom", fill="x", padx=8, pady=(0, 4))
        self._ppto_expandido = set()
    def _cargar_presupuesto(self):
        if not hasattr(self, "tbl_ppto"):
            return
        for item in self.tbl_ppto.get_children():
            self.tbl_ppto.delete(item)
        items       = getattr(self.obra, "items_presupuesto", [])
        incidencias = self.maestro["incidencias"]
        insumos_cat = self.maestro["insumos"]
        precios     = self._precios
        totales_rubro = {}
        rubro_idx_actual = None
        for idx, it in enumerate(items):
            if it.get("es_rubro"):
                rubro_idx_actual = idx
                totales_rubro[idx] = 0.0
                continue
            if rubro_idx_actual is None:
                continue
            cod_tar = it.get("cod_tar", "")
            subcont = (it.get("subcontrato") or "").strip().upper()
            cant    = it.get("cantidad") or 0.0
            lista_inc   = self.obra.incidencias_item(it, incidencias)
            precio_unit = (self._precios_tarea.get(idx) or
                           sum((precios.get(inc["cod_ins"], 0.0) or 0.0) * inc["cantidad"]
                               for inc in lista_inc))
            totales_rubro[rubro_idx_actual] += precio_unit * cant
        total_general = 0.0
        i_tarea = 0
        for idx, it in enumerate(items):
            if it.get("es_rubro"):
                rub  = it.get("rubro", "")
                desc = it.get("descripcion", "")
                sub  = totales_rubro.get(idx, 0.0)
                sub_str = f"$ {self._fmt_pp(sub)}" if sub else ""
                self.tbl_ppto.insert("", "end",
                    iid=f"rub_{idx}", tags=("rub_hdr",),
                    values=(rub, "", desc, "", "", "", "", "", sub_str))
                continue
            cod_tar  = it.get("cod_tar", "")
            subcont  = (it.get("subcontrato") or "").strip().upper()
            cant     = it.get("cantidad") or 0.0
            desc     = it.get("descripcion", "")
            unidad   = it.get("unidad", "")
            rub      = it.get("rubro", "")
            item_num = it.get("item", "")
            lista_inc  = self.obra.incidencias_item(it, incidencias)
            precio_unit      = 0.0
            todos_con_precio = True
            insumos_detalle  = []
            precio_manual    = self._precios_tarea.get(idx)
            # La composición se arma siempre, aunque el precio esté fijado a mano,
            # para poder verla al desplegar la tarea.
            for inc in lista_inc:
                cod_ins    = inc["cod_ins"]
                p_ins      = precios.get(cod_ins, 0.0) or 0.0
                cant_ins   = inc["cantidad"]
                sub_ins    = cant_ins * p_ins
                precio_unit += sub_ins
                if p_ins == 0:
                    todos_con_precio = False
                nombre_ins = insumos_cat.get(cod_ins, {}).get("nombre", cod_ins)
                insumos_detalle.append({
                    "cod": cod_ins, "nombre": nombre_ins,
                    "unidad": inc.get("unidad", ""),
                    "incidencia": cant_ins,
                    "precio": p_ins, "subtotal": sub_ins,
                })
            precio_analisis = precio_unit
            if precio_manual:
                precio_unit      = precio_manual
                todos_con_precio = True
            total_tarea    = precio_unit * cant
            total_general += total_tarea
            tag = ("tarea_ok" if todos_con_precio and precio_unit > 0
                   else "tarea_sinprecio") if i_tarea % 2 == 0 else \
                  ("tarea_alt" if todos_con_precio and precio_unit > 0
                   else "tarea_sinprecio")
            iid_tarea = f"tar_{idx}"
            expandido = iid_tarea in self._ppto_expandido
            prefijo   = "▼ " if expandido else "▶ "
            p_str = f"$ {self._fmt_pp(precio_unit)}" if precio_unit else "-"
            t_str = f"$ {self._fmt_pp(total_tarea)}"  if precio_unit else "-"
            c_str = self._fmt_q(cant, 2) if cant else "-"
            if it.get("solo_insumos"):      # etapa: fila que no suma cantidad a la tarea
                desc  += "   [solo insumos · no suma cantidad]"
                c_str += " ref."
                tag    = "solo_insumos"
            tags = (tag,)
            grupo = self._grupo_modalidad(subcont)
            if tag != "solo_insumos" and grupo != "propia":
                tags += ("mod_" + grupo,)
            modalidad = self._texto_modalidad(cod_tar, subcont)
            self.tbl_ppto.insert("", "end", iid=iid_tarea, tags=tags,
                values=(rub, item_num, prefijo + desc, modalidad,
                        unidad, c_str, "", p_str, t_str))
            if expandido:
                if precio_manual:
                    self.tbl_ppto.insert("", "end", iid=f"ins_{idx}_manual", tags=("insumo",),
                        values=("", "", f"    Precio unitario fijado a mano · el análisis da "
                                        f"$ {self._fmt_pp(precio_analisis)}",
                                "", "", "", "", "", ""))
                for j, ins in enumerate(insumos_detalle):
                    tag_ins = "insumo" if j % 2 == 0 else "insumo_alt"
                    p_i = f"$ {self._fmt_pu(ins['precio'])}" if ins['precio'] else "Sin precio"
                    s_i = f"$ {self._fmt_pp(ins['subtotal'])}" if ins['precio'] else "-"
                    t_i = f"$ {self._fmt_pp(ins['subtotal'] * cant)}" if ins['precio'] else "-"
                    self.tbl_ppto.insert("", "end",
                        iid=f"ins_{idx}_{j}", tags=(tag_ins,),
                        values=("", "", f"    {ins['nombre']}", "",
                                ins["unidad"], self._fmt_inc(ins["incidencia"]),
                                p_i, s_i, t_i))
            i_tarea += 1
        if total_general > 0:
            self.tbl_ppto.insert("", "end", iid="total_gen",
                tags=("total_general",),
                values=("", "", "TOTAL GENERAL", "", "", "", "", "",
                        f"$ {self._fmt_pt(total_general)}"))
        self.lbl_total_ppto.config(
            text=f"Total general:  $ {self._fmt_pt(total_general)}   "
                 f"({'sin precios completos' if not precios else 'basado en precios cargados'})")
    def _toggle_ppto(self, event=None):
        iid = self.tbl_ppto.identify_row(event.y)
        if not iid or not iid.startswith("tar_"):
            return
        col = self.tbl_ppto.identify_column(event.x)
        if col != "#3":
            return
        if iid in self._ppto_expandido:
            self._ppto_expandido.discard(iid)
        else:
            self._ppto_expandido.add(iid)
        self._cargar_presupuesto()
    def _exportar_presupuesto(self):
        """Exporta la pestaña 4 a Excel:
        - hoja «Presupuesto»: como en pantalla (P. Insumo / P. Parcial / Total), con
          los insumos de cada tarea debajo (agrupados: se pliegan con el botón «-»);
        - hoja «Insumos»: el total de cada insumo de la obra o etapa."""
        from tkinter import filedialog
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        nombre = getattr(self.obra, "nombre_etapa", "") if self.es_etapa else ""
        sufijo = ("_" + nombre.split("  ")[0].replace(" ", "_")) if nombre else ""
        ruta = filedialog.asksaveasfilename(
            parent=self,
            title="Exportar Presupuesto",
            initialdir=str(self.obra.carpeta),
            initialfile=f"Presupuesto_{self.obra.numero}_{self.obra.nombre}{sufijo}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        try:
            items       = getattr(self.obra, "items_presupuesto", [])
            incidencias = self.maestro["incidencias"]
            cat         = self.maestro["insumos"]
            precios     = self._precios
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Presupuesto"
            ft_hdr  = Font(name="Segoe UI", bold=True, color="FFFFFF", size=10)
            ft_tar  = Font(name="Segoe UI", size=10)
            ft_ins  = Font(name="Segoe UI", size=9, color="1A3A5C")
            ft_solo = Font(name="Segoe UI", size=10, color="5B2C83")
            fill_h  = PatternFill("solid", fgColor="1A3A5C")
            fill_t  = PatternFill("solid", fgColor="1D7A4A")
            fill_i  = PatternFill("solid", fgColor="EEF4FB")
            fill_s  = PatternFill("solid", fgColor="EDE4F5")
            al_c = Alignment(horizontal="center", vertical="center")
            al_l = Alignment(horizontal="left", vertical="center", wrap_text=True)
            al_r = Alignment(horizontal="right", vertical="center")
            brd  = Border(bottom=Side(style="thin", color="CCCCCC"))
            f_q, f_p, f_t = '#,##0.00', '"$"#,##0.00', '"$"#,##0'
            fill_mod = {"subc": PatternFill("solid", fgColor="FCE4D6"),
                        "total": PatternFill("solid", fgColor="E2EFDA")}
            headers = ["Rubro", "Ítem", "Descripción", "Modalidad", "Unidad", "Cantidad",
                       "P. Insumo", "P. Parcial", "Total"]
            for i, (h, w) in enumerate(zip(headers, [8, 8, 55, 24, 9, 12, 14, 14, 16]), 1):
                c = ws.cell(row=1, column=i, value=h)
                c.font, c.fill, c.alignment = ft_hdr, fill_h, al_c
                ws.column_dimensions[c.column_letter].width = w
            ws.row_dimensions[1].height = 22
            ws.sheet_properties.outlinePr.summaryBelow = False

            def fila(r, vals, fmts, font, fill=None, nivel=0):
                alns = [al_c, al_c, al_l, al_l, al_c, al_r, al_r, al_r, al_r]
                for ci, (v, fm, al) in enumerate(zip(vals, fmts, alns), 1):
                    c = ws.cell(row=r, column=ci, value=v)
                    c.font, c.alignment, c.border = font, al, brd
                    if fill:
                        c.fill = fill
                    if fm and v is not None:
                        c.number_format = fm
                if nivel:
                    ws.row_dimensions[r].outlineLevel = nivel

            row, total_general = 2, 0.0
            for idx, it in enumerate(items):
                if it.get("es_rubro"):
                    ws.merge_cells(f"A{row}:I{row}")
                    c = ws.cell(row=row, column=1,
                                value=f"  {it.get('rubro', '')}  —  {it.get('descripcion', '')}")
                    c.font, c.fill, c.alignment = ft_hdr, fill_h, al_l
                    row += 1
                    continue
                cant = it.get("cantidad") or 0.0
                lista = [] if self._precios_tarea.get(idx) else \
                    self.obra.incidencias_item(it, incidencias)
                pu = self._precios_tarea.get(idx) or \
                    sum((precios.get(x["cod_ins"], 0.0) or 0.0) * x["cantidad"] for x in lista)
                total_general += pu * cant
                desc = it.get("descripcion", "")
                solo = it.get("solo_insumos")
                if solo:
                    desc += "   [solo insumos · no suma cantidad]"
                letra = (it.get("subcontrato") or "").strip().upper()
                modalidad = self._texto_modalidad(it.get("cod_tar", ""), letra)
                fila(row, [it.get("rubro", ""), it.get("item", ""), desc, modalidad,
                           it.get("unidad", ""),
                           cant or None, None, pu or None, (pu * cant) or None],
                     [None, None, None, None, None, f_q, None, f_t, f_t],
                     ft_solo if solo else ft_tar, fill_s if solo else None)
                if modalidad and self._grupo_modalidad(letra) in fill_mod:
                    ws.cell(row=row, column=4).fill = fill_mod[self._grupo_modalidad(letra)]
                row += 1
                for x in lista:
                    p = precios.get(x["cod_ins"], 0.0) or 0.0
                    fila(row, ["", "", "    " + cat.get(x["cod_ins"], {}).get("nombre", x["cod_ins"]), "",
                               x.get("unidad", "") or cat.get(x["cod_ins"], {}).get("unidad", ""),
                               x["cantidad"], p or None, (p * x["cantidad"]) or None,
                               (p * x["cantidad"] * cant) or None],
                         [None, None, None, None, None, f_q, f_p, f_t, f_t], ft_ins, fill_i, nivel=1)
                    row += 1
            ws.merge_cells(f"A{row}:H{row}")
            c = ws.cell(row=row, column=1, value="TOTAL GENERAL")
            c.font, c.fill, c.alignment = ft_hdr, fill_t, al_r
            c = ws.cell(row=row, column=9, value=total_general)
            c.font, c.fill, c.alignment, c.number_format = ft_hdr, fill_t, al_r, f_t
            # Leyenda de la columna Modalidad
            row += 2
            ws.cell(row=row, column=3, value="Modalidad:").font = Font(name="Segoe UI", bold=True, size=9)
            for l, d in self._MODALIDAD_LEYENDA:
                row += 1
                c = ws.cell(row=row, column=3, value=f"{l} = {d}")
                c.font = Font(name="Segoe UI", size=9)
                g = self._grupo_modalidad(l)
                if g in fill_mod:
                    c.fill = fill_mod[g]
            ws.freeze_panes = "A2"

            # ── Hoja Insumos: total de cada insumo ────────────────────────
            wi = wb.create_sheet("Insumos")
            for i, (h, w) in enumerate(zip(["Código", "Insumo", "Unidad", "Cantidad",
                                            "P. Unit.", "Total"], [10, 50, 9, 14, 14, 16]), 1):
                c = wi.cell(row=1, column=i, value=h)
                c.font, c.fill, c.alignment = ft_hdr, fill_h, al_c
                wi.column_dimensions[c.column_letter].width = w
            r, tot = 2, 0.0
            for cod, d in sorted(self.obra.calcular_insumos(incidencias).items()):
                p = precios.get(cod, 0.0) or 0.0
                q = d["cantidad_total"]
                tot += p * q
                vals = [cod, cat.get(cod, {}).get("nombre", cod),
                        d.get("unidad") or cat.get(cod, {}).get("unidad", ""),
                        q, p or None, (p * q) or None]
                for ci, (v, fm) in enumerate(zip(vals, [None, None, None, f_q, f_p, f_t]), 1):
                    c = wi.cell(row=r, column=ci, value=v)
                    c.font, c.border = ft_tar, brd
                    if fm and v is not None:
                        c.number_format = fm
                        c.alignment = al_r
                r += 1
            wi.merge_cells(f"A{r}:E{r}")
            c = wi.cell(row=r, column=1, value="TOTAL INSUMOS")
            c.font, c.fill, c.alignment = ft_hdr, fill_t, al_r
            c = wi.cell(row=r, column=6, value=tot)
            c.font, c.fill, c.alignment, c.number_format = ft_hdr, fill_t, al_r, f_t
            wi.freeze_panes = "A2"
            wb.save(ruta)
            dif = abs(tot - total_general) > 1
            messagebox.showinfo("Exportado",
                f"Presupuesto exportado:\n{Path(ruta).name}\n\nHojas: Presupuesto e Insumos."
                + ("\n\nLa hoja Insumos no incluye las tareas con precio directo "
                   "(sin insumos), por eso su total es menor." if dif else ""),
                parent=self)
        except PermissionError:
            messagebox.showerror("Archivo en uso", "Cerralo en Excel y volvé a intentar.",
                                 parent=self)
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e), parent=self)
    def _editar_precio_tarea(self, event=None):
        iid = self.tbl_ppto.identify_row(event.y)
        if not iid or not iid.startswith("tar_"):
            return
        col = self.tbl_ppto.identify_column(event.x)
        if col not in ("#7", "#8"):   # P. Insumo / P. Parcial (el P.U. de la tarea)
            return
        idx = int(iid.split("_")[1])
        items = getattr(self.obra, "items_presupuesto", [])
        if idx >= len(items):
            return
        it     = items[idx]
        desc   = it.get("descripcion", "") or it.get("cod_tar", "")
        unidad = it.get("unidad", "")
        actual = self._precios_tarea.get(idx, "")

        # Cerrar el anterior si sigue abierto
        dlg_prev = getattr(self, "_dlg_precio_tarea", None)
        if dlg_prev and dlg_prev.winfo_exists():
            dlg_prev.destroy()

        def _aplicar(valor):
            if valor > 0:
                self._precios_tarea[idx] = valor
            else:
                self._precios_tarea.pop(idx, None)
            self._cargar_presupuesto()
            self._cargar_tareas()

        # Parent = root Tk (no VentanaObra) para evitar "owned window" de Windows
        # que bloquea el foco aunque no haya grab_set().
        root = self.nametowidget(".")
        dlg = _DlgVal(root, f"Precio directo — ítem {it.get('item','')}", desc, unidad,
                      actual, es_precio=True, on_confirmar=_aplicar)
        # Reposicionar relativo a esta ventana (el __init__ se centra sobre root)
        dlg.update_idletasks()
        x = self.winfo_x() + (self.winfo_width()  - dlg.winfo_width())  // 2
        y = self.winfo_y() + (self.winfo_height() - dlg.winfo_height()) // 2
        dlg.geometry(f"+{x}+{y}")
        self._dlg_precio_tarea = dlg
    def _on_tab_switch(self, idx: int):
        """Carga el contenido del tab activo."""
        if idx == 1:
            self._cargar_tareas()
        elif idx == 2:
            self._cargar_ins()
        elif idx == 3:
            self._cargar_presupuesto()
        elif idx == 4:
            self._cargar_rpt_insumos()
        elif idx == 5:
            self._cargar_rpt_materiales()
        elif idx == 6:
            self._cargar_rpt_mdo()
        elif idx == 7:
            self._cargar_rpt_detalle()
        elif idx == 8 and self._ejecucion:
            self._ejecucion.refrescar()
        elif idx == 9:
            self._cargar_ppto_mdo()
    def _actualizar_st(self):
        items = getattr(self.obra, "items_presupuesto", [])
        n_items = sum(1 for it in items if not it.get("es_rubro"))
        n_vnc   = sum(1 for it in items if not it.get("es_rubro") and it.get("cod_tar"))
        sin_vnc = n_items - n_vnc
        self.lbl_st.config(
            text=f"  {n_items} ítems  |  {n_vnc} vinculados  |  {sin_vnc} sin vincular")
        msg = f"⚠  {sin_vnc} tarea{'s' if sin_vnc!=1 else ''} sin equivalente." if sin_vnc else ""
        if hasattr(self, "lbl_sin_vinculo"):
            self.lbl_sin_vinculo.config(text=msg)
    def _guardar_precios_xlsx(self):
        precios_validos = {c: p for c, p in self._precios.items() if p and p > 0}
        if not precios_validos:
            return 0
        dlg = _DlgGuardarPrecios(self, self._nombre_precios,
                                  self._ruta_precios, CARPETA_PRECIOS)
        self.wait_window(dlg)
        if dlg.ruta_destino is None:
            return 0
        ruta_origen  = self._ruta_precios
        ruta_destino = dlg.ruta_destino
        try:
            import openpyxl
            if ruta_origen and ruta_origen.exists():
                wb = openpyxl.load_workbook(str(ruta_origen))
                ws = wb["Insumos"]
                actualizados = 0
                for row in ws.iter_rows(min_row=2):
                    if row[0].value is None:
                        continue
                    cod = str(row[0].value).strip()
                    if cod in precios_validos:
                        row[3].value = precios_validos[cod]
                        actualizados += 1
                wb.save(str(ruta_destino))
            else:
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = "Insumos"
                ws.append(["Codigo Insumo", "Descripcion", "Unidad", "Precio Unitario"])
                cat = self.maestro["insumos"]
                insumos_obra = self.obra.calcular_insumos(self.maestro["incidencias"])
                actualizados = 0
                for cod in sorted(insumos_obra):
                    ins = cat.get(cod, {})
                    precio = precios_validos.get(cod, None)
                    ws.append([cod, ins.get("nombre", ""),
                               ins.get("unidad", ""), precio])
                    if precio:
                        actualizados += 1
                wb.save(str(ruta_destino))
            self._ruta_precios   = ruta_destino
            self._nombre_precios = ruta_destino.name
            self.var_arch_prc.set(self._nombre_precios)
            return actualizados
        except Exception as e:
            messagebox.showwarning("Precios no guardados", str(e), parent=self)
            return 0
    def _volcar_precios_en_archivo(self) -> str:
        """Pasa los precios de la obra (pestaña 3) al PU_*.xlsx vinculado: actualiza
        los distintos y agrega al final los que faltan. Si hay cambios, deja antes una
        copia en data/. Devuelve un texto para la barra de estado ('' si no hizo nada)."""
        ruta = self._ruta_precios
        if not ruta or not Path(ruta).exists():
            return ""
        ruta = Path(ruta)
        try:
            en_archivo = cargar_precios(str(ruta))
        except Exception as e:
            messagebox.showwarning("Archivo de precios",
                f"No se pudo leer {ruta.name}:\n{e}", parent=self)
            return ""
        nuevos = {c: p for c, p in self._precios.items()
                  if p and p > 0 and abs((en_archivo.get(c) or 0) - p) > 0.004}
        if not nuevos:
            return ""
        from datetime import datetime
        from core.subcontratos import volcar_en_archivo
        bak = self.obra.carpeta_data / \
            f"{ruta.stem}_antes_guardar_{datetime.now():%Y-%m-%d_%H%M%S}{ruta.suffix}"
        try:
            bak.write_bytes(ruta.read_bytes())
            act, agr = volcar_en_archivo(ruta, nuevos, self.maestro["insumos"])
        except PermissionError:
            messagebox.showwarning("Archivo de precios",
                f"{ruta.name} está abierto en Excel: la obra se guardó, pero los "
                f"{len(nuevos)} precios nuevos o cambiados no se pasaron al archivo.\n"
                "Cerralo y volvé a guardar.", parent=self)
            return ""
        return f"  {ruta.name}: {act} precios actualizados, {agr} agregados."

    def _guardar(self, silencioso=False):
        if self.es_etapa:
            self._guardar_etapa()
            return
        try:
            self.obra.precios          = dict(self._precios)
            self.obra.precios_tarea    = {}   # ahora vive en cada ítem ("precio_manual")
            self.obra.archivo_precios  = self._nombre_precios
            self.obra.tareas = {}
            for it in self.obra.items_presupuesto:
                if it.get("es_rubro") or not it.get("cod_tar"):
                    continue
                cod = it["cod_tar"]
                t   = self.maestro["tareas_por_cod"].get(cod, {})
                self.obra.tareas[cod] = {
                    "cod":            cod,
                    "base":           t.get("base", cod),
                    "variante":       t.get("variante", " "),
                    "nombre":         t.get("nombre", ""),
                    "nombre_editado": it.get("descripcion", t.get("nombre", "")),
                    "unidad":         it.get("unidad", t.get("unidad", "")),
                    "rubro":          t.get("rubro", ""),
                    "cantidad":       it.get("cantidad", 0.0),
                    "subcontrato":    it.get("subcontrato", ""),
                }
            if not silencioso and self.obra.ruta_json.exists():
                dlg = _DlgGuardarVersion(self, self.obra)
                self.wait_window(dlg)
                if dlg.accion is None:
                    return
                if dlg.accion == "pisar":
                    self.obra.version = dlg.version_destino
                    self.obra.guardar(nueva_version=False, nota=dlg.nota)
                else:
                    self.obra.guardar(nueva_version=True, nota=dlg.nota)
            else:
                self.obra.guardar(nueva_version=False, nota="")
            txt_pu = self._volcar_precios_en_archivo()
            if not silencioso:
                ver = f"obra{self.obra.version:03d}.json"
                self.lbl_st.config(text=f"  Guardado en {ver}.{txt_pu}")
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e), parent=self)


    # ═══════════════════════════════════════════════════════════════
    #  Exportar Detalle de Tareas (valores numéricos)
    # ═══════════════════════════════════════════════════════════════

    def _exportar_rpt_detalle(self):
        """Exporta Detalle de Tareas a Excel con valores numéricos."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        import os

        items_ppto  = getattr(self.obra, "items_presupuesto", [])
        incidencias = self.maestro["incidencias"]
        cat         = self.maestro["insumos"]

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Detalle de Tareas"

        headers = ["Rubro", "Item", "Descripcion", "Unidad",
                   "Cantidad", "P.Unitario", "P.Total"]
        ws.append(headers)
        for cell in ws[1]:
            cell.font      = Font(bold=True, color="FFFFFF")
            cell.fill      = PatternFill("solid", fgColor="1D5A2A")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        COLOR_RUB  = "D4EDDA"
        COLOR_TOT  = "1D5A2A"
        COLOR_PAR  = "FFFFFF"
        COLOR_IMPAR = "F0F4FA"
        COLOR_INSA  = "EEF4FB"
        COLOR_INSB  = "E4ECF7"
        COLOR_SIN   = "FDE8E8"

        def _add(vals, bg, fg="000000", bold=False):
            ws.append(vals)
            ri = ws.max_row
            for cell in ws[ri]:
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.font = Font(bold=bold, color=fg)
            # Alinear columnas numéricas a la derecha
            for ci in (5, 6, 7):
                ws.cell(ri, ci).alignment = Alignment(horizontal="right")

        i_tar      = 0
        rub_counts = {}
        cur_rub_idx = None
        suma_total  = 0.0

        for idx, it in enumerate(items_ppto):
            if it.get("es_rubro"):
                cur_rub_idx = idx
                rub_counts[cur_rub_idx] = 0
                _add([it.get("rubro", ""), "", it.get("descripcion", ""),
                      "", "", "", ""],
                     COLOR_RUB, bold=True)
                continue

            cod_tar = it.get("cod_tar", "")
            subcont = (it.get("subcontrato") or "").strip().upper()
            cant    = it.get("cantidad") or 0.0
            desc    = it.get("descripcion", "")
            unidad  = it.get("unidad", "")
            rub     = it.get("rubro", "")
            rub_counts[cur_rub_idx] = rub_counts.get(cur_rub_idx, 0) + 1
            item_num = f"{rub_counts[cur_rub_idx]:02d}"

            if not cod_tar:
                _add([rub, item_num, f"[sin vincular]  {desc}",
                      unidad, cant or None, None, None],
                     COLOR_SIN)
                continue

            lista_inc  = self.obra.incidencias_item(it, incidencias, fallback=True)
            p_unit = self._precios_tarea.get(idx)
            if p_unit is None:
                p_unit = sum(
                    (self._precios.get(inc["cod_ins"], 0.0) or 0.0)
                    * inc.get("cantidad", 0.0)
                    for inc in lista_inc
                ) or None
            p_total = (p_unit * cant) if (p_unit is not None and cant) else None
            if p_total is not None:
                suma_total += p_total

            bg = COLOR_PAR if i_tar % 2 == 0 else COLOR_IMPAR
            cod_label = cod_tar + subcont if subcont else cod_tar
            _add([rub, item_num, f"{desc}  [{cod_label}]",
                  unidad, cant or None, p_unit, p_total], bg)

            # Insumos expandidos
            for j, inc in enumerate(lista_inc):
                cod_ins    = inc["cod_ins"]
                nombre_ins = cat.get(cod_ins, {}).get("nombre", cod_ins)
                unidad_ins = inc.get("unidad") or cat.get(cod_ins, {}).get("unidad", "")
                inc_cant   = inc.get("cantidad", 0)
                total_ins  = inc_cant * cant
                p_ins_u    = self._precios.get(cod_ins)
                p_ins_t    = (p_ins_u * total_ins) if p_ins_u is not None else None
                bg_ins = COLOR_INSA if j % 2 == 0 else COLOR_INSB
                _add(["", "", f"    {nombre_ins}",
                      unidad_ins, total_ins or None, p_ins_u, p_ins_t],
                     bg_ins, fg="1A3A5C")
            i_tar += 1

        # Fila TOTAL
        _add(["", "TOTAL", "", "", "", "", suma_total or None],
             COLOR_TOT, fg="FFFFFF", bold=True)

        # Ancho automático de columnas
        col_widths = [10, 6, 50, 10, 12, 14, 14]
        for i, w in enumerate(col_widths, 1):
            ws.column_dimensions[
                openpyxl.utils.get_column_letter(i)].width = w

        obra_nombre = (getattr(self.obra, "nombre", None) or
                       getattr(self.obra, "titulo", None) or "obra")
        nombre_safe = "".join(c for c in obra_nombre if c.isalnum() or c in " _-")
        nombre_archivo = f"{nombre_safe}_Detalle_de_Tareas.xlsx"
        from pathlib import Path
        ruta = Path(str(self.obra.carpeta)) / nombre_archivo
        try:
            wb.save(str(ruta))
            os.startfile(str(ruta))
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e), parent=self)

    # ═══════════════════════════════════════════════════════════════
    #  Barra de tabs personalizada
    # ═══════════════════════════════════════════════════════════════

    # ═══════════════════════════════════════════════════════════════
    #  Modo etapa (core/obra_etapa.py)
    # ═══════════════════════════════════════════════════════════════
    def _avisar_precios_distintos(self):
        cods = self.obra.diferencias_precio
        cat = self.maestro["insumos"]
        lista = "\n".join(f"  {c}  {cat.get(c, {}).get('nombre', '')}" for c in cods[:12])
        if len(cods) > 12:
            lista += f"\n  ... y {len(cods) - 12} más"
        messagebox.showinfo("Precios distintos según la tarea",
            "En esta etapa hay insumos con precios distintos según la tarea:\n\n"
            f"{lista}\n\nAcá se muestra un solo precio por insumo. Si no lo cambiás, "
            "cada tarea conserva el suyo al guardar (se ven en «Detalle de etapa…»).",
            parent=self)

    def _datos_etapa(self):
        """(etapa armada con lo que hay en pantalla, filas omitidas). No escribe."""
        self.obra.archivo_precios = self._nombre_precios
        return self.obra.armar_etapa(self.maestro, dict(self._precios))

    def _guardar_etapa(self):
        from core import etapas as E
        from tkinter import simpledialog
        data = self.obra.carpeta_data
        ejec = E.cargar_ejecucion(data)
        if not ejec:
            messagebox.showerror("Sin Original",
                "La obra no tiene Original definido.", parent=self)
            return
        self.obra.ejec = ejec
        etapa, omitidas = self._datos_etapa()
        nom = self.var_nom_etapa.get().strip()
        if nom == self._nom_etapa_ini.strip():
            # No se cambió en esta ventana: respetar el nombre que tenga en disco
            # (pudo cambiarse desde Ejecución con esta ventana abierta).
            nom = self._nombre_etapa_en_disco(etapa) or nom
        etapa["nombre"] = nom
        if omitidas:
            if not messagebox.askyesno("Filas sin tarea",
                    "Estas filas no tienen tarea vinculada ni precio y no se guardan:\n\n"
                    + "\n".join(f"  • {d}" for d in omitidas[:10])
                    + "\n\n¿Guardar igual?", parent=self):
                return
        if not etapa["items"]:
            messagebox.showinfo("Etapa vacía", "La etapa no tiene tareas.", parent=self)
            return
        if not (etapa.get("nombre") or "").strip():
            nom = simpledialog.askstring("Nombre de la etapa",
                f"Nombre para la {E.nombre_etapa(etapa)}:", parent=self)
            if nom is None:
                return
            etapa["nombre"] = nom.strip()
        falt = sum(1 for i in etapa["items"] if i.get("sin_precio"))
        if falt and not messagebox.askyesno("Insumos sin precio",
                f"{falt} tareas tienen insumos sin precio. ¿Guardar igual?", parent=self):
            return
        if etapa.get("variante"):
            E.guardar_variante(data, etapa, etapa["variante"])
            msg = f"{E.nombre_etapa(etapa)} guardada."
        elif self.obra.variantes_cambiadas(etapa):
            reg = E.registro(ejec)
            txt = lambda s: s or "propia"
            lista = "\n".join(
                f"  • {i['clave']} {i['descripcion'][:40]}:  Original "
                f"{txt(reg.get(i['clave'], {}).get('subcontrato', ''))} → acá {txt(i['subcontrato'])}"
                for i in self.obra.variantes_cambiadas(etapa)[:10])
            if not messagebox.askyesno("Tareas en otra variante",
                    "Estas tareas están en una variante distinta de la del Original:\n\n"
                    f"{lista}\n\n"
                    "La etapa real no se puede guardar así. ¿Guardarla como nueva "
                    "Variante? (no suma al ejecutado ni cambia estados)\n\n"
                    "Para guardar la etapa real, cambiá la variante en «2. Tareas» "
                    "(columna Subc.) y volvé a guardar.", parent=self):
                return
            etapa["variante"] = E.guardar_variante(data, etapa)
            msg = f"Guardada como {E.nombre_etapa(etapa)}."
        else:
            for i in etapa["items"]:     # las agregadas que estaban 'a realizar' → en curso
                if E.estado(ejec, i["clave"]) == "a_realizar":
                    ejec["estados"][i["clave"]] = "en_curso"
            E.guardar_etapa(data, ejec, etapa)
            msg = f"{E.nombre_etapa(etapa)} guardada."
        self._recargar_etapa(etapa)
        total = sum(i["cantidad"] * i["pu"] for i in etapa["items"])
        self.lbl_st.config(text=f"  {msg}  Total: $ {self._fmt_pt(total)}")

    def _nombre_etapa_en_disco(self, etapa) -> str:
        """Nombre guardado de la etapa (o variante) `etapa`; '' si no existe."""
        import json
        from core import etapas as E
        if etapa.get("variante"):
            ruta = E.ruta_variante(self.obra.carpeta_data, etapa["numero"], etapa["variante"])
        else:
            ruta = E.ruta_etapa(self.obra.carpeta_data, etapa["numero"])
        try:
            with open(ruta, encoding="utf-8") as f:
                return (json.load(f).get("nombre") or "").strip()
        except (OSError, ValueError):
            return ""

    def _recargar_etapa(self, etapa=None):
        """Vuelve a leer la etapa del disco (la de `etapa` o la abierta) y refresca."""
        import json
        from core import etapas as E
        et = etapa or self.obra.etapa
        if et.get("variante"):
            ruta = E.ruta_variante(self.obra.carpeta_data, et["numero"], et["variante"])
        else:
            ruta = E.ruta_etapa(self.obra.carpeta_data, et["numero"])
        if not ruta.exists():
            return
        with open(ruta, encoding="utf-8") as f:
            etapa = json.load(f)
        self.obra.recargar(etapa, E.cargar_ejecucion(self.obra.carpeta_data), self.maestro)
        self._nom_etapa_ini = self.obra.etapa.get("nombre", "") or ""
        self.var_nom_etapa.set(self._nom_etapa_ini)
        self._precios = igualar_precios(dict(self.obra.precios))
        self._nombre_precios = self.obra.archivo_precios or self._nombre_precios
        self.title(f"Obra {self.obra.titulo}")
        self.lbl_titulo.config(text=self._texto_titulo())
        self._item_sel_idx = None
        self._poblar_iz()
        self._on_tab_switch(self._tab_activo)
        self._actualizar_st()

    def _actualizar_incid_etapa(self):
        """Trae a las tareas de la etapa las incidencias actuales de la base de la obra.
        Respeta los insumos cambiados a mano y los agregados; no toca filas «solo
        insumos» ni tareas con precio directo. Queda en pantalla hasta «Guardar etapa»."""
        from core import etapas as E
        from ui.tab_ejecucion import texto_cambios_incidencias
        inc, cat = self.maestro["incidencias"], self.maestro.get("insumos")
        # Solo las filas que usan su propia lista de insumos (no las cambiadas de tarea)
        filas = [it for it in self.obra.items_presupuesto
                 if not it.get("es_rubro") and "insumos" in it and it.get("clave")
                 and it.get("_ins_de") == E.cod_incidencias(it.get("cod_tar", ""),
                                                             it.get("subcontrato", ""))]
        for it in filas:                    # el precio directo vive en precio_manual
            it["pu_manual"] = it.get("precio_manual") or None
        cambios = E.cambios_incidencias(filas, inc, False, cat)
        if not cambios:
            messagebox.showinfo("Incidencias de la etapa",
                "Las incidencias de la etapa ya coinciden con la base de la obra.",
                parent=self)
            return
        if not messagebox.askokcancel("Actualizar incidencias de la etapa",
                texto_cambios_incidencias(cambios)
                + "\n\nNo se tocan los insumos cambiados a mano ni los agregados.\n"
                  "Queda en pantalla: después apretá «Guardar etapa». ¿Actualizar?",
                parent=self):
            return
        precios = {**self.obra._precios_obra, **self._precios}
        n = E.actualizar_incidencias_items(filas, inc, False, precios, cat,
                                           E.registro(self.obra.ejec))
        for it in filas:                    # insumos nuevos: que tengan precio en la pestaña 3
            for x in it.get("insumos") or []:
                if x.get("precio") and not self._precios.get(x["cod_ins"]):
                    self._precios[x["cod_ins"]] = x["precio"]
        self._on_tab_switch(self._tab_activo)
        self.lbl_st.config(text=f"  {n} tareas con incidencias actualizadas. "
                                "Falta «Guardar etapa».")

    def _detalle_etapa(self):
        """Abre el editor de la etapa (Finaliza, incidencias por tarea, variantes)
        con lo que hay en pantalla. Si se guarda ahí, esta ventana se recarga."""
        import copy
        from types import SimpleNamespace
        from core import etapas as E
        from ui.tab_ejecucion import _DlgVersion
        data = self.obra.carpeta_data
        ejec = E.cargar_ejecucion(data)
        self.obra.ejec = ejec
        etapa, _omitidas = self._datos_etapa()
        tab = SimpleNamespace(v=self, data=data, ejec=ejec, obra=self.obra,
                              refrescar=self._recargar_etapa)
        _DlgVersion(tab, copy.deepcopy(etapa), dict(self._precios),
                    nueva=self.obra.es_nueva)

    def _build_custom_tabbar(self):
        """Frame con botones tk coloreados — reemplaza la tira de tabs nativa."""
        tabbar = tk.Frame(self, bg="#c0c0c0", height=30)
        tabbar.pack(fill="x", padx=8, pady=(8, 0))
        tabbar.pack_propagate(False)
        self._tab_btns  = {}
        self._tab_activo = 0

        # (índice del frame en _tab_frames, texto). Las columnas de la barra
        # siguen el orden de estas listas.
        TRABAJO = [
            (0, "  1. Rubros  "),
            (1, "  2. Tareas  "),
            (2, "  3. Insumos y precios  "),
            (3, "  4. Presupuesto  "),
            (9, "  5. MdeO  "),
        ] + ([] if self.es_etapa else [(8, "  6. Ejecución  ")])
        INFORMES_TABS = [
            (4, "  Insumos  "),
            (5, "  Materiales  "),
            (6, "  Mano de Obra  "),
            (7, "  Detalle Tareas  "),
        ]

        col = 0
        for idx, text in TRABAJO:
            btn = tk.Button(tabbar, text=text, font=FUENTE_S,
                            relief="flat", borderwidth=0, cursor="hand2",
                            command=lambda i=idx: self._select_nb(i))
            btn.grid(row=0, column=col, sticky="nsew", ipadx=4, ipady=3)
            self._tab_btns[idx] = btn
            col += 1

        # Lengueta INFORMES — amarilla, columna con weight=1
        lbl_inf = tk.Label(tabbar, text=" INFORMES ",
                           bg="#f5c400", fg="#333333",
                           font=("Segoe UI", 7, "bold"), anchor="center")
        lbl_inf.grid(row=0, column=col, sticky="nsew")
        tabbar.grid_columnconfigure(col, weight=1)   # col INFORMES se expande
        col += 1

        for idx, text in INFORMES_TABS:
            btn = tk.Button(tabbar, text=text, font=FUENTE_S,
                            relief="flat", borderwidth=0, cursor="hand2",
                            command=lambda i=idx: self._select_nb(i))
            btn.grid(row=0, column=col, sticky="nsew", ipadx=4, ipady=3)
            self._tab_btns[idx] = btn
            col += 1

        self._actualizar_estilos_tabbar()

    def _select_nb(self, idx: int):
        """Muestra el frame del tab idx y oculta los demas."""
        for i, frm in enumerate(self._tab_frames):
            if i == idx:
                frm.place(relx=0, rely=0, relwidth=1, relheight=1)
                frm.lift()
            else:
                frm.place_forget()
        self._tab_activo = idx
        self._actualizar_estilos_tabbar()
        self._on_tab_switch(idx)

    def _actualizar_estilos_tabbar(self):
        idx = getattr(self, "_tab_activo", 0)
        for i, btn in self._tab_btns.items():
            if i < 4 or i in (8, 9):   # trabajo
                bg = COLOR_HDR  if i == idx else "#dce8f0"
                fg = "white"    if i == idx else COLOR_HDR
            else:       # informe
                bg = COLOR_VERDE if i == idx else "#d4e8d4"
                fg = "white"     if i == idx else "#1d5a2a"
            btn.config(bg=bg, fg=fg)

    # ═══════════════════════════════════════════════════════════════
    #  INFORMES
    # ═══════════════════════════════════════════════════════════════

    @staticmethod
    @staticmethod
    def _fmt_q(v, dec=3) -> str:
        """Cantidad: notación argentina, `dec` decimales."""
        s = f"{v:,.{dec}f}"                          # "1,234.567"
        return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")  # "1.234,567"

    @classmethod
    def _fmt_inc(cls, v) -> str:
        """Incidencia con 2 decimales; las menores a 0,01 con 4 para no mostrar 0,00."""
        from decimal import Decimal, ROUND_HALF_UP
        v = v or 0.0
        dec = 4 if 0 < abs(v) < 0.005 else 2
        v = float(Decimal(repr(v)).quantize(Decimal(1).scaleb(-dec), ROUND_HALF_UP))
        return cls._fmt_q(v, dec)

    @staticmethod
    def _fmt_pu(v) -> str:
        """Precio Unitario: #.##0,00  (notación argentina, 2 decimales)."""
        s = f"{v:,.2f}"                          # "1,234.56"
        return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")  # "1.234,56"

    def _a_compra(self, cod_ins: str, unidad: str, cant: float, precio):
        """Pasa cantidad y precio de la unidad técnica (kg, m3, l...) a la unidad de
        compra del insumo (bolsa, panel, barra...), si tiene factor cargado.
        Devuelve (unidad, cantidad, precio, a_comprar); a_comprar es la cantidad
        redondeada hacia arriba (None si el insumo no tiene unidad de compra).
        El subtotal no cambia: cantidad/factor × precio·factor."""
        import math
        ins = self.maestro["insumos"].get(cod_ins, {})
        f   = ins.get("factor_compra") or 0.0
        uc  = ins.get("unidad_compra") or ""
        if f <= 0 or not uc:
            return unidad, cant, precio, None
        cant_c = cant / f
        return (uc, cant_c, precio * f if precio is not None else None,
                math.ceil(round(cant_c, 6)))

    @classmethod
    def _fmt_pp(cls, v) -> str:
        """P. Parcial y Total en 4. Presupuesto: sin decimales, salvo los
        importes menores a 1 (0,nn), que van con 2."""
        v = v or 0.0
        return cls._fmt_pu(v) if 0 < abs(v) < 1 else cls._fmt_pt(v)

    @staticmethod
    def _fmt_pt(v) -> str:
        """Precio Total: #.##0  (notación argentina, sin decimales)."""
        return f"{round(v):,}".replace(",", ".")  # "1.234"

    @staticmethod
    def _tipo_insumo(desc: str) -> str:
        """Clasifica un insumo: 'mdo' (mano de obra propia), 'subcontrato' o 'material'.
        Los subcontratos se llaman 'Subcontrato\u2026', 'M. de Obra\u2026' (variantes S/E/X/M)
        o 'Mat. y MdeO\u2026' (variantes T)."""
        d = desc.strip().lower()
        if d.startswith(("oficial", "ayudante", "prestaci\u00f3n mano", "prestacion mano")):
            return "mdo"
        if d.startswith(("subcontrato", "m. de obra", "mat. y mdeo")):
            return "subcontrato"
        return "material"

    def _make_rpt_tabla(self, parent, titulo, cols, anchos, textos, anclas,
                        cmd_actualizar, export_fn=None):
        """Arma la estructura estandar de una pestana de informe."""
        hdr = tk.Frame(parent, bg=COLOR_VERDE, height=36)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text=f"  {titulo}", bg=COLOR_VERDE, fg="white",
                 font=FUENTE_B).pack(side="left", padx=8)
        # Botón Exportar — se conecta al tbl después de crearlo (via lista mutable)
        _tbl_ref = [None]
        def _exportar():
            if export_fn is not None:
                export_fn()
            else:
                self._exportar_rpt(_tbl_ref[0], titulo, textos, cols)
        tk.Button(hdr, text="Exportar", bg="#155c38", fg="white",
                  font=FUENTE_S, relief="flat", padx=8, pady=2,
                  cursor="hand2", command=_exportar
                  ).pack(side="right", padx=8, pady=4)
        lbl = tk.Label(parent, text="", bg="#e8f0f8",
                       font=FUENTE_B, anchor="e", fg=COLOR_HDR, pady=4, padx=12)
        lbl.pack(side="bottom", fill="x", padx=8, pady=(0, 4))
        tbl = ttk.Treeview(parent, columns=cols, show="headings", selectmode="browse")
        _tbl_ref[0] = tbl
        for c in cols:
            tbl.heading(c, text=textos[c])
            tbl.column(c, width=anchos[c], minwidth=24, anchor=anclas.get(c, "center"))
        scr = ttk.Scrollbar(parent, orient="vertical", command=tbl.yview)
        tbl.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 8))
        tbl.pack(fill="both", expand=True, padx=(8, 0), pady=(4, 0))
        tbl.tag_configure("par",     background="#ffffff")
        tbl.tag_configure("impar",   background="#f0f4fa")
        tbl.tag_configure("rub_hdr", background="#d4edda",
                          font=("Segoe UI", 10, "bold"))
        tbl.tag_configure("sin_vnc", background="#fde8e8")
        tbl.tag_configure("ins_a",   background="#eef4fb",
                          foreground="#1a3a5c", font=("Segoe UI", 9))
        tbl.tag_configure("ins_b",   background="#e4ecf7",
                          foreground="#1a3a5c", font=("Segoe UI", 9))
        tbl.tag_configure("total_row", background="#1d5a2a", foreground="white",
                          font=("Segoe UI", 10, "bold"))
        return tbl, lbl

    @staticmethod
    def _vals_txt(tbl, iid) -> list:
        """Valores de una fila tal como se ven, como texto. tbl.item()["values"]
        pasa "0115" o "01" a número y se pierden los ceros de adelante."""
        return [str(v) for v in tbl.tk.splitlist(tbl.tk.call(tbl, "item", iid, "-values"))]

    def _exportar_rpt(self, tbl, titulo, textos, cols):
        """Exporta el contenido de una pestaña de informe a un archivo Excel."""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        import os
        from pathlib import Path
        from tkinter import messagebox

        if tbl is None:
            return

        _textos = lambda iid: self._vals_txt(tbl, iid)

        # Recolectar filas: adjuntas + hijos detachados (Detalle Tareas)
        all_rows = []
        for iid in tbl.get_children(""):
            vals = _textos(iid)
            tags = list(tbl.item(iid).get("tags") or [])
            all_rows.append((vals, tags))
            if hasattr(self, "_det_children") and iid in self._det_children:
                for child in self._det_children[iid]:
                    try:
                        cvals = _textos(child)
                        ctags = list(tbl.item(child).get("tags") or [])
                        all_rows.append((cvals, ctags))
                    except Exception:
                        pass

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = titulo[:31]

        # Encabezado
        headers = [textos[c] for c in cols]
        ws.append(headers)
        for cell in ws[1]:
            cell.font      = Font(bold=True, color="FFFFFF")
            cell.fill      = PatternFill("solid", fgColor="1D5A2A")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 18

        # Filas de datos
        COLOR_RUB  = "D4EDDA"
        COLOR_TOT  = "1D5A2A"
        COLOR_JOR  = "C8E6C9"
        COLOR_PAR  = "FFFFFF"
        COLOR_IMPAR = "F0F4FA"
        COLOR_INSA  = "EEF4FB"
        COLOR_INSB  = "E4ECF7"
        COLOR_SIN   = "FDE8E8"

        fill_map = {
            "total_row": (COLOR_TOT, "FFFFFF", True),
            "jornal_row": (COLOR_JOR, "1B5E20", True),
            "subtot_row": ("E8F0E8", "1D5A2A", True),
            "rub_hdr":   (COLOR_RUB,  "000000", True),
            "par":       (COLOR_PAR,  "000000", False),
            "impar":     (COLOR_IMPAR,"000000", False),
            "ins_a":     (COLOR_INSA, "1A3A5C", False),
            "ins_b":     (COLOR_INSB, "1A3A5C", False),
            "sin_vnc":   (COLOR_SIN,  "000000", False),
        }

        for vals, tags in all_rows:
            ws.append(vals)
            ri = ws.max_row
            bg, fg, bold = COLOR_PAR, "000000", False
            for tag in tags:
                if tag in fill_map:
                    bg, fg, bold = fill_map[tag]
                    break
            for cell in ws[ri]:
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.font = Font(bold=bold, color=fg)
                cell.number_format = "@"          # texto: conserva los ceros

        # Anchos de columna automáticos
        for col_cells in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col_cells), default=8)
            ws.column_dimensions[col_cells[0].column_letter].width = min(max_len + 4, 55)

        # Guardar en carpeta de la obra
        obra_nombre = (getattr(self.obra, "nombre", None) or
                       getattr(self.obra, "titulo", None) or "obra")
        nombre_safe = "".join(c for c in obra_nombre if c.isalnum() or c in " _-")
        titulo_safe = titulo.replace(" ", "_")
        nombre_archivo = f"{nombre_safe}_{titulo_safe}.xlsx"
        carpeta = Path(str(self.obra.carpeta))
        ruta = carpeta / nombre_archivo

        try:
            wb.save(str(ruta))
            os.startfile(str(ruta))
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e))

    # ── Insumos (todos) ─────────────────────────────────────────────
    def _build_rpt_insumos(self):
        cols    = ("cod", "nombre", "unidad", "cantidad", "p_unitario", "p_total", "acum")
        anchos  = {"cod": 80, "nombre": 270, "unidad": 60, "cantidad": 90,
                   "p_unitario": 100, "p_total": 100, "acum": 72}
        textos  = {"cod": "Codigo", "nombre": "Insumo",
                   "unidad": "Unidad", "cantidad": "Cantidad",
                   "p_unitario": "P.Unitario", "p_total": "P.Total", "acum": "% Acum."}
        anclas  = {"cod": "w", "nombre": "w", "unidad": "center", "cantidad": "e",
                   "p_unitario": "e", "p_total": "e", "acum": "e"}
        self.tbl_rpt_ins, self.lbl_rpt_ins = self._make_rpt_tabla(
            self.tab_rpt_ins, "Listado de Insumos",
            cols, anchos, textos, anclas, self._cargar_rpt_insumos)
        self._ins_ptmap = {}
        self._ins_stot  = 0.0
        _asc_ins = [True]
        def _sort_ins():
            tbl  = self.tbl_rpt_ins
            kids = list(tbl.get_children(""))
            data = [(tbl.item(k)["values"], k)
                    for k in kids if "total_row" not in (tbl.item(k)["tags"] or [])]
            def _n(v):
                try: return float(str(v[-2]).replace(".", "").replace(",", "."))
                except: return -1
            data.sort(key=lambda x: _n(x[0]), reverse=not _asc_ins[0])
            _asc_ins[0] = not _asc_ins[0]
            for i, (_, k) in enumerate(data):
                tbl.move(k, "", i)
            for k in kids:
                if "total_row" in (tbl.item(k)["tags"] or []):
                    tbl.move(k, "", "end")
            # recalcular % acumulado en el nuevo orden
            acum = 0.0
            for k in tbl.get_children(""):
                if "total_row" in (tbl.item(k)["tags"] or []):
                    continue
                pt = self._ins_ptmap.get(k, 0.0)
                if self._ins_stot:
                    acum += pt / self._ins_stot * 100
                vals = self._vals_txt(tbl, k)
                vals[-1] = f"{acum:.1f}%" if self._ins_stot else ""
                tbl.item(k, values=vals)
        self.tbl_rpt_ins.heading("p_total", text="P.Total ↕", command=_sort_ins)

    def _cargar_rpt_insumos(self, tipo=None):
        for item in self.tbl_rpt_ins.get_children():
            self.tbl_rpt_ins.delete(item)
        insumos_raw = self.obra.calcular_insumos(self.maestro["incidencias"])
        if not insumos_raw:
            self.tbl_rpt_ins.insert("", "end",
                values=("", "Sin tareas o cantidades cargadas.", "", "", "", ""))
            self.lbl_rpt_ins.config(text="")
            return
        cat = self.maestro["insumos"]
        i = 0
        suma_total = 0.0
        rows_pt    = []   # [(iid, p_total_num)]
        for cod_ins, datos in sorted(insumos_raw.items()):
            nombre = cat.get(cod_ins, {}).get("nombre", cod_ins)
            unidad = datos.get("unidad") or cat.get(cod_ins, {}).get("unidad", "")
            cant   = datos["cantidad_total"]
            if tipo and self._tipo_insumo(nombre) != tipo:
                continue
            p_unit  = self._precios.get(cod_ins)
            p_total = p_unit * cant if p_unit is not None else None
            unidad, cant, p_unit, _ = self._a_compra(cod_ins, unidad, cant, p_unit)
            pt_num  = p_total if p_total is not None else 0.0
            if p_total is not None:
                suma_total += p_total
            p_u_str = self._fmt_pu(p_unit)  if p_unit  is not None else ""
            p_t_str = self._fmt_pt(p_total) if p_total is not None else ""
            tag     = "par" if i % 2 == 0 else "impar"
            orig_vals = [cod_ins, nombre, unidad, self._fmt_q(cant, 2), p_u_str, p_t_str, ""]
            iid = self.tbl_rpt_ins.insert("", "end", tags=(tag,), values=orig_vals)
            rows_pt.append((iid, pt_num, orig_vals))
            i += 1
        # calcular % acumulado
        self._ins_ptmap = {iid: pt for iid, pt, _ in rows_pt}
        self._ins_stot  = suma_total
        acum = 0.0
        for iid, pt, orig_vals in rows_pt:
            if suma_total:
                acum += pt / suma_total * 100
            orig_vals[-1] = f"{acum:.1f}%" if suma_total else ""
            self.tbl_rpt_ins.item(iid, values=orig_vals)
        self.tbl_rpt_ins.insert("", "end", iid="ins_total_row", tags=("total_row",),
            values=("", "TOTAL", "", "", "", self._fmt_pt(suma_total), "100%"))
        label = {None: "Todos", "material": "Materiales",
                 "mdo": "M. de Obra", "subcontrato": "Subcontratos"}.get(tipo, tipo)
        self.lbl_rpt_ins.config(text=f"{label}: {i} insumos")

    # ── Materiales ──────────────────────────────────────────────────
    def _build_rpt_materiales(self):
        cols    = ("cod", "nombre", "unidad", "cantidad", "p_unitario", "p_total", "acum")
        anchos  = {"cod": 80, "nombre": 260, "unidad": 130, "cantidad": 90,
                   "p_unitario": 100, "p_total": 100, "acum": 72}
        textos  = {"cod": "Codigo", "nombre": "Material",
                   "unidad": "Unidad", "cantidad": "Cantidad",
                   "p_unitario": "P.Unitario", "p_total": "P.Total", "acum": "% Acum."}
        anclas  = {"cod": "w", "nombre": "w", "unidad": "center", "cantidad": "e",
                   "p_unitario": "e", "p_total": "e", "acum": "e"}
        self.tbl_rpt_mat, self.lbl_rpt_mat = self._make_rpt_tabla(
            self.tab_rpt_mat, "Materiales",
            cols, anchos, textos, anclas, self._cargar_rpt_materiales)
        self._mat_ptmap = {}
        self._mat_stot  = 0.0
        _asc_mat = [True]
        def _sort_mat():
            tbl  = self.tbl_rpt_mat
            kids = list(tbl.get_children(""))
            data = [(tbl.item(k)["values"], k)
                    for k in kids if "total_row" not in (tbl.item(k)["tags"] or [])]
            def _n(v):
                try: return float(str(v[-2]).replace(".", "").replace(",", "."))
                except: return -1
            data.sort(key=lambda x: _n(x[0]), reverse=not _asc_mat[0])
            _asc_mat[0] = not _asc_mat[0]
            for i, (_, k) in enumerate(data):
                tbl.move(k, "", i)
            for k in kids:
                if "total_row" in (tbl.item(k)["tags"] or []):
                    tbl.move(k, "", "end")
            acum = 0.0
            for k in tbl.get_children(""):
                if "total_row" in (tbl.item(k)["tags"] or []):
                    continue
                pt = self._mat_ptmap.get(k, 0.0)
                if self._mat_stot:
                    acum += pt / self._mat_stot * 100
                vals = self._vals_txt(tbl, k)
                vals[-1] = f"{acum:.1f}%" if self._mat_stot else ""
                tbl.item(k, values=vals)
        self.tbl_rpt_mat.heading("p_total", text="P.Total ↕", command=_sort_mat)

    def _cargar_rpt_materiales(self):
        for item in self.tbl_rpt_mat.get_children():
            self.tbl_rpt_mat.delete(item)
        insumos_raw = self.obra.calcular_insumos(self.maestro["incidencias"])
        # Insumos que se compran juntos (p.ej. 1412 cemento p/espolvoreado → 1411
        # cemento): en el informe de Materiales van sumados en una sola línea.
        insumos_raw = {k: dict(v) for k, v in (insumos_raw or {}).items()}
        for cod, destino in SUMAR_EN_MATERIALES.items():
            if cod in insumos_raw:
                d = insumos_raw.pop(cod)
                if destino in insumos_raw:
                    insumos_raw[destino]["cantidad_total"] += d["cantidad_total"]
                else:
                    d["unidad"] = d.get("unidad") or self.maestro["insumos"].get(destino, {}).get("unidad", "")
                    insumos_raw[destino] = d
        if not insumos_raw:
            self.tbl_rpt_mat.insert("", "end",
                values=("", "Sin tareas o cantidades cargadas.", "", "", "", ""))
            self.lbl_rpt_mat.config(text="")
            return
        cat = self.maestro["insumos"]
        i = 0
        suma_total = 0.0
        rows_pt    = []
        for cod_ins, datos in sorted(insumos_raw.items()):
            nombre = cat.get(cod_ins, {}).get("nombre", cod_ins)
            if self._tipo_insumo(nombre) != "material":
                continue
            unidad  = datos.get("unidad") or cat.get(cod_ins, {}).get("unidad", "")
            cant    = datos["cantidad_total"]
            p_unit  = self._precios.get(cod_ins)
            p_total = p_unit * cant if p_unit is not None else None
            # Unidad de compra (bolsa, panel, barra...) si la tiene. La cantidad es la que
            # hay que comprar, entera y redondeada hacia arriba; el total es cantidad × precio.
            import math
            unidad, cant, p_unit, a_comprar = self._a_compra(cod_ins, unidad, cant, p_unit)
            cant    = a_comprar if a_comprar is not None else math.ceil(round(cant, 6))
            p_total = p_unit * cant if p_unit is not None else None
            pt_num  = p_total if p_total is not None else 0.0
            if p_total is not None:
                suma_total += p_total
            p_u_str = self._fmt_pu(p_unit)  if p_unit  is not None else ""
            p_t_str = self._fmt_pt(p_total) if p_total is not None else ""
            c_str   = self._fmt_pt(cant)
            tag     = "par" if i % 2 == 0 else "impar"
            orig_vals = [cod_ins, nombre, unidad, c_str, p_u_str, p_t_str, ""]
            iid = self.tbl_rpt_mat.insert("", "end", tags=(tag,), values=orig_vals)
            rows_pt.append((iid, pt_num, orig_vals))
            i += 1
        self._mat_ptmap = {iid: pt for iid, pt, _ in rows_pt}
        self._mat_stot  = suma_total
        acum = 0.0
        for iid, pt, orig_vals in rows_pt:
            if suma_total:
                acum += pt / suma_total * 100
            orig_vals[-1] = f"{acum:.1f}%" if suma_total else ""
            self.tbl_rpt_mat.item(iid, values=orig_vals)
        self.tbl_rpt_mat.insert("", "end", iid="mat_total_row", tags=("total_row",),
            values=("", "TOTAL", "", "", "", self._fmt_pt(suma_total), "100%"))
        self.lbl_rpt_mat.config(text=f"Materiales: {i} items")

    # ── Mano de Obra ────────────────────────────────────────────────
    def _build_rpt_mdo(self):
        cols    = ("cod", "nombre", "unidad", "cantidad", "p_unitario", "p_total")
        anchos  = {"cod": 80, "nombre": 310, "unidad": 60, "cantidad": 100,
                   "p_unitario": 110, "p_total": 110}
        textos  = {"cod": "Codigo", "nombre": "Categoria M. de Obra",
                   "unidad": "Unidad", "cantidad": "Cantidad",
                   "p_unitario": "P.Unitario", "p_total": "P.Total"}
        anclas  = {"cod": "w", "nombre": "w", "unidad": "center", "cantidad": "e",
                   "p_unitario": "e", "p_total": "e"}
        self.tbl_rpt_mdo, self.lbl_rpt_mdo = self._make_rpt_tabla(
            self.tab_rpt_mdo, "Mano de Obra",
            cols, anchos, textos, anclas, self._cargar_rpt_mdo)
        _asc_mdo = [True]
        def _sort_mdo():
            # Ordena por P.Total dentro de cada bloque (propia / subcontratos);
            # las filas de subtotal, jornales y total quedan al pie de su bloque.
            tbl = self.tbl_rpt_mdo
            kids = list(tbl.get_children(""))
            _fixed = {"total_row", "jornal_row", "subtot_row"}
            def _n(v):
                try: return float(str(v[-1]).replace(".", "").replace(",", "."))
                except: return -1
            orden = []
            for sec in ("sec_p", "sec_s", "sec_t"):
                filas = [k for k in kids if sec in (tbl.item(k)["tags"] or [])]
                data = [k for k in filas if not (_fixed & set(tbl.item(k)["tags"] or []))]
                data.sort(key=lambda k: _n(tbl.item(k)["values"]), reverse=not _asc_mdo[0])
                orden += data + [k for k in filas if k not in data]
            _asc_mdo[0] = not _asc_mdo[0]
            for i, k in enumerate(orden):
                tbl.move(k, "", i)
        self.tbl_rpt_mdo.heading("p_total", text="P.Total ↕", command=_sort_mdo)

    def _cargar_rpt_mdo(self):
        for item in self.tbl_rpt_mdo.get_children():
            self.tbl_rpt_mdo.delete(item)
        insumos_raw = self.obra.calcular_insumos(self.maestro["incidencias"])
        if not insumos_raw:
            self.tbl_rpt_mdo.insert("", "end",
                values=("", "Sin tareas o cantidades cargadas.", "", "", "", ""))
            self.lbl_rpt_mdo.config(text="")
            return
        cat = self.maestro["insumos"]
        tbl = self.tbl_rpt_mdo
        tbl.tag_configure("jornal_row", background="#c8e6c9", foreground="#1b5e20",
                          font=("Segoe UI", 10, "bold"))
        tbl.tag_configure("subtot_row", background="#e8f0e8", foreground="#1d5a2a",
                          font=("Segoe UI", 10, "bold"))
        _jf = lambda v: f"{v:,.1f}".replace(",", "\x00").replace(".", ",") \
                                   .replace("\x00", ".") if v else ""
        # Clasificar
        propia, subc = [], []
        for cod_ins, datos in sorted(insumos_raw.items()):
            nombre = cat.get(cod_ins, {}).get("nombre", cod_ins)
            tipo = self._tipo_insumo(nombre)
            if tipo == "mdo":
                propia.append((cod_ins, nombre, datos))
            elif tipo == "subcontrato":
                subc.append((cod_ins, nombre, datos))
        i = 0
        def _filas(lista, sec):
            nonlocal i
            total = 0.0
            for cod_ins, nombre, datos in lista:
                unidad  = datos.get("unidad") or cat.get(cod_ins, {}).get("unidad", "")
                cant    = datos["cantidad_total"]
                p_unit  = self._precios.get(cod_ins)
                p_total = p_unit * cant if p_unit is not None else None
                if p_total is not None:
                    total += p_total
                tag = "par" if i % 2 == 0 else "impar"
                tbl.insert("", "end", tags=(tag, sec), values=(
                    cod_ins, nombre, unidad, self._fmt_q(cant, 2),
                    self._fmt_pu(p_unit) if p_unit is not None else "",
                    self._fmt_pt(p_total) if p_total is not None else ""))
                i += 1
            return total
        # ── Mano de obra propia: jornales por horas de oficial y ayudante
        tot_p = 0.0
        if propia:
            tot_p = _filas(propia, "sec_p")
            hs_of = sum(d["cantidad_total"] for _, n, d in propia
                        if n.strip().lower().startswith("oficial"))
            hs_ay = sum(d["cantidad_total"] for _, n, d in propia
                        if n.strip().lower().startswith("ayudante"))
            tbl.insert("", "end", iid="mdo_subtot_p", tags=("subtot_row", "sec_p"),
                values=("", "Subtotal M. de Obra propia", "", "", "", self._fmt_pt(tot_p)))
            for iid, txt, v in (("mdo_jornal_of", "Jornales Oficial",  hs_of / 8),
                                ("mdo_jornal_ay", "Jornales Ayudante", hs_ay / 8),
                                ("mdo_jornal_tot", "Total Jornales", (hs_of + hs_ay) / 8)):
                tbl.insert("", "end", iid=iid, tags=("jornal_row", "sec_p"),
                    values=("", "", "", "", txt, _jf(v)))
        # ── Subcontratos: jornales aproximados de una cuadrilla oficial + ayudante
        tot_s = 0.0
        if subc:
            tot_s = _filas(subc, "sec_s")
            tbl.insert("", "end", iid="mdo_subtot_s", tags=("subtot_row", "sec_s"),
                values=("", "Subtotal Subcontratos", "", "", "", self._fmt_pt(tot_s)))
            p_of, p_ay = self._precios.get("000114"), self._precios.get("000116")
            if p_of and p_ay:
                import math
                jc = math.ceil(round(tot_s / (8 * (p_of + p_ay)), 6))   # redondeo hacia arriba
                tbl.insert("", "end", iid="mdo_jornal_sub", tags=("jornal_row", "sec_s"),
                    values=("", "Subtotal ÷ 8 h × (Oficial + Ayudante)", "", "",
                            "Jornales cuadrilla Of+Ay (aprox.)",
                            f"{jc:,}".replace(",", ".") if jc else ""))
            else:
                tbl.insert("", "end", iid="mdo_jornal_sub", tags=("jornal_row", "sec_s"),
                    values=("", "Falta el precio del Oficial (000114) o del Ayudante (000116)",
                            "", "", "Jornales cuadrilla Of+Ay", ""))
        tbl.insert("", "end", iid="mdo_total_row", tags=("total_row", "sec_t"),
            values=("", "TOTAL", "", "", "", self._fmt_pt(tot_p + tot_s)))
        self.lbl_rpt_mdo.config(
            text=f"M. de Obra propia: {len(propia)}   ·   Subcontratos: {len(subc)}")

    # ── 5. MdeO: presupuesto de mano de obra por ítem ───────────────
    # S sin precio cargado = MdeO propia; E sin precio = W (criterio del usuario).
    _MDO_MODOS = [
        ("",  "Propia", "MdeO propia con mezcla en obra"),
        ("S", "S", "S — Subcontrato MdeO con mezcla en obra (sin precio: = MdeO propia)"),
        ("W", "W", "W — MdeO propia con H° elaborado"),
        ("E", "E", "E — Subcontrato MdeO con H° elaborado (sin precio: = W)"),
        ("M", "M", "M — Subc. MdeO con premezclado (albañilería)"),
    ]
    _MDO_SIN_PRECIO = {"S": "", "E": "W"}

    def _build_ppto_mdo(self):
        cols   = ("rubro", "item", "descripcion", "unidad", "cantidad",
                  "analisis", "p_unitario", "p_total")
        anchos = {"rubro": 42, "item": 42, "descripcion": 300, "unidad": 60,
                  "cantidad": 90, "analisis": 80, "p_unitario": 110, "p_total": 120}
        textos = {"rubro": "Rubro", "item": "Item", "descripcion": "Descripcion",
                  "unidad": "Unidad", "cantidad": "Cantidad", "analisis": "Análisis",
                  "p_unitario": "P.Unit. MdeO", "p_total": "P.Total MdeO"}
        anclas = {"rubro": "center", "item": "center", "descripcion": "w",
                  "unidad": "center", "cantidad": "e", "analisis": "center",
                  "p_unitario": "e", "p_total": "e"}
        f = self.tab_ppto_mdo
        self.tbl_ppto_mdo, self.lbl_ppto_mdo = self._make_rpt_tabla(
            f, "Presupuesto de Mano de Obra", cols, anchos, textos, anclas,
            self._cargar_ppto_mdo)
        self.tbl_ppto_mdo.tag_configure("fallback", foreground="#b05000")
        # Selector de modalidad, entre el encabezado y la tabla
        self._mdo_modo = tk.StringVar(value="")
        sel = tk.Frame(f, bg=COLOR_BG)
        scr = next((w for w in f.pack_slaves() if isinstance(w, ttk.Scrollbar)), None)
        sel.pack(fill="x", padx=8, pady=(6, 0), **({"before": scr} if scr else {}))
        tk.Label(sel, text="Mano de obra:", bg=COLOR_BG, font=FUENTE_B,
                 fg=COLOR_HDR).pack(side="left", padx=(0, 6))
        for letra, texto, _ in self._MDO_MODOS:
            tk.Radiobutton(sel, text=f" {texto} ", value=letra, variable=self._mdo_modo,
                           indicatoron=0, font=FUENTE_S, cursor="hand2",
                           bg="#dce8f0", fg=COLOR_HDR, selectcolor=COLOR_HDR,
                           activebackground="#c4d8e8", relief="flat", bd=1,
                           padx=8, pady=2, command=self._cargar_ppto_mdo
                           ).pack(side="left", padx=1)
        self.lbl_mdo_modo = tk.Label(sel, text="", bg=COLOR_BG, font=FUENTE_S,
                                     fg="#444", anchor="w")
        self.lbl_mdo_modo.pack(side="left", padx=10)

    def _cargar_ppto_mdo(self):
        tbl = self.tbl_ppto_mdo
        for iid in tbl.get_children():
            tbl.delete(iid)
        modo = self._mdo_modo.get()
        self.lbl_mdo_modo.config(
            text=next(d for l, _, d in self._MDO_MODOS if l == modo))
        # Botones: el elegido en blanco sobre azul
        for w in self.lbl_mdo_modo.master.winfo_children():
            if isinstance(w, tk.Radiobutton):
                w.config(fg="white" if w.cget("value") == modo else COLOR_HDR)
        items_ppto  = getattr(self.obra, "items_presupuesto", []) or []
        incidencias = self.maestro["incidencias"]
        cat         = self.maestro["insumos"]
        if not items_ppto:
            tbl.insert("", "end", values=("", "", "Sin items de presupuesto.",
                                          "", "", "", "", ""))
            self.lbl_ppto_mdo.config(text="")
            return

        def _mdo_unit(lista):
            return sum((self._precios.get(inc["cod_ins"]) or 0.0) * (inc.get("cantidad") or 0.0)
                       for inc in lista
                       if self._tipo_insumo(cat.get(inc["cod_ins"], {}).get("nombre", ""))
                       in ("mdo", "subcontrato"))

        total = 0.0
        sub_rub, iid_rub, rub_vals = 0.0, None, None
        n_items = n_fallback = n_sin_precio = 0
        i = 0

        def _cerrar_rubro():
            if iid_rub is not None:
                v = list(rub_vals)
                v[-1] = self._fmt_pt(sub_rub)
                tbl.item(iid_rub, values=v)

        for it in items_ppto:
            if it.get("es_rubro"):
                _cerrar_rubro()
                rub_vals = (it.get("rubro", ""), "", it.get("descripcion", ""),
                            "", "", "", "", "")
                iid_rub = tbl.insert("", "end", tags=("rub_hdr",), values=rub_vals)
                sub_rub = 0.0
                continue
            cod_tar = it.get("cod_tar", "")
            cant    = it.get("cantidad") or 0.0
            desc    = it.get("descripcion", "")
            vals_base = [it.get("rubro", ""), it.get("item", ""), desc,
                         it.get("unidad", ""), self._fmt_q(cant, 2) if cant else ""]
            if not cod_tar:
                tbl.insert("", "end", tags=("sin_vnc",),
                           values=vals_base[:2] + [f"  [sin vincular]  {desc}"]
                           + vals_base[3:] + ["", "", ""])
                continue
            n_items += 1
            tags = ["par" if i % 2 == 0 else "impar"]
            i += 1
            lista, cod_usado = None, cod_tar
            if modo:
                lista = self.obra.incidencias_item(dict(it, subcontrato=modo), incidencias)
                if lista:
                    cod_usado = cod_tar + modo
            if not lista:
                lista = self.obra.incidencias_item(dict(it, subcontrato=""), incidencias)
                if modo:                      # la tarea no tiene esa variante
                    n_fallback += 1
                    tags.append("fallback")
                    cod_usado = cod_tar + " *"
            pu = _mdo_unit(lista)
            # Subcontrato sin precio en la lista: vale como su referencia
            if modo in self._MDO_SIN_PRECIO and cod_usado == cod_tar + modo and any(
                    self._tipo_insumo(cat.get(x["cod_ins"], {}).get("nombre", "")) == "subcontrato"
                    and not self._precios.get(x["cod_ins"]) for x in lista):
                ref = self._MDO_SIN_PRECIO[modo]
                l_ref = self.obra.incidencias_item(dict(it, subcontrato=ref), incidencias)                     or self.obra.incidencias_item(dict(it, subcontrato=""), incidencias)
                pu = _mdo_unit(l_ref)
                cod_usado = f"{cod_tar}{modo} = {ref or 'propia'}"
                n_sin_precio += 1
                tags.append("fallback")
            pt = pu * cant
            total   += pt
            sub_rub += pt
            tbl.insert("", "end", tags=tuple(tags), values=vals_base + [
                cod_usado, self._fmt_pu(pu) if pu else "", self._fmt_pt(pt) if pt else ""])
        _cerrar_rubro()
        tbl.insert("", "end", tags=("total_row",), values=(
            "", "", "TOTAL MANO DE OBRA", "", "", "", "", self._fmt_pt(total)))
        txt = f"{n_items} ítems"
        if n_fallback:
            txt += (f"   ·   {n_fallback} sin variante {modo}: van con MdeO propia "
                    "(marcados con *)")
        if n_sin_precio:
            txt += f"   ·   {n_sin_precio} {modo} sin precio en la lista (= {self._MDO_SIN_PRECIO[modo] or 'propia'})"
        self.lbl_ppto_mdo.config(text=txt)

    # ── Detalle de Tareas ───────────────────────────────────────────
    def _build_rpt_detalle(self):
        cols   = ("rubro", "item", "descripcion", "unidad", "cantidad",
                  "p_unitario", "p_total")
        anchos = {"rubro": 42, "item": 42, "descripcion": 260,
                  "unidad": 60, "cantidad": 90, "p_unitario": 100, "p_total": 100}
        textos = {"rubro": "Rubro", "item": "Item", "descripcion": "Descripcion",
                  "unidad": "Unidad", "cantidad": "Cantidad",
                  "p_unitario": "P.Unitario", "p_total": "P.Total"}
        anclas = {"rubro": "center", "item": "center", "descripcion": "w",
                  "unidad": "center", "cantidad": "e",
                  "p_unitario": "e", "p_total": "e"}
        self.tbl_rpt_det, self.lbl_rpt_det = self._make_rpt_tabla(
            self.tab_rpt_det, "Detalle de Tareas",
            cols, anchos, textos, anclas, self._cargar_rpt_detalle,
            export_fn=self._exportar_rpt_detalle)
        self._det_children = {}   # tarea_iid → [child_iids]
        self._det_open     = set()  # iids actualmente abiertos
        def _toggle_det(event):
            iid = self.tbl_rpt_det.identify_row(event.y)
            if not iid.startswith("dtar_"):
                return
            children = self._det_children.get(iid, [])
            if not children:
                return
            vals = self._vals_txt(self.tbl_rpt_det, iid)
            if iid in self._det_open:
                for c in children:
                    self.tbl_rpt_det.detach(c)
                vals[2] = "▶" + vals[2][1:]
                self._det_open.discard(iid)
            else:
                all_top = list(self.tbl_rpt_det.get_children(""))
                pos = all_top.index(iid) + 1
                for j, c in enumerate(children):
                    self.tbl_rpt_det.move(c, "", pos + j)
                vals[2] = "▼" + vals[2][1:]
                self._det_open.add(iid)
            self.tbl_rpt_det.item(iid, values=vals)
        self.tbl_rpt_det.bind("<Button-1>", _toggle_det)

    def _cargar_rpt_detalle(self):
        # Eliminar filas adjuntas
        for item in self.tbl_rpt_det.get_children():
            self.tbl_rpt_det.delete(item)
        # Eliminar también los hijos detacheados de la carga anterior
        for children in getattr(self, "_det_children", {}).values():
            for c in children:
                try:
                    self.tbl_rpt_det.delete(c)
                except Exception:
                    pass
        items_ppto  = getattr(self.obra, "items_presupuesto", [])
        incidencias = self.maestro["incidencias"]
        cat         = self.maestro["insumos"]
        if not items_ppto:
            self.tbl_rpt_det.insert("", "end",
                values=("", "", "Sin items de presupuesto.", "", "", "", ""))
            self.lbl_rpt_det.config(text="")
            return
        self._det_children = {}
        self._det_open     = set()
        i_tar = 0
        n_tar = 0
        sin_vnc = 0
        suma_total    = 0.0
        cur_rubro_idx = None
        rubro_counts  = {}
        for idx, it in enumerate(items_ppto):
            if it.get("es_rubro"):
                cur_rubro_idx = idx
                rubro_counts[cur_rubro_idx] = 0
                self.tbl_rpt_det.insert("", "end", tags=("rub_hdr",),
                    values=(it.get("rubro", ""), "",
                            it.get("descripcion", ""), "", "", "", ""))
                continue
            cod_tar = it.get("cod_tar", "")
            subcont = (it.get("subcontrato") or "").strip().upper()
            cant    = it.get("cantidad") or 0.0
            desc    = it.get("descripcion", "")
            unidad  = it.get("unidad", "")
            rub     = it.get("rubro", "")
            item_num = it.get("item", "")
            if not cod_tar:
                sin_vnc += 1
                self.tbl_rpt_det.insert("", "end", tags=("sin_vnc",),
                    values=(rub, item_num, f"  [sin vincular]  {desc}", unidad,
                            self._fmt_q(cant, 2) if cant else "", "", ""))
                continue
            n_tar += 1
            lista_inc  = self.obra.incidencias_item(it, incidencias, fallback=True)
            tag_tar    = "par" if i_tar % 2 == 0 else "impar"
            cod_label  = cod_tar + subcont if subcont else cod_tar
            cant_str   = self._fmt_q(cant, 2) if cant else ""
            p_unit_tar = self._precios_tarea.get(idx)
            if p_unit_tar is None:
                p_unit_tar = sum(
                    (self._precios.get(inc["cod_ins"], 0.0) or 0.0) * inc.get("cantidad", 0.0)
                    for inc in lista_inc
                ) or None
            p_total_tar = p_unit_tar * cant if (p_unit_tar and cant) else None
            if p_total_tar is not None:
                suma_total += p_total_tar
            pu_str = self._fmt_pu(p_unit_tar)  if p_unit_tar  is not None else ""
            pt_str = self._fmt_pt(p_total_tar) if p_total_tar is not None else ""
            tar_iid = f"dtar_{idx}"
            flecha  = "▶ " if lista_inc else "  "
            self.tbl_rpt_det.insert("", "end", iid=tar_iid, tags=(tag_tar,),
                values=(rub, item_num, f"{flecha}{desc}  [{cod_label}]",
                        unidad, cant_str, pu_str, pt_str))
            child_iids = []
            for j, inc in enumerate(lista_inc):
                cod_ins    = inc["cod_ins"]
                nombre_ins = cat.get(cod_ins, {}).get("nombre", cod_ins)
                unidad_ins = inc.get("unidad") or cat.get(cod_ins, {}).get("unidad", "")
                inc_cant   = inc.get("cantidad", 0)
                total_ins  = inc_cant * cant
                p_ins_u    = self._precios.get(cod_ins)
                p_ins_t    = p_ins_u * total_ins if p_ins_u is not None else None
                p_iu_str   = self._fmt_pu(p_ins_u) if p_ins_u is not None else ""
                p_it_str   = self._fmt_pt(p_ins_t) if p_ins_t is not None else ""
                tag_ins    = "ins_a" if j % 2 == 0 else "ins_b"
                ins_iid    = f"dins_{idx}_{j}"
                self.tbl_rpt_det.insert("", "end", iid=ins_iid, tags=(tag_ins,),
                    values=("", "", f"    {nombre_ins}",
                            unidad_ins, self._fmt_q(total_ins, 2), p_iu_str, p_it_str))
                child_iids.append(ins_iid)
            if child_iids:
                self._det_children[tar_iid] = child_iids
                # empieza colapsado: desconectar hijos inmediatamente
                for c in child_iids:
                    self.tbl_rpt_det.detach(c)
            i_tar += 1
        self.tbl_rpt_det.insert("", "end", iid="det_total_row", tags=("total_row",),
            values=("", "TOTAL", "", "", "", "", self._fmt_pt(suma_total)))
        self.lbl_rpt_det.config(
            text=f"Tareas vinculadas: {n_tar}  |  Sin vincular: {sin_vnc}")


class _DlgInsumosTarea(tk.Toplevel):
    def __init__(self, parent, titulo: str, incidencias: list, insumos_cat: dict):
        super().__init__(parent)
        self.title("Insumos de la tarea")
        self.geometry("620x400")
        self.minsize(480, 300)
        hdr = tk.Frame(self, bg=COLOR_HDR, height=40)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text=f"  {titulo}",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B,
                 wraplength=580, anchor="w").pack(side="left", padx=12)
        cols = ("cod", "nombre", "unidad", "cantidad")
        tbl = ttk.Treeview(self, columns=cols, show="headings", selectmode="none")
        anchos  = {"cod": 72, "nombre": 320, "unidad": 60, "cantidad": 90}
        textos  = {"cod": "Código", "nombre": "Insumo",
                   "unidad": "Unidad", "cantidad": "Incidencia"}
        anclas  = {"cod": "w", "nombre": "w", "unidad": "center", "cantidad": "e"}
        for c in cols:
            tbl.heading(c, text=textos[c])
            tbl.column(c, width=anchos[c], anchor=anclas[c])
        scr = ttk.Scrollbar(self, orient="vertical", command=tbl.yview)
        tbl.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 8))
        tbl.pack(fill="both", expand=True, padx=(8, 0), pady=(6, 0))
        tbl.tag_configure("par",   background="#ffffff")
        tbl.tag_configure("impar", background="#f0f4fa")
        for i, inc in enumerate(incidencias):
            cod    = inc["cod_ins"]
            nombre = insumos_cat.get(cod, {}).get("nombre", cod)
            unidad = inc.get("unidad", "")
            cant   = inc.get("cantidad", 0)
            tag    = "par" if i % 2 == 0 else "impar"
            tbl.insert("", "end", tags=(tag,),
                       values=(cod, nombre, unidad, f"{cant:g}"))
        frm_pie = tk.Frame(self, bg=COLOR_BG, pady=6)
        frm_pie.pack(fill="x")
        tk.Label(frm_pie,
                 text=f"  {len(incidencias)} insumo{'s' if len(incidencias)!=1 else ''}",
                 bg=COLOR_BG, font=FUENTE_S, fg="#555").pack(side="left", padx=12)
        tk.Button(frm_pie, text="Cerrar", bg="#888", fg="white",
                  font=FUENTE, relief="flat", padx=12, pady=4,
                  command=self.destroy).pack(side="right", padx=12)
        self.bind("<Escape>", lambda _: self.destroy())
        self.update_idletasks()
        self.geometry(
            f"+{parent.winfo_x()+(parent.winfo_width()-self.winfo_width())//2}"
            f"+{parent.winfo_y()+(parent.winfo_height()-self.winfo_height())//2}")


class _DlgGuardarVersion(tk.Toplevel):
    def __init__(self, parent, obra):
        super().__init__(parent)
        self.title("Guardar obra")
        self.geometry("580x400")
        self.minsize(480, 300)
        self.grab_set()
        self.accion          = None   # "pisar" | "nueva"
        self.nota            = ""
        self.version_destino = None   # int, solo cuando accion == "pisar"
        self._obra = obra
        self._build_ui()
        self.bind("<Escape>", lambda _: self.destroy())
        self.update_idletasks()
        self.geometry(
            f"+{parent.winfo_x()+(parent.winfo_width()-self.winfo_width())//2}"
            f"+{parent.winfo_y()+(parent.winfo_height()-self.winfo_height())//2}")

    def _build_ui(self):
        # ── Cabecera ──────────────────────────────────────────────
        hdr = tk.Frame(self, bg=COLOR_HDR, height=40)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="  Guardar obra — seleccioná la versión destino",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).pack(side="left", padx=12)

        # ── Barra inferior ────────────────────────────────────────
        frm_bot = tk.Frame(self, bg=COLOR_BG, pady=8, padx=10)
        frm_bot.pack(side="bottom", fill="x")

        tk.Button(frm_bot, text="Cancelar",
                  bg="#888", fg="white", font=FUENTE,
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  command=self.destroy).pack(side="right", padx=(4, 0))
        tk.Button(frm_bot, text="↑ Nueva versión",
                  bg=COLOR_SEC, fg="white", font=FUENTE_B,
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  command=lambda: self._elegir("nueva")).pack(side="right", padx=(4, 0))
        tk.Button(frm_bot, text="Guardar sobre seleccionada",
                  bg=COLOR_VERDE, fg="white", font=FUENTE_B,
                  relief="flat", padx=10, pady=5, cursor="hand2",
                  command=lambda: self._elegir("pisar")).pack(side="right", padx=(4, 0))

        # Nombre / nota en su propia fila, a todo el ancho (arriba de los botones)
        frm_nota = tk.Frame(self, bg=COLOR_BG, padx=10, pady=(6))
        frm_nota.pack(side="bottom", fill="x")
        tk.Label(frm_nota, text="Nombre / nota:", bg=COLOR_BG,
                 font=FUENTE_B, fg=COLOR_HDR).pack(side="left", padx=(0, 6))
        self.var_nota = tk.StringVar()
        ent = ttk.Entry(frm_nota, textvariable=self.var_nota, font=FUENTE)
        ent.pack(side="left", fill="x", expand=True)
        ent.focus_set()

        # ── Treeview de versiones ─────────────────────────────────
        cols = ("archivo", "version", "fecha", "nota_ver")
        self.tbl = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        self.tbl.heading("archivo",  text="Archivo")
        self.tbl.heading("version",  text="Ver.")
        self.tbl.heading("fecha",    text="Fecha")
        self.tbl.heading("nota_ver", text="Nota")
        self.tbl.column("archivo",   width=120, minwidth=80)
        self.tbl.column("version",   width=50,  minwidth=40, anchor="center")
        self.tbl.column("fecha",     width=130, minwidth=90, anchor="center")
        self.tbl.column("nota_ver",  width=230, minwidth=80)

        scr = ttk.Scrollbar(self, orient="vertical", command=self.tbl.yview)
        self.tbl.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 8))
        self.tbl.pack(fill="both", expand=True, padx=(8, 0), pady=(6, 0))

        self.tbl.tag_configure("actual", background="#d4edda")
        self.tbl.tag_configure("par",    background="#ffffff")
        self.tbl.tag_configure("impar",  background="#eaf2fb")

        self.tbl.bind("<Double-1>", lambda _: self._elegir("pisar"))
        # Al elegir una versión se trae su nombre/nota para poder cambiarlo
        self.tbl.bind("<<TreeviewSelect>>", self._nota_de_seleccion)

        self._poblar()
        self._nota_de_seleccion()

    def _poblar(self):
        import json as _json
        jsons = sorted(self._obra.carpeta_data.glob("obra???.json"))
        notas = self._leer_notas()
        for i, j in enumerate(jsons):
            try:
                with open(j, encoding="utf-8") as f:
                    d = _json.load(f)
                ver   = d.get("version", i)
                fecha = d.get("fecha_creacion", "")
            except Exception:
                ver, fecha = i, ""
            nota_ver = notas.get(j.name, "")
            es_actual = (ver == self._obra.version)
            tag = "actual" if es_actual else ("par" if i % 2 == 0 else "impar")
            self.tbl.insert("", "end", iid=str(j), tags=(tag,),
                            values=(j.name, ver, fecha, nota_ver))
            if es_actual:
                self.tbl.selection_set(str(j))
                self.tbl.see(str(j))

    def _nota_de_seleccion(self, _=None):
        import re
        sel = self.tbl.selection()
        if sel:
            nota = self.tbl.item(sel[0], "values")[3]
            self.var_nota.set(re.sub(r"\s*\(desde obra\d{3}\.json\)\s*$", "", nota))

    def _leer_notas(self) -> dict:
        notas = {}
        ruta = self._obra.carpeta_data / "variaciones.txt"
        if not ruta.exists():
            return notas
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            partes = linea.split("  —  ")
            if partes:
                archivo = partes[0].strip()
                nota_v  = partes[-1].strip() if len(partes) >= 3 else ""
                notas[archivo] = nota_v
        return notas

    def _elegir(self, accion: str):
        if accion == "pisar":
            sel = self.tbl.selection()
            if not sel:
                messagebox.showwarning("Sin selección",
                    "Seleccioná una versión de la lista.", parent=self)
                return
            import re
            m = re.search(r"obra(\d+)\.json", Path(sel[0]).name)
            if not m:
                return
            self.version_destino = int(m.group(1))
        self.accion = accion
        self.nota   = self.var_nota.get().strip()
        self.destroy()


class _DlgEditarFila(tk.Toplevel):
    def __init__(self, parent, it: dict, es_rubro=False, cod_tar_label=None):
        super().__init__(parent)
        self.title("Encabezado de Rubro" if es_rubro else "Editar ítem")
        self.resizable(False, False)
        self.grab_set()
        self.resultado = None
        self._es_rubro = es_rubro
        frm = tk.Frame(self, padx=18, pady=14)
        frm.pack(fill="both", expand=True)
        campos = []
        def fila(label, val, row):
            tk.Label(frm, text=label, font=FUENTE_S, anchor="e", width=12
                     ).grid(row=row, column=0, sticky="e", pady=4)
            var = tk.StringVar(value=str(val) if val else "")
            ent = ttk.Entry(frm, textvariable=var, font=FUENTE, width=28)
            ent.grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=4)
            campos.append((label, var))
            return var, ent
        if es_rubro:
            v_rub, e_rub = fila("Rubro nro:", it.get("rubro", ""), 0)
            v_desc, _    = fila("Descripción:", it.get("descripcion", ""), 1)
            e_rub.focus_set()
        else:
            next_row = [0]
            def next_r():
                r = next_row[0]; next_row[0] += 1; return r
            v_rub,  e_rub = fila("Rubro:",      it.get("rubro", ""),      next_r())
            v_item, _     = fila("Ítem:",        it.get("item", ""),       next_r())
            v_desc, _     = fila("Descripción:", it.get("descripcion", ""),next_r())
            v_un,   _     = fila("Unidad:",      it.get("unidad", ""),     next_r())
            v_cant, _     = fila("Cantidad:",    it.get("cantidad", ""),   next_r())
            v_sub = None
            if it.get("cod_tar"):
                v_sub, _ = fila("Subcontrato:", it.get("subcontrato", ""), next_r())
                # Tarea vinculada — solo lectura + botón Desvincular
                row_tar = next_r()
                tk.Label(frm, text="Tarea std:", font=FUENTE_S, anchor="e", width=12
                         ).grid(row=row_tar, column=0, sticky="e", pady=(6, 2))
                frm_tar = tk.Frame(frm)
                frm_tar.grid(row=row_tar, column=1, sticky="ew", padx=(8, 0), pady=(6, 2))
                lbl_cod = cod_tar_label or it.get("cod_tar", "")
                tk.Label(frm_tar, text=lbl_cod[:55], font=FUENTE_S,
                         fg="#1a3a5c", anchor="w").pack(side="left", fill="x", expand=True)
                def _desvincular():
                    self.resultado = {
                        "es_rubro":    False,
                        "rubro":       v_rub.get().strip(),
                        "item":        v_item.get().strip(),
                        "descripcion": v_desc.get().strip(),
                        "unidad":      v_un.get().strip(),
                        "cantidad":    (float(v_cant.get().replace(",", "."))
                                        if v_cant.get().strip() else 0.0),
                        "cod_tar":     "",
                        "subcontrato": "",
                    }
                    self.destroy()
                tk.Button(frm_tar, text="Desvincular", bg=COLOR_ROJO, fg="white",
                          font=FUENTE_S, relief="flat", padx=6, pady=1,
                          cursor="hand2", command=_desvincular
                          ).pack(side="right")
            e_rub.focus_set()
        frm.grid_columnconfigure(1, weight=1)
        frm_btn = tk.Frame(self, pady=8)
        frm_btn.pack()
        def _ok():
            res = {"es_rubro": es_rubro}
            if es_rubro:
                res["rubro"]       = v_rub.get().strip()
                res["descripcion"] = v_desc.get().strip()
            else:
                res["rubro"]       = v_rub.get().strip()
                res["item"]        = v_item.get().strip()
                res["descripcion"] = v_desc.get().strip()
                res["unidad"]      = v_un.get().strip()
                try:
                    res["cantidad"] = float(v_cant.get().replace(",", ".")) if v_cant.get().strip() else 0.0
                except ValueError:
                    messagebox.showwarning("Valor inválido", "Cantidad debe ser un número.", parent=self)
                    return
                if it.get("cod_tar") and v_sub is not None:
                    res["subcontrato"] = v_sub.get().strip().upper()[:1]
            self.resultado = res
            self.destroy()
        tk.Button(frm_btn, text="Aceptar", bg=COLOR_VERDE, fg="white",
                  font=FUENTE_B, relief="flat", padx=12, pady=5,
                  command=_ok).pack(side="left", padx=4)
        tk.Button(frm_btn, text="Cancelar", bg="#888", fg="white", font=FUENTE,
                  relief="flat", padx=12, pady=5,
                  command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda _: _ok())
        self.bind("<Escape>", lambda _: self.destroy())
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(
            f"+{parent.winfo_x()+(parent.winfo_width()-w)//2}"
            f"+{parent.winfo_y()+(parent.winfo_height()-h)//2}")


class _DlgVal(tk.Toplevel):
    def __init__(self, parent, titulo, nombre, unidad, valor_actual,
                 es_precio=False, on_confirmar=None):
        """
        on_confirmar: callable(valor: float) para modo no-modal (sin grab_set).
        Si es None → modal clásico con grab_set + wait_window.
        """
        super().__init__(parent)
        self.title(titulo)
        self.geometry("380x180")
        self.resizable(False, False)
        self.resultado     = None
        self._on_confirmar = on_confirmar
        if on_confirmar is None:
            self.grab_set()
        tk.Label(self, text=nombre[:58], font=("Segoe UI", 9),
                 fg="#444", wraplength=360).pack(padx=16, pady=(14, 4), anchor="w")
        if unidad:
            tk.Label(self, text=f"Unidad: {unidad}",
                     font=FUENTE_S, fg="#777").pack(padx=16, anchor="w")
        frm = tk.Frame(self, pady=10)
        frm.pack(fill="x", padx=16)
        lbl = "Precio unitario: $" if es_precio else "Cantidad:"
        tk.Label(frm, text=lbl, font=FUENTE).pack(side="left")
        self.var = tk.StringVar(value=str(valor_actual) if valor_actual else "")
        ent = ttk.Entry(frm, textvariable=self.var, font=("Segoe UI", 11), width=14)
        ent.pack(side="left", padx=8)
        ent.select_range(0, "end")
        ent.focus_set()
        frm_btn = tk.Frame(self, pady=6)
        frm_btn.pack()
        tk.Button(frm_btn, text="Aceptar", bg=COLOR_VERDE, fg="white",
                  font=FUENTE_B, relief="flat", padx=12, pady=5,
                  command=self._ok).pack(side="left", padx=4)
        tk.Button(frm_btn, text="Cancelar", bg="#888", fg="white", font=FUENTE,
                  relief="flat", padx=12, pady=5,
                  command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda _: self._ok())
        self.bind("<Escape>", lambda _: self.destroy())
        self.update_idletasks()
        self.geometry(
            f"+{parent.winfo_x()+(parent.winfo_width()-self.winfo_width())//2}"
            f"+{parent.winfo_y()+(parent.winfo_height()-self.winfo_height())//2}")

    def _ok(self):
        txt = self.var.get().replace(",", ".").strip()
        try:
            valor = float(txt) if txt else 0.0
            self.resultado = valor
            self.destroy()
            if self._on_confirmar is not None:
                self._on_confirmar(valor)
        except ValueError:
            messagebox.showwarning("Valor invalido", "Ingresa un numero.", parent=self)


class _DlgGenerarPrecios(tk.Toplevel):
    """Pantalla para cargar precios unitarios y guardar PU_Fecha.xlsx en la carpeta de la obra."""

    def __init__(self, parent, insumos_obra: dict, insumos_cat: dict,
                 precios_actuales: dict, obra, ruta_archivo=None):
        super().__init__(parent)
        # Archivo de precios de la obra: si existe, se actualiza en el lugar
        self._ruta_vinculada = Path(ruta_archivo) if ruta_archivo else None
        if self._ruta_vinculada and not self._ruta_vinculada.exists():
            self._ruta_vinculada = None
        self.title(f"Precios — {self._ruta_vinculada.name}" if self._ruta_vinculada
                   else "Generar archivo de precios")
        self.geometry("800x520")
        self.minsize(620, 380)
        self.grab_set()

        self.precios_guardados = {}   # se rellena al guardar con éxito
        self.nombre_archivo    = ""
        self.ruta_archivo      = None

        self._insumos_obra = insumos_obra
        self._insumos_cat  = insumos_cat
        self._precios      = dict(precios_actuales)   # copia local
        self._obra         = obra

        self._build_ui()
        self.update_idletasks()
        px = parent.winfo_x() + (parent.winfo_width()  - self.winfo_width())  // 2
        py = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{px}+{py}")

    def _build_ui(self):
        # Cabecera
        hdr = tk.Frame(self, bg=COLOR_HDR, height=40)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="  Cargar precios unitarios",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).pack(side="left", padx=12)
        tk.Label(hdr, text="Buscar:", bg=COLOR_HDR, fg="white",
                 font=FUENTE_S).pack(side="left", padx=(24, 4))
        self._var_buscar = tk.StringVar()
        self._var_buscar.trace_add("write", lambda *_: self._filtrar())
        tk.Entry(hdr, textvariable=self._var_buscar, font=FUENTE_S,
                 width=24, relief="flat").pack(side="left", pady=6)

        # Botones (bottom)
        frm_btn = tk.Frame(self, bg=COLOR_BG, pady=8, padx=12)
        frm_btn.pack(side="bottom", fill="x")
        tk.Button(frm_btn,
                  text=(f"Guardar en {self._ruta_vinculada.name}"
                        if self._ruta_vinculada else "Guardar Excel"),
                  bg=COLOR_VERDE, fg="white", font=FUENTE_B,
                  relief="flat", padx=14, pady=5, cursor="hand2",
                  command=self._guardar).pack(side="right", padx=(4, 0))
        tk.Button(frm_btn, text="Cancelar",
                  bg="#888", fg="white", font=FUENTE,
                  relief="flat", padx=12, pady=5, cursor="hand2",
                  command=self.destroy).pack(side="right")
        tk.Label(frm_btn, text="Doble clic en un insumo para cargar su precio",
                 bg=COLOR_BG, font=FUENTE_S, fg="#777").pack(side="left")

        # Resumen
        self.lbl_res = tk.Label(self, text="", bg="#e8f0f8",
                                font=FUENTE_S, anchor="e", fg=COLOR_HDR,
                                pady=3, padx=12)
        self.lbl_res.pack(side="bottom", fill="x", padx=8, pady=(0, 2))

        # Treeview
        cols = ("cod", "nombre", "unidad", "cantidad", "precio")
        self.tbl = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        anchos = {"cod": 74, "nombre": 310, "unidad": 58, "cantidad": 90, "precio": 120}
        textos = {"cod": "Código", "nombre": "Insumo", "unidad": "Unidad",
                  "cantidad": "Cantidad total", "precio": "Precio Unit."}
        anclas = {"cod": "w", "nombre": "w", "unidad": "center", "cantidad": "e", "precio": "e"}
        for c in cols:
            self.tbl.heading(c, text=textos[c])
            self.tbl.column(c, width=anchos[c], minwidth=28, anchor=anclas[c])

        scr = ttk.Scrollbar(self, orient="vertical", command=self.tbl.yview)
        self.tbl.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y", padx=(0, 8))
        self.tbl.pack(fill="both", expand=True, padx=(8, 0), pady=(6, 0))

        self.tbl.tag_configure("con_precio", background="#d4edda")
        self.tbl.tag_configure("sin_precio", background="#fde8e8")

        self.tbl.bind("<Double-1>", self._doble_clic)
        self.bind("<F2>", self._doble_clic)

        self._poblar()

    def _filtrar(self):
        self._poblar()

    def _poblar(self):
        filtro = self._var_buscar.get().strip().lower()
        for item in self.tbl.get_children():
            self.tbl.delete(item)
        con = 0
        visibles = 0
        for cod, datos in sorted(self._insumos_obra.items()):
            nombre = self._insumos_cat.get(cod, {}).get("nombre", cod)
            if filtro and filtro not in cod.lower() and filtro not in nombre.lower():
                continue
            unidad = datos["unidad"]
            cant   = datos["cantidad_total"]
            cant_str = f"{cant:,.2f}" if cant else "-"
            precio = self._precios.get(cod)
            p_str  = f"$ {precio:,.2f}" if precio else ""
            tag    = "con_precio" if precio else "sin_precio"
            if precio:
                con += 1
            visibles += 1
            self.tbl.insert("", "end", iid=cod, tags=(tag,),
                            values=(cod, nombre, unidad, cant_str, p_str))
        total = len(self._insumos_obra)
        resumen = f"Con precio: {con}  |  Sin precio: {total - con}  |  Total: {total}"
        if filtro:
            resumen += f"  (mostrando {visibles} de {total})"
        self.lbl_res.config(text=resumen)

    def _doble_clic(self, event=None):
        if event and self.tbl.identify_region(event.x, event.y) == "heading":
            return
        sel = self.tbl.selection()
        if event:
            iid = self.tbl.identify_row(event.y)
            if iid:
                self.tbl.selection_set(iid)
                sel = (iid,)
        if not sel:
            return
        cod    = sel[0]
        datos  = self._insumos_obra[cod]
        nombre = self._insumos_cat.get(cod, {}).get("nombre", cod)
        actual = self._precios.get(cod, "")
        dlg = _DlgVal(self, f"Precio — {cod}", nombre, datos["unidad"],
                      actual, es_precio=True)
        self.wait_window(dlg)
        if dlg.resultado is not None:
            if dlg.resultado > 0:
                self._precios[cod] = dlg.resultado
            else:
                self._precios.pop(cod, None)
            igualar_precios(self._precios)
            self._poblar()
            if self.tbl.exists(cod):
                self.tbl.selection_set(cod)
                self.tbl.see(cod)

    def _guardar(self):
        try:
            import openpyxl
        except ImportError:
            messagebox.showerror("Falta librería",
                "Instalá openpyxl:  pip install openpyxl", parent=self)
            return

        if self._ruta_vinculada:
            self._guardar_en_archivo(openpyxl, self._ruta_vinculada)
            return

        from datetime import date
        from tkinter import filedialog
        fecha   = date.today().strftime("%Y-%m-%d")
        nombre_sugerido = f"PU_{fecha}.xlsx"
        carpeta = self._obra.carpeta_precios
        carpeta.mkdir(parents=True, exist_ok=True)

        ruta_str = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar archivo de precios",
            initialdir=str(carpeta),
            initialfile=nombre_sugerido,
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("Todos", "*.*")],
        )
        if not ruta_str:
            return
        ruta   = Path(ruta_str)
        nombre = ruta.name

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Insumos"
        ws.append(["Codigo Insumo", "Descripcion", "Unidad", "Precio Unitario"])
        for cod in sorted(self._insumos_obra):
            ins    = self._insumos_cat.get(cod, {})
            precio = self._precios.get(cod)
            ws.append([cod, ins.get("nombre", ""), ins.get("unidad", ""), precio])

        try:
            wb.save(str(ruta))
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e), parent=self)
            return

        self.precios_guardados = dict(self._precios)
        self.nombre_archivo    = nombre
        self.ruta_archivo      = ruta
        messagebox.showinfo("Guardado",
            f"Archivo guardado en:\n{ruta}", parent=self)
        self.destroy()

    def _guardar_en_archivo(self, openpyxl, ruta: Path):
        """Vuelca los precios en el archivo existente de la obra:
        actualiza el precio de los códigos que ya están y agrega al final
        los insumos de la obra que todavía no figuran. No toca el resto."""
        try:
            wb = openpyxl.load_workbook(str(ruta))
        except Exception as e:
            messagebox.showerror("Error al abrir", str(e), parent=self)
            return
        if "Insumos" not in wb.sheetnames:
            messagebox.showerror("Formato inválido",
                f"{ruta.name} no tiene la hoja 'Insumos'.", parent=self)
            return
        ws = wb["Insumos"]
        presentes = set()
        actualizados = 0
        for row in ws.iter_rows(min_row=2):
            if row[0].value is None:
                continue
            cod = str(row[0].value).strip()
            presentes.add(cod)
            nuevo = self._precios.get(cod)
            if nuevo and len(row) > 3 and row[3].value != nuevo:
                row[3].value = nuevo
                actualizados += 1
        agregados = 0
        for cod in sorted(self._insumos_obra):
            precio = self._precios.get(cod)
            if cod in presentes or not precio:
                continue
            ins = self._insumos_cat.get(cod, {})
            ws.append([cod, ins.get("nombre", ""), ins.get("unidad", ""), precio])
            agregados += 1
        try:
            wb.save(str(ruta))
        except PermissionError:
            messagebox.showerror("Archivo en uso",
                f"No se pudo guardar {ruta.name}.\n"
                "Cerralo en Excel y volvé a intentar.", parent=self)
            return
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e), parent=self)
            return
        self.precios_guardados = dict(self._precios)
        self.nombre_archivo    = ruta.name
        self.ruta_archivo      = ruta
        messagebox.showinfo("Guardado",
            f"{ruta.name}\n\nPrecios actualizados: {actualizados}\n"
            f"Insumos agregados: {agregados}", parent=self)
        self.destroy()


class _DlgGuardarPrecios(tk.Toplevel):
    def __init__(self, parent, nombre_actual, ruta_actual, carpeta_precios):
        super().__init__(parent)
        self.title("Guardar precios")
        self.geometry("460x220")
        self.resizable(False, False)
        self.grab_set()
        self.ruta_destino = None
        self._carpeta = carpeta_precios
        hdr = tk.Frame(self, bg=COLOR_HDR, height=42)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="  Guardar archivo de precios",
                 bg=COLOR_HDR, fg="white", font=FUENTE_B).pack(side="left", padx=12)
        frm = tk.Frame(self, pady=16, padx=20)
        frm.pack(fill="both", expand=True)
        if ruta_actual and Path(ruta_actual).exists():
            tk.Button(frm, text=f"Actualizar  {nombre_actual}",
                      bg=COLOR_VERDE, fg="white", font=FUENTE_B,
                      relief="flat", padx=12, pady=8, cursor="hand2", anchor="w",
                      command=lambda: self._elegir(Path(ruta_actual))
                      ).pack(fill="x", pady=(0, 8))
        tk.Button(frm, text="Guardar como nuevo archivo...",
                  bg=COLOR_SEC, fg="white", font=FUENTE_B,
                  relief="flat", padx=12, pady=8, cursor="hand2",
                  command=self._guardar_como).pack(fill="x", pady=(0, 8))
        tk.Button(frm, text="Cancelar  (no guardar precios)",
                  bg="#888", fg="white", font=FUENTE,
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self.destroy).pack(fill="x")
        self.update_idletasks()
        self.geometry(
            f"+{parent.winfo_x()+(parent.winfo_width()-self.winfo_width())//2}"
            f"+{parent.winfo_y()+(parent.winfo_height()-self.winfo_height())//2}")

    def _elegir(self, ruta):
        self.ruta_destino = ruta
        self.destroy()

    def _guardar_como(self):
        from tkinter import filedialog
        import datetime
        mes = datetime.date.today().strftime("%m_%Y")
        ruta = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar archivo de precios como...",
            initialdir=str(self._carpeta) if self._carpeta.exists()
                       else str(self._carpeta.parent),
            initialfile=f"PUnitarios_{mes}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("Todos", "*.*")],
        )
        if ruta:
            self.ruta_destino = Path(ruta)
            self.destroy()


