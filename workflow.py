"""Pure functions used by the dashboard and its tests."""
import re
import pandas as pd
from analysis import local_answer, retrieve


def profile(df):
    missing = df.isna().sum()
    return pd.DataFrame({"Type": df.dtypes.astype(str), "Missing": missing,
                         "Missing %": (missing * 100 / len(df)).round(1),
                         "Distinct": df.nunique()})


def clean(original, trim=False, numbers=(), missing="Keep", unique=False):
    df = original.copy()
    report = []
    if trim:
        for col in df.select_dtypes(include=["object", "string"]):
            before = df[col]
            after = before.map(lambda v: (v.strip() or None) if isinstance(v, str) else v)
            changed = (~(before.eq(after) | (before.isna() & after.isna()))).sum()
            report.append(f"{col} · {changed} cells trimmed or cleared")
            df[col] = after
    for col in numbers:
        values = pd.to_numeric(df[col], errors="coerce")
        invalid = (df[col].notna() & values.isna()).sum()
        report.append(f"{col} · converted to numeric, {invalid} invalid entries set to missing")
        df[col] = values
    if missing == "Remove incomplete rows":
        before = len(df)
        df = df.dropna()
        report.append(f"{before - len(df)} incomplete rows removed")
    if missing == "Fill numeric gaps with median":
        for col in df.select_dtypes(include="number"):
            n = df[col].isna().sum()
            if n and df[col].notna().any():
                median = df[col].median()
                df[col] = df[col].fillna(median)
                report.append(f"{col} · filled {n} gaps with {median:g}")
    if unique:
        before = len(df)
        df = df.drop_duplicates()
        report.append(f"{before - len(df)} duplicate rows removed, first occurrence kept")
    report.append(f"{len(df):,} rows retained · {df.isna().sum().sum():,} missing cells remain")
    return df, report



# Translate a question into column names, filters and a single Pandas operation.
def normalize(text):
    words = re.findall(r"\w+(?:\.\d+)?", str(text).lower().replace("_"," "))
    return " ".join(w[:-1] if len(w)>3 and w.endswith("s") and not w.endswith(("ss","us","ics","this","across","has")) else w for w in words)


def aliases(col):
    name = normalize(col)
    terms = {name}
    if name.endswith(" id"):
        terms.add(name[:-3])
    if name.startswith("total "):
        terms.add(name[6:])
    synonyms = {
        "employee id":["staff","worker","people","personnel"],
        "student id":["learner","pupil"],
        "transaction id":["order","purchase"],
        "working day":["work day","workday","scheduled day","days of work"],
        "absent day":["absence","days absent","absenteeism"],
        "present day":["days present","days attended"],
        "attendance rate":["attendance","attendance percentage"],
        "department":["dept"], "mathematics":["math","maths"],
        "average":["average mark","average score"],
        "total":["total score","total mark"], "unit":["quantity","units sold"],
        "total sale":["revenue","sales amount"], "sale":["revenue"]}
    terms.update(normalize(t) for t in synonyms.get(name,[]))
    return terms - {""}


