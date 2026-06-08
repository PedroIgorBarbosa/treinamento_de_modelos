#!/usr/bin/env python3
"""Traduz os nomes dos alimentos da USDA (ingles -> portugues).

A USDA descreve alimentos num vocabulario CONTROLADO e telegrafico, separado
por virgulas ("Beef, ground, raw"). Traducao automatica generica erra muito
nesse formato (deixa substantivos em ingles, troca termos de cozimento). Entao
usamos uma estrategia HIBRIDA, por segmento (entre virgulas):

  1. regras/glossario do DOMINIO tem PRIORIDADE (substantivos de alimento,
     metodos de preparo, descritores) -> traducao correta e consistente;
  2. marcas (palavras TODAS-MAIUSCULAS, ex.: KELLOGG'S) sao mantidas como estao;
  3. o que sobrar cai num modelo de traducao OFFLINE (Argos en->pt via
     ctranslate2 + sentencepiece), se disponivel.

O resultado e gravado em crosswalk/usda_name_pt.csv (versionavel), de modo que
a tabela final possa ser regenerada SEM o modelo de 70 MB.

Modelo (opcional, para o fallback NMT): .argosmodel en->pt descompactado, ex.:
  git clone --filter=blob:none --no-checkout https://github.com/bruno-viva/argos
  (cd argos && git checkout HEAD -- translate-en_pt-1_1.argosmodel)
  unzip translate-en_pt-1_1.argosmodel -d en_pt_model

Uso:
  python scripts/translate_usda.py \
      --food data/raw/usda_sr_legacy/food.csv \
      --out crosswalk/usda_name_pt.csv \
      --model /tmp/en_pt_model        # opcional
"""
import argparse
import csv
import os
import re

# --- Grupos de alimentos da USDA (25) -> PT -------------------------------
GROUP_PT = {
    "Dairy and Egg Products": "Laticínios e ovos",
    "Spices and Herbs": "Especiarias e ervas",
    "Baby Foods": "Alimentos infantis",
    "Fats and Oils": "Gorduras e óleos",
    "Poultry Products": "Aves",
    "Soups, Sauces, and Gravies": "Sopas, molhos e caldos",
    "Sausages and Luncheon Meats": "Embutidos e frios",
    "Breakfast Cereals": "Cereais matinais",
    "Fruits and Fruit Juices": "Frutas e sucos de frutas",
    "Pork Products": "Carne suína",
    "Vegetables and Vegetable Products": "Vegetais e derivados",
    "Nut and Seed Products": "Castanhas e sementes",
    "Beef Products": "Carne bovina",
    "Beverages": "Bebidas",
    "Finfish and Shellfish Products": "Peixes e frutos do mar",
    "Legumes and Legume Products": "Leguminosas e derivados",
    "Lamb, Veal, and Game Products": "Cordeiro, vitela e caça",
    "Baked Products": "Produtos de panificação",
    "Sweets": "Doces",
    "Cereal Grains and Pasta": "Grãos de cereais e massas",
    "Fast Foods": "Fast food",
    "Meals, Entrees, and Side Dishes": "Pratos prontos e acompanhamentos",
    "Snacks": "Salgadinhos e snacks",
    "American Indian/Alaska Native Foods": "Alimentos nativos (índios americanos/Alasca)",
    "Restaurant Foods": "Comida de restaurante",
}

# --- Regras por regex (aplicadas ao segmento, antes do glossario) ----------
REGEX_RULES = [
    (re.compile(r'^trimmed to (.+?) fat$', re.I), lambda m: f"aparado a {m.group(1)} de gordura"),
    (re.compile(r'^(\d+)% lean meat\s*/\s*(\d+)% fat$', re.I),
     lambda m: f"{m.group(1)}% carne magra / {m.group(2)}% gordura"),
    (re.compile(r'^(\d+(?:[.,]\d+)?)% milkfat$', re.I),
     lambda m: f"{m.group(1)}% de gordura láctea"),
    (re.compile(r'^(\d+(?:[.,]\d+)?)% fat$', re.I), lambda m: f"{m.group(1)}% de gordura"),
]

