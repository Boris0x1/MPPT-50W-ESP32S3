"""Compare complete telemetry frames from the same Proteus circuit and reporting interval."""
from pathlib import Path
import csv
import io
import json
import re
import statistics
from hashlib import sha256

work = Path(__file__).resolve().parent
repo = work.parents[3]
reference = repo / "simulacion/proteus/ejecucion_M7/ir2101_corregido"
test = work / "AdaptiveMeng"
header = "step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo"
uart_frame = re.compile(r"^\s*(\d+\.\d+)\s+UART0\s+(.+)$")
payload_frame = re.compile(r"^\d+,\d+\.\d+,(?:-?\d+\.\d+,){4}(PO|AdaptiveMeng)$")
step_first, step_last = 29, 199
reference_w = 50.00667625147193

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def parse(path, tag):
    saw_header = False
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = uart_frame.fullmatch(line)
        if match is None:
            continue
        wall, payload = match.groups()
        if payload == header:
            if saw_header:
                raise ValueError(f"Multiple sessions in {path.name}")
            saw_header = True
        elif saw_header and payload_frame.fullmatch(payload):
            if not payload.endswith("," + tag):
                raise ValueError(f"Unexpected algorithm in {path.name}: {payload}")
            entries.append(f"{wall},{payload}\n")
    if not entries:
        raise ValueError(f"No complete {tag} frames in {path.name}")
    body = f"t_proteus_s,{header}\n" + "".join(entries)
    rows = []
    for row in csv.DictReader(io.StringIO(body)):
        row = {name: int(val) if name == "step" else val if name == "algo" else float(val)
               for name, val in row.items()}
        assert abs(row["V_pv_V"] * row["I_pv_A"] - row["P_pv_W"]) < 0.0003
        assert 0 <= row["duty"] <= 716 / 1024 + 1e-6
        rows.append(row)
    assert rows[0]["step"] == 9
    assert all(b["step"] - a["step"] == 10 and b["t_ms"] > a["t_ms"]
               and b["t_proteus_s"] > a["t_proteus_s"] for a, b in zip(rows, rows[1:]))
    assert len({x["duty"] for x in rows}) > 1
    return body, rows

def summarize(rows, start, stop):
    selected = [r for r in rows if start <= r["step"] <= stop]
    assert [r["step"] for r in selected] == list(range(start, stop + 1, 10)), (start, stop)
    duration = (selected[-1]["t_ms"] - selected[0]["t_ms"]) / 1000
    joules = sum((b["t_ms"] - a["t_ms"]) * (a["P_pv_W"] + b["P_pv_W"]) / 2000
                 for a, b in zip(selected, selected[1:]))
    stats = {key: (min(values), statistics.mean(values), max(values)) for key in
             ("V_pv_V", "I_pv_A", "P_pv_W", "duty")
             for values in [[v[key] for v in selected]]}
    return dict(ventana_t_ms=[selected[0]["t_ms"], selected[-1]["t_ms"]], tramas=len(selected),
                energia_J=joules, potencia_media_temporal_W=joules / duration,
                seguimiento_energetico_pct=100 * joules / (duration * reference_w),
                minimo_media_maximo=stats)

def pwm_frequencies(path):
    return sorted({int(m) for m in re.findall(r"PWM on GPIO13: (\d+) Hz, duty ",
                                              path.read_text(encoding="utf-8")) if int(m) > 0})

po_uart = reference / "esp32model_ESP1_ordenado.log"
am_uart = test / "esp32model_ESP1.log"
po_engine = reference / "etree-esp32_ESP1_ordenado.log"
am_engine = test / "etree-esp32_ESP1.log"
baseline_project = reference / "Boost_ESP32_DevKitC.pdsprj"
project = test / "Boost_Adaptive_Meng.pdsprj"
firmware = test / "ESP32_mppt_po_promediado.merged.bin"

assert digest(baseline_project) == digest(project)
for p in ("PANEL_ZY50M2C.LIB","ZY50M2C-36.lib"):
    assert digest(reference / p) == digest(test / p)
assert digest(firmware) != digest(reference / firmware.name)
po_csv, po = parse(po_uart, "PO")
am_csv, adaptive = parse(am_uart, "AdaptiveMeng")
assert digest(reference / "telemetria_ordenado.csv") == sha256(po_csv.encode()).hexdigest()
for base, variant in zip(po, adaptive):
    assert base["step"] == variant["step"]
    assert abs(base["t_ms"] - variant["t_ms"]) <= 0.003

assert pwm_frequencies(po_engine) == pwm_frequencies(am_engine) == [74906]
evidence = dict(
    alcance="Comparación descriptiva de dos corridas auxiliares con ESP32 clásico, INA219AID e IR2101 en Proteus 8.13 SP0. Irradiancia STC y carga fija de 20 Ω. P&O es la corrida archivada del circuito ordenado. Adaptive Meng es la rama fastLocal de adaptive_meng_mppt.m portada a MicroPython con el mismo promediado del INA219AID. El ensayo cubre el control local con STC y carga fija.",
    parametros=dict(frecuencia_PWM_configurada_Hz=75000, frecuencia_PWM_registrada_Hz=74906,
                    paso_medicion_nominal_ms=2, periodo_actualizacion_usado_ms=20, carga_ohm=20,
                    potencia_MPP_modelo_W=reference_w, ventana_comun_pasos=[step_first,step_last]),
    PO=summarize(po,step_first,step_last),
    Adaptive_Meng=summarize(adaptive,step_first,step_last),
    regimen_tardio={tag:summarize(rows,109,199) for tag,rows in (("PO",po),("Adaptive_Meng",adaptive))},
    huellas={
        "proyecto_ambos":digest(project),
        "firmware_PO":digest(reference/firmware.name),
        "firmware_Adaptive_Meng":digest(firmware),
        "programa_Adaptive_Meng":digest(test/"main.py"),
        "UART_PO_archivado":digest(po_uart),
        "motor_PO_archivado":digest(po_engine),
        "UART_Adaptive_Meng":digest(am_uart),
        "motor_Adaptive_Meng":digest(am_engine),
        "telemetria_Adaptive_Meng":sha256(am_csv.encode()).hexdigest(),
        "referencia_MATLAB":digest(repo / "simulacion/algoritmos/adaptive_meng_mppt.m"),
        "procedencia_captura":digest(work / "procedencia_captura.json"),
    },
)
(test / "telemetria_adaptive_meng.csv").write_bytes(am_csv.encode())
(work / "comparacion_M7.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
print(json.dumps(evidence, ensure_ascii=False, indent=2))
