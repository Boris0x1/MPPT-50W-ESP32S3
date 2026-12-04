"""Process load-step UART without inferring unrecorded samples around the switch."""

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import mean, median

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "escalon_carga"
START_S = 0.640
RISE_S = 1e-6
PMP_W = 50.00667625147193
SIGNALS = ("V_pv_V", "I_pv_A", "P_pv_W", "duty")
HEADER = "step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo"
UART = re.compile(r"^\s*(\d+\.\d+)\s+UART0\s+(\d+,\d+\.\d+,(?:-?\d+\.\d+,){4}AdaptiveMeng)$", re.M)


def window(rows, start, end, minimum=3):
    samples = [r for r in rows if start <= float(r["t_proteus_s"]) <= end]
    if len(samples) < minimum:
        raise ValueError(f"Missing telemetry in [{start}, {end}]: {len(samples)} frames")
    time = [float(r["t_proteus_s"]) for r in samples]
    power = [float(r["P_pv_W"]) for r in samples]
    average = sum((b-a)*(p+q)/2 for a,b,p,q in zip(time,time[1:],power,power[1:]))/(time[-1]-time[0])
    return {
        "n": len(samples), "ventana_UART_s": [time[0],time[-1]], "P_media_integrada_W": average,
        **{key: {"media": mean(values), "min": min(values), "max": max(values)}
           for key in SIGNALS for values in [[float(r[key]) for r in samples]]},
    }


def main():
    path = RUN / "esp32model_ESP1.log"
    raw = path.read_bytes()
    payload = raw.decode("utf-8")
    if payload.count(HEADER) != 1:
        raise ValueError("Expected one Adaptive Meng telemetry header")
    frames = UART.findall(payload)
    table = "t_proteus_s," + HEADER + "\n" + "".join(f"{time},{line}\n" for time,line in frames)
    rows = list(csv.DictReader(io.StringIO(table)))
    for i, row in enumerate(rows, start=1):
        if int(row["step"]) != 10*i-1:
            raise ValueError("Missing or duplicated adaptive MPPT report")
        voltage,current,power,duty = (float(row[key]) for key in SIGNALS)
        if abs(voltage*current-power)>0.0003 or not 0 <= duty <= 716/1024+1e-6:
            raise ValueError(f"V × I or duty check failed at {row['step']}")
    wall_s = [float(r["t_proteus_s"]) for r in rows]
    if any(b <= a for a,b in zip(wall_s,wall_s[1:])):
        raise ValueError("Proteus time must increase")
    end = min(1.080,wall_s[-1])
    report = {
        "condicion": "Una corrida de Adaptive Meng local, STC fijas, adquisición nominal de 2 ms y duty cada 20 ms",
        "carga_ohm": [20,30], "configuracion": "R1 = 60 Ω en paralelo con S1 (VCR), 30 Ω a 0 V y 60 Ω a 5 V",
        "escalon_inicio_s_proteus": START_S, "pulso_subida_s": RISE_S,
        "referencia_STC_W": PMP_W,
        "escalon_ms_aprox_reloj_firmware": 1e3 * (
            START_S - median(float(r["t_proteus_s"])-float(r["t_ms"])/1e3 for r in rows)),
        "nota_temporal": "La marca Proteus corresponde a la recepción UART de la trama. Las ventanas evitan el borde del escalón y los dos relojes no se equiparan exactamente.",
        "n_tramas": len(rows),
        "antes": window(rows, .560, .635),
        "despues_inmediato": window(rows, .650, .755),
        "despues_tardio": window(rows, .880, end),
        "sha256_registro": sha256(raw).hexdigest(),
    }
    (RUN / "telemetria_escalon.csv").write_text(table, encoding="utf-8", newline="\n")
    (ROOT / "comparacion_escalon_M7b.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2)+"\n", encoding="utf-8"
    )
    for name in ("antes","despues_inmediato","despues_tardio"):
        info=report[name]
        print(name, info["ventana_UART_s"],info["P_media_integrada_W"],
              [info[key]["media"] for key in SIGNALS if key!="P_pv_W"])


if __name__ == "__main__":
    main()