# --- Glossario de SEGMENTOS inteiros (chave minuscula) ---------------------
PHRASE = {
    "cooked": "cozido", "raw": "cru", "canned": "enlatado", "frozen": "congelado",
    "roasted": "assado", "boiled": "cozido (fervido)", "broiled": "grelhado (no forno)",
    "grilled": "grelhado", "baked": "assado", "fried": "frito", "braised": "refogado",
    "stewed": "ensopado", "steamed": "no vapor", "smoked": "defumado", "cured": "curado",
    "dried": "seco", "dry": "seco", "fresh": "fresco", "prepared": "preparado",
    "unprepared": "não preparado", "drained": "escorrido", "with salt": "com sal",
    "without salt": "sem sal", "boneless": "sem osso", "bone-in": "com osso",
    "skinless": "sem pele", "meat only": "somente carne", "meat and skin": "carne e pele",
    "separable lean and fat": "parte magra e gordura separáveis",
    "separable lean only": "somente a parte magra separável",
    "separable fat": "gordura separável", "lean": "magro", "lean and fat": "magro e gordura",
    "all grades": "todas as categorias", "choice": "categoria choice",
    "select": "categoria select", "prime": "categoria prime",
    "broilers or fryers": "frango de corte", "mature seeds": "sementes maduras",
    "solids and liquids": "sólidos e líquidos", "dry mix": "mistura seca",
    "condensed": "condensado", "powder": "em pó", "powdered": "em pó",
    "variety meats and by-products": "miúdos e subprodutos",
    "reduced fat": "com gordura reduzida", "low fat": "com baixo teor de gordura",
    "lowfat": "semidesnatado", "nonfat": "desnatado", "fat free": "sem gordura",
    "fat-free": "sem gordura", "whole": "integral", "skim": "desnatado",
    "enriched": "enriquecido", "unenriched": "não enriquecido", "fortified": "fortificado",
    "unsalted": "sem sal", "salted": "salgado", "sweetened": "adoçado",
    "unsweetened": "sem açúcar", "ready-to-eat": "pronto para consumo",
    "commercially prepared": "preparado comercialmente", "home recipe": "receita caseira",
    "homemade": "caseiro", "imported": "importado", "domestic": "nacional",
    "new zealand": "Nova Zelândia", "australian": "australiano",
    "regular": "comum", "light": "light", "extra light": "extra light",
    "concentrate": "concentrado", "from concentrate": "de concentrado",
    "undiluted": "não diluído", "reconstituted": "reconstituído",
    "with added ascorbic acid": "com ácido ascórbico adicionado",
    "with added vitamin d": "com vitamina D adicionada",
    "with added calcium": "com cálcio adicionado",
    "unsweetened": "sem açúcar", "in water": "em água", "in oil": "em óleo",
    "in syrup": "em calda", "in tomato sauce": "em molho de tomate",
    "rinsed": "lavado", "not rinsed": "não lavado", "flaked": "em flocos",
    "chunk": "em pedaços", "sliced": "fatiado", "chopped": "picado",
    "shredded": "ralado", "diced": "em cubos", "ground": "moído",
    "whole grain": "integral", "wheat": "trigo", "white": "branco",
    "milk": "leite", "water": "água", "instant": "instantâneo",
    "loin": "lombo", "shoulder": "paleta", "rib": "costela", "round": "coxão",
    "chuck": "acém", "flank": "fraldinha", "brisket": "peito (corte)",
    "tenderloin": "filé mignon", "sirloin": "alcatra", "ribeye": "contrafilé",
    "steak": "bife", "roast": "assado (corte)", "breast": "peito", "thigh": "coxa",
    "drumstick": "coxa (sobrecoxa)", "wing": "asa", "leg": "perna", "back": "dorso",
    "giblets": "miúdos", "liver": "fígado", "with bone": "com osso",
    # cabecas de alta frequencia com ordem invertida (EN adj+subst -> PT subst+adj)
    "cereals ready-to-eat": "cereais matinais",
    "infant formula": "fórmula infantil",
    "ready-to-feed": "pronto para consumo", "ready to feed": "pronto para consumo",
    "low calorie": "baixo teor calórico", "retail parts": "cortes de varejo",
    "from concentrate": "de concentrado", "cream style": "estilo creme",
    "regular pack": "embalagem comum",
    # descritores frequentes (2a rodada de cobertura)
    "fast foods": "fast food", "plain": "natural", "ready-to-serve": "pronto para servir",
    "strained": "peneirado", "junior": "júnior", "dinner": "refeição",
    "restaurant": "restaurante", "alcoholic beverage": "bebida alcoólica",
    "dry heat": "calor seco", "moist heat": "calor úmido", "heated": "aquecido",
    "unheated": "não aquecido", "with added solution": "com solução adicionada",
    "mixed species": "espécies variadas", "drained solids": "sólidos escorridos",
    "prepared from recipe": "preparado a partir de receita",
    "composite of trimmed retail cuts": "composto de cortes de varejo aparados",
    "prepared with equal volume water": "preparado com igual volume de água",
    "prepared with water": "preparado com água", "low sodium": "baixo teor de sódio",
    "reduced sodium": "teor de sódio reduzido", "short loin": "lombo curto",
    "bottom round": "coxão duro", "top round": "coxão mole",
    "not reconstituted": "não reconstituído", "immature seeds": "sementes imaturas",
    "with iron": "com ferro", "year": "ano", "table": "de mesa",
    # combinacoes frequentes com ordem invertida / idiomaticas
    "ice cream": "sorvete", "soft serve": "sorvete cremoso",
    "whole milk": "leite integral", "skim milk": "leite desnatado",
    "chicken broth": "caldo de frango", "beef broth": "caldo de carne",
    "egg rolls": "rolinhos primavera", "brown and serve": "dourar e servir",
    "fast food": "fast food",
}

