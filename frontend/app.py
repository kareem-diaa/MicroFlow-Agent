"""MicroFlow AI dashboard (Streamlit). Talks to the FastAPI backend only through its REST API."""
from __future__ import annotations

import os
from datetime import date

import altair as alt
import pandas as pd
import requests
import streamlit as st

API = os.getenv("MICROFLOW_API", "http://127.0.0.1:8000")  # not "localhost": on Windows that name adds 2 seconds to every call
DEMO_USERS = {
    "SME owner - Al-Nour Bakery Supplies": "owner@alnour.example",
    "Advisor (assigned to Al-Nour)": "advisor@microflow.example",
    "Bank auditor (read-only)": "auditor@bank.example",
    "SME owner - Delta Textiles (other tenant)": "owner@delta.example",
}

ROLES = {"sme_owner": "Business owner", "advisor": "Advisor", "auditor": "Bank auditor"}

st.set_page_config(page_title="MicroFlow AI", page_icon="💧", layout="wide", initial_sidebar_state="expanded")
st.markdown(
    """
    <style>
      .block-container {padding-top: 1.5rem;}
      .mf-kpi {border:1px solid rgba(128,128,128,.25); border-radius:10px; padding:14px 16px;}
      .mf-kpi h4 {margin:0; font-size:.8rem; opacity:.7; font-weight:500;}
      .mf-kpi p {margin:2px 0 0; font-size:1.5rem; font-weight:650;}
      .sev-critical, .sev-warning, .sev-info {border-radius:8px; padding:7px 12px; margin:5px 0;}
      .sev-critical {background:rgba(217,54,62,.12);}
      .sev-warning  {background:rgba(232,163,61,.14);}
      .sev-info     {background:rgba(61,123,232,.09);}
      .mf-msg {white-space:pre-wrap; border-radius:8px; padding:10px 14px; background:rgba(128,128,128,.10); font-size:.92rem;}
      .mf-rtl {direction:rtl; text-align:right;}
      .mf-answer {border-radius:8px; padding:14px 16px; margin:6px 0 14px; white-space:pre-wrap; line-height:1.7; background:rgba(31,122,77,.10);}
    </style>
    """,
    unsafe_allow_html=True,
)


def call(method: str, path: str, **kwargs):
    headers = kwargs.pop("headers", {})
    if st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        r = requests.request(method, f"{API}{path}", headers=headers, timeout=120, **kwargs)
    except requests.ConnectionError:
        st.error(f"Cannot reach the API at {API}. Start it with: uvicorn backend.main:app --port 8000")
        st.stop()
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text
        return None, f"{r.status_code}: {detail}"
    return r.json(), None


def kpi(col, label, value):
    col.markdown(f"<div class='mf-kpi'><h4>{label}</h4><p>{value}</p></div>", unsafe_allow_html=True)


def text_box(text: str, css: str) -> None:
    """Shows text in a box, right to left when it is Arabic."""
    rtl = " mf-rtl" if any("\u0600" <= ch <= "\u06ff" for ch in text[:20]) else ""
    safe = text.replace("&", "&amp;").replace("<", "&lt;")
    st.markdown(f"<div class='{css}{rtl}'>{safe}</div>", unsafe_allow_html=True)


def egp(x) -> str:
    return f"EGP {x:,.0f}" if isinstance(x, (int, float)) else str(x)


# ---------------------------------------------------------------------------
# Sidebar: login
# ---------------------------------------------------------------------------
if "token" not in st.session_state:  # without this, visitors on a small screen see an empty page
    st.title("💧 MicroFlow AI")
    st.markdown("An AI agent that tells a small business it will run out of cash weeks before it happens, and prepares the cheapest way out.")
    st.info("Sign in from the menu on the left. On a small screen, open it with the » button at the top. In the demo, the password is already filled in.")

