"""Verify and summarize the nominal 2 ms Proteus run against Adaptive Meng at 20 ms."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from statistics import mean, pstdev

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "comparacion_adaptive_meng" / "AdaptiveMeng" / "telemetria_adaptive_meng.csv"
RUN = HERE / "control_2ms"
SIGNALS = ("V_pv_V", "I_pv_A", "P_pv_W", "duty")
HEADER = "step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo,updates,dt_min_us,dt_max_us"
REFERENCE_W = 50.00667625147193


def check_fast_trace(log):
    frames = re.findall(r"^\s*(\d+\.\d+)\s+UART0\s+(\d+,\d+\.\d+,[^\r\n]+,AdaptiveMeng2ms,\d+,\d+,\d+)$", log, re.M)
    if log.count(HEADER) != 1 or not frames:
        raise ValueError("Expected one UART header and at least one telemetry frame")
    table = "t_proteus_s," + HEADER + "\n"
    table += "".join(f"{stamp},{payload}\n" for stamp, payload in frames)
    rows = list(csv.DictReader(StringIO(table)))
    for i, row in enumerate(rows, start=1):
        if int(row["step"]) != 10 * i - 1 or int(row["updates"]) != 10 * i:
            raise ValueError(f"Missing control iterations or invalid reads near step {row['step']}")
        voltage, current, power, duty = (float(row[k]) for k in SIGNALS)
        if abs(power - voltage * current) > 0.0003 or not 0 <= duty <= 716 / 1024 + 1e-6:
            raise ValueError(f"Invalid sample near step {row['step']}")
    return table, rows


def describe(rows, start_ms, end_ms):
    xs = [r for r in rows if start_ms - 0.02 <= float(r["t_ms"]) <= end_ms + 0.02]
    time_ms = [float(r["t_ms"]) for r in xs]
    if len(xs) < 2 or any(b <= a for a, b in zip(time_ms, time_ms[1:])):
        raise ValueError("Missing or nonmonotone samples")
    if abs(time_ms[0] - start_ms) > 0.02 or abs(time_ms[-1] - end_ms) > 0.02:
        raise ValueError("Common window endpoints missing")
    result = {"n_tramas": len(xs), "t_ms": [time_ms[0], time_ms[-1]]}
    for signal in SIGNALS:
        samples = [float(row[signal]) for row in xs]
        result[signal] = {
            "media": mean(samples), "min": min(samples), "max": max(samples),
            "max_menos_min": max(samples) - min(samples), "desv_tipica": pstdev(samples),
        }
    power = [float(row["P_pv_W"]) for row in xs]
    energy_wms = sum((b - a) * (p + q) / 2 for a, b, p, q in zip(time_ms, time_ms[1:], power, power[1:]))
    result["P_media_trapecios_W"] = energy_wms / (time_ms[-1] - time_ms[0])
    result["eta_energetica_pct"] = 100 * result["P_media_trapecios_W"] / REFERENCE_W
    return result


def main():
    raw = RUN / "esp32model_ESP1.log"
    trace, fast = check_fast_trace(raw.read_text(encoding="utf-8"))
    with BASE.open(encoding="utf-8", newline="") as stream:
        slow = list(csv.DictReader(stream))
    common_end = 20 * ((min(float(fast[-1]["t_ms"]), float(slow[-1]["t_ms"])) + 2.01) // 20) - 2
    if common_end < 258:
        raise ValueError(f"Run stopped too early for a late-regime comparison ({common_end} ms)")
    windows = [(58, min(398, common_end)), (218, min(398, common_end))]
    summary = {
        "fuente": "Una corrida por calendario en Proteus 8.13 SP0 (31525), Adaptive Meng local, STC y 20 Ω",
        "alcance": "El alcance de los máximos y mínimos es la telemetría desacoplada de la portadora. La corrida de 20 ms promedia 5 lecturas; la de 2 ms emite una lectura de cada 10 actualizaciones.",
        "P_mpp_STC_W": REFERENCE_W,
        "n_tramas_2ms": len(fast),
        "n_actualizaciones_reportadas_2ms": int(fast[-1]["updates"]),
        "periodo_ciclos_informados_us": [
            min(int(row["dt_min_us"]) for row in fast),
            max(int(row["dt_max_us"]) for row in fast),
        ],
        "resultados": [
            {"ventana_nominal_ms": [start, end], "actualizacion_2ms": describe(fast, start, end),
             "actualizacion_20ms": describe(slow, start, end)}
            for start, end in windows
        ],
        "sha256_entradas": {raw.name: sha256(raw.read_bytes()).hexdigest(),
                            "telemetria_adaptive_meng.csv": sha256(BASE.read_bytes()).hexdigest()},
    }
    (RUN / "telemetria_2ms.csv").write_text(trace, encoding="utf-8", newline="\n")
    (HERE / "comparacion_temporizacion_M7b.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for entry in summary["resultados"]:
        print(entry["ventana_nominal_ms"], *[
            (entry[key]["P_media_trapecios_W"], entry[key]["P_pv_W"]["max_menos_min"])
            for key in ("actualizacion_2ms", "actualizacion_20ms")])
    print(summary["periodo_ciclos_informados_us"], summary["n_actualizaciones_reportadas_2ms"])


if __name__ == "__main__":
    main()

