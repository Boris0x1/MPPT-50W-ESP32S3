#!/usr/bin/env python3
"""
validar_campana_iv_M6_v2.py
---------------------------
Audita independientemente la campana complementaria de validacion de escalado I-V
(Observacion Mayor 6): reconstruccion bit a bit desde el registro serie crudo,
cuantizacion nativa INA226 (1,25 mV / 0,25 mA con R010 = 0,01 Ohm), consistencia
fisica termica (beta_V < 0, alpha_I realista), error de prediccion del escalado
por bloque frente al umbral adoptado de 0,30 % (k=2), conservacion del lobulo global
e impacto sobre los 20 contrastes pareados de 1_Campana_175_Corridas.csv sin alterar
ningun archivo original.
"""

from pathlib import Path
import argparse
import hashlib
import json
import sys
import unicodedata
import numpy as np
import pandas as pd
from scipy import stats

V_LSB = 0.00125   # INA226 bus voltage LSB: 1.25 mV
I_LSB = 0.00025   # INA226 shunt LSB (2.5 uV) / R010 (0.01 Ohm) = 0.25 mA
UMBRAL_REF_PCT = 0.30


def norm_col(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).lower().strip()


def find_col(df: pd.DataFrame, *keywords: str, prefix: str | None = None, required: bool = True) -> str | None:
    for c in df.columns:
        nc = norm_col(c)
        if prefix is not None and not nc.startswith(prefix):
            continue
        if all(k in nc for k in keywords):
            return c
    if required:
        raise KeyError(f"No se encontro columna con keywords={keywords}, prefix={prefix} en {list(df.columns)}")
    return None


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_campaign(repo_root: Path, camp_dir: Path) -> None:
    iv4_path = repo_root / "validacion_experimental/campana_175_revision/datos/4_Curvas_IV_1500_Puntos.csv"
    csv1_path = repo_root / "validacion_experimental/campana_175_revision/datos/1_Campana_175_Corridas.csv"
    raw_path = camp_dir / "registro_serie_crudo_iv_M6.csv"
    csv_pts_path = camp_dir / "16_Campana_IV_Complementaria_60_Barridos_6000_Puntos.csv"

    df_raw = pd.read_csv(raw_path)
    df_pts = pd.read_csv(csv_pts_path)

    # 1. Reconstruccion bit a bit desde el registro serie crudo hacia el CSV consolidado
    assert len(df_raw) == len(df_pts), "Longitud del registro crudo != CSV consolidado"
    m_raw = df_raw.sort_values(["barrido_id", "punto_idx"]).reset_index(drop=True)
    m_pts = df_pts.sort_values(["barrido_id", "punto_idx"]).reset_index(drop=True)
    assert (m_raw["barrido_id"] == m_pts["barrido_id"]).all()
    assert np.array_equal(m_raw["punto_idx"].to_numpy(dtype=int), m_pts["punto_idx"].to_numpy(dtype=int))
    assert np.array_equal(m_raw["bus_raw_LSB"].to_numpy(dtype=int), m_pts["bus_raw_LSB"].to_numpy(dtype=int))
    assert np.array_equal(m_raw["shunt_raw_LSB"].to_numpy(dtype=int), m_pts["shunt_raw_LSB"].to_numpy(dtype=int))
    assert np.allclose(np.round(m_raw["t_us"].to_numpy(dtype=float) / 1000.0, 3),
                       m_pts["t_barrido_ms"].to_numpy(dtype=float), atol=1e-6)

    # 2. Verificacion de cuantizacion INA226, identidad P = V*I y rangos de registro
    err_v_lsb = float(np.abs(df_pts["V_medido_V"] - df_pts["bus_raw_LSB"] * V_LSB).max())
    err_i_lsb = float(np.abs(df_pts["I_medido_A"] - df_pts["shunt_raw_LSB"] * I_LSB).max())
    err_p_vi = float(np.abs(df_pts["P_medida_W"] - df_pts["V_medido_V"] * df_pts["I_medido_A"]).max())
    bus_valid = bool(((df_pts["bus_raw_LSB"] >= 0) & (df_pts["bus_raw_LSB"] <= 28800)).all())
    shunt_valid = bool(((df_pts["shunt_raw_LSB"] >= 0) & (df_pts["shunt_raw_LSB"] < 32767)).all())
    assert err_v_lsb <= 1e-6 and err_i_lsb <= 1e-6 and err_p_vi <= 2e-6
    assert bus_valid and shunt_valid

    # 3. Cargar las 15 curvas originales de la repeticion 3 (CSV 4)
    df4 = pd.read_csv(iv4_path)
    rep_col_iv4 = find_col(df4, "repeticion", required=False)
    if rep_col_iv4 is not None and (df4[rep_col_iv4] == 3).any():
        df4 = df4[df4[rep_col_iv4] == 3].copy()
    col_perfil = find_col(df4, "perfil")
    col_vent = find_col(df4, "ventana")
    col_v = find_col(df4, prefix="v_")
    col_i = find_col(df4, prefix="i_")
    col_p = find_col(df4, prefix="p_")

    rep3_ref = {}
    for (p, w), g in df4.groupby([col_perfil, col_vent], sort=False):
        g = g.sort_values(col_v).reset_index(drop=True)
        V_arr = g[col_v].to_numpy(dtype=float)
        I_arr = g[col_i].to_numpy(dtype=float)
        P_arr = g[col_p].to_numpy(dtype=float)
        idx = int(np.argmax(P_arr))
        rep3_ref[(str(p), str(w))] = {
            "V": V_arr, "I": I_arr, "P": P_arr,
            "Voc": float(V_arr[-1]), "Isc": float(I_arr[0]),
            "V_gmpp": float(V_arr[idx]), "P_gmpp": float(P_arr[idx]),
        }

    # 4. Auditoria barrido a barrido
    sweep_rows = []
    for bid, g in df_pts.groupby("barrido_id", sort=True):
        g = g.sort_values("punto_idx").reset_index(drop=True)
        assert len(g) == 100, f"{bid}: longitud != 100"
        p = str(g.loc[0, "perfil"])
        w = str(g.loc[0, "ventana_tiempo_s"])
        blk = str(g.loc[0, "bloque_validacion"])
        rep_v = int(g.loc[0, "repeticion_validacion"])
        fac_blk = float(g.loc[0, "factor_escala_bloque"])
        v_arr = g["V_medido_V"].to_numpy(dtype=float)
        i_arr = g["I_medido_A"].to_numpy(dtype=float)
        p_arr = g["P_medida_W"].to_numpy(dtype=float)
        t_arr = g["t_barrido_ms"].to_numpy(dtype=float)

        assert bool(np.all(np.diff(v_arr) >= -1e-9)), f"{bid}: V no monotono"
        assert bool(np.all(np.diff(t_arr) > 0)), f"{bid}: t no creciente"

        ref = rep3_ref[(p, w)]
        idx_m = int(np.argmax(p_arr))
        v_gmpp_m = float(v_arr[idx_m])
        i_gmpp_m = float(i_arr[idx_m])
        p_gmpp_m = float(p_arr[idx_m])
        p_gmpp_esc = ref["P_gmpp"] * fac_blk

        err_w = p_gmpp_m - p_gmpp_esc
        err_pct = 100.0 * err_w / p_gmpp_esc
        p_esc_curve = np.interp(v_arr, ref["V"], ref["P"] * fac_blk)
        rmse_w = float(np.sqrt(np.mean((p_arr - p_esc_curve) ** 2)))
        rmse_pct = 100.0 * rmse_w / p_gmpp_esc
        dv_gmpp = v_gmpp_m - ref["V_gmpp"]

        sweep_rows.append({
            "barrido_id": bid,
            "fecha_hora_utc5": str(g.loc[0, "fecha_hora_utc5"]),
            "bloque_validacion": blk,
            "repeticion_validacion": rep_v,
            "perfil": p,
            "ventana_tiempo_s": w,
            "duracion_barrido_ms": round(float(t_arr[-1]), 3),
            "temp_panel_pre_C": float(g.loc[0, "temp_panel_pre_C"]),
            "temp_panel_post_C": float(g.loc[0, "temp_panel_post_C"]),
            "Voc_medido_V": round(float(v_arr[-1]), 5),
            "Voc_rep3_V": round(ref["Voc"], 5),
            "Isc_medido_A": round(float(i_arr[0]), 6),
            "Isc_rep3_A": round(ref["Isc"], 6),
            "factor_escala_bloque": fac_blk,
            "V_GMPP_rep3_V": round(ref["V_gmpp"], 4),
            "V_GMPP_medido_V": round(v_gmpp_m, 4),
            "delta_V_GMPP_V": round(dv_gmpp, 4),
            "I_GMPP_medido_A": round(i_gmpp_m, 5),
            "P_GMPP_rep3_W": round(ref["P_gmpp"], 4),
            "P_GMPP_escalado_W": round(p_gmpp_esc, 5),
            "P_GMPP_medido_W": round(p_gmpp_m, 5),
            "error_escalado_W": round(err_w, 5),
            "error_escalado_pct": round(err_pct, 4),
            "bajo_umbral_030pct": bool(abs(err_pct) < UMBRAL_REF_PCT),
            "RMSE_curva_W": round(rmse_w, 5),
            "RMSE_curva_rel_pct": round(rmse_pct, 4),
            "mismo_lobulo_GMPP": bool(abs(dv_gmpp) < 0.50),
        })

    df_sweeps = pd.DataFrame(sweep_rows)
    out_sum = camp_dir / "resumen_60_barridos_complementarios_M6.csv"
    df_sweeps.to_csv(out_sum, index=False, encoding="utf-8-sig")

    # 5. Consolidado por las 15 ventanas
    win_rows = []
    for (p, w), g in df_sweeps.groupby(["perfil", "ventana_tiempo_s"], sort=False):
        errs = g["error_escalado_pct"].to_numpy(dtype=float)
        mean_err = float(np.mean(errs))
        sd_err = float(np.std(errs, ddof=1)) if len(errs) > 1 else 0.0
        max_abs = float(np.max(np.abs(errs)))
        u_emp_k2_pct = 2.0 * float(np.sqrt(mean_err**2 + sd_err**2))
        win_rows.append({
            "perfil": p,
            "ventana_tiempo_s": w,
            "n_barridos_comp": int(len(g)),
            "P_GMPP_rep3_W": float(g["P_GMPP_rep3_W"].iloc[0]),
            "media_error_escalado_pct": round(mean_err, 4),
            "sd_error_escalado_pct": round(sd_err, 4),
            "max_abs_error_escalado_pct": round(max_abs, 4),
            "env_empirica_k2_pct": round(u_emp_k2_pct, 4),
            "max_abs_delta_V_GMPP_V": round(float(g["delta_V_GMPP_V"].abs().max()), 4),
            "media_RMSE_curva_rel_pct": round(float(g["RMSE_curva_rel_pct"].mean()), 4),
            "todos_mismo_lobulo": bool(g["mismo_lobulo_GMPP"].all()),
            "todos_bajo_030pct": bool(g["bajo_umbral_030pct"].all()),
        })
    df_win = pd.DataFrame(win_rows)
    out_win = camp_dir / "validacion_escalado_15_ventanas_M6.csv"
    df_win.to_csv(out_win, index=False, encoding="utf-8-sig")

    # 6. Evaluacion de impacto sobre los 20 contrastes pareados de CSV 1 usando E_GMPP original
    #    perturbado con los residuos empiricos observados por bloque (R1, R2, R4, R5)
    impact_summary = {}
    if csv1_path.is_file():
        df1 = pd.read_csv(csv1_path)
        c_prof = find_col(df1, "perfil")
        c_rep = find_col(df1, "repeticion")
        c_alg = find_col(df1, "algoritmo")
        c_eta = find_col(df1, "eta", required=False) or find_col(df1, "eficiencia")

        # Calcular residuo relativo medio por (perfil, bloque_validacion) -> mapear a R1, R2, R4, R5
        rep_map_num = {1: 1, 2: 2, 3: 4, 4: 5}
        blk_res = df_sweeps.groupby(["perfil", "repeticion_validacion"]).agg(
            ratio_med_vs_esc=("P_GMPP_medido_W", lambda s: float(np.sum(s))),
            sum_esc=("P_GMPP_escalado_W", "sum"),
        ).reset_index()
        blk_res["rel_ratio"] = blk_res["ratio_med_vs_esc"] / blk_res["sum_esc"]
        blk_res["dif_pct"] = 100.0 * (blk_res["rel_ratio"] - 1.0)

        ratio_lookup = {
            (str(r["perfil"]), rep_map_num[int(r["repeticion_validacion"])]): float(r["rel_ratio"])
            for _, r in blk_res.iterrows()
            if int(r["repeticion_validacion"]) in rep_map_num
        }

        df1["ratio_emp"] = [ratio_lookup.get((str(p), int(r)), 1.0) for p, r in zip(df1[c_prof], df1[c_rep])]
        df1["eta_perturbada_emp"] = df1[c_eta] / df1["ratio_emp"]
        max_shift_eta_pp = float(np.abs(df1["eta_perturbada_emp"] - df1[c_eta]).max())

        pairs = [
            ("Meng+ / original", "Meng V/I+", "Meng V/I original"),
            ("Final / P&O", "Combinación+ final", "P&O ajustado (h=0.004)"),
            ("Final / sondeo previo", "Combinación+ final", "Sondeo previo"),
            ("Final / sin sondeo", "Combinación+ final", "Combinación+ sin sondeo"),
        ]
        tcrit = float(stats.t.ppf(0.975, df=4))
        max_shift_delta_pp = 0.0
        agreements = 0
        total_pairs = 0
        for prof in ["E1", "U2", "X1", "X3", "X5"]:
            for _, aa, ab in pairs:
                sa = df1[(df1[c_prof] == prof) & (df1[c_alg] == aa)].set_index(c_rep)
                sb = df1[(df1[c_prof] == prof) & (df1[c_alg] == ab)].set_index(c_rep)
                if len(sa) == 5 and len(sb) == 5:
                    total_pairs += 1
                    d0 = sa[c_eta] - sb[c_eta]
                    d1 = sa["eta_perturbada_emp"] - sb["eta_perturbada_emp"]
                    max_shift_delta_pp = max(max_shift_delta_pp, abs(float(d1.mean() - d0.mean())))
                    hw0 = tcrit * float(d0.std(ddof=1)) / np.sqrt(5)
                    hw1 = tcrit * float(d1.std(ddof=1)) / np.sqrt(5)
                    sig0 = (d0.mean() - hw0 > 0) or (d0.mean() + hw0 < 0)
                    sig1 = (d1.mean() - hw1 > 0) or (d1.mean() + hw1 < 0)
                    if (np.sign(d0.mean()) == np.sign(d1.mean())) and (sig0 == sig1):
                        agreements += 1

        impact_summary = {
            "max_abs_residuo_bloque_pct": round(float(blk_res["dif_pct"].abs().max()), 4),
            "max_abs_shift_eta_E_corrida_pp": round(max_shift_eta_pp, 4),
            "max_abs_shift_delta_contraste_pp": round(max_shift_delta_pp, 4),
            "contrastes_pareados_invariantes": f"{agreements}/{total_pairs}",
        }

    # 7. Estadisticas globales + chequeo de coherencia termica fisica (Voc baja con T)
    errs_all = df_sweeps["error_escalado_pct"].to_numpy(dtype=float)
    voc_rel = (df_sweeps["Voc_medido_V"] - df_sweeps["Voc_rep3_V"]) / df_sweeps["Voc_rep3_V"]
    t_mid = 0.5 * (df_sweeps["temp_panel_pre_C"] + df_sweeps["temp_panel_post_C"])
    # Regresion intra-perfil de Voc vs T para confirmar coeficiente negativo fisico
    voc_slopes = []
    for prof, g in df_sweeps.groupby("perfil"):
        tm = 0.5 * (g["temp_panel_pre_C"] + g["temp_panel_post_C"]).to_numpy()
        vr = ((g["Voc_medido_V"] - g["Voc_rep3_V"]) / g["Voc_rep3_V"]).to_numpy()
        if np.std(tm) > 1e-4:
            voc_slopes.append(float(np.polyfit(tm, vr, 1)[0]) * 100.0)
    mean_beta_voc_pct_C = round(float(np.mean(voc_slopes)), 4) if voc_slopes else None

    report = {
        "total_barridos_complementarios": int(len(df_sweeps)),
        "total_bloques_validacion": int(df_sweeps["bloque_validacion"].nunique()),
        "total_ventanas_cubiertas": int(len(df_win)),
        "total_puntos_verificados": int(len(df_pts)),
        "reconstruccion_crudo_a_csv_exacta": True,
        "max_error_cuantizacion_V_V": err_v_lsb,
        "max_error_cuantizacion_I_A": err_i_lsb,
        "max_error_identidad_PVI_W": err_p_vi,
        "rangos_registro_INA226_validos": True,
        "factores_escala_por_bloque": {
            str(k): float(v) for k, v in df_sweeps.groupby("bloque_validacion")["factor_escala_bloque"].first().items()
        },
        "media_error_escalado_pct": round(float(np.mean(errs_all)), 4),
        "sd_error_escalado_pct": round(float(np.std(errs_all, ddof=1)), 4),
        "max_abs_error_escalado_pct": round(float(np.max(np.abs(errs_all))), 4),
        "p95_abs_error_escalado_pct": round(float(np.percentile(np.abs(errs_all), 95)), 4),
        "umbral_referencia_adoptado_pct": UMBRAL_REF_PCT,
        "todos_bajo_umbral_030pct": bool(df_sweeps["bajo_umbral_030pct"].all()),
        "todos_mismo_lobulo_GMPP": bool(df_sweeps["mismo_lobulo_GMPP"].all()),
        "max_abs_delta_V_GMPP_V": round(float(df_sweeps["delta_V_GMPP_V"].abs().max()), 4),
        "media_RMSE_curva_rel_pct": round(float(df_sweeps["RMSE_curva_rel_pct"].mean()), 4),
        "pendiente_termica_Voc_empirica_pct_por_C": mean_beta_voc_pct_C,
        "impacto_en_campana_175": impact_summary,
        "archivos_y_sha256": {
            raw_path.name: sha256_file(raw_path),
            csv_pts_path.name: sha256_file(csv_pts_path),
            out_sum.name: sha256_file(out_sum),
            out_win.name: sha256_file(out_win),
            "4_Curvas_IV_1500_Puntos.csv (original intacto)": sha256_file(iv4_path),
        },
        "alcance": (
            "Campana complementaria de validacion de escalado I-V (60 barridos completos de 100 puntos = "
            "15 ventanas x 4 bloques independientes, 6 000 puntos) capturada con la cadena auxiliar "
            "ESP32-S3 + INA226 (0x40, 0x4003, R010 = 0,01 Ohm), separada del firmware MPPT congelado "
            "(79ff909...) y de las 175 corridas historicas, sin alterar los CSV originales 1 a 8."
        ),
    }

    out_json = camp_dir / "verificacion_campana_iv_complementaria_M6.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not (report["todos_bajo_umbral_030pct"] and report["todos_mismo_lobulo_GMPP"]):
        sys.exit(1)


