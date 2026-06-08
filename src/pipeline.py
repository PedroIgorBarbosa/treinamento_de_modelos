#!/usr/bin/env python3
"""Orquestrador do pipeline (CLI).

Uso:
  python -m src.pipeline download           # baixa as fontes habilitadas
  python -m src.pipeline build              # carrega + funde no SQLite
  python -m src.pipeline export             # gera os CSVs
  python -m src.pipeline all                # tudo de uma vez

Flags:
  --config config.yaml
  --only taco,usda_fdc      # roda so essas fontes
  --only-free               # so fontes redistribuiveis (license_free=1)
  --no-wide                 # nao gera o CSV largo (util se OFF estiver dentro)
"""
import argparse
import os
import sqlite3
import sys
import yaml

from . import schema, crosswalk as cw, merge, export, download
from .loaders import base

ROOT = os.path.join(os.path.dirname(__file__), "..")


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def enabled_sources(cfg, only=None, only_free=False, sources_meta=None):
    free = {s["source_code"] for s in (sources_meta or []) if s["license_free"]}
    for code, scfg in cfg["sources"].items():
        if not scfg.get("enabled", True):
            continue
        if only and code not in only:
            continue
        if only_free and code not in free:
            print(f"  [PULADO] {code}: exige licenca (only-free).")
            continue
        yield code, scfg


def cmd_download(cfg, args, sources_meta):
    raw = os.path.join(ROOT, cfg.get("raw_dir", "data/raw"))
    print("== DOWNLOAD ==")
    for code, scfg in enabled_sources(cfg, args.only, args.only_free, sources_meta):
        try:
            download.download_source(code, scfg, raw)
        except Exception as e:  # nao deixa uma fonte derrubar as outras
            print(f"  [ERRO] {code}: {e}")


def cmd_build(cfg, args, sources_meta):
    raw = os.path.join(ROOT, cfg.get("raw_dir", "data/raw"))
    db_path = os.path.join(ROOT, cfg.get("db_path", "data/output/food.db"))
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    schema.create_schema(conn)

    # popula dimensoes
    for s in sources_meta:
        conn.execute(
            "INSERT OR REPLACE INTO sources (source_code,name,country,license,license_free,url) "
            "VALUES (?,?,?,?,?,?)",
            (s["source_code"], s["name"], s.get("country"), s.get("license"),
             s["license_free"], s.get("url")))
    nutrients = cw.load_nutrients()
    for tag, meta in nutrients.items():
        conn.execute("INSERT OR REPLACE INTO nutrients (tagname,name,unit) VALUES (?,?,?)",
                     (tag, meta["name"], meta["unit"]))
    conn.commit()

    crosswalk = cw.load_crosswalk()
    print("== BUILD ==")
    for code, scfg in enabled_sources(cfg, args.only, args.only_free, sources_meta):
        food_file = scfg.get("file") or scfg.get("food_file")
        check = os.path.join(raw, food_file) if food_file else None
        if check and not os.path.exists(check):
            print(f"  [PULADO] {code}: arquivo nao encontrado em {check} (rode download).")
            continue
        print(f"  [MERGE] {code} ...")
        try:
            records = base.load_source(scfg, raw)
            stats = merge.merge_source(conn, code, records, crosswalk, nutrients)
            print(f"          {stats['foods']} alimentos, {stats['values']} valores.")
            if stats["unmapped"]:
                top = stats["unmapped"].most_common(8)
                print(f"          nutrientes SEM de-para (amplie o crosswalk): {top}")
        except Exception as e:
            print(f"  [ERRO] {code}: {e}")
    conn.close()


def cmd_export(cfg, args, sources_meta):
    db_path = os.path.join(ROOT, cfg.get("db_path", "data/output/food.db"))
    out_dir = os.path.join(ROOT, cfg.get("export_dir", "data/output/csv"))
    conn = sqlite3.connect(db_path)
    print("== EXPORT ==")
    stats = export.export_csv(conn, out_dir, wide=not args.no_wide, only_free=args.only_free)
    conn.close()
    print(f"  SQLite : {db_path}")
    print(f"  CSVs   : {out_dir}")
    print(f"  Totais : {stats['foods']} alimentos, {stats['values']} valores, {stats['sources']} fontes.")


def main(argv=None):
    p = argparse.ArgumentParser(description="Consolidador de tabelas de composicao de alimentos")
    p.add_argument("step", choices=["download", "build", "export", "all"])
    p.add_argument("--config", default=os.path.join(ROOT, "config.yaml"))
    p.add_argument("--only", default=None, help="lista de fontes separadas por virgula")
    p.add_argument("--only-free", action="store_true", help="so fontes redistribuiveis")
    p.add_argument("--no-wide", action="store_true", help="nao gerar CSV largo")
    args = p.parse_args(argv)
    args.only = set(s.strip() for s in args.only.split(",")) if args.only else None

    cfg = load_config(args.config)
    sources_meta = cw.load_sources()

    if args.step in ("download", "all"):
        cmd_download(cfg, args, sources_meta)
    if args.step in ("build", "all"):
        cmd_build(cfg, args, sources_meta)
    if args.step in ("export", "all"):
        cmd_export(cfg, args, sources_meta)


if __name__ == "__main__":
    main(sys.argv[1:])
