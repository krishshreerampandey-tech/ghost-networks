"""Ghost Networks: how often do California's government provider directories disagree?

Reads only the aggregate tables in app/data (built by ghost_networks.aggregates).
Run locally:  uv run streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"

# Validated categorical slots 1-2 (dataviz reference palette): blue = everyone else,
# orange = behavioral health. Orange is <3:1 on white, so every chart is direct-labeled.
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

st.set_page_config(page_title="Ghost Networks", page_icon="🩺", layout="centered")

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&family=Inter:wght@400;500;600&display=swap');
      html, body, [class*="css"], .stMarkdown, p, li { font-family: 'Inter', system-ui, sans-serif; color: #191919; }
      h1, h2, h3 { font-family: 'Source Serif 4', Georgia, serif !important; letter-spacing: -0.01em; }
      h1 { font-size: 2.6rem !important; line-height: 1.1 !important; }
      .dek { font-size: 1.15rem; color: #444; line-height: 1.5; margin-top: -0.4rem; }
      .kicker { text-transform: uppercase; letter-spacing: .08em; font-size: .75rem; color: #666; font-weight: 600; }
      .stat { border-top: 2px solid #191919; padding-top: .5rem; }
      .stat .v { font-family: 'Source Serif 4', Georgia, serif; font-size: 2.1rem; font-weight: 700; line-height: 1.1; }
      .stat .l { font-size: .85rem; color: #555; line-height: 1.35; }
      .note { font-size: .8rem; color: #666; }
      .bh { color: #c2541c; font-weight: 600; }
      .callout { background: #f6f6f4; border-left: 3px solid #191919; padding: .8rem 1rem; margin: 1rem 0; }
      [data-testid="stMetricValue"] { font-family: 'Source Serif 4', Georgia, serif; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load():
    h = json.loads((DATA / "headline.json").read_text())
    t = {p.stem: pd.read_csv(p, dtype={"fips": str}) for p in DATA.glob("*.csv")}
    gj = json.loads((DATA / "ca_counties.geojson").read_text())
    return h, t, gj


H, T, GJ = load()


def pct(x: float, d: int = 0) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.{d}f}%"


def style(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=16, b=8), plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Inter, system-ui, sans-serif", color=INK, size=13), showlegend=False,
        hoverlabel=dict(bgcolor="white", font_color=INK, bordercolor=GRID),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont_color=INK_2)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont_color=INK_2)
    return fig


def stat(value: str, label: str) -> str:
    return f'<div class="stat"><div class="v">{value}</div><div class="l">{label}</div></div>'


story, explore, methods = st.tabs(["The story", "Explore by county", "Methods & data"])

# ───────────────────────────── Story ─────────────────────────────
with story:
    st.markdown('<div class="kicker">California · provider data quality</div>', unsafe_allow_html=True)
    st.title("Ghost networks start in the government's own directories")
    st.markdown(
        f'<p class="dek">I compared the address of every California clinician in the national NPI Registry '
        f"against Medicare's provider directory. For mental health providers, the two disagree "
        f'<span class="bh">{pct(H["bh_mismatch"])}</span> of the time, and when I web-verified a random sample, '
        f"about half of those disagreements were real errors.</p>",
        unsafe_allow_html=True,
    )
    c = st.columns(3)
    c[0].markdown(stat(f'{H["n_in_both"]:,}', "CA clinicians listed in both directories"), unsafe_allow_html=True)
    c[1].markdown(stat(f'<span class="bh">{pct(H["bh_mismatch"])}</span> vs {pct(H["other_mismatch"])}',
                       "addresses disagree: behavioral health vs. everyone else"), unsafe_allow_html=True)
    lo, hi = H["verified_real_error_ci"]
    c[2].markdown(stat(pct(H["verified_real_error"]),
                       f"of web-verified disagreements were real errors (weighted; 95% CI {pct(lo)}–{pct(hi)})"),
                  unsafe_allow_html=True)

    st.markdown("### Therapists and counselors are the most likely to be listed in the wrong place")
    bt = T["bh_types"].dropna(subset=["mismatch_rate"]).sort_values("mismatch_rate")
    fig = go.Figure(go.Bar(
        x=bt["mismatch_rate"], y=bt["bh_type"], orientation="h", marker_color=ORANGE,
        marker_line_width=0, text=[pct(v) for v in bt["mismatch_rate"]], textposition="outside",
        textfont_color=INK, customdata=bt["n"],
        hovertemplate="<b>%{y}</b><br>%{x:.1%} of %{customdata:,} clinicians<extra></extra>",
    ))
    fig.add_vline(x=H["other_mismatch"], line_color=BLUE, line_width=2, line_dash="dot")
    fig.add_annotation(x=H["other_mismatch"], y=1.06, yref="paper", text=f"All other clinicians {pct(H['other_mismatch'])}",
                       showarrow=False, font=dict(color=INK_2, size=12), xanchor="center")
    fig.update_xaxes(tickformat=".0%", range=[0, 0.85])
    st.plotly_chart(style(fig, 330), width="stretch", config={"displayModeBar": False})
    st.markdown(
        '<p class="note">Share of clinicians whose NPI Registry address matches none of their Medicare practice '
        "locations. Counselors and marriage & family therapists could first bill Medicare only in January 2024, so their "
        "Medicare records are new while their NPI records may be years old. That is one possible reason they mismatch "
        "most (a hypothesis, not tested here).</p>", unsafe_allow_html=True)

    st.markdown("### It isn't explained by telehealth or solo practice")
    gp = T["group_profile"].set_index("group")
    st.markdown(
        f"Behavioral health clinicians are far more likely to work solo "
        f"({pct(gp.loc['Behavioral health','solo_practice'])} vs {pct(gp.loc['All other','solo_practice'])}) and to "
        f"offer telehealth ({pct(gp.loc['Behavioral health','offers_telehealth'])} vs "
        f"{pct(gp.loc['All other','offers_telehealth'])}), so either might be expected to cause address churn. In fact both are "
        "linked to *lower* odds of a mismatch. A logistic regression that holds both fixed, along with how old the record is, how many sites the clinician works at, and region, "
        "finds the gap **gets slightly larger**, not smaller:"
    )
    m = H["model"]
    st.markdown(
        stat(f'<span class="bh">+{m["bh_ame"]*100:.1f} pts</span>',
             f"adjusted behavioral-health effect on the chance of an address mismatch "
             f"(95% CI +{m['bh_ame_lo']*100:.1f} to +{m['bh_ame_hi']*100:.1f}; n = {m['n']:,})"),
        unsafe_allow_html=True,
    )
    labels = {
        "bh": "Behavioral health clinician", "telehealth": "Offers telehealth", "solo": "Solo practice",
        "yrs_since_update": "Each year since NPI last updated", "yrs_since_npi": "Each year since NPI issued",
        "n_sites": "Each additional Medicare location",
    }
    mt = T["model_terms"].assign(
        Factor=lambda d: d["term"].map(labels),
        **{"Odds ratio": lambda d: d["odds_ratio"].map(lambda v: f"{v:.2f}"),
           "95% CI": lambda d: [f"{a:.2f}–{b:.2f}" for a, b in zip(d["or_95ci_low"], d["or_95ci_high"])],
           "p": lambda d: d["p_value"].map(lambda v: "<0.001" if v < 0.001 else f"{v:.3f}")},
    )[["Factor", "Odds ratio", "95% CI", "p"]]
    st.dataframe(mt, hide_index=True, width="stretch")
    st.markdown('<p class="note">Odds ratio above 1 = more likely to mismatch. Logistic regression with robust '
                "standard errors and regional (ZIP3) fixed effects.</p>", unsafe_allow_html=True)

    st.markdown("### Old records are wrong more often, and the NPI Registry is usually the stale one")
    sd = T["staleness"].dropna(subset=["mismatch_rate"])
    fig = go.Figure()
    for grp, color in [("All other", BLUE), ("Behavioral health", ORANGE)]:
        d = sd[sd["group"] == grp]
        fig.add_trace(go.Scatter(
            x=d["years_since_update"], y=d["mismatch_rate"], mode="lines+markers", name=grp,
            line=dict(color=color, width=2), marker=dict(size=8, color=color, line=dict(color="white", width=2)),
            customdata=d["n"], hovertemplate=f"<b>{grp}</b><br>%{{x}} yrs since update: %{{y:.1%}} "
                                             "(n=%{customdata:,})<extra></extra>",
        ))
        last = d.iloc[-1]
        fig.add_annotation(x=last["years_since_update"], y=last["mismatch_rate"], text=grp, showarrow=False,
                           xanchor="left", xshift=10, font=dict(color=INK, size=12))
    fig.update_xaxes(title_text="Years since the NPI record was last updated (15 = 15+)", range=[-0.5, 19])
    fig.update_yaxes(tickformat=".0%", title_text="Address disagrees")
    st.plotly_chart(style(fig, 340), width="stretch", config={"displayModeBar": False})
    nlo, nhi = H["nppes_share_ci"]
    st.markdown(
        f"In the web-verified sample, when exactly one directory was wrong it was the **NPI Registry "
        f"about {pct(H['nppes_share_of_wrong'])} of the time** (weighted; 95% CI {pct(nlo)}–{pct(nhi)}). Clinicians must keep "
        "Medicare current to get paid; nothing forces them to update their NPI."
    )

    st.markdown("### Some clinicians are still listed where they trained")
    st.markdown(
        "Several verified errors pointed to the hospital where a clinician did residency or fellowship "
        "(a urologist still listed at his fellowship hospital, an anesthesiologist at his residency program years "
        "after moving to Texas). Overall, teaching-hospital addresses are actually *more* accurate, because most "
        "people listed there are current faculty. But an old record hurts twice as much there:"
    )
    tx = T["teaching_x_age"]
    fig = go.Figure()
    for age, color in [("Updated in last 5 years", BLUE), ("Not updated in 5+ years", ORANGE)]:
        d = tx[tx["record_age"] == age]
        fig.add_trace(go.Bar(
            x=d["address_type"], y=d["mismatch_rate"], name=age, marker_color=color, marker_line_color="white",
            marker_line_width=2, text=[pct(v) for v in d["mismatch_rate"]], textposition="outside",
            textfont_color=INK, customdata=d["n"],
            hovertemplate=f"<b>%{{x}}</b> · {age}<br>%{{y:.1%}} (n=%{{customdata:,}})<extra></extra>",
        ))
    fig.update_layout(barmode="group", bargap=0.35, showlegend=True,
                      legend=dict(orientation="h", y=1.12, x=0, font=dict(color=INK)))
    fig.update_yaxes(tickformat=".0%", range=[0, 0.7])
    st.plotly_chart(style(fig, 320).update_layout(showlegend=True), width="stretch",
                    config={"displayModeBar": False})
    th = T["teaching_hospitals"].head(6)
    st.markdown(
        "Residency-heavy county hospitals stand out. At **Harbor-UCLA**, "
        f"{pct(th.iloc[0]['mismatch_rate'])} of clinicians listed there in the NPI Registry are somewhere else in "
        "Medicare, mostly at nearby Kaiser and community clinics: likely graduates who moved on."
    )
    st.dataframe(
        th.assign(mismatch_rate=th["mismatch_rate"] * 100).rename(
            columns={"teaching_hospital": "Teaching hospital (NPI address)", "n": "Clinicians",
                     "mismatch_rate": "Address disagrees"}),
        hide_index=True, width="stretch",
        column_config={"Address disagrees": st.column_config.NumberColumn(format="%.0f%%")},
    )

    st.markdown("### Medicare lists telehealth headquarters as practice locations")
    st.markdown(
        f"In the web-verified sample, 7 therapists' Medicare addresses were the billing headquarters of online-therapy "
        f"companies, in Miami, North Carolina and Silicon Valley, shared by many unrelated clinicians. Across the "
        f"state, <span class='bh'>{pct(gp.loc['Behavioral health','medicare_only_out_of_state'],1)}</span> of "
        f"behavioral health clinicians have *only* out-of-state Medicare locations, vs "
        f"{pct(gp.loc['All other','medicare_only_out_of_state'],1)} of everyone else. A patient can't walk into "
        "any of those addresses. This is a separate, narrower pattern from Medicare's telehealth flag, which (as above) "
        "goes with *fewer* mismatches.", unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="callout"><b>Why it matters.</b> Insurer directories, the ones patients actually use, are '
        "built partly from these government sources. If the source is wrong, the error flows downstream: a patient in "
        "crisis calls a number or drives to an address where their therapist hasn't worked in years.</div>",
        unsafe_allow_html=True,
    )

# ───────────────────────────── Explore ─────────────────────────────
with explore:
    st.markdown("### Address disagreement by county")
    view = st.radio("Clinicians", ["All", "Behavioral health", "All other"], horizontal=True)
    col = {"All": "mismatch_rate", "Behavioral health": "mismatch_rate_Behavioral health",
           "All other": "mismatch_rate_All other"}[view]
    ncol = {"All": "n", "Behavioral health": "n_Behavioral health", "All other": "n_All other"}[view]
    cd = T["county"].copy()
    # Gray base layer so suppressed counties stay visible instead of vanishing into the page.
    fig = go.Figure(go.Choropleth(
        geojson=GJ, locations=cd["fips"], z=[0] * len(cd), colorscale=[[0, "#ececec"], [1, "#ececec"]],
        showscale=False, marker_line_color="white", marker_line_width=1, text=cd["county"],
        hovertemplate="<b>%{text}</b><br>Too few clinicians to show<extra></extra>",
    ))
    shown = cd.dropna(subset=[col])
    fig.add_trace(go.Choropleth(
        geojson=GJ, locations=shown["fips"], z=shown[col], colorscale=SEQ, zmin=0.3, zmax=0.75,
        marker_line_color="white", marker_line_width=1, text=shown["county"], customdata=shown[ncol],
        colorbar=dict(title="", tickformat=".0%", thickness=10, len=0.6, x=0.92),
        hovertemplate="<b>%{text}</b><br>%{z:.0%} disagree<br>n = %{customdata:,.0f}<extra></extra>",
    ))
    fig.update_geos(fitbounds="locations", visible=False, projection_type="mercator")
    fig = style(fig, 560)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.markdown('<p class="note">Counties with fewer than 30 clinicians in the selected group are left blank. '
                "Each ZIP code is assigned to the county containing most of its land area.</p>",
                unsafe_allow_html=True)
    st.dataframe(
        cd[["county", ncol, col]].assign(**{col: cd[col] * 100})
        .rename(columns={"county": "County", ncol: "Clinicians", col: "Address disagrees"})
        .sort_values("Address disagrees", ascending=False),
        hide_index=True, width="stretch",
        column_config={"Address disagrees": st.column_config.NumberColumn(format="%.0f%%"),
                       "Clinicians": st.column_config.NumberColumn(format="%d")},
    )

# ───────────────────────────── Methods ─────────────────────────────
with methods:
    st.markdown("### How this was built")
    st.markdown(
        f"""
