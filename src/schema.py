"""Esquema do banco consolidado (modelo normalizado em formato longo).

Quatro tabelas:
  sources         -> uma linha por base de dados de origem (com licenca)
  nutrients       -> catalogo canonico de nutrientes (tagname INFOODS + unidade)
  foods           -> uma linha por alimento de cada fonte (com proveniencia)
  food_nutrients  -> os valores em si (por 100 g), ligando food -> nutriente

Mantemos cada alimento como uma linha propria por fonte (nao fundimos
"arroz da TACO" com "arroz da USDA"): isso preserva a rastreabilidade e
evita erros de deduplicacao. A coluna license_free permite filtrar, na hora
de publicar, apenas o que e redistribuivel.
"""

DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    source_code   TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    country       TEXT,
    license       TEXT,
    license_free  INTEGER NOT NULL DEFAULT 0,  -- 1 = livre/redistribuivel, 0 = exige licenca
    url           TEXT
);

CREATE TABLE IF NOT EXISTS nutrients (
    tagname  TEXT PRIMARY KEY,   -- tagname INFOODS, ex.: PROT-, FAT, ENERC
    name     TEXT NOT NULL,
    unit     TEXT NOT NULL       -- unidade canonica, ex.: g, mg, ug, kcal
);

CREATE TABLE IF NOT EXISTS foods (
    food_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source_code     TEXT NOT NULL REFERENCES sources(source_code),
    source_food_id  TEXT NOT NULL,
    food_name       TEXT NOT NULL,
    food_group      TEXT,
    scientific_name TEXT,
    processing_nova INTEGER,     -- classificacao NOVA (1-4) quando disponivel
    UNIQUE (source_code, source_food_id)
);

CREATE TABLE IF NOT EXISTS food_nutrients (
    food_id        INTEGER NOT NULL REFERENCES foods(food_id),
    tagname        TEXT NOT NULL REFERENCES nutrients(tagname),
    value_per_100g REAL,
    unit           TEXT,
    data_type      TEXT,          -- analytic | calculated | label
    PRIMARY KEY (food_id, tagname)
);

CREATE INDEX IF NOT EXISTS idx_foods_source   ON foods(source_code);
CREATE INDEX IF NOT EXISTS idx_foods_name     ON foods(food_name);
CREATE INDEX IF NOT EXISTS idx_fn_tagname     ON food_nutrients(tagname);
"""


def create_schema(conn):
    conn.executescript(DDL)
    conn.commit()
