# imprime las versiones instaladas de las dependencias de pyproject.toml y de todo lo que ellas necesitan.
# no hay uv ni pip-tools instalados, asi que se recorre el arbol con importlib.metadata.
#
# uso: python pipelines/lockfile.py > requirements.lock

import os, platform, re, sys
from importlib import metadata

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def directas():
    with open(os.path.join(RAIZ, "pyproject.toml"), encoding="utf-8") as f:
        texto = f.read()
    bloque = re.search(r"^dependencies = \[(.*?)\]", texto, re.S | re.M).group(1)
    return [Requirement(x).name for x in re.findall(r'"([^"]+)"', bloque)]


def main():
    pendientes, versiones = directas(), {}
    while pendientes:
        nombre = canonicalize_name(pendientes.pop())
        if nombre in versiones:
            continue
        try:
            dist = metadata.distribution(nombre)
        except metadata.PackageNotFoundError:
            continue
        versiones[nombre] = dist.version
        for r in dist.requires or []:
            req = Requirement(r)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                pendientes.append(req.name)
    print(f"# generado con python pipelines/lockfile.py (python {platform.python_version()}, {platform.system()})")
    for nombre in sorted(versiones):
        print(f"{nombre}=={versiones[nombre]}")


if __name__ == "__main__":
    main()