# --- Glossario de PALAVRAS (fallback palavra-a-palavra; chave minuscula) ----
WORD = {
    # ligacao
    "and": "e", "or": "ou", "with": "com", "without": "sem", "in": "em", "of": "de",
    "to": "a", "the": "o", "added": "adicionado", "only": "somente", "all": "todos",
    "from": "de", "not": "não", "no": "sem", "for": "para", "type": "tipo",
    # substantivos de alimento (cabeca)
    "beef": "carne bovina", "pork": "carne suína", "lamb": "cordeiro", "veal": "vitela",
    "chicken": "frango", "turkey": "peru", "duck": "pato", "goose": "ganso",
    "fish": "peixe", "shrimp": "camarão", "crab": "caranguejo", "lobster": "lagosta",
    "egg": "ovo", "eggs": "ovos", "cheese": "queijo", "milk": "leite",
    "butter": "manteiga", "cream": "creme", "yogurt": "iogurte", "yoghurt": "iogurte",
    "rice": "arroz", "bread": "pão", "pasta": "massa", "noodles": "macarrão",
    "flour": "farinha", "oil": "óleo", "sugar": "açúcar", "honey": "mel",
    "salt": "sal", "water": "água", "juice": "suco", "soup": "sopa", "sauce": "molho",
    "gravy": "caldo", "cake": "bolo", "cookies": "biscoitos", "cookie": "biscoito",
    "crackers": "bolachas", "cracker": "bolacha", "candies": "doces", "candy": "doce",
    "beans": "feijão", "bean": "feijão", "peas": "ervilhas", "pea": "ervilha",
    "lentils": "lentilhas", "potatoes": "batatas", "potato": "batata",
    "tomato": "tomate", "tomatoes": "tomates", "onion": "cebola", "onions": "cebolas",
    "garlic": "alho", "carrot": "cenoura", "carrots": "cenouras", "corn": "milho",
    "wheat": "trigo", "oat": "aveia", "oats": "aveia", "barley": "cevada",
    "apple": "maçã", "apples": "maçãs", "banana": "banana", "bananas": "bananas",
    "orange": "laranja", "oranges": "laranjas", "grape": "uva", "grapes": "uvas",
    "strawberry": "morango", "strawberries": "morangos", "lemon": "limão",
    "nuts": "castanhas", "nut": "castanha", "almonds": "amêndoas", "almond": "amêndoa",
    "peanut": "amendoim", "peanuts": "amendoim", "walnuts": "nozes", "walnut": "noz",
    "seeds": "sementes", "seed": "semente", "chocolate": "chocolate",
    "coffee": "café", "tea": "chá", "beverage": "bebida", "beverages": "bebidas",
    "beer": "cerveja", "wine": "vinho", "soup": "sopa", "snacks": "salgadinhos",
    "snack": "salgadinho", "pudding": "pudim", "puddings": "pudins",
    "cereal": "cereal", "cereals": "cereais", "squash": "abóbora", "spices": "especiarias",
    "spice": "especiaria", "herbs": "ervas", "mushroom": "cogumelo", "mushrooms": "cogumelos",
    "pepper": "pimenta", "pork": "carne suína", "ham": "presunto", "bacon": "bacon",
    "sausage": "linguiça", "frankfurter": "salsicha", "salami": "salame",
    "tuna": "atum", "salmon": "salmão", "cod": "bacalhau", "sardine": "sardinha",
    "sardines": "sardinhas", "game": "caça", "meat": "carne", "meatballs": "almôndegas",
    "formula": "fórmula", "infant": "infantil", "babyfood": "comida de bebê",
    "dressing": "molho", "salad": "salada", "vegetable": "vegetal", "vegetables": "vegetais",
    "fruit": "fruta", "fruits": "frutas", "grain": "grão", "grains": "grãos",
    "yolk": "gema", "white": "branco", "whites": "claras",
    # adjetivos / metodos / descritores
    "raw": "cru", "cooked": "cozido", "boiled": "cozido", "roasted": "assado",
    "baked": "assado", "fried": "frito", "grilled": "grelhado", "broiled": "grelhado",
    "braised": "refogado", "stewed": "ensopado", "steamed": "no vapor",
    "smoked": "defumado", "cured": "curado", "dried": "seco", "dry": "seco",
    "fresh": "fresco", "frozen": "congelado", "canned": "enlatado",
    "prepared": "preparado", "unprepared": "não preparado", "drained": "escorrido",
    "enriched": "enriquecido", "fortified": "fortificado", "whole": "integral",
    "skim": "desnatado", "lean": "magro", "fat": "gordura", "boneless": "sem osso",
    "skinless": "sem pele", "skin": "pele", "bone": "osso", "ground": "moído",
    "sliced": "fatiado", "chopped": "picado", "shredded": "ralado", "diced": "em cubos",
    "mashed": "amassado", "creamed": "cremoso", "toasted": "torrado",
    "salted": "salgado", "unsalted": "sem sal", "sweetened": "adoçado",
    "unsweetened": "sem açúcar", "light": "light", "regular": "comum",
    "large": "grande", "small": "pequeno", "medium": "médio", "extra": "extra",
    "low": "baixo", "high": "alto", "reduced": "reduzido", "free": "sem",
    "nonfat": "desnatado", "lowfat": "semidesnatado", "powder": "em pó",
    "powdered": "em pó", "liquid": "líquido", "solid": "sólido", "instant": "instantâneo",
    "concentrate": "concentrado", "condensed": "condensado", "diluted": "diluído",
    "imported": "importado", "domestic": "nacional", "commercial": "comercial",
    "homemade": "caseiro", "cooked": "cozido", "drained": "escorrido",
    "red": "vermelho", "green": "verde", "yellow": "amarelo", "dark": "escuro",
    "sweet": "doce", "sour": "azedo", "bitter": "amargo", "hot": "quente",
    "cold": "frio", "young": "jovem", "mature": "maduro", "ripe": "maduro",
    "loin": "lombo", "shoulder": "paleta", "rib": "costela", "round": "coxão",
    "chuck": "acém", "steak": "bife", "roast": "assado", "breast": "peito",
    "thigh": "coxa", "wing": "asa", "leg": "perna", "liver": "fígado",
    "giblets": "miúdos", "drumstick": "sobrecoxa", "variety": "variedade",
    "ready-to-eat": "pronto para consumo", "ready-to-feed": "pronto para consumo",
    "long-grain": "grão longo", "medium-grain": "grão médio", "short-grain": "grão curto",
    "flavor": "sabor", "flavored": "com sabor", "calorie": "caloria", "calories": "calorias",
    "herring": "arenque", "tamarind": "tamarindo", "stewing": "para ensopar",
    "simmered": "cozido em fogo brando", "spread": "pasta para passar",
    "margarine": "margarina", "retail": "varejo", "parts": "cortes",
    "pack": "embalagem", "style": "estilo", "toddler": "criança pequena",
    "syrup": "calda", "broth": "caldo", "iron": "ferro", "solids": "sólidos",
    "vanilla": "baunilha", "fluid": "líquido", "short": "curto", "plain": "natural",
    "strained": "peneirado", "junior": "júnior", "heated": "aquecido",
    "dinner": "refeição", "species": "espécies", "sodium": "sódio",
    # frutas, vegetais, caca e termos comuns (cobrem grupos inteiros da USDA)
    "okra": "quiabo", "moose": "alce", "elk": "alce", "rabbit": "coelho",
    "deer": "veado", "bison": "bisão", "quail": "codorna", "patty": "hambúrguer",
    "ice": "gelo", "scalloped": "gratinado", "assorted": "sortido",
    "kale": "couve", "spinach": "espinafre", "broccoli": "brócolis",
    "cauliflower": "couve-flor", "cabbage": "repolho", "lettuce": "alface",
    "cucumber": "pepino", "celery": "aipo", "pumpkin": "abóbora",
    "zucchini": "abobrinha", "eggplant": "berinjela", "avocado": "abacate",
    "pineapple": "abacaxi", "mango": "manga", "papaya": "mamão", "peach": "pêssego",
    "pear": "pera", "cherry": "cereja", "cherries": "cerejas", "plum": "ameixa",
    "watermelon": "melancia", "melon": "melão", "coconut": "coco",
    "olives": "azeitonas", "olive": "azeitona", "rye": "centeio",
    "shrimp": "camarão", "crab": "caranguejo", "clams": "moluscos",
    "oysters": "ostras", "mussels": "mexilhões", "scallops": "vieiras",
    "raisins": "passas", "dates": "tâmaras", "figs": "figos", "apricot": "damasco",
    "blueberries": "mirtilos", "raspberries": "framboesas", "blackberries": "amoras",
    "cranberries": "cranberries", "spinach": "espinafre",
}


