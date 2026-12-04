import html
import os

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="NIST CSF 2.0 Risk Dashboard", page_icon="🛡️", layout="wide")

REQUIRED = ["Function", "Subcategory ID", "Subcategory Description", "Rating", "Evidence & Notes"]
FUNCTION_ORDER = ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]

# Palette (matches the presentation deck): navy + gold, risk colors only for risk
NAVY, GOLD, INK, SLATE, MIST = "#14213D", "#C9A227", "#1B2333", "#5B6B85", "#EEF1F6"
RED, AMBER, GREEN = "#C0392B", "#E0A526", "#3A8F5C"
BANDS = [  # (upper bound, name, strong color, tint) from the project's heatmap thresholds
    (1.2, "Critical", RED, "#F7E1DE"),
    (2.2, "Developing", AMBER, "#FBF0D6"),
    (3.0, "Strong", GREEN, "#DFF0E5"),
]


def band_of(score):
    for upper, name, color, tint in BANDS:
        if score <= upper:
            return name, color, tint
    return BANDS[-1][1:]


# ---------------------------------------------------------------- Styles
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap');
.ak-head h1 {font-family:'Source Serif 4',Georgia,serif; font-weight:700; color:#14213D;
  font-size:2.6rem; line-height:1.1; margin:0 0 .35rem 0; padding:0; letter-spacing:-.01em;}
