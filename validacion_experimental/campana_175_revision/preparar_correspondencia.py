"""Build derived comparison tables, without editing original data."""
from pathlib import Path
import json

H = Path(__file__).resolve().parent
comparisons = json.loads((H / "comparacion_simulacion_experimentacion.json").read_text(encoding="utf-8"))
recovery = json.loads((H / "auditoria_recuperacion.json").read_text(encoding="utf-8"))


def fmt(x):
    return f"{x:.3f}".replace(".", ",")


rows = [
    r"\begin{table*}[!t]\centering\scriptsize",
    r"\caption{Correspondencia de la ablación: $\Delta=\mathrm{final}-\mathrm{sin\ sondeo}$. La simulación procede de los archivos de la Tabla~\ref{tab:ablacion_extension}; la campaña se recalcula de cinco registros por grupo. $N$ cuenta exploraciones declaradas: en cada celda experimental el recuento es idéntico en las cinco repeticiones. E1 no dispone de un par numérico sin sondeo en esa tabla.}\label{tab:correspondencia_ablacion}",
    r"\setlength{\tabcolsep}{4pt}",
    r"\begin{tabular}{lrrcrrcp{4.0cm}}\toprule",
    r"&\multicolumn{3}{c}{Simulación}&\multicolumn{3}{c}{Campaña}&\\",
    r"Perfil & $\Delta\eta_E$ (pp) & $\Delta E$ (J) & $N_{\rm f}/N_{\rm s}$ & $\Delta\eta_E$ (pp) & $\Delta E$ (J) & $N_{\rm f}/N_{\rm s}$ & Correspondencia y límite\\\midrule",
]
interpret = {
    "E1": "Diferencia sin exploraciones; causa no establecida.",
    "U2": "Efecto energético cercano a cero; no prueba equivalencia.",
    "X1": "Mayor energía, con distinta magnitud de mejora.",
    "X3": "Mayor energía; recuperación al 95\\% no confirmada en la traza.",
    "X5": "Pérdida energética con sondeo en ambos conjuntos.",
}
for q in comparisons:
    sim = q["simulation"]
    if sim:
        ss = [fmt(sim["delta_eta_pp"]), fmt(sim["delta_energy_J"]),
              f'{sim["full_explorations"]}/{sim["without_explorations"]}']
    else:
        ss = ["--", "--", "--"]
    values = [q["profile"], *ss, fmt(q["welch"]["delta"]), fmt(q["delta_energy_J"]),
              f'{q["full_explorations"][0]}/{q["without_explorations"][0]}',
              interpret[q["profile"]]]
    rows.append(" & ".join(values) + r"\\")
rows += [r"\bottomrule\end{tabular}\end{table*}"]
(H / "tabla_correspondencia.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
s2 = "\n".join(rows).replace("table*", "table").replace(
    r"\ref{tab:ablacion_extension}", "10 del manuscrito")
(H / "tabla_correspondencia_s2.tex").write_text(s2.replace(r"\begin{table}[!t]", r"\begin{table}[H]") + "\n", encoding="utf-8")

rows = [
    r"\begin{center}\small",
    r"\begin{tabular}{llrrrr}\toprule",
    r"Perfil / variante & Corrida & $\tau_{95}$ CSV (s) & $P_{\max}$ (W) & $0{,}95P_{GMPP}$ (W) & $\tau_{95}$ traza (s)\\\midrule",
]
for q in recovery["runs"]:
    if q["algorithm"] not in ["Combinación+ final", "Combinación+ sin sondeo"]:
        continue
    variant = "final" if q["algorithm"] == "Combinación+ final" else "sin sondeo"
    recalculated = (fmt(q["recalculated_tau_s"]) if q["recalculated_tau_s"] is not None
                    else "$>" + fmt(q["censored_lower_bound_s"]) + "$")
    reported = q["reported_tau"].replace(".", ",")
    if reported.startswith(">"):
        reported = "$" + reported + "$"
    rows.append(" & ".join([q["profile"] + " / " + variant, q["run_id"], reported,
                            fmt(q["maximum_power_W"]), f"{q['threshold_W']:.4f}".replace(".", ","),
                            recalculated]) + r"\\")
rows += [r"\bottomrule\end{tabular}\end{center}"]
(H / "tabla_recuperacion.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")

rows = [r"\begin{center}\small\begin{tabular}{lrrrr}\toprule",
        r"Perfil & $\Delta\bar\eta_E$ (pp) & IC 95\% inferior & IC 95\% superior & gl de Welch\\\midrule"]
for q in comparisons:
    w = q["welch"]
    rows.append(" & ".join([q["profile"], fmt(w["delta"]), fmt(w["ci95_lower"]),
                            fmt(w["ci95_upper"]), fmt(w["df"])]) + r"\\")
rows += [r"\bottomrule\end{tabular}\end{center}"]
(H / "tabla_intervalos_diferencias.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
print("Created simulation/campaign, recovery and Welch-interval tables.")
