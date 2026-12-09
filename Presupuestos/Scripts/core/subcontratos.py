"""
subcontratos.py
Recalcula el precio de los insumos de subcontrato de las variantes S y E
a partir de los precios básicos (oficial, ayudante, equipos).

Criterio:
  - Variante S: lleva los mismos materiales que la tarea base, pero reemplaza
    la mano de obra (y los equipos que trae el subcontratista) por un insumo
    de subcontrato. Su precio = suma de precio x cantidad de los insumos de la
    tarea base que la S no tiene. Excepción: las tareas de FACTOR_S llevan
    solo ese % de las horas de oficial y ayudante (equipos al 100 %).
  - Variantes con descuento: el porcentaje se aplica al costo de las horas de
    oficial y ayudante de la tarea base; los equipos que trae el subcontratista
    (los demás insumos que la S reemplaza) se suman al 100 %.
      E: subcontrato con H° elaborado, solo si no tiene precio en la lista:
         = MdeO de la W (Ayudante de la propia − 2 h por m³ de H° elaborado).
      M (albañilería): subcontrato con mezcla premezclada o Plasticor. Como la W:
         Oficial de la base + Ayudante de la base − HS_MEZCLA_M h por m³ de mezcla
         (m³ de mezcla = arena de la tarea base), porque no se prepara la mezcla
         de tres componentes en obra. Equipos al 100 %.
      X de los pisos de H°A° (tareas con X y sin E): subcontrato con hormigón
        elaborado (FACTOR_X). Las X de estructura (que conviven con la E) se
        siguen cargando a mano.

Lo usan el botón "Recalcular subcontratos" de la ventana de la obra y el
script recalcular_subcontratos.py.
"""
from pathlib import Path

FACTOR_E = 0.80
HS_MEZCLA_M = 2.0     # h de ayudante que se ahorran por m³ de mezcla en la M (desde 2026-12-09; antes M = 90 %)
ARENAS = ("1511", "2221", "2222")   # arena gruesa, mediana y fina: volumen de mezcla de la base
FACTOR_X = 0.80
# S que no valen el 100 % de la MdeO de la base: {cod_tarea_base: factor}
FACTOR_S = {"5170": 0.80}    # Juntas con Siding
# Tareas cuyos subcontratos tienen precio fijado a mano: el recálculo no los toca.
# (El 0115 salió el 2026-12-08: su $1.000 no era definitivo; la S vale como la propia.)
PRECIO_FIJO = set()
# Reglas de precio por tarea de referencia. Las de la planilla Horas_MdeO_Pisos_HA
# (S = 1,5 × W, E = precio de mercado) se sacaron el 2026-12-08: la S vale lo mismo
# que la MdeO propia y la E lo mismo que la W. {variante: (tarea de referencia, factor)}
REGLAS_PRECIO = {}
HORMIGON_ELABORADO = "1821"
_PREFIJOS_SUBCONTRATO = ("subcontrato", "m. de obra", "mat. y mdeo")


def _insumo_subcontrato(maestro, cod_variante, cods_base):
    """Código del insumo de subcontrato de una variante (el que no está en la
    tarea base y se llama 'Subcontrato…' / 'M. de Obra…'). None si no hay uno solo."""
    cat = maestro["insumos"]
    cands = [x["cod_ins"] for x in maestro["incidencias"].get(cod_variante, [])
             if x["cod_ins"] not in cods_base
             and cat.get(x["cod_ins"], {}).get("nombre", "").strip().lower()
                    .startswith(_PREFIJOS_SUBCONTRATO)]
    return cands[0] if len(cands) == 1 else None


