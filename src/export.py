"""Exporta o banco consolidado para CSV.

Gera:
  sources.csv          -> fontes + licencas
  nutrients.csv        -> catalogo de nutrientes
  foods.csv            -> todos os alimentos (com fonte/licenca)
  food_nutrients_long.csv  -> formato longo (1 linha por alimento+nutriente)
  food_nutrients_wide.csv  -> formato largo (1 linha por alimento, colunas = nutrientes)

O 'wide' pode ficar enorme se Open Food Facts/Branded estiverem incluidos;
use only_free=True ou filtre por fonte se precisar de algo manejavel.
"""
import os
import pandas as pd


def export_csv(conn, out_dir, wide=True, only_free=False):
    os.makedirs(out_dir, exist_ok=True)
    free_clause = "WHERE s.license_free = 1" if only_free else ""

    pd.read_sql_query("SELECT * FROM sources", conn).to_csv(
        os.path.join(out_dir, "sources.csv"), index=False)
    pd.read_sql_query("SELECT * FROM nutrients", conn).to_csv(
        os.path.join(out_dir, "nutrients.csv"), index=False)

    foods = pd.read_sql_query(
        f"""SELECT f.food_id, f.source_code, s.name AS source_name,
                   s.license, s.license_free, f.source_food_id,
                   f.food_name, f.food_group, f.scientific_name, f.processing_nova
            FROM foods f JOIN sources s ON s.source_code = f.source_code
            {free_clause}""", conn)
    foods.to_csv(os.path.join(out_dir, "foods.csv"), index=False)

    long_df = pd.read_sql_query(
        f"""SELECT fn.food_id, f.source_code, f.food_name,
                   fn.tagname, n.name AS nutrient, fn.value_per_100g, fn.unit, fn.data_type
            FROM food_nutrients fn
            JOIN foods f   ON f.food_id = fn.food_id
            JOIN sources s ON s.source_code = f.source_code
            JOIN nutrients n ON n.tagname = fn.tagname
            {free_clause}""", conn)
    long_df.to_csv(os.path.join(out_dir, "food_nutrients_long.csv"), index=False)

    if wide and not long_df.empty:
        pivot = long_df.pivot_table(
            index="food_id", columns="tagname", values="value_per_100g", aggfunc="first")
        wide_df = foods.merge(pivot, on="food_id", how="left")
        wide_df.to_csv(os.path.join(out_dir, "food_nutrients_wide.csv"), index=False)

    return {
        "foods": len(foods),
        "values": len(long_df),
        "sources": pd.read_sql_query("SELECT COUNT(*) c FROM sources", conn)["c"][0],
    }