with st.sidebar:
    st.title("💧 MicroFlow AI")
    st.caption("Sees a cash shortage weeks ahead and prepares the way out. Synthetic data, sandbox lenders.")
    if "token" not in st.session_state:
        health, _ = call("GET", "/api/health")
        if health and health.get("demo_users"):
            email = DEMO_USERS[st.selectbox("Sign in as", list(DEMO_USERS))]
            pw = st.text_input("Password", type="password", value=os.getenv("MICROFLOW_DEMO_PASSWORD") or "Demo@2026!")
        else:
            email = st.text_input("E-mail")
            pw = st.text_input("Password", type="password")
        if st.button("Sign in", type="primary", width="stretch"):
            data, err = call("POST", "/api/auth/login", json={"email": email, "password": pw})
            if err:
                st.error(err)
            else:
                st.session_state.token = data["access_token"]
                st.rerun()
        st.stop()
    me, err = call("GET", "/api/me")
    if err:
        st.session_state.pop("token", None)
        st.rerun()
    st.success(f"{me['name']}\n\nRole: **{ROLES.get(me['role'], me['role'])}**")
    biz_options = {b["name"]: b["id"] for b in me["businesses"]}
    if not biz_options:
        st.warning("No businesses in scope")
        st.stop()
    biz_name = st.selectbox("Business", list(biz_options))
    BID = biz_options[biz_name]
    with st.expander("My permissions"):
        st.write(", ".join(me["permissions"]))
    if st.button("Sign out", width="stretch"):
        st.session_state.clear()
        st.rerun()

perms = set(me["permissions"])
P = {"business_id": BID}
st.header(biz_name)

PLANNED, BASELINE, FALLBACK = "#257de0", "#ec4647", "#0f8a5f"
CASES = {"As we expect": "expected", "Better than we expect": "optimistic", "Nobody agrees": "pessimistic"}
FACTORS = {
    "inflow_stability": "Steady income", "net_cash_margin": "Cash margin", "obligation_consistency": "Bills paid on time",
    "digital_footprint": "Digital payments", "receivables_quality": "Customers pay on time", "buyer_concentration": "Many customers",
    "liquidity_buffer": "Cash reserve",
}
STAGE = {"ready": "✅ Ready", "written": "📝 Written, not run on Huawei yet", "planned": "🗓️ Planned"}
LEVERS = {
    "send_reminders": ("📨", "Remind customers"),
    "extend_supplier_terms": ("🤝", "Ask suppliers for time"),
    "offer_early_payment_discount": ("🏷️", "Offer an early-payment discount"),
    "factor_invoices": ("🧾", "Sell an invoice to a factoring company"),
    "take_loan": ("🏦", "Take a loan"),
}


def pct(x) -> str:
    return "-" if x is None else f"{x:.0%}"


def lever_text(a: dict) -> str:
    kind = a["type"]
    if kind == "send_reminders":
        return f"{len(a['invoice_numbers'])} invoices worth {egp(a['amount'])}"
    if kind == "extend_supplier_terms":
        return f"{a['weeks']} more weeks on {a['share']:.0%} of each bill, about {egp(a['weekly_amount'])} a week"
    if kind == "offer_early_payment_discount":
        return f"{a['discount_rate']:.0%} off invoice {a['invoice_numbers'][0]} if {a['buyer_name']} pays within {a['pay_within_days']} days"
    if kind == "factor_invoices":
        return f"{', '.join(a['invoice_numbers'])}: {egp(a['amount'])} now, {a['yearly_rate']:.0%} a year, with {a['provider']}"
    return f"{egp(a['amount'])} for {a['months']} months at {a['yearly_rate']:.0%} a year, with {a['provider']}"


def day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def case_text(b: dict) -> str:
    """The assumptions of one case in plain words."""
    if not b["suppliers_accept"] and not b["reminder_removes"]:
        return "Reminders change nothing, no customer takes a discount, and suppliers refuse to wait."
    return (f"A reminder removes {b['reminder_removes']:.0%} of the predicted delay, {b['discount_accepted_by']:.0%} of customers take an early-payment discount, "
            "and suppliers agree to wait.")


def fallback_text(f: dict) -> str:
    if not f["found"]:
        return "We found no safe fallback with the test lenders. Talk to your advisor before you start this plan."
    first = f"sell invoice {', '.join(f['also_sell'])} this week for {egp(f['also_sell_amount'])}. Then " if f["also_sell"] else ""
    return (f"{first}decide by **{day(f['decide_by'])}** on a loan of **{egp(f['loan'])}**, so the money arrives by {day(f['money_by'])}. "
            f"Total cost: **{egp(f['total_cost'])}**. Chance of running out of cash: **{pct(f['shortfall_risk'])}**.")


