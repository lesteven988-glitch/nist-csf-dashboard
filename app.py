import html
import os

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Student Org Security Maturity Review", page_icon="🛡️", layout="wide",
                   initial_sidebar_state="collapsed")

REQUIRED = ["Function", "Subcategory ID", "Subcategory Description", "Rating", "Evidence & Notes"]
FUNCTION_ORDER = ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]

# The team's 30-day remediation roadmap (same weeks as slide 5 of the deck)
ROADMAP = [
    ("Week 1", "Lock down officer handoffs", ["RC.RP-01", "PR.AA-01"]),
    ("Week 2", "Write the incident response card", ["RS.MA-01", "RS.CO-02"]),
    ("Week 3", "Assign ownership and review access", ["GV.RM-01", "ID.AM-01", "DE.CM-01"]),
    ("Week 4", "Assess risk and document data handling", ["ID.RA-01", "GV.OC-01", "PR.DS-01"]),
]
TARGETS = {"Level 3: fully implemented": 3, "Level 2: documented (the 30-day goal)": 2}

# Palette (matches the presentation deck): navy + gold; risk colors only for risk
NAVY, GOLD, INK, SLATE = "#14213D", "#C9A227", "#1B2333", "#5B6B85"
RED, AMBER, GREEN = "#C0392B", "#E0A526", "#3A8F5C"
BANDS = [  # (upper bound, name, strong color, tint): the workbook's heatmap thresholds
    (1.2, "Critical", RED, "#F7E1DE"),
    (2.2, "Developing", AMBER, "#FBF0D6"),
    (3.0, "Strong", GREEN, "#DFF0E5"),
]
LOWERS = [0.0, 1.3, 2.3]  # displayed lower bounds of each band


def band_of(score):
    for upper, name, color, tint in BANDS:
        if score <= upper:
            return name, color, tint
    return BANDS[-1][1:]


def esc(x):
    return html.escape(str(x))


def fmt_pct(v):
    return f"{v:.0f}%" if abs(v - round(v)) < 0.05 else f"{v:.1f}%"


