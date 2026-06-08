"""Motores genericos de carga.

Em vez de um arquivo Python diferente por fonte (fragil), usamos dois
motores configurados pelo config.yaml:

  engine: relational  -> 3 arquivos (alimentos, nutrientes, valores).
                         Encaixe perfeito para USDA FoodData Central e CNF.
  engine: wide        -> 1 tabela, alimentos nas linhas e nutrientes nas
                         colunas. Encaixe para TACO, CIQUAL, CoFID, Frida,
                         NUTTAB, IBGE e Open Food Facts.

Cada motor devolve um fluxo de "registros normalizados" (dicts) que o
restante do pipeline transforma em linhas das tabelas do banco.
A unica coisa especifica de cada fonte fica no config + no de-para.
"""
import os
import pandas as pd


def _read(path, sep=None, dtype=str, **kw):
    """Le CSV/TSV/Excel de forma tolerante, tudo como texto por padrao."""
    ext = os.path.splitext(path)[1].lower()
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(path, dtype=dtype, **kw)
    if sep is None:
        sep = "\t" if ext in {".tsv", ".txt"} else ","
    return pd.read_csv(path, sep=sep, dtype=dtype, low_memory=False,
                       encoding=kw.pop("encoding", "utf-8"), **kw)


def iter_relational(cfg, raw_dir):
    """Le os 3 arquivos relacionais e gera registros (1 por valor de nutriente)."""
    c = cfg["columns"]
    foods = _read(os.path.join(raw_dir, cfg["food_file"]))
    nutr = _read(os.path.join(raw_dir, cfg["nutrient_file"]))
    vals = _read(os.path.join(raw_dir, cfg["value_file"]))

    nutr_idx = {
        row[c["nutrient_id"]]: (row[c["nutrient_name"]], row.get(c.get("nutrient_unit"), ""))
        for _, row in nutr.iterrows()
    }
    food_idx = {
        row[c["food_id"]]: (
            row.get(c["food_name"], ""),
            row.get(c.get("food_group"), None),
            row.get(c.get("food_datatype"), cfg.get("default_data_type")),
        )
        for _, row in foods.iterrows()
    }

    val_nid = c.get("value_nutrient_id", c["nutrient_id"])  # col do id no arquivo de valores
    for _, v in vals.iterrows():
        fid = v[c["food_id"]]
        nid = v[val_nid]
        if fid not in food_idx or nid not in nutr_idx:
            continue
        name, group, dtype = food_idx[fid]
        nut_name, nut_unit = nutr_idx[nid]
        yield {
            "source_food_id": fid,
            "food_name": name,
            "food_group": group,
            "scientific_name": None,
            "processing_nova": None,
            "source_nutrient_key": nut_name,
            "value_raw": v.get(c["value"]),
            "source_unit": nut_unit,
            "data_type": dtype or cfg.get("default_data_type"),
        }


def iter_wide(cfg, raw_dir):
    """Le 1 tabela larga e "derrete" as colunas de nutrientes em registros.

    Suporta chunksize (para arquivos enormes, ex.: Open Food Facts) e um
    filtro de linha row_filter: {column, contains} para reter so o Brasil.
    """
    c = cfg["columns"]
    path = os.path.join(raw_dir, cfg["file"])
    sep = cfg.get("sep")
    units = {k.lower(): v for k, v in cfg.get("units", {}).items()}
    id_cols = [c["food_id"], c["food_name"]]
    for opt in ("food_group", "scientific_name"):
        if c.get(opt):
            id_cols.append(c[opt])
    rfilter = cfg.get("row_filter")
    chunksize = cfg.get("chunksize")

    def handle(df):
        if rfilter:
            col, needle = rfilter["column"], str(rfilter["contains"]).lower()
            df = df[df[col].astype(str).str.lower().str.contains(needle, na=False)]
        present_ids = [col for col in id_cols if col in df.columns]
        if rfilter and rfilter["column"] not in present_ids:
            present_ids.append(rfilter["column"])  # nao tratar a coluna de filtro como nutriente
        ignore = set(cfg.get("ignore_columns", []))
        nutrient_cols = [col for col in df.columns if col not in present_ids and col not in ignore]
        for _, row in df.iterrows():
            for col in nutrient_cols:
                yield {
                    "source_food_id": row.get(c["food_id"]),
                    "food_name": row.get(c["food_name"], ""),
                    "food_group": row.get(c.get("food_group"), None),
                    "scientific_name": row.get(c.get("scientific_name"), None),
                    "processing_nova": None,
                    "source_nutrient_key": col,
                    "value_raw": row.get(col),
                    "source_unit": units.get(col.lower(), ""),
                    "data_type": cfg.get("default_data_type"),
                }

    if chunksize:
        for chunk in pd.read_csv(path, sep=sep or "\t", dtype=str,
                                 chunksize=chunksize, low_memory=False,
                                 encoding=cfg.get("encoding", "utf-8")):
            yield from handle(chunk)
    else:
        yield from handle(_read(path, sep=sep, encoding=cfg.get("encoding", "utf-8")))


ENGINES = {"relational": iter_relational, "wide": iter_wide}


def load_source(cfg, raw_dir):
    engine = ENGINES.get(cfg["engine"])
    if engine is None:
        raise ValueError(f"engine desconhecida: {cfg['engine']}")
    yield from engine(cfg, raw_dir)