def cash_chart(plan: dict, after: dict, after_name: str, fallback: list[float] | None = None):
    """Expected balance before and after, with the 80% range of the plan. The fallback line is dashed."""
    before = plan["before"]
    lines = pd.DataFrame(
        [{"week": w, "balance": v, "case": "Do nothing"} for w, v in zip(plan["weeks"], before["expected_path"])]
        + [{"week": w, "balance": v, "case": after_name} for w, v in zip(plan["weeks"], after["expected_path"])]
    )
    names, colors, name = ["Do nothing", after_name], [BASELINE, PLANNED], "Rescue plan, then the fallback"
    if fallback:
        names, colors = [*names, name], [*colors, FALLBACK]
    band = pd.DataFrame({"week": plan["weeks"], "low": after["p10"], "high": after["p90"]})
    area = alt.Chart(band).mark_area(opacity=0.15, color=PLANNED).encode(x=alt.X("week:T", title=None), y=alt.Y("low:Q", title="Closing balance (EGP)"), y2="high:Q")

    def draw(data: pd.DataFrame, dash: list[int]):
        return alt.Chart(data).mark_line(strokeWidth=2.5, strokeDash=dash, point=alt.OverlayMarkDef(size=45)).encode(
            x="week:T", y="balance:Q",
            color=alt.Color("case:N", title=None, scale=alt.Scale(domain=names, range=colors), legend=alt.Legend(orient="top", labelLimit=260)),
            tooltip=[alt.Tooltip("week:T"), "case", alt.Tooltip("balance:Q", format=",.0f")],
        )
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="gray", strokeDash=[4, 4]).encode(y="y:Q")
    chart = area + zero + draw(lines, [1, 0])
    if fallback:
        chart = chart + draw(pd.DataFrame([{"week": w, "balance": v, "case": name} for w, v in zip(plan["weeks"], fallback)]), [6, 4])
    return chart.properties(height=340)


tabs = st.tabs(["1 · Connect data", "2 · Cash forecast", "3 · Rescue plan", "4 · Agent and approvals", "5 · Readiness score", "6 · Security", "7 · Huawei Cloud"])

# ---------------------------------------------------------------------------
# 1. Connect data
# ---------------------------------------------------------------------------
with tabs[0]:
    if "data:upload" not in perms:
        st.info("Your role cannot upload data.")
    else:
        if st.button("Load the demo business (synthetic)", type="primary"):
            data, err = call("POST", "/api/demo/load-samples")
            if err:
                st.error(err)
            else:
                st.success(f"Loaded {len(data['files'])} files")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.subheader("Egyptian sources")
            st.caption("ETA e-invoice, Paymob, Excel ledger, bank and InstaPay messages, WhatsApp export. The source is detected from the file.")
            f = st.file_uploader("File", type=["json", "csv", "xlsx", "txt"], key="conn")
            if f and st.button("Detect and import"):
                data, err = call("POST", "/api/connectors/import", params=P, files={"file": (f.name, f.getvalue())})
                if err:
                    st.error(err)
                else:
                    n = data.get("invoices_added", data.get("transactions_added", 0))
                    st.success(f"{data['connector_name']}: {n} new records")
                    for w in data["warnings"]:
                        st.warning(w)
        with c2:
            st.subheader("Bank statement")
            st.caption("PDF or CSV statement, or receipt notes in Arabic or English.")
            f = st.file_uploader("Statement", type=["pdf", "csv", "txt"], key="stmt")
            if f and st.button("Import statement"):
                data, err = call("POST", "/api/upload-statement", params=P, files={"file": (f.name, f.getvalue())})
                if err:
                    st.error(err)
                else:
                    st.success(f"{data['transactions_added']} transactions added")
        with c3:
            st.subheader("Invoices")
            st.caption("XML batch, JSON or PDF invoice.")
            f = st.file_uploader("Invoice file", type=["xml", "json", "pdf"], key="inv")
            if f and st.button("Import invoices"):
                data, err = call("POST", "/api/upload-invoice", params=P, files={"file": (f.name, f.getvalue())})
                if err:
                    st.error(err)
                else:
                    st.success(f"{data['invoices_added']} invoices added")
        with st.expander("Supported Egyptian sources"):
            data, err = call("GET", "/api/connectors")
            if data:
                st.dataframe(pd.DataFrame(data)[["name", "formats", "produces", "basis"]], hide_index=True, width="stretch")
    if "data:read" in perms:
        invs, err = call("GET", "/api/invoices", params=P)
        if invs:
            st.subheader("Open invoices and when they will really be paid")
            df = pd.DataFrame(invs)
            st.dataframe(
                df[df["status"] == "open"][["invoice_number", "buyer_name", "amount", "due_date", "predicted_delay_days", "expected_collection_date"]],
                width="stretch", hide_index=True,
            )