def is_brandword(tok):
    """Palavra predominantemente em MAIUSCULAS (marca/sigla) -> manter como esta."""
    alpha = [ch for ch in tok if ch.isalpha()]
    if len(alpha) < 2:
        return False
    upper = sum(1 for ch in alpha if ch.isupper())
    return upper / len(alpha) >= 0.6


_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'%./-]*|\d+[%./\d-]*|[^\sA-Za-z\d]")


def translate_words(seg):
    """Tenta traduzir palavra-a-palavra. Retorna (texto, faltou_alguma)."""
    out, missed = [], False
    for tok in seg.split():
        if is_brandword(tok):
            out.append(tok)
        elif tok.lower().strip(".,;") in WORD:
            out.append(WORD[tok.lower().strip(".,;")])
        elif re.fullmatch(r"[\d%./-]+", tok):  # numeros/medidas
            out.append(tok)
        else:
            out.append(tok)
            missed = True
    return " ".join(out), missed


def post_fix(text):
    """Substitui, no texto vindo do NMT, termos de alimento que sobraram em EN."""
    def repl(m):
        w = m.group(0)
        return WORD.get(w.lower(), w)
    return re.sub(r"[A-Za-z]+", repl, text)


def make_translator(model_dir):
    """Carrega o NMT offline; devolve fn(list[str])->list[str] ou None."""
    if not model_dir or not os.path.isdir(model_dir):
        return None
    try:
        import ctranslate2
        import sentencepiece as spm
    except Exception:
        return None
    sp = spm.SentencePieceProcessor(model_file=os.path.join(model_dir, "sentencepiece.model"))
    tr = ctranslate2.Translator(os.path.join(model_dir, "model"), device="cpu",
                                compute_type="int8")

    def fn(texts):
        toks = [sp.encode(t, out_type=str) for t in texts]
        res = tr.translate_batch(toks, max_batch_size=64, beam_size=2)
        return [post_fix(sp.decode(r.hypotheses[0])) for r in res]
    return fn


