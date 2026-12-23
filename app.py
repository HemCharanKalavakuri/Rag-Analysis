import os
import re
from html import escape
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from analysis import generate, read_table, retrieve
from workflow import answer, clean, profile

st.set_page_config(page_title="Excel AI | Workspace", page_icon=":material/insights:", layout="wide")
load_dotenv(Path(__file__).with_name(".env"), encoding="utf-8-sig")
st.markdown("""<style>
.stApp {background:#f6f8fc;color:#142b46}
.block-container {max-width:1250px;padding-top:3.7rem;padding-bottom:5rem}
[data-testid=stSidebar]{background:white;border-right:1px solid #e3e9f1}
[data-testid=stMetric],[data-testid=stVerticalBlockBorderWrapper],[data-testid=stChatMessage]{
 background:white;border:1px solid #e1e8f0;border-radius:16px;padding:16px;box-shadow:0 3px 9px #16345004}
[data-testid=stMetricValue]{color:#123a55;font-weight:650}
[data-testid=stChatMessage]:has([data-testid=stChatMessageAvatarUser]){background:#e6f5f2}
h1,h2,h3 {letter-spacing:-.035em;color:#102d49}
.stButton button,.stDownloadButton button{border-radius:10px;font-weight:600}
.hero{background:linear-gradient(110deg,#102c49,#165469 75%,#08766d);border-radius:19px;
 padding:30px 34px;margin-bottom:10px;color:white}
.hero strong{font-size:clamp(25px,3vw,38px);letter-spacing:-1px;display:block;margin:8px 0}
.hero small,.step{color:#85ead8;font-size:12px;font-weight:700;letter-spacing:2px}
.hero p{color:#dcecf5;margin:0}.step{color:#08766d}
.filebar{border-left:4px solid #0d9488;background:#e5f6f2;padding:10px 16px;border-radius:10px;overflow-wrap:anywhere;color:#14534f;font-size:15px}
.filebar b{color:#10324b;margin-right:12px}
[data-testid=stMetric]{border-top:3px solid #81c8c1;padding:12px 16px}
[data-testid=stMetricValue]{font-size:1.65rem}
[data-testid=stSidebar] button p{text-align:left}
</style>""", unsafe_allow_html=True)

pages = ["Upload Data", "EDA & Cleaning", "AI Chat", "Explore Charts", "Inspect Data"]
icons = ["upload_file", "cleaning_services", "forum", "monitoring", "table_view"]
s = st.session_state
s.setdefault("page", 0)
s.setdefault("revision", 0)


def go(page):
    s.page = page


def activate(df, notes=None):
    s.table = df.copy()
    s.notes = notes or []
    s.history = []
    s.revision += 1
    s.chart = {}


def load(file, name):
    try:
        table = read_table(file, name)
    except Exception:
        st.error("Unable to open this file. Check the first sheet, headers and UTF-8 encoding for CSV.")
        return
    s.original = table
    s.filename = name
    activate(table)
    go(1)
    st.rerun()


def metrics(df):
    for box, label, value in zip(st.columns(4), ["Rows", "Columns", "Missing cells", "Duplicate rows"],
                                 [len(df), len(df.columns), df.isna().sum().sum(), df.duplicated().sum()]):
        box.metric(label, f"{value:,}")


def preview(df):
    st.dataframe(df.head(100), width="stretch")
    st.caption("First 100 records at most · Record numbers follow the original table, starting at 2.")


def export(df):
    st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8-sig"),
                       "analysis.csv", "text/csv", icon=":material/download:")


def reset():
    for k in ("table","original","history","notes","filename","chart"):
        s.pop(k,None)
    s.revision += 1
    go(0)


