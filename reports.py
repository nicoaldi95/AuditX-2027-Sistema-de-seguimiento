from datetime import date
from io import BytesIO
from html import escape
from flask import request, send_file
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from domain import check


def export(fmt, p, events):
    start, end = [date.fromisoformat(request.args[k]) for k in ["start", "end"]]
    check(start <= end and fmt in ["pdf", "xlsx"])
    rows = [
        (p["name"], f"Estado a {date.today()} · {p['pct']} %"),
        (
            "Plan",
            str(p["planned"]) + " %"
            if p["planned"] != None
            else "Fechas por confirmar",
        ),
        ("Entrega", p["end"] or p["target"]),
        ("Siguiente paso", p["next"]),
    ]
    for key, label in [
        ("phases", "Fase"),
        ("packages", "Paquete"),
        ("milestones", "Hito"),
        ("tasks", "Actividad"),
    ]:
        for r in p[key]:
            info = [
                r.get("state"),
                r.get("level"),
                r.get("window"),
                r.get("end"),
                r.get("note"),
            ]
            if key in ("packages", "phases"):
                info.insert(0, f"{r['pct']} %")
            rows.append(
                (r.get("kind") or label, r["name"], " · ".join(filter(None, info)))
            )
    rows.append(("Bitácora", f"{start} a {end} UTC"))
    for r in events:
        if start <= date.fromisoformat(r["time"][:10]) <= end:
            rows.append(
                (
                    r["time"][:10],
                    r["name"],
                    r["note"],
                    r["author"],
                    "Cliente" if r["public"] else "Interno",
                )
            )
    buf = BytesIO()
    if fmt == "xlsx":
        from openpyxl.styles import Alignment

        wb = Workbook()
        sheet = wb.active
        sheet.title = "Seguimiento"
        for row in rows:
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                cell.data_type = "s"
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        for k, v in zip("ABCDE", [24, 62, 65, 20, 16]):
            sheet.column_dimensions[k].width = v
        sheet.freeze_panes = "A2"
        wb.save(buf)
    else:
        styles = getSampleStyleSheet()
        story = []
        for i, row in enumerate(rows):
            story.extend(
                [
                    Paragraph(
                        " · ".join(escape(c) for c in row),
                        styles["BodyText" if i else "Title"],
                    ),
                    Spacer(1, 5),
                ]
            )
        SimpleDocTemplate(buf, pagesize=A4).build(story)
    buf.seek(0)
    return send_file(
        buf, as_attachment=True, download_name=f"AuditX-{start}-{end}.{fmt}"
    )
