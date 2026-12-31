"""Departamento de Uruguay (res.country.state) a partir de la ciudad que manda BMG.

BMG manda sólo la ciudad: "MONTEVIDEO", "CANELONES", "TOLEDO - CANELONES", "ZONA FRANCA WTC - MONTEVIDEO"...
Sin departamento, el contacto no sirve para cotizar el flete por zona (pedido del dueño, 2026-12-31).

Regla:
1. la ciudad es el nombre de un departamento;
2. la ciudad termina en "- DEPARTAMENTO";
3. la ciudad empieza con "DEPARTAMENTO -" ("RIO NEGRO - YOUNG");
4. la ciudad nombra a Montevideo en cualquier parte.
Si no se puede deducir, devuelve False y el contacto queda sin departamento, como antes.
"""
import re
import unicodedata

_cache = {}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", texto.replace("(UY)", "")).strip(" .-")


def _departamentos(odoo_api):
    """{nombre normalizado: id} de los 19 departamentos y el id de Uruguay; se lee una vez por corrida."""
    if "deps" not in _cache:
        paises = odoo_api.env["res.country"].search([("code", "=", "UY")], limit=1)
        uy = paises[0] if paises else False
        deps = {}
        if uy:
            for s in odoo_api.env["res.country.state"].search_read([("country_id", "=", uy)], ["name"]):
                deps[_normalizar(s["name"])] = s["id"]
        _cache["uy"], _cache["deps"] = uy, deps
    return _cache["uy"], _cache["deps"]


def departamento_desde_ciudad(ciudad, deps):
    """Id del departamento según la ciudad, o False. `deps` = {nombre normalizado: id}."""
    c = _normalizar(ciudad)
    if not c or not deps:
        return False
    if c in deps:
        return deps[c]
    m = re.search(r"-\s*([A-Z ]+)$", c)
    if m and _normalizar(m.group(1)) in deps:
        return deps[_normalizar(m.group(1))]
    m = re.match(r"([A-Z ]+?)\s*-", c)
    if m and _normalizar(m.group(1)) in deps:
        return deps[_normalizar(m.group(1))]
    if "MONTEVIDEO" in c and "MONTEVIDEO" in deps:
        return deps["MONTEVIDEO"]
    return False


def valores_departamento(odoo_api, ciudad, country_id):
    """Valores para agregar al contacto: {'state_id': ...} si el país es Uruguay (o no hay país, y entonces
    también {'country_id': Uruguay}). Otro país o ciudad sin deducir → {}. Un error de lectura no frena el
    pedido: devuelve {}."""
    try:
        uy, deps = _departamentos(odoo_api)
    except Exception as e:
        print(f"    ⚠️ No se pudieron leer los departamentos de Uruguay: {e}")
        return {}
    if not uy or (country_id and country_id != uy):
        return {}
    depto = departamento_desde_ciudad(ciudad, deps)
    if not depto:
        return {}
    return {"state_id": depto} if country_id else {"state_id": depto, "country_id": uy}