def recommend(table):
    dates = list(table.select_dtypes(include="datetime"))
    labels = [c for c in table.select_dtypes(exclude=["number","datetime"])
              if 1 < table[c].nunique() <= 30 and not c.lower().endswith("id")]
    measures = [c for c in table.select_dtypes(include="number") if not c.lower().endswith("id")]
    target = next((c for c in measures if c.lower() in ("total sales","sales","attendance rate","average")),None)
    y = target or next(iter(measures),None)
    x = next(iter(labels or dates or list(table.columns)))
    agg = "Count" if not y else ("Sum" if any(t in y.lower() for t in ("sales","units","amount","revenue","days")) else "Mean")
    return {"Chart":"Line" if x in dates and y else "Bar","Category / X":x,"Calculation":agg,"Measure":y}


def filter_view(table):
    st.caption("Filters affect charts, preview and export only. Chat uses the full active table.")
    with st.container(border=True):
        left, right = st.columns(2)
        term = left.text_input("Search all columns",placeholder="Type a name, ID or value",key=f"query{rev}").strip()
        categories = [c for c in table if 1 < table[c].nunique() <= 100 and table[c].nunique()<len(table) and not pd.api.types.is_numeric_dtype(table[c])]
        field = right.segmented_control("Filter column",categories,key=f"field{rev}") if categories else None
        if field is not None:
            values=st.multiselect("Include values",sorted(table[field].dropna().astype(str).unique()),key=f"values{rev}{field}")
            if values:
                table=table[table[field].astype(str).isin(values)]
        if term:
            mask=table.astype("string").apply(lambda c:c.str.contains(term,case=False,regex=False,na=False))
            table=table[mask.any(axis=1)]
        st.caption(f"Showing {len(table):,} of {len(s.table):,} records")
    return table


ready = "table" in s
with st.sidebar:
    st.markdown("## :primary[:material/insights:] Excel AI")
    st.caption("ANALYSIS WORKSPACE")
    for i, label in enumerate(pages):
        st.button(label, icon=f":material/{icons[i]}:", width="stretch", key=f"nav{i}",
                  type="primary" if i == s.page else "tertiary", on_click=go, args=(i,))
    st.divider()
    st.caption("ACTIVE DATASET")
    if ready:
        st.text(s.filename)
        st.caption(f"{len(s.table):,} rows · {len(s.table.columns)} columns")
        st.badge("Cleaned copy" if s.notes else "Original", color="green")
    else:
        st.caption("No file selected")
    st.divider()
    st.caption("Session only · Refreshing the browser clears your workspace.")

if ready:
    label, switch, clear = st.columns([5,1.35,1.15],vertical_alignment="center")
    label.markdown(f'<div class="filebar"><b>{escape(s.filename)}</b> {len(s.table):,} rows · {"Cleaned" if s.notes else "Original"}</div>',unsafe_allow_html=True)
    switch.button("Switch file",on_click=go,args=(0,),width="stretch")
    clear.button("Reset",on_click=reset,width="stretch",help="Clear this session and its chat. Your files stay on disk.")
if s.page == 0:
    st.markdown("""<div class="hero"><small>01 &nbsp; / &nbsp; UPLOAD DATA</small>
    <strong>Explore your spreadsheet</strong>
    <p>Check data quality, ask questions and compare results in interactive charts.</p></div>""",
                unsafe_allow_html=True)
    left, right = st.columns([1.65, 1])
    with left.container(border=True):
        st.subheader("Import a file")
        st.caption("CSV or Excel · 5 MB maximum · First worksheet only")
        file = st.file_uploader("Select a spreadsheet", type=["csv", "xlsx"], label_visibility="collapsed",key=f"upload{s.revision}")
        if ready:
            st.caption("Opening another file replaces the current session and chat.")
        if st.button("Open dataset", type="primary", disabled=file is None, icon=":material/arrow_forward:"):
            load(file, file.name)
    with right.container(border=True):
        st.subheader("Try a sample")
        st.write("Explore electronics sales across four cities with a fictional dataset.")
        st.caption("10 records · 5 columns · 1 missing value")
        if st.button("Use sample data", icon=":material/play_circle:"):
            load(Path(__file__).with_name("sample.csv"), "sample.csv")
    if ready:
        st.button("Continue with active data", on_click=go, args=(1,))
    st.stop()

