"""Genera figuras y métricas del CSV experimental sin modificar sus muestras."""
from __future__ import annotations

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(__file__).resolve().parent
SOURCE = DATA_DIR / "Validacion_Experimental_Final_X1_X3_Corregida-v2.csv"
FIG_DIR = ROOT / "figuras"
FIELDS = ["Perfil", "t_rel_s", "GMPP_W", "P_PO_W", "V_PO_V", "P_Comb_W", "V_Comb_V"]
CONTROLS = [("PO", "P_PO_W", "V_PO_V", "P&O", "#527DA5", "--"),
            ("Combinacion", "P_Comb_W", "V_Comb_V", "Combinación", "#087E67", "-")]


def integrate(t: np.ndarray, y: np.ndarray) -> float:
    return float(np.sum(np.diff(t) * (y[1:] + y[:-1]) / 2))


def exact_energy(rows: list[dict[str, str]], field: str) -> float:
    total = Decimal(0)
    for left, right in zip(rows, rows[1:]):
        dt = Decimal(right["t_rel_s"]) - Decimal(left["t_rel_s"])
        total += dt * (Decimal(left[field]) + Decimal(right[field])) / 2
    return float(total)


def read_data() -> tuple[dict[str, dict[str, np.ndarray]], dict]:
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"Columnas no reconocidas: {reader.fieldnames}")
        rows = list(reader)
    if set(row["Perfil"] for row in rows) != {"X1", "X3"}:
        raise ValueError("Se esperaban los perfiles X1 y X3.")
    data, results = {}, {}
    for profile, expected_n, expected_tf in [("X1", 2001, 4.0), ("X3", 3001, 6.0)]:
        source_rows = [row for row in rows if row["Perfil"] == profile]
        values = {name: np.array([float(row[name]) for row in source_rows]) for name in FIELDS[1:]}
        if not all(np.isfinite(value).all() for value in values.values()):
            raise ValueError(f"Valores no finitos en {profile}.")
        t = values["t_rel_s"]
        if len(t) != expected_n or t[0] != 0 or t[-1] != expected_tf:
            raise ValueError(f"Horizonte o recuento inesperado en {profile}.")
        if not np.allclose(np.diff(t), .002, rtol=0, atol=1e-12):
            raise ValueError(f"Malla temporal irregular o duplicada en {profile}.")
        if np.any(values["GMPP_W"] <= 0):
            raise ValueError(f"Referencia no positiva en {profile}.")
        reference_energy = integrate(t, values["GMPP_W"])
        assert abs(reference_energy - exact_energy(source_rows, "GMPP_W")) < 1e-10
        changes = np.r_[0, np.flatnonzero(np.diff(values["GMPP_W"]) != 0) + 1]
        record = {"muestras": len(t), "inicio_s": float(t[0]), "fin_s": float(t[-1]),
                  "intervalo_s": .002, "energia_referencia_J": reference_energy,
                  "escalones_referencia": [{"tiempo_s": float(t[k]), "potencia_W": float(values["GMPP_W"][k])} for k in changes],
                  "controles": {}}
        for key, p_field, v_field, _, _, _ in CONTROLS:
            energy = integrate(t, values[p_field])
            assert abs(energy - exact_energy(source_rows, p_field)) < 1e-10
            record["controles"][key] = {"energia_J": energy,
                                         "eta_E_porcentaje": 100 * energy / reference_energy}
        record["ganancia_energia_J"] = record["controles"]["Combinacion"]["energia_J"] - record["controles"]["PO"]["energia_J"]
        record["ganancia_eta_E_pp"] = record["controles"]["Combinacion"]["eta_E_porcentaje"] - record["controles"]["PO"]["eta_E_porcentaje"]
        data[profile], results[profile] = values, record
    report = {"archivo": SOURCE.name, "sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              "muestras_totales": len(rows), "integracion": "Regla trapezoidal sobre t_rel_s; horizonte completo por perfil",
              "muestras_omitidas": 0, "suavizado": False,
              "procedencia": "Resultados experimentales aportados por los autores",
              "comparacion": "Ejecuciones independientes y sucesivas, alineadas por tiempo relativo",
              "referencia": "GMPP externo reconstruido de barridos I-V físicos previos por escalón estacionario",
              "perfiles": results}
    return data, report