def translate_segment(seg, nmt_cache):
    s = seg.strip()
    if not s:
        return ""
    low = s.lower()
    for rx, fn in REGEX_RULES:
        m = rx.match(s)
        if m:
            return fn(m)
    if low in PHRASE:
        return PHRASE[low]
    # "X flavor" -> "sabor de X" (reordena adjetivo->substantivo)
    if low.endswith(" flavor"):
        base = translate_segment(s[:-len(" flavor")].strip(), nmt_cache)
        if base:
            return f"sabor de {base}"
    txt, missed = translate_words(s)
    if not missed:
        return txt
    return nmt_cache.get(s, txt)  # NMT (preenchido em lote) ou melhor esforco


def main():
    ap = argparse.ArgumentParser(description="Traduz nomes de alimentos USDA EN->PT")
    ap.add_argument("--food", default="data/raw/usda_sr_legacy/food.csv")
    ap.add_argument("--out", default="crosswalk/usda_name_pt.csv")
    ap.add_argument("--model", default=os.environ.get("EN_PT_MODEL", ""))
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.food, encoding="utf-8")))
    nmt = make_translator(a.model)
    print(f"NMT: {'ativo' if nmt else 'INDISPONIVEL (so glossario)'}")

    # 1a passada: descobre os segmentos que precisam de NMT.
    need = set()
    for r in rows:
        for seg in r["description"].split(","):
            s = seg.strip()
            if not s or s.lower() in PHRASE or any(rx.match(s) for rx, _ in REGEX_RULES):
                continue
            _, missed = translate_words(s)
            if missed:
                need.add(s)
    nmt_cache = {}
    if nmt and need:
        need = sorted(need)
        print(f"traduzindo {len(need)} segmentos unicos via NMT...")
        BATCH = 256
        for i in range(0, len(need), BATCH):
            chunk = need[i:i + BATCH]
            for src, dst in zip(chunk, nmt(chunk)):
                nmt_cache[src] = dst

    # 2a passada: monta o nome PT por alimento.
    out_rows = []
    for r in rows:
        segs = [translate_segment(s, nmt_cache) for s in r["description"].split(",")]
        pt = ", ".join(x for x in segs if x)
        out_rows.append({"source_food_id": r["fdc_id"],
                         "name_en": r["description"], "name_pt": pt})

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["source_food_id", "name_en", "name_pt"])
        wr.writeheader()
        wr.writerows(out_rows)
    print(f"OK: {len(out_rows)} nomes -> {a.out}")


if __name__ == "__main__":
    main()