st.markdown(f'<div class="step">EXCEL AI &nbsp; / &nbsp; 0{s.page+1}</div>', unsafe_allow_html=True)
st.title(pages[s.page])
if not ready:
    st.info("Open a spreadsheet or try the sample to begin.")
    st.button("Choose data", on_click=go, args=(0,), type="primary")
    st.stop()

df = s.table
rev = s.revision
suggested = recommend(df)
if s.page == 1:
    st.caption("Review the active table. Preview changes before applying them to a separate copy.")
    metrics(df)
    completeness = 1 - df.isna().sum().sum()/df.size
    st.progress(float(completeness),text=f"{completeness:.1%} of cells filled")
    a,b,c=st.columns(3)
    a.button("Ask about this data",on_click=go,args=(2,),width="stretch")
    b.button("View recommended chart",on_click=go,args=(3,),width="stretch")
    c.button("Search records",on_click=go,args=(4,),width="stretch")
    with st.container(border=True):
        st.subheader("Column health")
        st.dataframe(profile(df), width="stretch", column_config={
            "Missing %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%")})
        with st.expander("Summary statistics"):
            st.dataframe(df.describe(include="all").T.astype(str), width="stretch")
    if s.notes:
        with st.expander("Applied changes", expanded=True):
            for note in s.notes:
                st.text(note)
            export(df)
            st.button("Restore original", on_click=activate, args=(s.original,))
    with st.container(border=True):
        st.subheader("Prepare a clean copy")
        st.caption("Each preview starts from the original. Applying or restoring clears chat history.")
        a,b = st.columns(2)
        trim = a.checkbox("Trim whitespace and treat blank text as missing", key=f"trim{rev}")
        unique = a.checkbox("Remove duplicate rows after cleaning", key=f"dup{rev}")
        numbers = b.multiselect("Convert to numbers", list(s.original.columns),
                                help="Invalid values become missing. Avoid converting identifiers.", key=f"num{rev}")
        missing = b.selectbox("Missing values", ["Keep", "Fill numeric gaps with median",
                                                "Remove incomplete rows"], key=f"miss{rev}")
        candidate, notes = clean(s.original, trim, numbers, missing, unique)
        for note in notes:
            st.text(note)
        preview(candidate)
        if candidate.empty:
            st.warning("No rows remain. Change the cleaning options.")
        st.button("Apply clean copy", disabled=candidate.empty or not (trim or unique or numbers or missing != "Keep"),
                  on_click=activate, args=(candidate,notes), icon=":material/check:")
    st.button("Continue to AI Chat", type="primary", on_click=go, args=(2,), icon=":material/arrow_forward:")