.ak-head p {font-family:'Public Sans',sans-serif; color:#5B6B85; font-size:1.05rem; margin:0;}
.ak-hero {display:grid; grid-template-columns:minmax(220px,300px) 1fr; gap:2.5rem; align-items:center;
  margin:1.6rem 0 .6rem 0; padding:1.6rem 1.8rem; background:#F6F7FA; border:1px solid #E3E7EE; border-radius:10px;}
.ak-num {font-family:'Public Sans',sans-serif; color:#1B2333;}
.ak-num .pct {display:block; font-family:'Source Serif 4',Georgia,serif; font-weight:700; font-size:4.2rem;
  line-height:1; color:#14213D; font-variant-numeric:tabular-nums;}
.ak-num .lbl {display:block; font-size:1rem; font-weight:600; margin-top:.35rem;}
.ak-num .sub {display:block; font-size:.92rem; color:#5B6B85; margin-top:.15rem;}
.ak-num .chg {display:block; font-size:.9rem; margin-top:.8rem; color:#5B6B85; max-width:30ch; line-height:1.4;}
.ak-num .chg b {color:#2F7A4D;}
.ak-num .chg b.down {color:#C0392B;}
.ak-scale {padding:3.9rem 0 .4rem 0; font-family:'Public Sans',sans-serif;}
.ak-rail {position:relative;}
.ak-track {display:flex; height:16px; border-radius:8px; overflow:hidden;}
.ak-track span {display:block; height:100%;}
.ak-ticks {position:relative; height:1.2rem; margin-top:.45rem; font-size:.8rem; color:#5B6B85;}
.ak-ticks span {position:absolute; transform:translateX(-50%); font-variant-numeric:tabular-nums;}
.ak-ticks span:first-child {transform:none;} .ak-ticks span:last-child {transform:translateX(-100%);}
.ak-zones {display:flex; font-size:.82rem; color:#5B6B85; margin-top:.2rem;}
.ak-zones span {display:block;}
.ak-pin {position:absolute; bottom:-4px; transform:translateX(-50%); display:flex; flex-direction:column; align-items:center;}
.ak-pin i {display:block; width:4px; border-radius:2px;}
.ak-pin em {font-style:normal; font-size:.82rem; font-weight:600; white-space:nowrap; font-variant-numeric:tabular-nums;}
.ak-pin em {margin-bottom:.2rem;}
.ak-pin.now i {background:#14213D; height:26px;} .ak-pin.now em {color:#14213D;}
.ak-pin.sim i {background:#C9A227; height:52px;} .ak-pin.sim em {color:#8C6D12;}
.ak-pin.sim {animation:ak-pop .35s ease-out;}
@keyframes ak-pop {from {opacity:0; transform:translate(-50%,6px);} to {opacity:1; transform:translate(-50%,0);}}
@media (prefers-reduced-motion: reduce) {.ak-pin.sim {animation:none;}}
.ak-facts {display:flex; flex-wrap:wrap; gap:.6rem 2.4rem; font-family:'Public Sans',sans-serif; font-size:.95rem;
  color:#1B2333; margin:0 0 1.4rem .2rem;}
.ak-facts b {font-variant-numeric:tabular-nums;}
.ak-gap {border-bottom:1px solid #E3E7EE; font-family:'Public Sans',sans-serif;}
.ak-gap summary {display:flex; align-items:center; gap:1rem; padding:.95rem .2rem; cursor:pointer; list-style:none;}
.ak-gap summary::-webkit-details-marker {display:none;}
.ak-gap summary:focus-visible {outline:2px solid #C9A227; outline-offset:2px; border-radius:6px;}
.ak-badge {flex:none; width:2.1rem; height:2.1rem; border-radius:50%; display:flex; align-items:center;
  justify-content:center; color:#fff; font-weight:700; font-size:1rem;}
.ak-gap .id {font-weight:700; color:#14213D; min-width:6.2rem;}
.ak-gap .ttl {flex:1; font-weight:500; color:#1B2333;}
.ak-gap .fn {color:#5B6B85; font-size:.9rem;}
.ak-gap .chev {color:#5B6B85; transition:transform .15s;}
.ak-gap[open] .chev {transform:rotate(90deg);}
.ak-gap .body {padding:0 .2rem 1.1rem 3.1rem; max-width:80ch; line-height:1.55; color:#1B2333;}
.ak-gap .body h4 {font-family:'Public Sans',sans-serif; font-size:.92rem; font-weight:700; color:#14213D; margin:.6rem 0 .2rem 0; padding:0;}
.ak-gap .body p {margin:0 0 .4rem 0; font-size:.95rem;}
.ak-note {font-family:'Public Sans',sans-serif; color:#5B6B85; font-size:.95rem; margin:.2rem 0 .8rem 0; max-width:80ch;}
@media (max-width: 800px) {.ak-hero {grid-template-columns:1fr; gap:1rem;} .ak-num .pct {font-size:3.2rem;}}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- Data
st.sidebar.subheader("Data source")
uploaded_file = st.sidebar.file_uploader("Upload a completed assessment workbook (.xlsx)", type=["xlsx"])


def clean_assessment(df):
    """Make the Assessment tab safe to use, whichever version of the workbook was uploaded."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    # The course workbook calls the evidence column "Evidence & Justification"
    if "Evidence & Notes" not in df.columns and "Evidence & Justification" in df.columns:
        df = df.rename(columns={"Evidence & Justification": "Evidence & Notes"})
    # Accept a numeric Rating column, or derive it from a "0 - Not Implemented ..." dropdown label
    if "Rating" not in df.columns and "Maturity Rating" in df.columns:
        df["Rating"] = df["Maturity Rating"]
    df["Rating"] = pd.to_numeric(df["Rating"].astype(str).str.strip().str[0], errors="coerce")
    df = df.dropna(subset=["Subcategory ID"])  # ignore blank rows below the table
    unrated = df["Rating"].isna().sum()
    df = df.dropna(subset=["Rating"])
    df["Rating"] = df["Rating"].astype(int).clip(0, 3)
    df["Evidence & Notes"] = df["Evidence & Notes"].fillna("")
    extra = [c for c in ["Recommended Zero-Cost Fix"] if c in df.columns]
    return df[REQUIRED + extra].reset_index(drop=True), unrated


def read_org_name(source):
    try:
        scope = pd.read_excel(source, sheet_name="Target Scope", header=None)
        hit = scope[scope[0].astype(str).str.strip() == "Organization"]
        return str(hit.iloc[0, 1]) if not hit.empty else None
    except Exception:
        return None


@st.cache_data
def load_default_data(file_version):
    # file_version (the file's modified time) makes the cache refresh whenever a new workbook is committed
    return pd.read_excel("nist_assessment.xlsx", sheet_name="Assessment"), read_org_name("nist_assessment.xlsx")


def esc(x):
    return html.escape(str(x))


def fmt_pct(v):
    return f"{v:.0f}%" if abs(v - round(v)) < 0.05 else f"{v:.1f}%"


try:
    if uploaded_file is not None:
        raw_in = pd.read_excel(uploaded_file, sheet_name="Assessment")
        uploaded_file.seek(0)
        org_name = read_org_name(uploaded_file)
    else:
        raw_in, org_name = load_default_data(os.path.getmtime("nist_assessment.xlsx"))

    missing = [c for c in ["Function", "Subcategory ID", "Subcategory Description"] if c not in raw_in.columns]
    if missing:
        raise ValueError(f"Missing column(s) in the Assessment tab: {', '.join(missing)}")

    raw_df, unrated = clean_assessment(raw_in)
    if raw_df.empty:
        raise ValueError("No rated controls found in the Assessment tab.")

    # Live edits from the editor tab. Streamlit keeps them in session_state as {row: {column: value}}.
    # The key carries a version number: "Undo all edits" bumps it so the table redraws from the original ratings.
    st.session_state.setdefault("editor_version", 0)
    EDITOR_KEY = f"assessment_editor_{st.session_state.editor_version}"
    base_df = raw_df.copy()
    for pos, changes in st.session_state.get(EDITOR_KEY, {}).get("edited_rows", {}).items():
        pos = int(pos)
        if pos >= len(base_df):
            continue
        for col, val in changes.items():
            if col == "Rating":
                val = pd.to_numeric(val, errors="coerce")
                if pd.isna(val):
                    continue
                val = int(min(max(round(val), 0), 3))
            if col in base_df.columns:
                base_df.iat[pos, base_df.columns.get_loc(col)] = val
    n_edits = int((base_df["Rating"] != raw_df["Rating"]).sum())

    # ---------------------------------------------------------------- Sidebar: simulator + filter
    st.sidebar.divider()
    st.sidebar.subheader("What-if simulator")
    st.sidebar.caption("Tick a control to see the scores as if it were fully implemented (rated 3).")
    simulated_df = base_df.copy()
    n_sim = 0
    for idx, row in simulated_df[simulated_df["Rating"] < 3].iterrows():
        label = f"Remediate {row['Subcategory ID']}: {row['Subcategory Description']} (now {row['Rating']})"
        if st.sidebar.checkbox(label, key=f"sim_{idx}"):
            simulated_df.at[idx, "Rating"] = 3
            simulated_df.at[idx, "Evidence & Notes"] = "[Simulated fix] Control treated as fully implemented."
            n_sim += 1

    def reset_simulator():
        for k in list(st.session_state.keys()):
            if str(k).startswith("sim_"):
                st.session_state[k] = False

    st.sidebar.button("Reset simulator", on_click=reset_simulator, width="stretch")

    st.sidebar.divider()
    st.sidebar.subheader("Filter")
    present = [f for f in FUNCTION_ORDER if f in simulated_df["Function"].unique()]
    present += [f for f in simulated_df["Function"].unique() if f not in present]
    selected_function = st.sidebar.multiselect("NIST functions shown in the chart and tables", options=present, default=present)
    filtered_df = simulated_df[simulated_df["Function"].isin(selected_function)]

    # ---------------------------------------------------------------- Header
    st.markdown(
        f"""<div class="ak-head"><h1>{esc(org_name or "Student Org")}</h1>
<p>NIST CSF 2.0 risk and governance assessment of {len(raw_df)} controls across all six functions</p></div>""",
        unsafe_allow_html=True,
    )
    if unrated:
        st.warning(f"{unrated} control(s) have no rating yet and are left out of the scores. Rate them in the workbook's Assessment tab.")

    # ---------------------------------------------------------------- Hero: posture + maturity scale
    orig_avg, cur_avg = raw_df["Rating"].mean(), simulated_df["Rating"].mean()
    orig_pct = raw_df["Rating"].sum() / (len(raw_df) * 3) * 100
    cur_pct = simulated_df["Rating"].sum() / (len(simulated_df) * 3) * 100
    delta = cur_pct - orig_pct

    parts = []
    if n_sim:
        parts.append(f"{n_sim} simulated fix{'es' if n_sim != 1 else ''}")
    if n_edits:
        parts.append(f"{n_edits} live edit{'s' if n_edits != 1 else ''}")
    if parts and abs(delta) > 1e-9:
        cls = "" if delta > 0 else ' class="down"'
        chg = f"<b{cls}>{'Up' if delta > 0 else 'Down'} {abs(delta):.1f} points</b> from the assessed {fmt_pct(orig_pct)}, with {' and '.join(parts)}."
    elif parts:
        chg = f"No change from the assessed {fmt_pct(orig_pct)} with {' and '.join(parts)}."
    else:
        chg = "As assessed. Edit ratings or use the simulator to explore changes."

    track = "".join(
        f'<span style="width:{(upper - lower) / 3 * 100:.3f}%;background:{tint}"></span>'
        for (upper, _, _, tint), lower in zip(BANDS, [0.0, 1.2, 2.2])
    )
    zones = "".join(
        f'<span style="width:{(upper - lower) / 3 * 100:.3f}%">{name} ({lower + (0.1 if lower else 0):.1f}–{upper:.1f})</span>'
        for (upper, name, _, _), lower in zip(BANDS, [0.0, 1.2, 2.2])
    )
    ticks = "".join(f'<span style="left:{t / 3 * 100:.3f}%">{t}</span>' for t in range(4))
    pins = f'<div class="ak-pin now" style="left:{orig_avg / 3 * 100:.3f}%"><em>Assessed {orig_avg:.2f}</em><i></i></div>'
    if abs(cur_avg - orig_avg) > 1e-9:
        pins += f'<div class="ak-pin sim" style="left:{cur_avg / 3 * 100:.3f}%"><em>With changes {cur_avg:.2f}</em><i></i></div>'

    zero = int((simulated_df["Rating"] == 0).sum())
    fscore = simulated_df.groupby("Function")["Rating"].mean().reindex(present).dropna()
    weakest, strongest = fscore.idxmin(), fscore.idxmax()

    st.markdown(
        f"""<div class="ak-hero" role="group" aria-label="Overall security maturity">
<div class="ak-num"><span class="pct" data-k="posture">{fmt_pct(cur_pct)}</span>
<span class="lbl">overall security posture</span>
<span class="sub" data-k="avg">Average maturity {cur_avg:.2f} of 3 across {len(simulated_df)} controls</span>
<span class="chg">{chg}</span></div>
<div class="ak-scale"><div class="ak-rail">{pins}<div class="ak-track">{track}</div></div><div class="ak-ticks">{ticks}</div><div class="ak-zones">{zones}</div></div>
</div>
<div class="ak-facts"><span><b>{zero}</b> control{'s' if zero != 1 else ''} not implemented (rated 0)</span>
<span>Weakest function: <b>{esc(weakest)} {fscore[weakest]:.2f}</b></span>
<span>Strongest function: <b>{esc(strongest)} {fscore[strongest]:.2f}</b></span></div>""",
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------- Tabs
    tab1, tab2, tab3 = st.tabs(["Function chart", "Live editable table", "Priority action items"])

    with tab1:
        st.subheader("Maturity score by NIST function")
        func_scores = (filtered_df.groupby("Function")["Rating"].mean()
                       .reindex([f for f in present if f in selected_function]).dropna().reset_index())
        func_scores["Band"] = func_scores["Rating"].apply(lambda v: band_of(v)[0])
        order = func_scores["Function"].tolist()
        zones_df = pd.DataFrame([{"lo": lo, "hi": hi, "Band": name}
                                 for (hi, name, _, _), lo in zip(BANDS, [0.0, 1.2, 2.2])])
        band_names = [b[1] for b in BANDS]
        bg = alt.Chart(zones_df).mark_rect(opacity=1).encode(
            y=alt.Y("lo:Q", scale=alt.Scale(domain=[0, 3]), title="Average maturity (0–3)"),
            y2="hi:Q",
            color=alt.Color("Band:N", scale=alt.Scale(domain=band_names, range=[b[3] for b in BANDS]), legend=None),
        )
        bars = alt.Chart(func_scores).mark_bar(size=56, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
            x=alt.X("Function:N", sort=order, axis=alt.Axis(labelAngle=0, title=None, labelFontSize=13, labelColor=INK, ticks=False, domain=False)),
            y=alt.Y("Rating:Q", scale=alt.Scale(domain=[0, 3])),
            color=alt.Color("Band:N", scale=alt.Scale(domain=band_names, range=[b[2] for b in BANDS]), legend=None),
            tooltip=["Function", alt.Tooltip("Rating:Q", title="Average", format=".2f"), "Band"],
        )
        labels = alt.Chart(func_scores).mark_text(dy=-11, fontSize=14, fontWeight="bold", color=INK).encode(
            x=alt.X("Function:N", sort=order), y="Rating:Q", text=alt.Text("Rating:Q", format=".2f"))
        chart = alt.layer(bg, bars, labels).resolve_scale(color="independent").properties(height=380).configure(
            font="Public Sans, Helvetica, Arial, sans-serif").configure_view(stroke=None).configure_axis(
            gridColor="#FFFFFF", gridOpacity=0.7, labelColor=SLATE, titleColor=SLATE, titleFontWeight=500, domainColor="#D5DAE3")
        st.altair_chart(chart, width="stretch")
        st.markdown('<p class="ak-note">Background shading shows the heatmap bands from the workbook: '
                    'Critical 0.0–1.2, Developing 1.3–2.2, Strong 2.3–3.0.</p>', unsafe_allow_html=True)

        st.subheader("Control ratings")
        def highlight_scores(val):
            return {0: "background-color:#F7E1DE;color:#8E2A20;font-weight:700;",
                    1: "background-color:#FBE9E2;color:#8E2A20;font-weight:700;",
                    2: "background-color:#FBF0D6;color:#7A5A0A;font-weight:700;",
                    3: "background-color:#DFF0E5;color:#245C3B;font-weight:700;"}.get(val, "")
        st.dataframe(filtered_df.style.map(highlight_scores, subset=["Rating"]), width="stretch", hide_index=True)

    with tab2:
        st.subheader("Edit ratings live")
        st.markdown('<p class="ak-note">Double-click a rating (0–3) or evidence note to change it. The posture, scale, '
                    'chart, simulator and priority list update as soon as you press Enter.</p>', unsafe_allow_html=True)

        def reset_edits():
            st.session_state.pop(EDITOR_KEY, None)
            st.session_state.editor_version += 1

        st.data_editor(
            raw_df,
            key=EDITOR_KEY,
            column_config={
                "Rating": st.column_config.NumberColumn("Rating (0-3)", min_value=0, max_value=3, step=1, required=True),
                "Evidence & Notes": st.column_config.TextColumn("Evidence & Notes", width="large"),
            },
            disabled=["Function", "Subcategory ID", "Subcategory Description"],
            width="stretch",
            num_rows="fixed",
            hide_index=True,
        )
        c1, c2 = st.columns(2)
        c1.button("Undo all edits", on_click=reset_edits, width="stretch")
        c2.download_button(
            label="Download edited assessment (CSV)",
            data=base_df.to_csv(index=False).encode("utf-8"),
            file_name="updated_nist_assessment.csv",
            mime="text/csv",
            width="stretch",
        )

    with tab3:
        st.subheader("Critical and high-risk gaps")
        critical = simulated_df[simulated_df["Rating"] <= 1].sort_values("Rating", kind="stable")
        if critical.empty:
            st.success("Every control is now rated 2 or higher. No critical gaps remain.")
        else:
            st.markdown(f'<p class="ak-note">{len(critical)} controls rated 0 or 1, lowest first. '
                        'Select a control to see the evidence and the recommended fix.</p>', unsafe_allow_html=True)
            rows = []
            for _, r in critical.iterrows():
                _, color, _ = band_of(r["Rating"])
                badge_bg = RED if r["Rating"] == 0 else "#D9663F"
                fix = r.get("Recommended Zero-Cost Fix", "")
                fix_html = f"<h4>Recommended zero-cost fix</h4><p>{esc(fix)}</p>" if isinstance(fix, str) and fix.strip() else ""
                rows.append(
                    f"""<details class="ak-gap"{' open' if r['Rating'] == 0 else ''}><summary>
<span class="ak-badge" style="background:{badge_bg}" aria-label="Rating {r['Rating']}">{r['Rating']}</span>
<span class="id">{esc(r['Subcategory ID'])}</span><span class="ttl">{esc(r['Subcategory Description'])}</span>
<span class="fn">{esc(r['Function'])}</span><span class="chev" aria-hidden="true">›</span></summary>
<div class="body"><h4>Evidence</h4><p>{esc(r['Evidence & Notes'])}</p>{fix_html}</div></details>""")
            st.markdown("".join(rows), unsafe_allow_html=True)

except Exception as e:
    st.markdown('<div class="ak-head"><h1>Upload the assessment workbook to begin</h1>'
                '<p>Use the sidebar to upload <b>nist_assessment.xlsx</b>, or add it to the app\'s GitHub folder.</p></div>',
                unsafe_allow_html=True)
    st.info("The workbook needs a sheet named Assessment with the columns Function, Subcategory ID, "
            "Subcategory Description, Rating and Evidence & Notes (or Evidence & Justification).")
    with st.expander("Technical details"):
        st.code(f"{type(e).__name__}: {e}")