def answer(df, question):
    q = normalize(question.replace(">=", " at least ").replace("<=", " at most ").replace(">", " above ").replace("<", " below "))
    q = re.sub(r"^(?:please )?(?:can you |could you |would you )?(?:please )?(?:tell me |show me |give me )?", "", q)
    q = q.replace("what s ","what is ").replace("in the excel file","in the file")
    data = df
    empty = df.iloc[:0]
    def clarify():
        return ("I couldn't identify a reliable calculation for that question. "
                "Try one measure and an exact category, or ask for a summary. "
                "Available columns: " + ", ".join(df.columns[:15]), empty, "Local clarification")

    def result(text, evidence=None):
        rows = data if evidence is None else evidence
        return text, rows.head(5), f"Local calculation · {len(data):,} rows in scope"

    if re.fullmatch(r"(?:please )?(?:give me |show me |provide |what is in |tell me about )?(?:a |this |the )?(?:brief )?(?:summary|summarize|summarise|overview|describe|data summary)(?: of)?(?: this| the| my)?(?: file| dataset| data| spreadsheet| table)?",q) or q in ("what is in this file","what column are there","list column"):
        return result(f"This table has {len(df):,} rows and {len(df.columns)} columns. "
                      f"I found {df.isna().sum().sum():,} missing cells and {df.duplicated().sum():,} duplicate rows.\n"
                      + "Columns: " + ", ".join(df.columns))
    if q in ("missing value","how many missing value are there","missing cell","how many missing value"):
        return result(f"There are {df.isna().sum().sum():,} missing cells.",df[df.isna().any(axis=1)])

    # Prefer long phrases such as 'working days' to individual words.
    def contains(term, text):
        return f" {term} " in f" {text} "
    def remove(term, text):
        return (" "+text+" ").replace(" "+term+" "," ").strip()

    pattern = r"\b(top|bottom|highest|lowest|largest|smallest|most|least|best|worst|maximum|minimum|max|min)\b(?: (\d+))?"
    rank = re.search(pattern,q)
    counting = bool(re.search(r"\b(how many|number of|count|unique|distinct|different)\b",q))
    avg = bool(re.search(r"\b(average|avg|mean)\b",q))
    total = bool(re.search(r"\b(sum|total|combined|altogether|how much)\b",q))
    if re.search(r"\b(why|predict|forecast|not|except|excluding|without|or|versus|compare|between)\b",q):
        return clarify()
    remaining = q
    fields = []
    terms = sorted(((t,c) for c in df for t in aliases(c)),key=lambda pair:-len(pair[0]))
    for term,col in terms:
        if contains(term,remaining):
            if term in ("average","total") and len(q.split())>1 and any(
                    other!=col and contains(t,q) for t,other in terms if t not in ("average","total") and pd.api.types.is_numeric_dtype(df[other])):
                continue
            if term == "average" and contains("attendance", q):
                continue
            if col not in fields:
                fields.append(col)
            remaining=remove(term,remaining)
    numeric = [c for c in fields if pd.api.types.is_numeric_dtype(df[c]) and not normalize(c).endswith(" id")]
    categories = [c for c in fields if c not in numeric]
    filters=[]
    # Restrict categorical matches to literal values that appear in this question.
    matches=[]
    for c in df:
        if pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_datetime64_any_dtype(df[c]):
            continue
        for value in df[c].dropna().unique():
            label = normalize(value)
            if label and contains(label,remaining) and not (label.isdigit() and rank):
                matches.append((label,c,value))
    for label,c,value in sorted(matches,key=lambda x:-len(x[0])):
        if not contains(label,remaining):
            continue
        if sum(item[0]==label for item in matches)>1:
            return clarify()
        data=data[data[c]==value]
        filters.append(f"{c} = {value}")
        remaining=remove(label,remaining)
        if c in categories:
            categories.remove(c)
    threshold = re.search(r"\b(at least|at most|more than|less than|above|below|over|under|greater than|higher than|lower than) (\d+(?:\.\d+)?)\b",remaining)
    if threshold:
        if len(numeric)!=1:
            return clarify()
        col=numeric.pop()
        op,value=threshold.groups()
        number=float(value)
        values=data[col]
        mask = values.ge(number) if op=="at least" else values.le(number) if op=="at most" else values.gt(number) if op in ("above","over","more than","greater than","higher than") else values.lt(number)
        data=data[mask]
        filters.append(f"{col} {op} {value}")
        remaining=remove(threshold[0],remaining)
    scope = (" ("+", ".join(filters)+")") if filters else ""
    if data.empty:
        return result("No rows match"+scope+".")
    if rank and rank[2] and int(rank[2])==0:
        return clarify()
    if rank:
        remaining=re.sub(pattern," ",remaining)
    filler = """what are is the a an of in on at for from by per each grouped group across broken down according to
    show give tell me please can could you find list calculate get display report do we have there here this that my
    file table dataset data spreadsheet sheet workbook uploaded active current all overall entire out recorded how many
    number count unique distinct different total sum combined altogether much average avg mean row record entry entrie
    which who ha has had with having and value work working belong belonging scored score mark where equal to only
    rank ranked highest lowest based sorted id ids""".split()
    unknown = [w for w in remaining.split() if w not in filler]
    if not (rank or counting or total or avg or threshold) and not contains("row",q) and not contains("record",q):
        if filters and not unknown and len(filters)==1 and len(data)>1:
            return result(f"I found {len(data):,} matching records{scope}. The first matches are shown below.",data)
        hits=retrieve(df,question)
        if hits.empty or (unknown and q.startswith(("what ","which ","how ","who "))):
            return clarify()
        return local_answer(df,question,hits),hits,"Local search · closest keyword matches"
    if unknown or len(numeric)>1 or (avg and total and "total sale" not in q and "total mark" not in q):
        return clarify()
    if counting and not numeric and not categories and not filters and not re.search(r"\b(row|record|entrie)\b",q):
        return clarify()
    if not numeric and (avg or rank) and not counting and not re.search(r"\b(most|least)\b",q):
        return clarify()
    if not numeric and not categories and not counting and not re.search(r"\b(row|record|entrie)\b",q):
        return clarify()
    metric=numeric[0] if numeric else None
    group=None
    if rank or re.search(r"\b(by|each|per|across|grouped)\b",q):
        for c in categories:
            if any(re.search(r"\b(?:by|each|per|across) (?:the )?"+re.escape(t)+r"\b",q) for t in aliases(c)):
                group=c
                break
        if not group and categories:
            group=next((c for c in categories if not normalize(c).endswith(" id")),categories[0])
        if group:
            categories.remove(group)
    if len(categories)>1 or (metric and any(not normalize(c).endswith(" id") for c in categories)):
        return clarify()
    entity=categories[0] if categories else None
    if metric is None and not group:
        if entity:
            count=data[entity].nunique()
            label=normalize(entity).removesuffix(" id")
            plural=label+"s" if count!=1 else label
            return result(f"I found {count:,} unique {plural}{scope} using the {entity} column.",data.dropna(subset=[entity]).drop_duplicates(entity))
        return result(f"I found {len(data):,} rows{scope}.")
    low=rank and rank[1] in ("bottom","lowest","smallest","least","minimum","min","worst")
    op="mean" if avg and normalize(metric or "")!="average" else "sum"
    if metric and group and not total and ("rate" in normalize(metric) or normalize(metric) in ("average","attendance")):
        op="mean"
    if metric and counting and not total and not rank and not avg:
        op="nunique" if re.search(r"\b(unique|different|distinct)\b",q) else "count"
    if metric and not data[metric].notna().any():
        return result(f"{metric} has no usable numbers.")
    if group:
        groups=data.groupby(group,dropna=False)
        if metric:
            series=groups[metric].sum(min_count=1) if op=="sum" else groups[metric].agg(op)
            title=f"{op.title()} of {metric}"
        elif entity:
            series=groups[entity].nunique()
            title=f"Distinct {entity} count"
        else:
            series=groups.size()
            title="Row count"
        series=series.dropna().sort_values(ascending=bool(low))
        limit=min(int(rank[2] or (5 if rank[1] in ("top","bottom") else 1)),50) if rank else 50
        if rank and not rank[2] and rank[1] not in ("top","bottom"):
            series=series[series==series.iloc[0]]
        shown=series.head(limit)
        lines=[f"{name}: {value:,.2f}" for name,value in shown.items()]
        note=f" Showing {len(shown)} of {len(series)} groups." if len(shown)<len(series) else ""
        return result(f"{title} by {group}{scope}.{note}\n"+"\n".join(lines),data[data[group].isin(shown.index)])
    if rank:
        op="min" if low else "max"
        if rank[1] in ("top","bottom") or rank[2]:
            ranked=data.dropna(subset=[metric]).sort_values(metric,ascending=bool(low)).head(min(50,int(rank[2] or 5)))
            return result(f"Here are {len(ranked)} records ranked by {metric}{scope}.\n"+"\n".join(
                f"Record {i}: {v:,.2f}" for i,v in ranked[metric].items()),ranked)
    value=data[metric].agg(op)
    evidence=data[data[metric]==value] if rank else data.dropna(subset=[metric])
    label={"mean":"average","sum":"total","max":"highest value","min":"lowest value","count":"nonempty count","nunique":"distinct count"}[op]
    return result(f"The {label} for {metric}{scope} is {value:,.2f} across {data[metric].count():,} numeric entries.",evidence)

