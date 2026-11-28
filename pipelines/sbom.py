# SBOM del proyecto (H-13): lista de dependencias con version y licencia, antes de exponer el servicio (fase 4).
#
# toma los paquetes fijados en requirements.lock (la verdad del proyecto, no todo el entorno) y busca la licencia
# en los metadatos instalados. escribe un json en formato CycloneDX y una tabla legible en markdown.
#
#   python pipelines/sbom.py
#     docs/fase4/sbom.json   CycloneDX 1.5
#     docs/fase4/SBOM.md     tabla paquete / version / licencia

import datetime as dt
import importlib.metadata as md
import json
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(RAIZ, "requirements.lock")
SALIDA_JSON = os.path.join(RAIZ, "docs", "fase4", "sbom.json")
SALIDA_MD = os.path.join(RAIZ, "docs", "fase4", "SBOM.md")


def licencia(nombre):
    try:
        meta = md.metadata(nombre)
    except md.PackageNotFoundError:
        return ""
    lic = (meta.get("License-Expression") or "").strip()
    if lic:
        return lic
    clasif = [c.split("::")[-1].strip() for c in (meta.get_all("Classifier") or [])
              if c.startswith("License") and "OSI Approved" not in c.split("::")[-1]]
    if clasif:
        return clasif[0]
    campo = (meta.get("License") or "").strip()
    return campo.splitlines()[0][:60] if campo else ""


def paquetes():
    out = []
    with open(LOCK, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-]+)==(.+)$", linea)
            if m:
                out.append((m.group(1), m.group(2), licencia(m.group(1))))
    return out


# artefactos de terceros que no son paquetes de Python, asi que no salen de requirements.lock: hoy solo el
# modelo de embeddings de M5 (ADR-015). Se declaran a mano porque tienen licencia propia.
MODELOS = [{"nombre": "intfloat/multilingual-e5-small", "version": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
            "licencia": "MIT", "para": "embeddings densos de texto (M5, ADR-015)",
            "nota": "pre-entrenado y congelado; se carga de la cache local, sin red"}]


def cyclonedx(pkgs):
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5",
        "metadata": {"timestamp": dt.datetime.now().astimezone().isoformat(),
                     "component": {"type": "application",
                                   "name": "recomendador-contrataciones-mype", "version": "fase4"}},
        "components": [{"type": "library", "name": n, "version": v,
                        "licenses": ([{"license": {"name": lic}}] if lic else []),
                        "purl": f"pkg:pypi/{n.lower()}@{v}"} for n, v, lic in pkgs]
        + [{"type": "machine-learning-model", "name": m["nombre"], "version": m["version"],
            "licenses": [{"license": {"id": m["licencia"]}}],
            "description": m["para"]} for m in MODELOS],
    }


def main():
    pkgs = paquetes()
    os.makedirs(os.path.dirname(SALIDA_JSON), exist_ok=True)
    with open(SALIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(cyclonedx(pkgs), f, ensure_ascii=False, indent=2)
    with open(SALIDA_MD, "w", encoding="utf-8") as f:
        f.write("# SBOM — dependencias del proyecto\n\n")
        f.write(f"Generado con `python pipelines/sbom.py` el {dt.date.today()}. "
                f"Fuente: `requirements.lock` ({len(pkgs)} paquetes). "
                "El formato CycloneDX está en `docs/fase4/sbom.json`.\n\n")
        f.write("| Paquete | Versión | Licencia |\n|---|---|---|\n")
        for n, v, lic in pkgs:
            f.write(f"| {n} | {v} | {lic or '—'} |\n")
        if MODELOS:
            f.write("\n## Modelos pre-entrenados\n\n")
            f.write("No son paquetes de Python, así que no salen de `requirements.lock`. "
                    "Tienen licencia propia y se declaran aparte.\n\n")
            f.write("| Modelo | Revisión | Licencia | Para qué |\n|---|---|---|---|\n")
            for m in MODELOS:
                f.write(f"| {m['nombre']} | `{m['version'][:8]}` | {m['licencia']} | {m['para']} |\n")
            f.write("\n" + "\n".join(f"- {m['nombre']}: {m['nota']}" for m in MODELOS) + "\n")
    print(f"SBOM: {len(pkgs)} paquetes y {len(MODELOS)} modelos -> {os.path.relpath(SALIDA_JSON, RAIZ)}, "
          f"{os.path.relpath(SALIDA_MD, RAIZ)}")


if __name__ == "__main__":
    main()