def calcular_subcontratos(maestro, items_presupuesto, precios, factor_e=FACTOR_E,
                          hs_mezcla_m=HS_MEZCLA_M):
    """Devuelve (valores, detalle, avisos).
    valores: {cod_insumo_subcontrato: precio}
    detalle: filas para mostrar (tarea, insumo, cálculo, valor)
    avisos:  tareas que no se pudieron calcular y por qué
    """
    inc = maestro["incidencias"]
    tareas = maestro["tareas_por_cod"]
    bases = sorted({it["cod_tar"] for it in items_presupuesto
                    if not it.get("es_rubro") and it.get("cod_tar")})
    valores, detalle, avisos = {}, [], []
    cat = maestro["insumos"]
    es_mo = lambda c: cat.get(c, {}).get("nombre", "").strip().lower() \
                          .startswith(("oficial", "ayudante"))
    equipos_s = {}
    for b in bases:
        if b not in inc or b + "S" not in tareas or b in PRECIO_FIJO:
            continue
        cods_base = {x["cod_ins"] for x in inc[b]}
        cods_s = {x["cod_ins"] for x in inc.get(b + "S", [])}
        sub_s = _insumo_subcontrato(maestro, b + "S", cods_base)
        if not sub_s:
            avisos.append(f"{b}S: no se encontró un único insumo de subcontrato.")
            continue
        reemplazados = [x for x in inc[b] if x["cod_ins"] not in cods_s]
        sin_precio = [x["cod_ins"] for x in reemplazados if not precios.get(x["cod_ins"])]
        if not reemplazados:
            avisos.append(f"{b}S: la tarea base no tiene mano de obra que reemplazar.")
            continue
        if sin_precio:
            avisos.append(f"{b}S: falta el precio de {', '.join(sin_precio)}. "
                          f"No se recalculó {sub_s} (ni su variante E).")
            continue
        v_s = round(sum(precios[x["cod_ins"]] * x["cantidad"] for x in reemplazados), 2)

        # Variantes con descuento: E (hormigón), M (premezclado) y X de los pisos de
        # H°A° (las que no tienen E). El porcentaje se aplica solo al costo de las
        # horas de oficial y ayudante de la tarea base; los equipos que trae el
        # subcontratista (p. ej. el alquiler de la alisadora) van al 100 %.
        mo = round(sum(precios[x["cod_ins"]] * x["cantidad"]
                       for x in reemplazados if es_mo(x["cod_ins"])), 2)
        equipos = round(v_s - mo, 2)

        if b in FACTOR_S:
            f = FACTOR_S[b]
            valores[sub_s] = round(mo * f + equipos, 2)
            calc = f"{f:.0%} × MdeO {mo:,.2f}" + (f" + equipos {equipos:,.2f}" if equipos else "")
        else:
            valores[sub_s] = v_s
            calc = " + ".join(f"{x['cod_ins']} {x['cantidad']:g}×{precios[x['cod_ins']]:,.0f}"
                              for x in reemplazados)
        detalle.append((b + "S", sub_s, calc, valores[sub_s]))

        equipos_s[b] = equipos
        for letra in ("M", "X"):
            if b + letra not in tareas:
                continue
            if letra == "X" and b + "E" in tareas:
                continue    # X de estructura: precio a mano
            sub_v = _insumo_subcontrato(maestro, b + letra, cods_base)
            if not sub_v:
                avisos.append(f"{b}{letra}: no se encontró un único insumo de subcontrato.")
                continue
            if letra == "M":
                # Oficial igual; Ayudante − hs_mezcla_m h por m³ de mezcla (= arena de la base)
                m3 = sum(x["cantidad"] for x in inc[b] if x["cod_ins"] in ARENAS)
                es_ay = lambda c: cat.get(c, {}).get("nombre", "").strip().lower().startswith("ayudante")
                ahorro = round(sum(precios[x["cod_ins"]] * min(hs_mezcla_m * m3, x["cantidad"])
                                   for x in reemplazados if es_ay(x["cod_ins"])), 2)
                v = round(mo - ahorro + equipos, 2)
                calc = f"MdeO {mo:,.2f} − Ayudante {hs_mezcla_m:g} h × {m3:g} m³ mezcla ({ahorro:,.2f})"
            else:
                v = round(mo * FACTOR_X + equipos, 2)
                calc = f"{FACTOR_X:.0%} × MdeO {mo:,.2f}"
            valores[sub_v] = v
            if equipos:
                calc += f" + equipos {equipos:,.2f}"
            detalle.append((b + letra, sub_v, calc, v))

    # E (subcontrato con H° elaborado): solo si no tiene precio en la lista. Vale lo
    # mismo que la W: Oficial de la propia y Ayudante de la propia − 2 h por m³ de H°
    # elaborado (las horas de la tarea W; si no hay W, se calculan con el H° de la E).
    # No depende de que la tarea tenga S. Equipos: los que reemplaza la S, si la hay.
    for b in bases:
        if b not in inc or b + "E" not in tareas or b in PRECIO_FIJO:
            continue
        cods_base = {x["cod_ins"] for x in inc[b]}
        sub_e = _insumo_subcontrato(maestro, b + "E", cods_base)
        if not sub_e:
            avisos.append(f"{b}E: no se encontró un único insumo de subcontrato.")
            continue
        if precios.get(sub_e):
            continue                     # ya tiene precio en la lista: no se toca
        horas = [x for x in inc.get(b + "W", []) if es_mo(x["cod_ins"])]
        origen = f"MdeO {b}W"
        if not horas:
            m3 = sum(x["cantidad"] for x in inc[b + "E"] if x["cod_ins"] == HORMIGON_ELABORADO)
            horas = [dict(x, cantidad=max(x["cantidad"] - 2 * m3, 0)
                          if cat.get(x["cod_ins"], {}).get("nombre", "").strip().lower()
                          .startswith("ayudante") else x["cantidad"])
                     for x in inc[b] if es_mo(x["cod_ins"])]
            origen = f"MdeO {b} (Ayudante − 2 h × {m3:g} m³)"
        faltan = [x["cod_ins"] for x in horas if not precios.get(x["cod_ins"])]
        if not horas or faltan:
            avisos.append(f"{b}E: falta el precio de {', '.join(faltan) or 'oficial/ayudante'}.")
            continue
        mo_w = round(sum(precios[x["cod_ins"]] * x["cantidad"] for x in horas), 2)
        eq = equipos_s.get(b, 0.0)
        valores[sub_e] = round(mo_w + eq, 2)
        detalle.append((b + "E", sub_e, f"{origen} {mo_w:,.2f}"
                        + (f" + equipos {eq:,.2f}" if eq else ""), valores[sub_e]))

    # Reglas propias de plateas / pisos / carpeta: reemplazan lo calculado arriba.
    for var, (ref, f) in REGLAS_PRECIO.items():
        b = var[:-1]
        if b not in bases or var not in tareas or ref not in inc:
            continue
        sub_v = _insumo_subcontrato(maestro, var, {x["cod_ins"] for x in inc.get(b, [])})
        if not sub_v:
            avisos.append(f"{var}: no se encontró un único insumo de subcontrato.")
            continue
        horas = [x for x in inc[ref] if es_mo(x["cod_ins"])]
        faltan = [x["cod_ins"] for x in horas if not precios.get(x["cod_ins"])]
        if faltan:
            avisos.append(f"{var}: falta el precio de {', '.join(faltan)}.")
            continue
        mo_ref = round(sum(precios[x["cod_ins"]] * x["cantidad"] for x in horas), 2)
        v = round(mo_ref * f, 2)
        valores[sub_v] = v
        detalle = [d for d in detalle if d[0] != var]
        detalle.append((var, sub_v, f"{f:.2f} × MdeO {ref} {mo_ref:,.2f}", v))
    return valores, detalle, avisos


def volcar_en_archivo(ruta, valores, insumos_cat):
    """Escribe los valores en la hoja 'Insumos' del archivo de precios:
    actualiza las filas existentes y agrega al final las que faltan.
    Devuelve (actualizados, agregados). Lanza PermissionError si está abierto en Excel."""
    import openpyxl
    ruta = Path(ruta)
    wb = openpyxl.load_workbook(str(ruta))
    if "Insumos" not in wb.sheetnames:
        raise ValueError(f"{ruta.name} no tiene la hoja 'Insumos'.")
    ws = wb["Insumos"]
    filas = {str(r[0].value).strip(): r for r in ws.iter_rows(min_row=2)
             if r[0].value is not None}
    act = agr = 0
    for cod, v in sorted(valores.items()):
        if cod in filas:
            if filas[cod][3].value != v:
                filas[cod][3].value = v
                act += 1
        else:
            ins = insumos_cat.get(cod, {})
            ws.append([cod, ins.get("nombre", ""), ins.get("unidad", ""), v])
            agr += 1
    wb.save(str(ruta))
    return act, agr
