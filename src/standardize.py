"""Padronizacao de unidades e limpeza de valores.

Tudo e convertido para a unidade canonica do nutriente (definida em
nutrients.unit). Massa -> g/mg/ug; energia -> kcal (kJ convertido).
Valores como "tr", "traces", "<0,1", "Tr", "[10]" sao tratados.
"""
import re

# Fatores para converter QUALQUER unidade de massa para GRAMAS.
_MASS_TO_G = {
    "g": 1.0, "gram": 1.0, "grams": 1.0,
    "mg": 1e-3, "miligram": 1e-3,
    "ug": 1e-6, "µg": 1e-6, "mcg": 1e-6, "microgram": 1e-6,
    "kg": 1e3,
}

_ENERGY = {"kcal", "cal", "kj", "kjoule", "kilojoule"}


def clean_number(raw):
    """Converte um valor cru de tabela em float, ou None.

    Trata: 'tr'/'traces' -> 0; '<0,1' -> 0,1; virgula decimal; colchetes;
    strings vazias / 'NA' / 'N' / '-' -> None (ausente, NAO zero).
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        try:
            f = float(raw)
            return None if f != f else f  # descarta NaN
        except (TypeError, ValueError):
            return None
    s = str(raw).strip()
    if s == "" or s.lower() in {"na", "n/a", "nd", "n.d.", "-", "", "n"}:
        return None
    if s.lower() in {"tr", "trace", "traces", "vestigios", "vestígios", "*"}:
        return 0.0
    s = s.replace("[", "").replace("]", "").replace("<", "").replace(">", "")
    s = s.replace(",", ".").strip()
    m = re.search(r"-?\d+\.?\d*", s)
    if not m:
        return None
    try:
        return float(m.group())
    except ValueError:
        return None


def normalize_unit(unit):
    if unit is None:
        return ""
    return str(unit).strip().lower().replace("μ", "µ")


def convert_value(value, source_unit, target_unit):
    """Converte 'value' de source_unit para target_unit.

    Suporta massa (g/mg/ug/kg) e energia (kcal<->kj). Se nao souber
    converter (ex.: UI/IU de vitaminas), retorna o valor inalterado e
    sinaliza convertido=False para o chamador decidir.
    Retorna (valor_convertido, convertido_bool).
    """
    if value is None:
        return None, True
    su = normalize_unit(source_unit)
    tu = normalize_unit(target_unit)
    if su == tu or su == "":
        return value, True

    # Energia
    if su in _ENERGY and tu in _ENERGY:
        if su.startswith("kj") and tu == "kcal":
            return value / 4.184, True
        if su == "kcal" and tu.startswith("kj"):
            return value * 4.184, True
        return value, True

    # Massa
    if su in _MASS_TO_G and tu in _MASS_TO_G:
        grams = value * _MASS_TO_G[su]
        return grams / _MASS_TO_G[tu], True

    # Nao convertivel automaticamente (ex.: IU). Mantem e sinaliza.
    return value, False