# ---------------------------------------------------------------------------
# 2. Cash forecast
# ---------------------------------------------------------------------------
with tabs[1]:
    if "forecast:run" not in perms:
        st.info("Your role cannot run forecasts.")
    else:
        fc, err = call("POST", "/api/forecast-cashflow", params=P)
        if err:
            st.warning(err)
        else:
            c = st.columns(4)
            kpi(c[0], "Balance today", egp(fc["start_balance"]))
            kpi(c[1], "Lowest balance expected", egp(fc["min_balance_base"]))
            kpi(c[2], "If customers pay 3 weeks later", egp(fc["min_balance_stress"]))
            kpi(c[3], "Missing for a 7-day buffer", egp(fc["funding_gap_base"]))
            names = {"base": "Expected", "stress": "Customers pay later"}
            df = pd.DataFrame([{"week": r["week_start"], "case": names[k], "balance": r["closing_balance"]} for k, rows in fc["scenarios"].items() for r in rows])
            line = alt.Chart(df).mark_line(point=True, strokeWidth=2.5).encode(
                x=alt.X("week:T", title=None),
                y=alt.Y("balance:Q", title="Closing balance (EGP)"),
                color=alt.Color("case:N", title=None, scale=alt.Scale(domain=list(names.values()), range=[PLANNED, BASELINE]), legend=alt.Legend(orient="top")),
                tooltip=[alt.Tooltip("week:T"), "case", alt.Tooltip("balance:Q", format=",.0f")],
            )
            zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="gray", strokeDash=[4, 4]).encode(y="y:Q")
            st.altair_chart((zero + line).properties(height=340), width="stretch")
            st.markdown("#### Alerts")
            for a in [x for x in fc["alerts"] if x["severity"] != "info"]:
                st.markdown(f"<div class='sev-{a['severity']}'>{a['message']}</div>", unsafe_allow_html=True)
            overdue = [x["message"] for x in fc["alerts"] if x["severity"] == "info"]
            if overdue:
                with st.expander(f"{len(overdue)} overdue invoices"):
                    st.markdown("\n".join(f"- {m}" for m in overdue))
            with st.expander("Week by week, and the assumptions"):
                st.dataframe(pd.DataFrame(fc["scenarios"]["base"]), hide_index=True, width="stretch")
                st.markdown("\n".join(f"- {a}" for a in fc["assumptions"]))

