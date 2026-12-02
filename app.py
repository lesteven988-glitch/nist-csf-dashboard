import streamlit as st
import pandas as pd
import altair as alt

# Page Configuration
st.set_page_config(page_title="NIST CSF 2.0 Assessment Tool", layout="wide")

st.title("🛡️ Student Org NIST CSF 2.0 Risk Dashboard")
st.subheader("Interactive Governance, Risk & Remediation Simulator")

REQUIRED = ["Function", "Subcategory ID", "Subcategory Description", "Rating", "Evidence & Notes"]
FUNCTION_ORDER = ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]

# 1. File Uploader or Default Load
st.sidebar.header("📂 1. Data Source")
uploaded_file = st.sidebar.file_uploader("Upload your completed Excel (.xlsx)", type=["xlsx"])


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
def load_default_data():
    return pd.read_excel("nist_assessment.xlsx", sheet_name="Assessment"), read_org_name("nist_assessment.xlsx")


try:
    if uploaded_file is not None:
        raw_in = pd.read_excel(uploaded_file, sheet_name="Assessment")
        uploaded_file.seek(0)
        org_name = read_org_name(uploaded_file)
    else:
        raw_in, org_name = load_default_data()

    missing = [c for c in ["Function", "Subcategory ID", "Subcategory Description"] if c not in raw_in.columns]
    if missing:
        raise ValueError(f"Missing column(s) in the Assessment tab: {', '.join(missing)}")

    raw_df, unrated = clean_assessment(raw_in)
    if org_name:
        st.caption(f"🏛️ Target Organization: **{org_name}**")
    if unrated:
        st.warning(f"{unrated} control(s) have no rating yet and are excluded from the scores.")
    if raw_df.empty:
        raise ValueError("No rated controls found in the Assessment tab.")

    # Apply any edits made in the Live Editable Table so they flow through the whole dashboard.
    # Streamlit keeps the editor's changes in session_state as {row position: {column: new value}}.
    # The key carries a version number: "Undo All Edits" bumps it, which gives the table a fresh
    # widget so it redraws from the original ratings (clearing session state alone leaves the old numbers on screen).
    st.session_state.setdefault("editor_version", 0)
    EDITOR_KEY = f"assessment_editor_{st.session_state.editor_version}"
    base_df = raw_df.copy()
    edited_rows = st.session_state.get(EDITOR_KEY, {}).get("edited_rows", {})
    for pos, changes in edited_rows.items():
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

    # 2. Interactive "What-If" Remediation Simulator in Sidebar
    st.sidebar.markdown("---")
    st.sidebar.header("🎛️ 2. Remediation Simulator")
    st.sidebar.caption("Toggle controls below to simulate how fixing gaps improves overall maturity:")

    simulated_df = base_df.copy()
    low_controls = simulated_df[simulated_df["Rating"] < 3]

    for idx, row in low_controls.iterrows():
        label = f"Remediate {row['Subcategory ID']} (Current: {row['Rating']})"
        if st.sidebar.checkbox(label, key=f"sim_{idx}"):
            simulated_df.at[idx, "Rating"] = 3
            simulated_df.at[idx, "Evidence & Notes"] = "✅ [SIMULATED FIX] Control upgraded to Level 3."

    def reset_simulator():
        for k in list(st.session_state.keys()):
            if str(k).startswith("sim_"):
                st.session_state[k] = False

    st.sidebar.button("Reset Simulator", on_click=reset_simulator, width="stretch")

    # 3. Filter Controls
    st.sidebar.markdown("---")
    st.sidebar.header("🔍 3. Filter View")
    present = [f for f in FUNCTION_ORDER if f in simulated_df["Function"].unique()]
    present += [f for f in simulated_df["Function"].unique() if f not in present]
    selected_function = st.sidebar.multiselect(
        "Filter by NIST Function:",
        options=present,
        default=present
    )

    filtered_df = simulated_df[simulated_df["Function"].isin(selected_function)]

    # 4. Overall Maturity Metrics with Deltas
    orig_avg = raw_df["Rating"].mean()
    sim_avg = simulated_df["Rating"].mean()
    delta_avg = sim_avg - orig_avg

    orig_pct = (raw_df["Rating"].sum() / (len(raw_df) * 3)) * 100
    sim_pct = (simulated_df["Rating"].sum() / (len(simulated_df) * 3)) * 100
    delta_pct = sim_pct - orig_pct

    # Always reserve this slot so the page layout (and the selected tab) stays put after an edit
    # Always render this line so the page layout (and the selected tab) stays put after an edit
    st.caption(f"✏️ Live edits applied: {n_edits} rating change(s) from the editor tab. Deltas compare against the original workbook."
               if n_edits else "✏️ No live edits yet. Change ratings in the Live Editable Table tab to see the scores update.")
    col1, col2, col3 = st.columns(3)
    col1.metric("Controls Evaluated", len(simulated_df))
    col2.metric(
        "Average Maturity Score (0-3)",
        f"{sim_avg:.2f}",
        delta=f"{delta_avg:+.2f}" if delta_avg != 0 else None
    )
    col3.metric(
        "Overall Security Posture",
        f"{sim_pct:.1f}%",
        delta=f"{delta_pct:+.1f}%" if delta_pct != 0 else None
    )

    st.markdown("---")

    # 5. Interactive Tabs for Clean Presentation
    tab1, tab2, tab3 = st.tabs(["📊 Function Chart & Heatmap", "📝 Live Editable Table", "🚨 Priority Action Items"])

    with tab1:
        st.subheader("Maturity Score by NIST Function")
        func_scores = (filtered_df.groupby("Function")["Rating"].mean()
                       .reindex([f for f in present if f in selected_function]).reset_index())
        func_scores["Status"] = pd.cut(func_scores["Rating"], bins=[-0.01, 1.2, 2.2, 3.0],
                                       labels=["Red (0.0-1.2)", "Yellow (1.3-2.2)", "Green (2.3-3.0)"]).astype(str)
        order = func_scores["Function"].tolist()
        bars = alt.Chart(func_scores).mark_bar(color="#2e7bcf", size=60).encode(
            x=alt.X("Function:N", sort=order, axis=alt.Axis(labelAngle=0, title=None)),
            y=alt.Y("Rating:Q", scale=alt.Scale(domain=[0, 3]), title="Average Maturity (0-3)"),
            color=alt.Color("Status:N", title="Heatmap Band",
                            scale=alt.Scale(domain=["Red (0.0-1.2)", "Yellow (1.3-2.2)", "Green (2.3-3.0)"],
                                            range=["#e06666", "#f1c232", "#6aa84f"])),
            tooltip=["Function", alt.Tooltip("Rating:Q", format=".2f"), "Status"],
        )
        labels = alt.Chart(func_scores).mark_text(dy=-10, fontSize=14, fontWeight="bold").encode(
            x=alt.X("Function:N", sort=order), y="Rating:Q", text=alt.Text("Rating:Q", format=".2f"))
        st.altair_chart((bars + labels).properties(height=360), width="stretch")
        st.caption("Scale: 0 = Not Implemented · 1 = Partial · 2 = Largely · 3 = Fully Implemented")

        st.subheader("Detailed Control Assessment")
        def highlight_scores(val):
            if val == 0:
                return 'background-color: #ff9999; color: black;'
            elif val == 1:
                return 'background-color: #ffcc99; color: black;'
            elif val == 2:
                return 'background-color: #ffff99; color: black;'
            elif val == 3:
                return 'background-color: #99ff99; color: black;'
            return ''

        st.dataframe(
            filtered_df.style.map(highlight_scores, subset=["Rating"]),
            width="stretch",
            hide_index=True
        )

    with tab2:
        st.subheader("Interactive Assessment Editor")
        st.info("Edit any rating (0-3) or evidence note below. Changes update the metrics, the bar chart, "
                "the simulator and the priority list immediately.")

        def reset_edits():
            st.session_state.pop(EDITOR_KEY, None)
            st.session_state.editor_version += 1

        edited_df = st.data_editor(
            raw_df,
            key=EDITOR_KEY,
            column_config={
                "Rating": st.column_config.NumberColumn(
                    "Rating (0-3)",
                    min_value=0,
                    max_value=3,
                    step=1,
                    required=True,
                ),
                "Evidence & Notes": st.column_config.TextColumn("Evidence & Notes", width="large"),
            },
            disabled=["Function", "Subcategory ID", "Subcategory Description"],
            width="stretch",
            num_rows="fixed",
            hide_index=True
        )
        c1, c2 = st.columns(2)
        c1.button("↩️ Undo All Edits", on_click=reset_edits, width="stretch")
        # Download updated CSV (live edits included; simulated fixes are not saved)
        csv = base_df.to_csv(index=False).encode('utf-8')
        c2.download_button(
            label="📥 Download Updated Assessment (CSV)",
            data=csv,
            file_name="updated_nist_assessment.csv",
            mime="text/csv",
            width="stretch"
        )

    with tab3:
        st.subheader("Critical & High-Risk Gaps (Rated 0 or 1)")
        critical_gaps = simulated_df[simulated_df["Rating"] <= 1].sort_values("Rating", kind="stable")

        if not critical_gaps.empty:
            for idx, row in critical_gaps.iterrows():
                icon = "🔴" if row["Rating"] == 0 else "🟠"
                with st.expander(f"{icon} [{row['Subcategory ID']}] {row['Subcategory Description']} — Rating: {row['Rating']}", expanded=row["Rating"] == 0):
                    st.write(f"**Audit Evidence:** {row['Evidence & Notes']}")
                    fix = row.get("Recommended Zero-Cost Fix", "")
                    if isinstance(fix, str) and fix.strip():
                        st.write(f"**Recommended Zero-Cost Fix:** {fix}")
        else:
            st.success("🎉 All critical gaps have been remediated! Every control is rated 2 or higher.")

except Exception as e:
    st.warning("👋 Welcome! Please upload your completed `nist_assessment.xlsx` file using the sidebar on the left (or ensure it is in the app folder).")
    st.info("Expected Excel sheet name: `Assessment` | Expected columns: `Function`, `Subcategory ID`, `Subcategory Description`, `Rating`, `Evidence & Notes` (or `Evidence & Justification`)")
    with st.expander("Technical details (for troubleshooting)"):
        st.code(f"{type(e).__name__}: {e}")
