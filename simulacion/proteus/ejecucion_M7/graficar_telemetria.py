from argparse import ArgumentParser
import csv
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent


def read_case(name):
    with (ROOT / name / "telemetria.csv").open(encoding="utf-8", newline="") as stream:
        return [{key: float(value) for key, value in row.items() if key != "algo"}
                for row in csv.DictReader(stream)]


def plot(output, cases):
    width, height = 180 * mm, 108 * mm
    sheet = canvas.Canvas(str(output), pagesize=(width, height), invariant=1)
    sheet.setTitle("Proteus Boost diagnostic runs")
    sheet.setFillColor(colors.HexColor("#182432"))
    sheet.setFont("Helvetica-Bold", 13)
    sheet.drawString(24, height - 22, "Proteus Boost diagnostic runs")
    left, right = 58, width - 24
    max_t = max(row["t_ms"] for _, _, rows in cases for row in rows)
    grid_step = 100 if max_t < 950 else 200
    stop = int(max_t / grid_step + 1) * grid_step

    for label, key, top, bottom, ymax, ticks in [
        ("PV power (W)", "P_pv_W", height - 52, 166, 55, (0, 10, 20, 30, 40, 50)),
        ("Duty command", "duty", 132, 55, 0.55, (0.0, 0.1, 0.2, 0.3, 0.4, 0.5)),
    ]:
        x_coord = lambda t: left + (right - left) * t / stop
        y_coord = lambda value: bottom + (top - bottom) * value / ymax
        sheet.setFont("Helvetica", 8.5)
        sheet.setFillColor(colors.HexColor("#182432"))
        sheet.drawString(left, top + 4, label)
        for tick in ticks:
            y = y_coord(tick)
            sheet.setStrokeColor(colors.HexColor("#e2e6eb"))
            sheet.setLineWidth(0.45)
            sheet.line(left, y, right, y)
            sheet.drawRightString(left - 6, y - 3, str(tick))
        for tick in range(0, stop + 1, grid_step):
            x = x_coord(tick)
            sheet.setStrokeColor(colors.HexColor("#e2e6eb"))
            sheet.line(x, bottom, x, top)
            if key == "duty":
                sheet.drawCentredString(x, bottom - 13, str(tick))
        if key == "P_pv_W":
            sheet.setDash(2, 3)
            sheet.setStrokeColor(colors.HexColor("#66717e"))
            y = y_coord(50.006676)
            sheet.line(left, y, right, y)
            sheet.setDash()
            sheet.setFillColor(colors.HexColor("#424e5b"))
            sheet.setFont("Helvetica", 7.5)
            sheet.drawRightString(right - 3, y + 3, "STC model MPP 50.01 W")

        for index, (_, color, rows) in enumerate(cases):
            sheet.setStrokeColor(color)
            sheet.setFillColor(color)
            sheet.setLineWidth(1.1)
            if index == 0:
                sheet.setDash(6, 3)
            if index == 1:
                sheet.setDash(1.5, 2)
            points = [(x_coord(row["t_ms"]), y_coord(row[key])) for row in rows]
            path = sheet.beginPath()
            path.moveTo(*points[0])
            for point in points[1:]:
                path.lineTo(*point)
            sheet.drawPath(path)
            sheet.setDash()
            for point in points:
                sheet.circle(*point, 1.35, stroke=0, fill=1)

    sheet.setFillColor(colors.HexColor("#182432"))
    sheet.setFont("Helvetica", 8.5)
    sheet.drawCentredString((left + right) / 2, 29, "Time from control start (ms)")
    positions = [28, 167, 327]
    for index, (label, color, _) in enumerate(cases):
        x = positions[index]
        sheet.setFillColor(color)
        sheet.circle(x, 13, 2.4, stroke=0, fill=1)
        sheet.setFillColor(colors.HexColor("#182432"))
        sheet.drawString(x + 7, 10, label)
    sheet.showPage()
    sheet.save()


if __name__ == "__main__":
    parser = ArgumentParser(description="Plot the archived Proteus UART telemetry.")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = [
        ("IR2101, 2 ms P&O", colors.HexColor("#6c7784"), read_case("ir2101")),
        ("Ideal driver, 2 ms P&O", colors.HexColor("#b25524"), read_case("driver_ideal")),
    ]
    if (ROOT / "driver_ideal_promediado" / "telemetria.csv").is_file():
        cases.append(("Ideal driver, 20 ms P&O", colors.HexColor("#155a8a"),
                      read_case("driver_ideal_promediado")))
    plot(args.output, cases)
