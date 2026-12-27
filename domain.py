"""Reglas del proyecto. Los porcentajes se calculan siempre en el servidor."""

import json
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
from uuid import uuid4

STATES = [
    "Pendiente",
    "En desarrollo",
    "En revisión",
    "En pruebas",
    "Completado",
    "Bloqueado",
]
LEVELS = ["Sin verificar", "Configurado", "Desarrollado", "Probado", "Aprobado"]
GROUPS = ["phases", "packages", "tasks", "milestones"]


def initial():
    d = json.loads(Path(__file__).with_name("seed.json").read_text())
    data = dict(
        name="AuditX 2027",
        phase="f3",
        package="p3",
        start="",
        end="",
        target="Junio – julio de 2027",
        buttons=340,
        forms=50,
        requirements=56,
        ai=12,
        cut=d["fecha"],
        latest=d["ultimo"],
        next=d["siguiente"],
        phases=[],
        packages=[],
        tasks=[],
        milestones=[],
    )
    for i, (name, h, p, note) in enumerate(d["fases"]):
        data["phases"].append(
            dict(
                id=f"f{i}",
                name=name,
                hours=h,
                manual=p,
                note=note,
                state=STATES[4 if p == 100 else 1 if p else 0],
            )
        )
    for i, row in enumerate(d["paquetes"]):
        key = f"p{i}"
        data["packages"].append(
            dict(
                id=key,
                name=row[0],
                phase="f3",
                note=row[1],
                hours=[120, 80, 40, 120, 160, 40, 40, 80, 80, 40, 40][i],
            )
        )
        if i < len(d["botones"]):
            for label, kind in d["botones"][i]:
                data["tasks"].append(
                    dict(
                        id=uuid4().hex,
                        name=label,
                        package=key,
                        kind="Enlace" if kind == "enlace" else "Botón",
                        state=STATES[int(kind == "flujo")],
                        level=LEVELS[int(kind == "flujo")],
                        hours=1,
                    )
                )
    for i, (when, title, note) in enumerate(d["hitos"]):
        data["milestones"].append(
            dict(id="m" + str(i), name=title, note=note, window=when, state=STATES[0])
        )
    return data


def check(ok, msg="Datos incorrectos"):
    if not ok:
        raise ValueError(msg)


def validate(x):
    check(isinstance(x, dict) and all(isinstance(x.get(k), list) for k in GROUPS))
    ids = set()
    for group in ["project"] + GROUPS:
        for r in [x] if group == "project" else x[group]:
            check(isinstance(r, dict))
            for k, v in r.items():
                if group == "project" and k in GROUPS:
                    continue
                if k in [
                    "buttons",
                    "forms",
                    "requirements",
                    "ai",
                    "hours",
                    "spent",
                    "manual",
                ]:
                    if k in ["manual", "spent"] and v is None:
                        continue
                    check(
                        type(v) in (float, int)
                        and 0 <= v <= (100 if k == "manual" else 1000000),
                        "Valor numérico fuera de rango",
                    )
                else:
                    check(isinstance(v, str) and len(v) <= 3000)
            check(
                r.get("name", "").strip() and len(r["name"]) <= 240,
                "Indica un nombre de hasta 240 caracteres",
            )
            if group != "project":
                check(r.get("id") and r["id"] not in ids)
                ids.add(r["id"])
            if group in GROUPS[:3]:
                check(r.get("hours", 0) > 0, "El peso debe ser positivo")
            check(
                r.get("state", STATES[0]) in STATES
                and r.get("level", LEVELS[0]) in LEVELS
            )
            for a, b in [("start", "end"), ("actual", "finish")]:
                for k in [a, b]:
                    if r.get(k):
                        date.fromisoformat(r[k])
                if r.get(a) and r.get(b):
                    check(r[a] <= r[b], "Revisa el orden de las fechas")
            for k in ["commit", "evidence"]:
                if r.get(k):
                    check(
                        urlsplit(r[k]).scheme == "https" and urlsplit(r[k]).hostname,
                        "Usa enlaces HTTPS",
                    )
    for key, group, parent in [
        ("phase", "phases", "packages"),
        ("package", "packages", "tasks"),
    ]:
        valid = {r["id"] for r in x[group]}
        check(
            x.get(key) in valid and all(r.get(key) in valid for r in x[parent]),
            "Reasigna los elementos relacionados antes de eliminar",
        )
    for group in GROUPS:
        deps = {r["id"]: r.get("depends") for r in x[group]}
        for node in deps:
            seen = set()
            while node:
                check(
                    node in deps and node not in seen,
                    "Dependencia inexistente o circular",
                )
                seen.add(node)
                node = deps[node]


def weighted(rows, key="pct"):
    total = sum(r["hours"] for r in rows)
    return round(sum(r["hours"] * r[key] for r in rows) / total, 2) if total else 0


def plan(r):
    if not r.get("start") or not r.get("end"):
        return None
    a, b = map(date.fromisoformat, [r["start"], r["end"]])
    return round(min(1, max(0, (date.today() - a).days / max(1, (b - a).days))) * 100)


def compute(x):
    for t in x["tasks"]:
        t["pct"] = dict(zip(LEVELS, [0, 0, 60, 85, 100]))[t["level"]]
    for group, sub, key in [
        ("packages", "tasks", "package"),
        ("phases", "packages", "phase"),
    ]:
        for r in x[group]:
            children = [
                t for t in x[sub] if t[key] == r["id"] and t.get("kind") != "Enlace"
            ]
            r["pct"] = (
                r["manual"] if r.get("manual") is not None else weighted(children)
            )
            r["planned"] = plan(r)
            if group == "packages":
                r["count"] = len(children)
                r["configured"] = sum(t["level"] != LEVELS[0] for t in children)
    x["pct"] = round(weighted(x["phases"]), 1)
    x["planned"] = (
        round(weighted(x["phases"], "planned"), 1)
        if all(r["planned"] is not None for r in x["phases"])
        else plan(x)
    )
    return x