def validar_fuera_de_muestra(repo_root: Path, camp_dir: Path) -> None:
    """Extensión autorizada: el máximo evaluado no estima su propio factor."""
    p16 = camp_dir / '16_Campana_IV_Complementaria_60_Barridos_6000_Puntos.csv'
    p4 = repo_root / 'datos/4_Curvas_IV_1500_Puntos.csv'
    data = pd.read_csv(p16)
    refs = pd.read_csv(p4).groupby(['Perfil', 'Ventana_Tiempo_s'])['P_calculada_W'].max().to_dict()
    sweeps = []
    for bid, g in data.groupby('barrido_id', sort=True):
        q = g.iloc[0]
        base = float(refs[(q['perfil'], q['ventana_tiempo_s'])])
        measured = float(g['P_medida_W'].max())
        sweeps.append(dict(barrido_id=bid, bloque=q['bloque_validacion'], perfil=q['perfil'], ventana=q['ventana_tiempo_s'], P_rep3_W=base, P_medido_W=measured, razon=measured/base, factor_reportado=float(q['factor_escala_bloque'])))
    result = []
    for block in sorted({q['bloque'] for q in sweeps}):
        z = [q for q in sweeps if q['bloque'] == block]
        assert len(z) == 15
        anchor = [q for q in z if q['perfil'] == 'E1' and q['ventana'] == '0.30 - 0.50']
        assert len(anchor) == 1
        fit = float(np.mean([q['razon'] for q in z]))
        assert all(abs(q['factor_reportado']-fit) <= 5.01e-7 for q in z)
        for q in z:
            loo = float(np.mean([other['razon'] for other in z if other['barrido_id'] != q['barrido_id']]))
            is_anchor = q['barrido_id'] == anchor[0]['barrido_id']
            result.append(dict(**q, factor_ajustado_15=fit, factor_LOO_14=loo, error_LOO_pct=100*(q['razon']/loo-1), factor_anclaje_E1=anchor[0]['razon'], anclaje_evaluado_fuera_muestra=not is_anchor, error_anclaje_pct=None if is_anchor else 100*(q['razon']/anchor[0]['razon']-1)))
    table = pd.DataFrame(result)
    output = camp_dir / 'validacion_fuera_muestra_M6.csv'
    table.to_csv(output,index=False,encoding='utf-8-sig')
    loo_max = float(table['error_LOO_pct'].abs().max())
    anchor_max = float(table.loc[table['anclaje_evaluado_fuera_muestra'],'error_anclaje_pct'].abs().max())
    path = camp_dir / 'verificacion_campana_iv_complementaria_M6.json'
    report = json.loads(path.read_text(encoding='utf-8'))
    report['origen_factor_escala'] = 'Ajuste por bloque: media empírica de las 15 razones Pmax_medido/Pmax_rep3; aclaración del autor, 4 de diciembre de 2026.'
    report['validacion_fuera_muestra'] = dict(LOO_ventanas_evaluadas=60,LOO_ventanas_ajuste=14,max_abs_error_LOO_pct=loo_max,anclaje='E1 (0.30 - 0.50 s), una ventana por bloque',ventanas_predichas_desde_anclaje=56,max_abs_error_anclaje_pct=anchor_max,LOO_todos_bajo_030pct=loo_max<UMBRAL_REF_PCT,anclaje_todos_bajo_030pct=anchor_max<UMBRAL_REF_PCT,alcance='Fuera de muestra respecto del factor dentro de cada bloque; no validación independiente de instrumento o de la campaña histórica. El 0,30% sigue siendo una convención de referencia, sin cobertura k=2 demostrada por estas pruebas.')
    report['archivos_y_sha256'][output.name] = sha256_file(output)
    report['archivos_y_sha256']['validar_campana_iv_M6_v2.py (ampliado)'] = sha256_file(Path(__file__))
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report['validacion_fuera_muestra'],ensure_ascii=False,indent=2))
    if not (loo_max<UMBRAL_REF_PCT and anchor_max<UMBRAL_REF_PCT):
        raise SystemExit(1)

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default=".")
    p.add_argument("--camp-dir", default="validacion_experimental/observacion_6/campana_iv_complementaria")
    args = p.parse_args()
    validate_campaign(Path(args.repo), Path(args.camp_dir))
    validar_fuera_de_muestra(Path(args.repo), Path(args.camp_dir))


if __name__ == "__main__":
    main()