# ---------------------------------------------------------------------------
# 3. Rescue plan
# ---------------------------------------------------------------------------
with tabs[2]:
    if "forecast:run" not in perms:
        st.info("Your role cannot build a rescue plan.")
    else:
        rp, err = call("GET", "/api/rescue-plan", params=P)
        if err:
            st.warning(err)
        elif not rp["needed"]:
            st.success("Cash stays positive for the next 13 weeks. No borrowing is needed.")
        else:
            before, fallback = rp["before"], rp["fallback"]
            by_case = {c["case"]: c for c in rp["cases"]}
            choice = CASES[st.radio("How will customers and suppliers respond?", list(CASES), horizontal=True)]
            plan = next(o for o in by_case[choice]["options"] if o["name"] == "Rescue plan")
            st.caption(case_text(by_case[choice]["behaviour"]) + " This is our assumption, not a measurement.")
            c = st.columns(4)
            kpi(c[0], "Cost of the plan", egp(plan["total_cost"]))
            kpi(c[1], "Money borrowed", egp(plan["borrowed"]))
            kpi(c[2], "Chance of running out of cash", f"{pct(before['shortfall_risk'])} → {pct(plan['shortfall_risk'])}")
            kpi(c[3], "Lowest balance", f"{egp(before['lowest_balance'])} → {egp(plan['lowest_balance'])}")
            if not rp["meets_target"]:
                st.warning("This is the best plan found, but it does not reach the safety target. Talk to an advisor.")
            if fallback["needed"]:
                # Shown for every case: the owner must know the way out before he starts, not after.
                (st.warning if choice == "pessimistic" else st.info)("**If nobody agrees:** " + fallback_text(fallback))
            st.altair_chart(cash_chart(rp, plan, "Rescue plan", fallback.get("expected_path") if choice == "pessimistic" else None), width="stretch")
            st.caption(f"Shaded: 80% of {rp['simulations']:,} simulations of when customers pay. {rp['plans_tried']:,} plans were compared; the cheapest safe one is shown. "
                       f"Calculated on data up to {day(rp['as_of'])}.")
            st.markdown("#### The steps")
            for n, a in enumerate(rp["actions"], start=1):
                icon, title = LEVERS[a["type"]]
                st.markdown(f"{n}. {icon} **{title}**: {lever_text(a)}. Cost: **{egp(a['cost'])}**")
            st.markdown("#### Compared with other ways")
            risks = {case: {o["name"]: o["shortfall_risk"] for o in result["options"]} for case, result in by_case.items()}
            table = [{"Option": a["name"], "Cost": egp(a["total_cost"]), "Borrowed": egp(a["borrowed"]),
                      **{f"Risk: {label.lower()}": pct(risks[case][a["name"]]) for label, case in CASES.items()}} for a in rp["alternatives"]]
            if fallback.get("found"):
                table.append({"Option": "Rescue plan, then the fallback", "Cost": egp(fallback["total_cost"]), "Borrowed": egp(fallback["borrowed"]),
                              "Risk: as we expect": "-", "Risk: better than we expect": "-", "Risk: nobody agrees": pct(fallback["shortfall_risk"])})
            st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
            st.caption(f"Risk is the chance of running out of cash within {len(rp['weeks'])} weeks. Our limit is {pct(rp['risk_target'])}. "
                       "Selling invoices or taking a loan does not depend on customers or suppliers saying yes, so that risk stays the same.")
            st.markdown("#### Try your own idea")
            w = st.columns(4)
            body = {
                "send_reminders": w[0].checkbox("Send reminders", value=True),
                "supplier_share": w[1].slider("Supplier bills paid 2 weeks later (%)", 0, 20, 10, 5) / 100,
                "factor_invoices": w[2].multiselect("Invoices to factor", next((a["invoice_numbers"] for a in rp["actions"] if a["type"] == "factor_invoices"), [])
                                                    + [i for a in rp.get("plan_b", {}).get("actions", []) if a["type"] == "factor_invoices" for i in a["invoice_numbers"]]),
                "loan_amount": float(w[3].number_input("Loan (EGP)", 0, 400_000, 0, 10_000)),
            }
            body["factor_invoices"] = list(dict.fromkeys(body["factor_invoices"]))
            trial, err = call("POST", "/api/what-if", params=P, json=body)
            if err:
                st.warning(err)
            else:
                t = trial["after"]
                st.info(f"If people respond as we expect: cost {egp(t['total_cost'])} · lowest balance {egp(t['lowest_balance'])} · chance of running out {pct(t['shortfall_risk'])}")
            with st.expander("What this plan assumes"):
                st.markdown("\n".join(f"- {a}" for a in rp["assumptions"]))
                if rp["sensitivity"]:
                    st.markdown("**If only some people say no**")
                    st.dataframe(pd.DataFrame([{"Case": s["case"], "Lowest balance": egp(s["lowest_balance"]), "Risk": pct(s["shortfall_risk"])}
                                               for s in rp["sensitivity"]]), hide_index=True, width="stretch")
                if rp.get("plan_b"):
                    st.caption(f"Plan B if only the suppliers refuse: {egp(rp['plan_b']['total_cost'])}, risk {pct(rp['plan_b']['shortfall_risk'])}.")

