"""Baixa os arquivos brutos de cada fonte para data/raw/.

- Fontes com 'download_url' sao baixadas automaticamente (zip e extraido).
- Fontes com 'manual: true' NAO podem ser baixadas por URL direta
  (ex.: TBCA, ou Excel atras de formulario). O script apenas avisa onde
  baixar manualmente e coloca o arquivo esperado em data/raw/.
"""
import io
import os
import zipfile
import requests

HEADERS = {"User-Agent": "food-table-builder/1.0 (+data pipeline)"}


def download_source(source_code, cfg, raw_dir):
    raw_dir = os.path.join(raw_dir, cfg.get("subdir", ""))
    os.makedirs(raw_dir, exist_ok=True)
    if cfg.get("manual"):
        print(f"  [MANUAL] {source_code}: baixe manualmente em {cfg.get('manual_url', cfg.get('download_url'))}")
        print(f"           e salve o(s) arquivo(s) esperado(s) em {raw_dir}")
        return False
    url = cfg.get("download_url")
    if not url:
        print(f"  [SKIP] {source_code}: sem download_url no config.")
        return False

    print(f"  [GET] {source_code}: {url}")
    r = requests.get(url, headers=HEADERS, timeout=300, stream=True)
    r.raise_for_status()
    content = r.content

    if url.lower().endswith(".zip") or cfg.get("is_zip"):
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            z.extractall(raw_dir)
        print(f"        extraido em {raw_dir}")
    else:
        fname = cfg.get("download_as") or os.path.basename(url.split("?")[0])
        with open(os.path.join(raw_dir, fname), "wb") as f:
            f.write(content)
        print(f"        salvo como {fname}")
    return True
