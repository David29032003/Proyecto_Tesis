# compara dos resumen.json de experimentos valor por valor.
#
# uso: python pipelines/comparar_resumen.py <antes.json> <despues.json> [--tolerancia 0]
#
# sirve para la invariante que el proyecto repite en cada fase: si se agrega algo que no deberia cambiar un
# modelo ya adoptado, se vuelve a correr ese modelo y los dos resumenes tienen que dar lo mismo. La fase 3b lo
# hizo a mano con los 2 357 valores de baselines y m2; esto lo automatiza.
#
# recorre los dos json en paralelo y reporta las hojas que difieren, las que faltan y las que sobran.

import argparse, json, sys


def hojas(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from hojas(v, f"{p}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from hojas(v, f"{p}[{i}]")
    else:
        yield p, o


def comparar(antes, despues, tol=0.0):
    a, b = dict(hojas(antes)), dict(hojas(despues))
    distintas, faltan, sobran = [], sorted(set(a) - set(b)), sorted(set(b) - set(a))
    for k in sorted(set(a) & set(b)):
        x, y = a[k], b[k]
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
            if abs(x - y) > tol:
                distintas.append((k, x, y))
        elif x != y:
            distintas.append((k, x, y))
    return {"valores": len(a), "distintas": distintas, "faltan": faltan, "sobran": sobran}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("antes")
    p.add_argument("despues")
    p.add_argument("--tolerancia", type=float, default=0.0)
    x = p.parse_args()
    with open(x.antes, encoding="utf-8") as f:
        antes = json.load(f)
    with open(x.despues, encoding="utf-8") as f:
        despues = json.load(f)
    r = comparar(antes, despues, x.tolerancia)
    print(f"valores comparados: {r['valores']}")
    print(f"distintas: {len(r['distintas'])} | solo en el primero: {len(r['faltan'])} | "
          f"solo en el segundo: {len(r['sobran'])}")
    for k, a, b in r["distintas"][:40]:
        print(f"  {k}: {a!r} -> {b!r}")
    if len(r["distintas"]) > 40:
        print(f"  ... y {len(r['distintas']) - 40} mas")
    for k in r["faltan"][:10]:
        print(f"  falta: {k}")
    for k in r["sobran"][:10]:
        print(f"  sobra: {k}")
    iguales = not (r["distintas"] or r["faltan"] or r["sobran"])
    print("\nIGUALES: los dos resumenes coinciden en todos los valores" if iguales
          else "\nDIFIEREN: revisar las diferencias de arriba")
    sys.exit(0 if iguales else 1)


if __name__ == "__main__":
    main()