# ---------------------------------------------------------------------------
# 4. Agent and approvals
# ---------------------------------------------------------------------------
with tabs[3]:
    if "agent:run" in perms:
        platform, _ = call("GET", "/api/platform")
        if platform:
            st.caption(f"Planner: **{platform['llm']['label']}** ({platform['llm']['model']}). The planner chooses tools; tested code does every calculation.")
        lang = st.radio("Message language", ["Egyptian Arabic", "English"], horizontal=True)
        if st.button("Run the agent", type="primary"):
            with st.spinner("The agent is working"):
                res, err = call("POST", "/api/agent/run", params={**P, "language": "ar" if lang == "Egyptian Arabic" else "en"})
            if err:
                st.error(err)
            else:
                st.session_state.agent = res
        res = st.session_state.get("agent")
        if res:
            text_box(res["answer"], "mf-answer")
            left, right = st.columns(2)
            with left:
                st.markdown("#### What it did")
                for s in res["steps"]:
                    st.markdown(f"**{s['step'].capitalize()}**: {s['summary']}")
            with right:
                st.markdown("#### Tools it called")
                for t in res["trace"]:
                    st.markdown(f"{'✅' if t['ok'] else '⛔'} `{t['tool']}`" + ("" if t["ok"] else f" refused: {t['error']}"))
                st.caption(f"Every sentence is written by code from these results. Blocked attempts: {len(res['blocked'])} · decision hash `{res['decision_sha256'][:16]}…`")
            for n in res["notes"]:
                st.caption(n)
        inbox, err = call("GET", "/api/agent/actions", params=P)
        waiting = [m for m in inbox or [] if m["status"] == "pending_owner_approval"]
        if inbox:
            st.markdown(f"#### Messages waiting for the owner ({len(waiting)})")
            for m in waiting:
                with st.container(border=True):
                    st.markdown(f"**{m['title']}**" + (f" · {egp(m['amount'])}" if m["amount"] else ""))
                    text_box(m["message"], "mf-msg")
                    if "actions:approve" in perms:
                        b1, b2, _ = st.columns([1, 1, 4])
                        for col, label, verb in ((b1, "Approve", "approve"), (b2, "Reject", "reject")):
                            if col.button(label, key=f"m{verb}{m['id']}", type="primary" if verb == "approve" else "secondary"):
                                _, e = call("POST", f"/api/agent/actions/{m['id']}/{verb}")
                                if e:
                                    st.error(e)
                                else:
                                    st.rerun()
            done = len(inbox) - len(waiting)
            if done:
                st.caption(f"{done} already decided. Approved messages go to a sandbox outbox; nothing real is sent.")
    if "financing:read" in perms:
        apps, err = call("GET", "/api/financing/applications", params=P)
        if apps:
            st.markdown("#### Financing applications")
            path = {"pending_advisor_review": "Step 1 of 2: waiting for the advisor", "pending_owner_approval": "Waiting for the owner"}
            for a in apps:
                with st.container(border=True):
                    st.markdown(f"**#{a['id']} · {a['provider']}** · {a['product'].replace('_', ' ')} · {path.get(a['status'], a['status'].replace('_', ' '))}")
                    st.write(f"Money: {egp(a['funds_unlocked'])} · Cost: {egp(a['total_cost'])}")
                    if a.get("provider_response"):
                        st.json(a["provider_response"], expanded=False)
                    buttons = []
                    if a["status"] == "pending_advisor_review" and "financing:review" in perms:
                        buttons = [("Support", "advisor-review?approve=true"), ("Do not support", "advisor-review?approve=false")]
                    elif a["status"] == "pending_owner_approval" and "financing:approve" in perms:
                        buttons = [("Approve and submit", "approve"), ("Reject", "reject")]
                    for col, (label, verb) in zip(st.columns([1, 1, 3]), buttons):
                        if col.button(label, key=f"a{label}{a['id']}"):
                            _, e = call("POST", f"/api/financing/applications/{a['id']}/{verb}")
                            if e:
                                st.error(e)
                            else:
                                st.rerun()
    if "agent:ask" in perms:
        st.markdown("#### Ask the agent")
        st.caption("Please do not type personal details of other people. Known patterns are hidden automatically, but not every name can be recognised.")
        q = st.text_input("For example: أعمل إيه؟ · مين هيتأخر في الدفع؟ · Should I take a loan?")
        if q:
            ans, err = call("POST", "/api/agent/ask", json={"question": q, "business_id": BID})
            if err:
                st.error(err)
            else:
                text_box(ans["answer"], "mf-answer")
                st.caption(f"{ans['planner']} · source: {', '.join(dict.fromkeys(f['tool'] for f in ans['facts'] if f['tool'])) or 'none'}")
                if any(ans["hidden"].values()):
                    st.caption("Names, phone numbers or ID numbers in your question were hidden before it was processed.")

