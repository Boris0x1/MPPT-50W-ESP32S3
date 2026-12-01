"""Extract and verify CSV frames emitted by the Proteus ESP32 model on UART0."""

import argparse
import csv
import io
import json
import re
import statistics
from pathlib import Path


HEADER = "step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo"
UART = re.compile(r"^\s*(\d+\.\d+)\s+UART0\s+(.+)$")
FRAME = re.compile(r"^\d+,\d+\.\d+,(?:-?\d+\.\d+,){4}PO$")
MAX_DUTY = 716 / 1024


def process(log):
    records = []
    header_seen = False
    for line in log.splitlines():
        match = UART.fullmatch(line)
        if match is None:
            continue
        sim_s, payload = match.groups()
        if payload == HEADER:
            if header_seen:
                raise ValueError("Multiple UART sessions in a single input")
            header_seen = True
        elif header_seen and FRAME.fullmatch(payload):
            records.append((sim_s, payload))

    if not records:
        raise ValueError("No complete P&O frames in UART0")
    text = f"t_proteus_s,{HEADER}\n" + "".join(
        f"{timestamp},{payload}\n" for timestamp, payload in records
    )
    samples = list(csv.DictReader(io.StringIO(text)))
    step = [int(sample["step"]) for sample in samples]
    time = [float(sample["t_ms"]) for sample in samples]
    if any(b - a != 10 for a, b in zip(step, step[1:])):
        raise ValueError("Missing or duplicate telemetry steps")
    if any(b <= a for a, b in zip(time, time[1:])):
        raise ValueError("Non-increasing time stamp")
    for sample in samples:
        voltage = float(sample["V_pv_V"])
        current = float(sample["I_pv_A"])
        power = float(sample["P_pv_W"])
        if abs(voltage * current - power) > 0.0003:
            raise ValueError(f"V × I mismatch at step {sample['step']}")
        if not (0 <= float(sample["duty"]) <= MAX_DUTY + 1e-6):
            raise ValueError(f"Duty outside configured limits at step {sample['step']}")
    return text, samples


def summarize(samples, start_ms, reference_w=None):
    window = [sample for sample in samples if float(sample["t_ms"]) >= start_ms]
    if not window:
        raise ValueError("The requested summary window contains no data")
    result = {
        "complete_uart_frames": len(samples),
        "window_frames": len(window),
        "window_t_ms": [float(window[0]["t_ms"]), float(window[-1]["t_ms"])],
        "window_statistics": {
            key: {
                "min": min(values),
                "mean": statistics.mean(values),
                "max": max(values),
            }
            for key in ("V_pv_V", "I_pv_A", "P_pv_W", "duty")
            for values in ([float(sample[key]) for sample in window],)
        },
    }
    if reference_w is not None:
        if reference_w <= 0 or len(window) < 2:
            raise ValueError("Efficiency needs a positive reference and at least two samples")
        time_ms = [float(sample["t_ms"]) for sample in window]
        power_w = [float(sample["P_pv_W"]) for sample in window]
        energy_wms = sum((end - start) * (first + last) / 2 for start, end, first, last in zip(
            time_ms, time_ms[1:], power_w, power_w[1:]
        ))
        result["eta_mppt_en_ventana_pct"] = (
            100 * energy_wms / ((time_ms[-1] - time_ms[0]) * reference_w)
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("csv_output", type=Path)
    parser.add_argument("--start-ms", type=float, default=0)
    parser.add_argument("--reference-w", type=float, help="Constant maximum PV power in the model")
    args = parser.parse_args()
    text, samples = process(args.log.read_text(encoding="utf-8"))
    args.csv_output.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps(summarize(samples, args.start_ms, args.reference_w), indent=2))


if __name__ == "__main__":
    main()
