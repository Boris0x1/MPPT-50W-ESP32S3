"""Read-only source-data comparisons for Observation 3. No simulation is run.

All generated outputs are descriptive analyses of the four supplied CSVs.
Neither provenance nor deployed firmware is independently authenticated here.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import statistics
import numpy as np

H = Path(__file__).resolve().parent
R = H.parents[1]
PROFILES = ["E1", "U2", "X1", "X3", "X5"]
FULL = "Combinación+ final"
WITHOUT = "Combinación+ sin sondeo"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    (H / name).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")


def student_pdf(x, df):
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2))
    return c / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)


def integral_simpson(f, a, b, tol=1e-12, depth=22):
    def simpson(a, b, fa, fm, fb):
        return (b - a) * (fa + 4 * fm + fb) / 6

    def refine(a, b, fa, fm, fb, whole, eps, left):
        m = (a + b) / 2
        lm, rm = (a + m) / 2, (m + b) / 2
        fl, fr = f(lm), f(rm)
        s1 = simpson(a, m, fa, fl, fm)
        s2 = simpson(m, b, fm, fr, fb)
        delta = s1 + s2 - whole
        if left == 0 or abs(delta) <= 15 * eps:
            return s1 + s2 + delta / 15
        return (refine(a, m, fa, fl, fm, s1, eps / 2, left - 1)
                + refine(m, b, fm, fr, fb, s2, eps / 2, left - 1))

    fa, fm, fb = f(a), f((a + b) / 2), f(b)
    return refine(a, b, fa, fm, fb, simpson(a, b, fa, fm, fb), tol, depth)


def student_cdf(x, df):
    if x < 0:
        return 1 - student_cdf(-x, df)
    return 0.5 + integral_simpson(lambda u: student_pdf(u, df), 0, x)


def student_critical(df, prob=0.975):
    lo, hi = 0., 16.
    assert student_cdf(hi, df) > prob
    for _ in range(55):
        mid = (lo + hi) / 2
        if student_cdf(mid, df) < prob:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def welch(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = statistics.variance(a), statistics.variance(b)
    na, nb = len(a), len(b)
    aa, bb = va / na, vb / nb
    se = math.sqrt(aa + bb)
    df = (aa + bb) ** 2 / (aa ** 2 / (na - 1) + bb ** 2 / (nb - 1))
    tc = student_critical(df)
    delta = ma - mb
    return dict(delta=delta, se=se, df=df, t=delta / se,
                ci95_lower=delta - tc * se, ci95_upper=delta + tc * se,
                critical=tc, p_two_sided=2 * (1 - student_cdf(abs(delta / se), df)))


from verificar_fuentes import verificar_fuentes

def main():
    assert abs(student_critical(4) - 2.7764451051977987) < 2e-9
    assert abs(student_cdf(0, 4) - 0.5) < 1e-14
    assert abs(student_critical(8) - 2.306004135204166) < 2e-9
    sources = verificar_fuentes(H)
    campaign = read_csv(H / "datos/1_Campana_175_Corridas.csv")
    traces = read_csv(H / "datos/3_Trazas_X1_X3_5002_Muestras.csv")
    ids = {q["ensayo_id"]: q for q in campaign}
    assert len(ids) == len(campaign) == 175
    full_sim = json.loads((R / "simulacion_unificada/mejora_control/retorno_completo.json")
                         .read_text(encoding="utf-8-sig"))
    ab_sim = json.loads((R / "simulacion_unificada/mejora_control/retorno_ablacion.json")
                       .read_text(encoding="utf-8-sig"))
    sim_profiles = dict(U2="U2_rampa", X1="X1_escalones_y_carga",
                        X3="X3_lobulo_remoto", X5="X5_lobulos_secundarios")
    comparisons = []
    for profile in PROFILES:
        groups = [[q for q in campaign if q["perfil"] == profile and q["algoritmo"] == alg]
                  for alg in [FULL, WITHOUT]]
        assert all(len(g) == 5 for g in groups)
        eta = [[100 * float(q["E_PV_capturada_J"]) / float(q["E_GMPP_barrido_IV_J"])
                for q in group] for group in groups]
        energies = [[float(q["E_PV_capturada_J"]) for q in group] for group in groups]
        w = welch(*eta)
        sim = None
        if profile in sim_profiles:
            f = next(q for q in full_sim if q["perfil"] == sim_profiles[profile])
            b = next(q for q in ab_sim if q["perfil"] == sim_profiles[profile]
                     and q["variante"] == "Sin_sondeo")
            for q in [f, b]:
                path = R / "simulacion_unificada/mejora_control" / q["archivo"]
                assert sha(path) == q["sha256"]
            sim = dict(delta_eta_pp=f["eta_E"] - b["eta_E"],
                       delta_energy_J=f["energia_J"] - b["energia_J"],
                       full_eta=f["eta_E"], without_eta=b["eta_E"],
                       full_explorations=f["exploraciones"],
                       without_explorations=b["exploraciones"],
                       sources=[f["archivo"], b["archivo"]])
        comparisons.append(dict(
            profile=profile, simulation=sim,
            full_mean_eta=statistics.mean(eta[0]),
            without_mean_eta=statistics.mean(eta[1]),
            full_sd_eta=statistics.stdev(eta[0]),
            without_sd_eta=statistics.stdev(eta[1]),
            delta_energy_J=statistics.mean(energies[0]) - statistics.mean(energies[1]),
            welch=w,
            full_explorations=[int(q["exploraciones_iniciadas"]) for q in groups[0]],
            without_explorations=[int(q["exploraciones_iniciadas"]) for q in groups[1]],
            full_tau_reported=[q["tau_95_s"] for q in groups[0]],
            without_tau_reported=[q["tau_95_s"] for q in groups[1]],
            full_ids=[q["ensayo_id"] for q in groups[0]],
            without_ids=[q["ensayo_id"] for q in groups[1]]))
    recovery = []
    flags = []
    columns = [
        ("P_PO_004_W", "V_PO_004_V", "I_PO_A", "ID_PO_CSV1"),
        ("P_MengVI_Plus_W", "V_MengVI_Plus_V", "I_MengPlus_A", "ID_MengPlus_CSV1"),
        ("P_Comb_Plus_W", "V_Comb_Plus_V", "I_Comb_A", "ID_Comb_CSV1"),
        ("P_Comb_Plus_SinSondeo_W", "V_Comb_Plus_SinSondeo_V",
         "I_SinSondeo_A", "ID_SinSondeo_CSV1")]
    graph = json.loads((H / "datos_figuras.json").read_text(encoding="utf-8"))
    for profile, event, end in [("X1", 2.43, 3.17), ("X3", 1.13, 6.)]:
        rows = [q for q in traces if q["Perfil"] == profile]
        t = np.array([float(q["t_rel_s"]) for q in rows])
        ref = np.array([float(q["GMPP_barrido_IV_W"]) for q in rows])
        qplot = next(q for q in graph["traces"] if q["profile"] == profile)
        assert np.array_equal(t, np.array(qplot["t"]))
        assert np.array_equal(ref, np.array(qplot["reference"]))
        eligible = (t >= event + .001 - 1e-12) & (t <= end + 1e-12)
        for k, (power, voltage, current, id_col) in enumerate(columns):
            run_ids = set(q[id_col] for q in rows)
            assert len(run_ids) == 1
            uid = next(iter(run_ids))
            recorded = ids[uid]["tau_95_s"]
            p = np.array([float(q[power]) for q in rows])
            v = np.array([float(q[voltage]) for q in rows])
            i = np.array([float(q[current]) for q in rows])
            assert np.array_equal(p, np.array(qplot["P"])[:, k])
            assert np.array_equal(v, np.array(qplot["V"])[:, k])
            assert np.array_equal(i, np.array(qplot["I"])[:, k])
            ok = p >= .95 * ref
            starts = []
            for j in np.flatnonzero(eligible):
                last = np.searchsorted(t, t[j] + .050 - 1e-12)
                if last < len(t) and t[last] <= end + 1e-12 and ok[j:last + 1].all():
                    starts.append(j)
            tau = float(t[starts[0]] - event) if starts else None
            try:
                numeric_report = float(recorded)
            except ValueError:
                numeric_report = None
            recovery.append(dict(
                profile=profile, run_id=uid, algorithm=ids[uid]["algoritmo"],
                event_s=event, window_end_s=end,
                window_basis="Declared X1 protocol until next event 3.17 s; X3 until 6 s",
                reported_tau=recorded, recalculated_tau_s=tau,
                censored_lower_bound_s=None if tau is not None else end - event,
                maximum_power_W=float(p[eligible].max()),
                threshold_W=float((.95 * ref[eligible]).min()),
                reaches_95_at_any_sample=bool(ok[eligible].any()),
                finite_summary_conflicts_with_trace=(numeric_report is not None and tau is None)))
        probe = np.array([int(q["Exploracion_Activa"]) for q in rows])
        audit = np.array([int(q["Auditoria_Completa_Activa"]) for q in rows])
        uid = rows[0]["ID_Comb_CSV1"]
        flags.append(dict(profile=profile, run_id=uid,
                          probing_flag_starts=int(np.sum(np.diff(np.r_[0, probe]) > 0)),
                          audit_flag_starts=int(np.sum(np.diff(np.r_[0, audit]) > 0)),
                          total_explorations_in_summary=int(ids[uid]["exploraciones_iniciadas"]),
                          equivalence_of_counter_and_flags_not_documented=True))
    save("comparacion_simulacion_experimentacion.json", comparisons)
    save("auditoria_recuperacion.json", dict(
        definition="First 95% GMPP attainment held continuously for >=50 ms, excluding first 1 ms",
        runs=recovery, flags=flags, interpretation="No new source measurements or simulated samples."))
    corrected = []
    for q in recovery:
        result = (f"{q['recalculated_tau_s']:.3f}" if q["recalculated_tau_s"] is not None
                  else f">{q['censored_lower_bound_s']:.3f}")
        corrected.append(dict(
            ensayo_id=q["run_id"], perfil=q["profile"], algoritmo=q["algorithm"],
            repeticion=3, tau_95_original_s=q["reported_tau"], tau_95_rectificada_s=result,
            estado="censurado" if q["recalculated_tau_s"] is None else "confirmado",
            criterio=">=95% GMPP durante >=50 ms consecutivos",
            evento_s=q["event_s"], fin_ventana_s=q["window_end_s"],
            P_max_ventana_W=q["maximum_power_W"], umbral_W=q["threshold_W"],
            discrepancia_original_rectificada=q["finite_summary_conflicts_with_trace"]))
    with (H / "metricas_recuperacion_rectificadas.csv").open(
            "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(corrected[0]))
        writer.writeheader()
        writer.writerows(corrected)
    rows = []
    for q in comparisons:
        sim = q["simulation"]
        rows.append(dict(profile=q["profile"],
                         simulation_delta_eta_pp=sim["delta_eta_pp"] if sim else "",
                         simulation_delta_energy_J=sim["delta_energy_J"] if sim else "",
                         simulation_N_full=sim["full_explorations"] if sim else "",
                         simulation_N_without=sim["without_explorations"] if sim else "",
                         experiment_delta_eta_pp=q["welch"]["delta"],
                         experiment_CI95_diff_lower=q["welch"]["ci95_lower"],
                         experiment_CI95_diff_upper=q["welch"]["ci95_upper"],
                         experiment_delta_energy_J=q["delta_energy_J"],
                         experiment_N_full=";".join(map(str, q["full_explorations"])),
                         experiment_N_without=";".join(map(str, q["without_explorations"]))))
    with (H / "comparacion_simulacion_experimentacion.csv").open("w", encoding="utf-8-sig",
                                                               newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for q in comparisons:
        print(q["profile"], "delta exp", round(q["welch"]["delta"], 6),
              "Welch CI", [round(q["welch"][v], 6) for v in ["ci95_lower", "ci95_upper"]],
              "N", q["full_explorations"], q["without_explorations"])
    print("Finite recovery times contradicted by supplied traces:",
          sum(q["finite_summary_conflicts_with_trace"] for q in recovery))


if __name__ == "__main__":
    main()
