"""Crea la variante M (premezclado + subcontrato MdeO) en una base de tareas.
Uso: python crear_M.py <ruta.db> [--aplicar]   (sin --aplicar solo muestra)"""
import sqlite3
import sys

DB = sys.argv[1]
APLICAR = "--aplicar" in sys.argv
D = 1600                      # kg de premezcla seca por m3 de mortero fresco
MEZCLA = {"1411", "2211", "2212", "2221", "2222", "2251"}   # cemento, cales, arenas, hidrófugo
PREMEZCLAS = [("2281", "Premezcla para asiento de mamposterías"),
              ("2282", "Premezcla para revoque grueso"),
              ("2283", "Premezcla para revoque fino"),
              ("2284", "Premezcla para revoque grueso hidrófugo")]
ASIENTO = ["2310", "2320", "2411", "2412", "2413", "2414", "2415", "2418",
           "2421", "2422", "2423", "2424", "2425", "2426"]
REVOQUES = {   # tarea: [(premezcla, kg/m2)]
    "2631": [("2282", 35)], "2632": [("2282", 35)], "2634": [("2282", 35)], "2635": [("2282", 35)],
    "2641": [("2283", 5)], "2642": [("2283", 5)], "2643": [("2283", 5)], "2644": [("2283", 5)],
    "2651": [("2282", 35), ("2283", 5)], "2652": [("2282", 35), ("2283", 5)],
    "2671": [("2282", 35), ("2283", 5)], "2672": [("2282", 35), ("2283", 5)],
    "2653": [("2284", 35), ("2283", 5)], "2654": [("2284", 35), ("2283", 5)],
}

B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
dec = lambda s: sum(B36.index(ch) * 36 ** i for i, ch in enumerate(reversed(s.upper())))


def enc(n, w=4):
    s = ""
    while n:
        s = B36[n % 36] + s
        n //= 36
    return s.rjust(w, "0")


def nuevo_id_insumo(conn, cod):          # igual que app_tareas._nuevo_id_insumo
    ant = conn.execute("SELECT id_insumo FROM insumos WHERE cod_ins<? AND id_insumo IS NOT NULL "
                       "ORDER BY cod_ins DESC LIMIT 1", (cod,)).fetchone()
    sig = conn.execute("SELECT id_insumo FROM insumos WHERE cod_ins>? AND id_insumo IS NOT NULL "
                       "ORDER BY cod_ins LIMIT 1", (cod,)).fetchone()
    usados = {dec(r[0]) for r in conn.execute("SELECT id_insumo FROM insumos WHERE id_insumo IS NOT NULL")}
    a = dec(ant[0]) if ant else -1
    b = dec(sig[0]) if sig else max(usados, default=0) + 1000
    n = (a + b) // 2 if b - a > 1 else max(usados, default=0) + 500
    while n in usados:
        n += 1
    return enc(n)


c = sqlite3.connect(DB)
# 1) variante M: tabla de variantes y trigger que reconoce la letra
c.execute("INSERT OR REPLACE INTO variantes (variante,nombre,descripcion) VALUES "
          "('M','Premezclado + subcontrato MdeO','Albañilería con mezcla premezclada y "
          "subcontrato de mano de obra (90% del S); el comitente pone los materiales')")
sql = c.execute("SELECT sql FROM sqlite_master WHERE name='sync_tar_ins'").fetchone()[0]
if "'X','M')" not in sql:
    nuevo = sql.replace("('S','E','T','X')", "('S','E','T','X','M')")
    assert nuevo != sql
    c.execute("DROP TRIGGER sync_tar_ins")
    c.execute(nuevo)
# 2) premezclas
for cod, desc in PREMEZCLAS:
    if not c.execute("SELECT 1 FROM insumos WHERE cod_ins=?", (cod,)).fetchone():
        c.execute("INSERT INTO insumos (cod_ins,descripcion,unidad,activo,id_insumo) VALUES (?,?,?,1,?)",
                  (cod, desc, "Kg", nuevo_id_insumo(c, cod)))
unidad = lambda ci: c.execute("SELECT unidad FROM insumos WHERE cod_ins=?", (ci,)).fetchone()[0]
# 3) tareas M
for t in ASIENTO + list(REVOQUES):
    desc, uni, id_rs = c.execute("SELECT descripcion,unidad,id_rs FROM tareas WHERE cod_tar=?", (t,)).fetchone()
    base = dict(c.execute("SELECT cod_ins,cantidad FROM incidencias WHERE cod_tar=?", (t,)).fetchall())
    s = dict(c.execute("SELECT cod_ins,cantidad FROM incidencias WHERE cod_tar=?", (t + "S",)).fetchall())
    materiales = {k: v for k, v in s.items() if k in base and k not in MEZCLA}
    if t in ASIENTO:
        prem = [("2281", round(base["2221"] * D, 2))]
    else:
        prem = REVOQUES[t]
    sub = "2M" + t
    if not c.execute("SELECT 1 FROM insumos WHERE cod_ins=?", (sub,)).fetchone():
        c.execute("INSERT INTO insumos (cod_ins,descripcion,unidad,activo,id_insumo) VALUES (?,?,?,1,?)",
                  (sub, f"M. de Obra c/premezcla {desc}", uni, nuevo_id_insumo(c, sub)))
    if not c.execute("SELECT 1 FROM tareas WHERE cod_tar=?", (t + "M",)).fetchone():
        usados = {dec(r[0][2:]) for r in c.execute(
            "SELECT id_tarea FROM tareas WHERE id_rs=? AND id_tarea IS NOT NULL", (id_rs,))}
        seq = 0
        while seq in usados:
            seq += 1
        c.execute("INSERT INTO tareas (cod_tar,descripcion,unidad,activo,id_tarea,id_rs) VALUES (?,?,?,1,?,?)",
                  (t + "M", desc, uni, id_rs + enc(seq, 2), id_rs))
    filas = list(materiales.items()) + prem + [(sub, 1.0)]
    for ci, q in filas:
        c.execute("INSERT OR REPLACE INTO incidencias (cod_tar,cod_ins,cantidad,unidad) VALUES (?,?,?,?)",
                  (t + "M", ci, q, unidad(ci)))
    print(f"{t}M  {desc[:44]:44} {uni:3} " + "  ".join(f"{ci}:{q:g}" for ci, q in filas))
if APLICAR:
    c.commit()
    print("\nAPLICADO en", DB)
else:
    c.rollback()
    print("\n(simulación: no se escribió nada)")