def save_plot(data: dict[str, dict[str, np.ndarray]]) -> None:
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "axes.titlesize": 9, "axes.labelsize": 8,
                         "legend.fontsize": 8, "pdf.fonttype": 42,
                         "axes.unicode_minus": False})
    fig, axs = plt.subplots(2, 2, figsize=(7.25, 4.65), sharex="col", layout="constrained")
    titles = ["(a) X1: potencia", "(b) X3: potencia"]
    fmt = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ","))
    for col, profile in enumerate(["X1", "X3"]):
        values = data[profile]
        t, reference = values["t_rel_s"], values["GMPP_W"]
        axs[0, col].plot(t, reference, color="#343A40", ls=":", lw=1.2, label="GMPP externo", zorder=5)
        for _, p_field, v_field, label, color, style in CONTROLS:
            axs[0, col].plot(t, values[p_field], color=color, ls=style, lw=.8, label=label)
            axs[1, col].plot(t, values[v_field], color=color, ls=style, lw=.8, label=label)
        axs[0, col].set_title(titles[col], loc="left", pad=7)
        axs[1, col].set_title(f"({'c' if col == 0 else 'd'}) {profile}: tensión", loc="left", pad=7)
        axs[0, col].set_ylabel("Potencia FV (W)")
        axs[1, col].set_ylabel("Tensión FV (V)")
        axs[1, col].set_xlabel("Tiempo relativo (s)")
        axs[0, col].set_ylim(0, 48 if col == 0 else 17)
        axs[1, col].set_ylim(0, 22 if col == 0 else 16)
        change_times = t[np.flatnonzero(np.diff(reference) != 0) + 1]
        for ax in axs[:, col]:
            ax.set_xlim(t[0], t[-1])
            ax.grid(alpha=.20, lw=.6)
            ax.xaxis.set_major_formatter(fmt)
            ax.yaxis.set_major_formatter(fmt)
            ax.tick_params(labelsize=7.5)
            for event in change_times:
                ax.axvline(event, color="#59616B", lw=.7, ls=(0, (2, 3)), alpha=.5, zorder=0)
        if col == 0:
            axs[0, col].annotate("0,83 s", xy=(.83, 46), ha="right", fontsize=7, color="#59616B")
            axs[0, col].annotate("2,43 s", xy=(2.43, 46), ha="left", fontsize=7, color="#59616B")
        else:
            axs[0, col].annotate("1,13 s", xy=(1.13, 16.2), ha="left", fontsize=7, color="#59616B")
    handles, labels = axs[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=3, frameon=False)
    import sys
    sys.path.insert(0,str(ROOT / "simulacion_unificada"))
    from nombres_controladores import display
    from matplotlib.text import Text
    for label in fig.findobj(Text): label.set_text(display(label.get_text()))
    FIG_DIR.mkdir(exist_ok=True)
    for extension in ["pdf", "png"]:
        fig.savefig(FIG_DIR / f"validacion_experimental_X1_X3.{extension}", dpi=220, bbox_inches="tight")
    plt.close(fig)


def save_table(report: dict) -> None:
    es = lambda value: f"{value:.3f}".replace(".", ",")
    lines = [r"% Generada desde el CSV experimental por generar_figuras.py.",
             r"\begin{table}[!htbp]\centering\small",
             r"\caption{Energía experimental e índice $\eta_E$ respecto del GMPP externo reconstruido. Se integra todo el registro de cada perfil.}\label{tab:exp_energia}",
             r"\begin{tabular}{llrr}\toprule",
             r"Perfil & Control & Energía (J) & $\eta_E$ (\%)\\\midrule"]
    for profile in ["X1", "X3"]:
        for key, label in [("PO", r"P\&O"), ("Combinacion", "Combinación")]:
            row = report["perfiles"][profile]["controles"][key]
            lines.append(f"{profile} & {label} & {es(row['energia_J'])} & {es(row['eta_E_porcentaje'])}" + r"\\")
    lines.extend([r"\bottomrule\end{tabular}", r"\end{table}", ""])
    (DATA_DIR / "tabla_energia.tex").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    data, report = read_data()
    save_plot(data)
    save_table(report)
    (DATA_DIR / "metricas.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