elif s.page == 2:
    key = bool(os.getenv("GEMINI_API_KEY"))
    cloud = False
    if key:
        cloud = st.checkbox("Use Gemini for searches · send each question and up to five matching rows to Google",
                            key=f"cloud{rev}")
    else:
        st.badge("Local analysis · No language model connected", color="blue")
    if key:
        st.badge("Gemini enabled for searches" if cloud else "Local calculations · Gemini available",color="green" if cloud else "blue")
    st.caption("Calculations use all relevant records. Search uses TF-IDF. Each question stands alone.")
    num = list(df.select_dtypes(include="number"))
    with st.chat_message("assistant"):
        st.write("Ask me to summarize this file, count unique values, compare groups or find a record.")
    ideas = ["Summarize this dataset"]
    entity = next((c for c in df if c.lower().endswith(" id")),None)
    if entity:
        ideas.append(f"How many unique {entity} values are there?")
    if num:
        measure = suggested["Measure"] or num[0]
        ideas.append(f"Average {measure}" if measure.lower()!="average" else f"Highest {num[0]}")
    ideas.append("Missing values")
    clicked = None
    for col,idea in zip(st.columns(3), ideas[:3]):
        if col.button(idea, width="stretch"):
            clicked=idea
    if s.history and st.button("Clear conversation"):
        s.history = []
        st.rerun()
    question = st.chat_input("Ask about your data", max_chars=500) or clicked
    if question and question.strip():
        identifiers = re.findall(r"\b(?:STU|EMP|TXN)\d{4,}\b",question.upper())
        absent = [code for code in identifiers if not any(df[c].astype(str).str.strip().str.upper().eq(code).any() for c in df)]
        if absent:
            result = f"I couldn't find {absent[0]} in {s.filename}. Check the ID or use Switch file to open the correct dataset."
            sources,mode = df.iloc[:0],"Local ID check"
        else:
            result, sources, mode = answer(df, question)
        if cloud and mode == "Local clarification":
            sources = retrieve(df,question)
        if cloud and mode.startswith(("Local search","Local clarification")) and not sources.empty:
            try:
                with st.spinner("Checking matching records…"):
                    result = generate(question, sources)
                mode = "Gemini generated · verify against sources"
            except Exception:
                mode = "Gemini unavailable · local keyword search"
        s.history.append((question,result,sources,mode))
    for question,result,sources,mode in s.history:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.caption(mode)
            st.text(result)
            if not sources.empty:
                with st.expander("Source rows · up to five shown"):
                    st.dataframe(sources, width="stretch")

elif s.page == 3:
    st.text(f"Recommended · {suggested['Chart']} chart · {suggested['Calculation']} {suggested['Measure'] or 'of records'} by {suggested['Category / X']}")
    with st.expander("Search and filter chart data"):
        df=filter_view(df)
    if df.empty:
        st.info("No matching records. Clear the search or choose another value.")
        st.stop()
    numeric = list(df.select_dtypes(include="number"))
    with st.container(border=True):
        def choose(box, name, options):
            default = s.chart.get(name,suggested.get(name))
            value = box.selectbox(name, options, index=options.index(default) if default in options else 0,
                                  key=f"{name}{rev}")
            s.chart[name] = value
            return value
        a,b,c,d = st.columns(4)
        kind = choose(a,"Chart",["Bar","Line","Scatter"] if numeric else ["Bar","Line"])
        x = choose(b,"Category / X",list(df.columns))
        agg = choose(c,"Calculation",["Individual"] if kind=="Scatter" else (["Sum","Mean","Count"] if numeric else ["Count"]))
        if agg != "Count":
            y = choose(d,"Measure",numeric)
        if kind == "Scatter":
            fig = px.scatter(df,x=x,y=y,hover_name=df.index.astype(str))
        else:
            groups = df.groupby(x,dropna=False)
            if agg == "Count":
                values = groups.size()
            else:
                values = groups[y].mean() if agg=="Mean" else groups[y].sum(min_count=1)
            fig = (px.bar if kind=="Bar" else px.line)(x=values.index.astype(str),y=values.values,
                    labels={"x":x,"y":"Rows" if agg=="Count" else f"{agg} of {y}"})
        fig.update_traces(marker_color="#08766d")
        if kind=="Line":
            fig.update_traces(line_color="#08766d",mode="lines+markers")
        fig.update_layout(height=405,margin=dict(t=20,b=25,l=15,r=15),plot_bgcolor="white")
        st.plotly_chart(fig, width="stretch", theme=None)
        st.caption("Hover for values · Drag to zoom · Double-click to reset")

    with st.expander("Preview and download chart data"):
        preview(df)
        export(df)
else:
    metrics(df)
    active, stats, original = st.tabs(["Active data", "Column summary", "Original data"])
    with active:
        view=filter_view(df)
        if view.empty:
            st.info("No matches. Try another keyword or clear the filter.")
        else:
            preview(view)
            export(view)
    with stats:
        st.dataframe(profile(df), width="stretch")
        st.dataframe(df.describe(include="all").T.astype(str), width="stretch")
    with original:
        preview(s.original)