# ---------------------------------------------------------------------------
# 5. Readiness score
# ---------------------------------------------------------------------------
with tabs[4]:
    if "credit:score" in perms and st.button("Calculate the score", type="primary"):
        _, err = call("POST", "/api/score-credit", params=P)
        if err:
            st.error(err)
    dossier, err = call("GET", "/api/credit-dossier", params=P)
    if err:
        st.info("No score yet. " + ("Click the button above." if "credit:score" in perms else "Ask the owner or advisor to generate one."))
    else:
        c = st.columns(4)
        kpi(c[0], "Readiness score", f"{dossier['score']} / 100")
        kpi(c[1], "Grade", dossier["grade"])
        kpi(c[2], "Months of data", dossier["metrics"]["history_months"])
        kpi(c[3], "Annualised turnover", egp(dossier["metrics"]["annualised_turnover"]))
        st.markdown("#### Why this score")
        bd = pd.DataFrame(dossier["breakdown"])
        bd["factor"] = bd["factor"].map(FACTORS).fillna(bd["factor"])
        chart = alt.Chart(bd).mark_bar().encode(
            x=alt.X("contribution:Q", title="Points contributed"),
            y=alt.Y("factor:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            color=alt.Color("sub_score:Q", scale=alt.Scale(scheme="redyellowgreen", domain=[0, 100]), title="Sub-score"),
            tooltip=["factor", "sub_score", "weight", "contribution", "explanation"],
        ).properties(height=260)
        st.altair_chart(chart, width="stretch")
        st.dataframe(bd[["factor", "sub_score", "weight", "contribution", "explanation"]], hide_index=True, width="stretch")
        s1, s2 = st.columns(2)
        s1.markdown("**Strengths**\n\n" + "\n".join(f"- {x}" for x in dossier["top_strengths"]))
        s2.markdown("**Risks**\n\n" + "\n".join(f"- {x}" for x in dossier["top_risks"]))
        st.markdown("#### Policy checks")
        for chk in dossier["policy_checks"]:
            st.markdown(f"{'✅' if chk['passed'] else '⚠️'} **{chk['check'].replace('_', ' ')}**: {chk['detail']}")
        st.caption(f"{dossier['method']} Model: {dossier['model_version']}. Generated {dossier['generated_at']}.")

# ---------------------------------------------------------------------------
# 6. Security
# ---------------------------------------------------------------------------
with tabs[5]:
    if "audit:verify" in perms and st.button("Verify hash chain integrity", type="primary"):
        res, err = call("GET", "/api/audit-logs/verify")
        if err:
            st.error(err)
        elif res["valid"]:
            st.success(f"Chain intact: {res['entries_checked']} entries. Head hash `{res['head_hash'][:24]}…`")
        else:
            st.error(f"Chain broken at entry {res['broken_at_id']}")
    logs, err = call("GET", "/api/audit-logs", params={"limit": 300})
    if err:
        st.info(err)
    elif logs:
        df = pd.DataFrame(logs)
        df["entry_hash"] = df["entry_hash"].str[:16] + "…"
        df["prev_hash"] = df["prev_hash"].str[:16] + "…"
        st.dataframe(df[["id", "ts", "actor", "role", "action", "business_id", "prev_hash", "entry_hash", "details"]],
                     hide_index=True, width="stretch", height=380)
    st.markdown("#### What the database actually stores")
    sample, err = call("GET", "/api/security/at-rest-sample", params=P)
    if sample:
        st.caption("Invoice fields are AES-256-GCM envelopes: a per-value data key wrapped by the master key, bound to the column by AAD.")
        st.json(sample)
    with st.expander("Role permission matrix"):
        st.markdown(
            "| Permission | SME owner | Advisor | Auditor |\n|---|:-:|:-:|:-:|\n"
            "| Upload data | ✅ | | |\n| Read invoices | ✅ | ✅ | |\n| Score credit / forecast / run agent | ✅ | ✅ | |\n"
            "| Read dossier & applications | ✅ | ✅ | ✅ (amounts masked) |\n| Approve messages and financing | ✅ | | |\n| Review financing when the score is below 60 | | ✅ | |\n"
            "| Audit log | own business | own business | all + chain verify |"
        )

# ---------------------------------------------------------------------------
# 7. Huawei Cloud
# ---------------------------------------------------------------------------
with tabs[6]:
    platform, err = call("GET", "/api/platform")
    if platform:
        st.subheader("How each part maps to Huawei Cloud")
        st.caption("This demo runs locally. \"Ready\" means the code path exists and is tested here; nothing is deployed on Huawei Cloud yet.")
        st.dataframe(pd.DataFrame([{"Part": x["part"], "Huawei Cloud service": x["huawei_service"], "Stage": STAGE[x["stage"]], "Running now": x["running_now"], "Code": x["code"]}
                                   for x in platform["services"]]), hide_index=True, width="stretch")