# ---------------------------------------------------------------- Styles
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap');
[data-testid="stMainBlockContainer"] {max-width:1180px; padding-top:2.2rem;}
[data-testid="stSidebarCollapsedControl"] {display:none;}
[data-testid="stCheckbox"] label p, [data-testid="stCheckbox"] label div {white-space:normal !important; overflow:visible !important; text-overflow:clip !important;}
.ak, .ak p, .ak dt, .ak dd, .ak summary {font-family:'Public Sans',Helvetica,Arial,sans-serif;}
.ak h1 *, .ak h2 *, .ak h3 * {font-family:inherit !important;}
.ak-head {display:flex; justify-content:space-between; align-items:flex-end; gap:2rem; flex-wrap:wrap;
  padding-bottom:1.1rem; border-bottom:2px solid #14213D;}
.ak-head h1 {font-family:'Source Serif 4',Georgia,serif !important; font-weight:700; color:#14213D; font-size:2.5rem;
  line-height:1.1; margin:0 0 .3rem 0; padding:0; letter-spacing:-.01em;}
.ak-head .sub {color:#5B6B85; font-size:1.02rem; margin:0;}
.ak-head dl {margin:0; display:grid; grid-template-columns:auto auto; gap:.15rem .9rem; font-size:.88rem; max-width:430px;}
.ak-head dt {color:#5B6B85;} .ak-head dd {margin:0; color:#1B2333; font-weight:500;}
.ak-h2 {font-family:'Source Serif 4',Georgia,serif !important; font-weight:700; color:#14213D; font-size:1.75rem;
  margin:2.6rem 0 .25rem 0; padding:0; line-height:1.2;}
.ak-lede {color:#5B6B85; font-size:1rem; margin:0 0 1.1rem 0; max-width:75ch; line-height:1.5;}
.ak-hero {display:grid; grid-template-columns:minmax(220px,290px) 1fr; gap:2.5rem; align-items:center; margin:1.6rem 0 .4rem 0;}
.ak-num .pct {display:block; font-family:'Source Serif 4',Georgia,serif; font-weight:700; font-size:4.6rem;
  line-height:1; color:#14213D; font-variant-numeric:tabular-nums;}
.ak-num .lbl {display:block; font-size:1rem; font-weight:600; margin-top:.4rem; color:#1B2333;}
.ak-num .sub {display:block; font-size:.92rem; color:#5B6B85; margin-top:.15rem;}
.ak-num .chg {display:block; font-size:.9rem; margin-top:.75rem; color:#5B6B85; max-width:32ch; line-height:1.4;}
.ak-num .chg b {color:#2F7A4D;} .ak-num .chg b.down {color:#C0392B;}
.ak-scale {padding:3.9rem 0 .2rem 0;}
.ak-rail {position:relative;}
.ak-track {display:flex; height:16px; border-radius:8px; overflow:hidden;}
.ak-track span {display:block; height:100%;}
.ak-ticks {position:relative; height:1.2rem; margin-top:.45rem; font-size:.8rem; color:#5B6B85;}
.ak-ticks span {position:absolute; transform:translateX(-50%); font-variant-numeric:tabular-nums;}
.ak-ticks span:first-child {transform:none;} .ak-ticks span:last-child {transform:translateX(-100%);}
.ak-zones {display:flex; font-size:.82rem; color:#5B6B85; margin-top:.2rem;}
.ak-pin {position:absolute; bottom:-4px; transform:translateX(-50%); display:flex; flex-direction:column; align-items:center;}
.ak-pin i {display:block; width:4px; border-radius:2px;}
.ak-pin em {font-style:normal; font-size:.82rem; font-weight:600; white-space:nowrap; margin-bottom:.2rem; font-variant-numeric:tabular-nums;}
.ak-pin.now i {background:#14213D; height:26px;} .ak-pin.now em {color:#14213D;}
.ak-pin.sim i {background:#C9A227; height:52px;} .ak-pin.sim em {color:#8C6D12;}
.ak-pin.sim {animation:ak-pop .35s ease-out;}
@keyframes ak-pop {from {opacity:0; transform:translate(-50%,6px);} to {opacity:1; transform:translate(-50%,0);}}
@media (prefers-reduced-motion: reduce) {.ak-pin.sim {animation:none;}}
.ak-facts {display:flex; flex-wrap:wrap; gap:.5rem 2.4rem; font-size:.95rem; color:#1B2333; margin:.6rem 0 0 0;}
.ak-facts b {font-variant-numeric:tabular-nums;}
.ak-week {font-size:.85rem; color:#8C6D12; font-weight:700; margin:0;}
.ak-wtitle {font-size:1rem; font-weight:600; color:#14213D; margin:.1rem 0 .5rem 0; line-height:1.3; min-height:2.6em;}
.ak-board {display:grid; grid-template-columns:repeat(6,1fr); gap:1rem; margin:.4rem 0 .2rem 0;}
.ak-col h3 {font-family:'Source Serif 4',Georgia,serif !important; font-size:1.1rem; font-weight:700; color:#14213D; margin:0; padding:0;}
.ak-col .avg {font-size:.85rem; font-weight:600; margin:.05rem 0 .55rem 0; font-variant-numeric:tabular-nums;}
.ak-tile {border-radius:8px; padding:.6rem .65rem .65rem .65rem; margin-bottom:.6rem;}
.ak-tile .cid {font-weight:700; font-size:.85rem; color:#14213D;}
.ak-tile .cname {font-size:.82rem; color:#1B2333; line-height:1.3; margin:.1rem 0 .45rem 0; min-height:2.1em;}
.ak-pips {display:flex; gap:4px; align-items:center;}
.ak-pips i {display:block; width:18px; height:7px; border-radius:2px; background:#FFFFFF; border:1px solid rgba(20,33,61,.18);}
.ak-pips span {font-size:.78rem; color:#5B6B85; margin-left:.4rem; white-space:nowrap;}
.ak-live {font-size:.98rem; color:#1B2333; margin:.2rem 0 .7rem 0;}
.ak-live b {font-variant-numeric:tabular-nums;}
.ak-gap {border-bottom:1px solid #E3E7EE;}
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
.ak-gap .body h4 {font-size:.92rem; font-weight:700; color:#14213D; margin:.6rem 0 .2rem 0; padding:0;}
.ak-gap .body p {margin:0 0 .4rem 0; font-size:.95rem;}
.ak-foot {margin-top:3rem; padding-top:1rem; border-top:1px solid #E3E7EE; color:#5B6B85; font-size:.85rem;}
@media (max-width: 900px) {.ak-board {grid-template-columns:repeat(3,1fr);} .ak-hero {grid-template-columns:1fr; gap:1rem;}
  .ak-num .pct {font-size:3.4rem;} .ak-head dl {max-width:none;}}
</style>
""",
    unsafe_allow_html=True,
)


def h2(title, lede=None):
    st.markdown(f'<div class="ak"><h2 class="ak-h2">{esc(title)}</h2>'
                + (f'<p class="ak-lede">{lede}</p>' if lede else "") + "</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------- Data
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


def read_scope(source):
    """Label -> value pairs from the workbook's Target Scope tab (empty if missing)."""
    try:
        scope = pd.read_excel(source, sheet_name="Target Scope", header=None)
        out = {}
        for _, r in scope.iterrows():
            k, v = str(r[0]).strip(), r[1] if len(r) > 1 else None
            if k and k != "nan" and isinstance(v, str) and v.strip() and not v.startswith("["):
                out.setdefault(k, v.strip())
        return out
    except Exception:
        return {}


@st.cache_data
def load_default_data(file_version):
    # file_version (the file's modified time) makes the cache refresh whenever a new workbook is committed
    return pd.read_excel("nist_assessment.xlsx", sheet_name="Assessment"), read_scope("nist_assessment.xlsx")


def render_uploader():
    with st.expander("Use a different assessment workbook"):
        st.file_uploader("Upload a completed workbook (.xlsx) with an Assessment sheet", type=["xlsx"], key="upload")


try:
    # The uploader sits at the bottom of the page; its file is available from session state on every rerun
    uploaded_file = st.session_state.get("upload")
    if uploaded_file is not None:
        uploaded_file.seek(0)
        raw_in = pd.read_excel(uploaded_file, sheet_name="Assessment")
        uploaded_file.seek(0)
        scope = read_scope(uploaded_file)
    else:
        raw_in, scope = load_default_data(os.path.getmtime("nist_assessment.xlsx"))

    missing = [c for c in ["Function", "Subcategory ID", "Subcategory Description"] if c not in raw_in.columns]
    if missing:
        raise ValueError(f"Missing column(s) in the Assessment tab: {', '.join(missing)}")
    raw_df, unrated = clean_assessment(raw_in)
    if raw_df.empty:
        raise ValueError("No rated controls found in the Assessment tab.")

    # Live edits from the editor. Streamlit keeps them in session_state as {row: {column: value}}.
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

    # What-if simulator state (its checkboxes are drawn further down the page, in "Plan the fixes")
    target = TARGETS.get(st.session_state.get("sim_target"), 3)
    ids = base_df["Subcategory ID"].tolist()
    simulated_df = base_df.copy()
    n_sim = 0
    for i, cid in enumerate(ids):
        if st.session_state.get(f"sim_{cid}") and simulated_df.at[i, "Rating"] < target:
            simulated_df.at[i, "Rating"] = target
            simulated_df.at[i, "Evidence & Notes"] = f"[Simulated fix] Treated as Level {target}."
            n_sim += 1

    present = [f for f in FUNCTION_ORDER if f in simulated_df["Function"].unique()]
    present += [f for f in simulated_df["Function"].unique() if f not in present]

    # ---------------------------------------------------------------- Header
    org = scope.get("Organization", "Student Org")
    meta = [(k, scope[k]) for k in ["Officer Interviewed", "Assessment Team", "Assessment Date"] if k in scope]
    meta_html = "".join(f"<dt>{esc(k.replace('Officer Interviewed', 'Interviewed'))}</dt><dd>{esc(v.split(' (')[0])}</dd>"
                        for k, v in meta)
    st.markdown(
        f"""<div class="ak ak-head"><div><h1>{esc(org)}</h1>
<p class="sub">Security maturity review against NIST CSF 2.0, {len(raw_df)} controls across {len(present)} functions</p></div>
<dl>{meta_html}</dl></div>""",
        unsafe_allow_html=True,
    )
    if unrated:
        st.warning(f"{unrated} control(s) have no rating yet and are left out of the scores. Rate them in the workbook's Assessment tab.")

    # ---------------------------------------------------------------- Where the organization stands
    orig_avg, cur_avg = raw_df["Rating"].mean(), simulated_df["Rating"].mean()
    orig_pct = raw_df["Rating"].sum() / (len(raw_df) * 3) * 100
    cur_pct = simulated_df["Rating"].sum() / (len(simulated_df) * 3) * 100
    delta = cur_pct - orig_pct

    parts = []
    if n_sim:
        parts.append(f"{n_sim} planned fix{'es' if n_sim != 1 else ''} to Level {target}")
    if n_edits:
        parts.append(f"{n_edits} live edit{'s' if n_edits != 1 else ''}")
    if parts and abs(delta) > 1e-9:
        cls = "" if delta > 0 else ' class="down"'
        chg = (f"<b{cls}>{'Up' if delta > 0 else 'Down'} {abs(delta):.1f} points</b> from the assessed "
               f"{fmt_pct(orig_pct)}, with {' and '.join(parts)}.")
    elif parts:
        chg = f"No change from the assessed {fmt_pct(orig_pct)} with {' and '.join(parts)}."
    else:
        chg = "As assessed. Plan fixes or edit ratings below to see how this moves."

    track = "".join(f'<span style="width:{(up - lo) / 3 * 100:.3f}%;background:{tint}"></span>'
                    for (up, _, _, tint), lo in zip(BANDS, [0.0, 1.2, 2.2]))
    zones = "".join(f'<span style="width:{(up - lo) / 3 * 100:.3f}%">{name} ({show:.1f}–{up:.1f})</span>'
                    for (up, name, _, _), lo, show in zip(BANDS, [0.0, 1.2, 2.2], LOWERS))
    ticks = "".join(f'<span style="left:{t / 3 * 100:.3f}%">{t}</span>' for t in range(4))
    pins = f'<div class="ak-pin now" style="left:{orig_avg / 3 * 100:.3f}%"><em>Assessed {orig_avg:.2f}</em><i></i></div>'
    if abs(cur_avg - orig_avg) > 1e-9:
        pins += f'<div class="ak-pin sim" style="left:{cur_avg / 3 * 100:.3f}%"><em>With changes {cur_avg:.2f}</em><i></i></div>'
    zero = int((simulated_df["Rating"] == 0).sum())
    fscore = simulated_df.groupby("Function")["Rating"].mean().reindex(present).dropna()
    weakest, strongest = fscore.idxmin(), fscore.idxmax()
    if fscore.max() - fscore.min() < 1e-9:
        spread_html = f"<span>All functions at <b>{fscore.max():.2f}</b></span>"
    else:
        spread_html = (f"<span>Weakest function: <b>{esc(weakest)} {fscore[weakest]:.2f}</b></span>"
                       f"<span>Strongest function: <b>{esc(strongest)} {fscore[strongest]:.2f}</b></span>")

    st.markdown(
        f"""<div class="ak"><div class="ak-hero" role="group" aria-label="Overall security maturity">
<div class="ak-num"><span class="pct" data-k="posture">{fmt_pct(cur_pct)}</span>
<span class="lbl">overall security posture</span>
<span class="sub" data-k="avg">Average maturity {cur_avg:.2f} of 3</span>
<span class="chg">{chg}</span></div>
<div class="ak-scale"><div class="ak-rail">{pins}<div class="ak-track">{track}</div></div>
<div class="ak-ticks">{ticks}</div><div class="ak-zones">{zones}</div></div></div>
<div class="ak-facts"><span><b>{zero}</b> control{'s' if zero != 1 else ''} not implemented (rated 0)</span>
{spread_html}</div></div>""",
        unsafe_allow_html=True,
    )

    # ---------------------------------------------------------------- Plan the fixes (what-if simulator)
    h2("Plan the fixes", "Tick controls from the 30-day roadmap to see the posture above as if they were fixed. "
                         "Nothing in the workbook changes.")
    week_ids = [cid for _, _, cids in ROADMAP for cid in cids]
    other_ids = [cid for cid in ids if cid not in week_ids]

    def set_plan(value):
        for i, cid in enumerate(ids):
            # Controls already at the chosen level stay unticked (they are greyed out)
            st.session_state[f"sim_{cid}"] = bool(value and base_df.at[i, "Rating"] < target)

    c_t, c_a, c_b = st.columns([2.2, 1, 1], vertical_alignment="bottom")
    c_t.radio("Fix each ticked control to", list(TARGETS), key="sim_target", horizontal=True)
    c_a.button("Tick the whole plan", on_click=set_plan, args=(True,), width="stretch")
    c_b.button("Clear the plan", on_click=set_plan, args=(False,), width="stretch")

    by_id = {r["Subcategory ID"]: r for _, r in base_df.iterrows()}

    def plan_checkbox(cid):
        r = by_id[cid]
        done = r["Rating"] >= target
        label = f"{cid} {r['Subcategory Description']}" + (f", already {r['Rating']}" if done else f", now {r['Rating']}")
        st.checkbox(label, key=f"sim_{cid}", disabled=bool(done))

    cols = st.columns(len(ROADMAP))
    for col, (week, title, cids) in zip(cols, ROADMAP):
        with col:
            st.markdown(f'<div class="ak"><p class="ak-week">{week}</p><p class="ak-wtitle">{esc(title)}</p></div>',
                        unsafe_allow_html=True)
            for cid in cids:
                if cid in by_id:
                    plan_checkbox(cid)
    if other_ids:
        with st.expander(f"Other controls in this workbook ({len(other_ids)})"):
            for cid in other_ids:
                plan_checkbox(cid)

    # ---------------------------------------------------------------- Maturity by function (bar chart + board)
    h2("Maturity by function", "Average rating per NIST CSF 2.0 function, shaded by the workbook's heatmap bands.")
    selected = st.multiselect("Functions shown", options=present, default=present, label_visibility="collapsed")
    view = simulated_df[simulated_df["Function"].isin(selected)]

    fs = view.groupby("Function")["Rating"].mean().reindex([f for f in present if f in selected]).dropna().reset_index()
    fs["Band"] = fs["Rating"].apply(lambda v: band_of(v)[0])
    order = fs["Function"].tolist()
    band_names = [b[1] for b in BANDS]
    zones_df = pd.DataFrame([{"lo": lo, "hi": up, "Band": name} for (up, name, _, _), lo in zip(BANDS, [0.0, 1.2, 2.2])])
    bg = alt.Chart(zones_df).mark_rect().encode(
        x=alt.X("lo:Q", scale=alt.Scale(domain=[0, 3]), title="Average maturity (0–3)", axis=alt.Axis(values=[0, 1, 2, 3])),
        x2="hi:Q",
        color=alt.Color("Band:N", scale=alt.Scale(domain=band_names, range=[b[3] for b in BANDS]), legend=None),
    )
    bars = alt.Chart(fs).mark_bar(size=26, cornerRadiusTopRight=3, cornerRadiusBottomRight=3).encode(
        y=alt.Y("Function:N", sort=order, title=None, axis=alt.Axis(labelFontSize=14, labelColor=INK, ticks=False, domain=False, labelPadding=10)),
        x=alt.X("Rating:Q", scale=alt.Scale(domain=[0, 3])),
        color=alt.Color("Band:N", scale=alt.Scale(domain=band_names, range=[b[2] for b in BANDS]), legend=None),
        tooltip=["Function", alt.Tooltip("Rating:Q", title="Average", format=".2f"), "Band"],
    )
    labels = alt.Chart(fs).mark_text(align="left", dx=7, fontSize=14, fontWeight="bold", color=INK).encode(
        y=alt.Y("Function:N", sort=order), x="Rating:Q", text=alt.Text("Rating:Q", format=".2f"))
    chart = (alt.layer(bg, bars, labels).resolve_scale(color="independent")
             .properties(height=max(120, 52 * len(order)))
             .configure(font="Public Sans, Helvetica, Arial, sans-serif")
             .configure_view(stroke=None)
             .configure_axis(gridColor="#FFFFFF", gridOpacity=0.8, labelColor=SLATE, titleColor=SLATE,
                             titleFontWeight=500, domainColor="#D5DAE3"))
    st.altair_chart(chart, width="stretch")

    pip_color = {0: RED, 1: RED, 2: AMBER, 3: GREEN}
    tile_tint = {0: "#F7E1DE", 1: "#F9E8E4", 2: "#FBF0D6", 3: "#DFF0E5"}
    board = []
    for fn in [f for f in present if f in selected]:
        rows = view[view["Function"] == fn]
        avg = rows["Rating"].mean()
        tiles = []
        for i, r in rows.iterrows():
            was = base_df.at[i, "Rating"]
            pips = "".join(f'<i style="background:{pip_color[r["Rating"]]};border-color:{pip_color[r["Rating"]]}"></i>'
                           if k < r["Rating"] else "<i></i>" for k in range(3))
            note = f"{r['Rating']} of 3" + (f", was {was}" if was != r["Rating"] else "")
            tiles.append(f'<div class="ak-tile" style="background:{tile_tint[r["Rating"]]}">'
                         f'<div class="cid">{esc(r["Subcategory ID"])}</div><div class="cname">{esc(r["Subcategory Description"])}</div>'
                         f'<div class="ak-pips" aria-label="Rating {note}">{pips}<span>{note}</span></div></div>')
        board.append(f'<div class="ak-col"><h3>{esc(fn)}</h3><p class="avg" style="color:{band_of(avg)[1]}">{avg:.2f} average</p>'
                     + "".join(tiles) + "</div>")
    if board:
        st.markdown(f'<div class="ak"><div class="ak-board">{"".join(board)}</div></div>', unsafe_allow_html=True)

    # ---------------------------------------------------------------- Edit ratings live (data editor)
    h2("Edit ratings live", "Double-click a rating (0–3) or an evidence note and press Enter. "
                            "Every score on this page updates right away.")
    live_delta = cur_pct - orig_pct
    st.markdown(f'<div class="ak"><p class="ak-live">Posture now <b data-k="live">{fmt_pct(cur_pct)}</b>'
                + (f" ({'up' if live_delta > 0 else 'down'} {abs(live_delta):.1f} points from the assessment)" if abs(live_delta) > 1e-9 else " (same as assessed)")
                + "</p></div>", unsafe_allow_html=True)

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
    e1, e2, _ = st.columns([1, 1.4, 1.6])
    e1.button("Undo all edits", on_click=reset_edits, width="stretch")
    e2.download_button("Download edited assessment (CSV)", data=base_df.to_csv(index=False).encode("utf-8"),
                       file_name="updated_nist_assessment.csv", mime="text/csv", width="stretch")

    # ---------------------------------------------------------------- Priority gaps
    critical = simulated_df[simulated_df["Rating"] <= 1].sort_values("Rating", kind="stable")
    h2("Priority gaps", f"{len(critical)} control{'s' if len(critical) != 1 else ''} rated 0 or 1, lowest first. "
                        "Select one to see the evidence and the recommended zero-cost fix." if len(critical) else None)
    if critical.empty:
        st.success("Every control is now rated 2 or higher. No critical gaps remain.")
    else:
        rows = []
        for _, r in critical.iterrows():
            fix = r.get("Recommended Zero-Cost Fix", "")
            fix_html = f"<h4>Recommended zero-cost fix</h4><p>{esc(fix)}</p>" if isinstance(fix, str) and fix.strip() else ""
            rows.append(
                f"""<details class="ak-gap"{' open' if r['Rating'] == 0 else ''}><summary>
<span class="ak-badge" style="background:{RED if r['Rating'] == 0 else '#D9663F'}" aria-label="Rating {r['Rating']}">{r['Rating']}</span>
<span class="id">{esc(r['Subcategory ID'])}</span><span class="ttl">{esc(r['Subcategory Description'])}</span>
<span class="fn">{esc(r['Function'])}</span><span class="chev" aria-hidden="true">›</span></summary>
<div class="body"><h4>Evidence</h4><p>{esc(r['Evidence & Notes'])}</p>{fix_html}</div></details>""")
        st.markdown(f'<div class="ak">{"".join(rows)}</div>', unsafe_allow_html=True)

    st.markdown('<div class="ak ak-foot">Ratings: 0 not implemented, 1 partially implemented, 2 largely implemented '
                '(documented), 3 fully implemented. Posture = points earned ÷ (controls × 3).</div>', unsafe_allow_html=True)
    render_uploader()

except Exception as e:
    st.markdown('<div class="ak ak-head"><div><h1>Upload the assessment workbook to begin</h1>'
                '<p class="sub">Add nist_assessment.xlsx to the app\'s GitHub folder, or upload it below.</p></div></div>',
                unsafe_allow_html=True)
    st.info("The workbook needs a sheet named Assessment with the columns Function, Subcategory ID, "
            "Subcategory Description, Rating and Evidence & Notes (or Evidence & Justification).")
    with st.expander("Technical details"):
        st.code(f"{type(e).__name__}: {e}")
    render_uploader()