- **Sources.** CMS NPPES NPI Registry (snapshot {H['nppes_snapshot']}), CMS Doctors & Clinicians National
  Downloadable File (Dec 2026), CMS Open Payments teaching hospital list, and the 2020 Census ZIP–county file.
  All public.
- **Who's compared.** {H['n_in_both']:,} active, individual California clinicians who appear in both directories
  and have an address in each.
- **Matching.** Addresses are standardized (USPS abbreviations, punctuation, directionals) and scored 0–100 with
  token-set similarity; a different house number caps the score at 50. A clinician counts as a mismatch only if
  their NPI addresses (primary *and* secondary) match **none** of their Medicare locations at a score of 85+. Scores
  are bimodal, so moving the cutoff anywhere from 70 to 95 changes the behavioral-health rate by under 2 points.
- **Model.** Logistic regression with robust standard errors and ZIP3 fixed effects.
- **Verification.** A stratified sample of {H['verified_n']} mismatches (50 behavioral health, 50 other, random within
  each group), checked against search results and employer pages. Sites that copy the NPI Registry were not
  counted as evidence. {H['verified_n'] - H['verified_resolved']} couldn't be resolved and are excluded. Behavioral health is
  {pct(H['bh_share_of_mismatches'])} of all mismatches but half the sample, so statewide rates are reweighted
  (stratified estimator). The real-error rate is similar in both groups ({pct(H['verified_real_error_bh'])} vs
  {pct(H['verified_real_error_other'])}).
- **What a mismatch is not.** About half of disagreements are clinicians working at several sites of one health
  system (Kaiser, UC Davis), which isn't an error. That's why the headline error figure comes from the verified
  sample, not the raw mismatch rate.
- **Privacy.** This app shows aggregates only. Groups under 30 clinicians are suppressed.
"""
    )
    st.markdown("### Download the aggregate tables")
    for name, df in sorted(T.items()):
        st.download_button(f"{name}.csv", df.to_csv(index=False), file_name=f"{name}.csv", mime="text/csv",
                           key=f"dl-{name}")
