"""Aplica o de-para + conversao de unidade e insere no banco.

Para cada registro normalizado vindo de um loader:
  1. resolve o tagname INFOODS do nutriente (senao, ignora e contabiliza);
  2. converte o valor para a unidade canonica do tagname;
  3. insere/garante o alimento (unico por fonte) e grava o valor.

Mantem um cache (source_code, source_food_id) -> food_id para nao
reconsultar o banco a cada valor.
"""
from collections import Counter
from . import crosswalk as cw
from . import standardize as st


def merge_source(conn, source_code, records, crosswalk, nutrients):
    cur = conn.cursor()
    food_cache = {}
    unmapped = Counter()
    n_values = 0
    n_foods = 0

    def get_food_id(rec):
        nonlocal n_foods
        key = (source_code, str(rec["source_food_id"]))
        if key in food_cache:
            return food_cache[key]
        cur.execute(
            "INSERT OR IGNORE INTO foods "
            "(source_code, source_food_id, food_name, food_group, scientific_name, processing_nova) "
            "VALUES (?,?,?,?,?,?)",
            (source_code, str(rec["source_food_id"]), str(rec.get("food_name") or ""),
             rec.get("food_group"), rec.get("scientific_name"), rec.get("processing_nova")),
        )
        cur.execute(
            "SELECT food_id FROM foods WHERE source_code=? AND source_food_id=?",
            (source_code, str(rec["source_food_id"])),
        )
        fid = cur.fetchone()[0]
        food_cache[key] = fid
        n_foods += 1
        return fid

    for rec in records:
        if rec.get("source_food_id") in (None, "", "nan"):
            continue
        tagname = cw.resolve_tagname(crosswalk, source_code, rec["source_nutrient_key"])
        if not tagname:
            unmapped[str(rec["source_nutrient_key"])] += 1
            continue
        if tagname not in nutrients:
            unmapped[f"<tagname ausente no catalogo: {tagname}>"] += 1
            continue

        value = st.clean_number(rec.get("value_raw"))
        target_unit = nutrients[tagname]["unit"]
        value, converted = st.convert_value(value, rec.get("source_unit"), target_unit)
        unit = target_unit if converted else st.normalize_unit(rec.get("source_unit"))

        fid = get_food_id(rec)
        cur.execute(
            "INSERT OR IGNORE INTO food_nutrients "
            "(food_id, tagname, value_per_100g, unit, data_type) VALUES (?,?,?,?,?)",
            (fid, tagname, value, unit, rec.get("data_type")),
        )
        n_values += 1

    conn.commit()
    return {"foods": len(food_cache), "values": n_values, "unmapped": unmapped}
