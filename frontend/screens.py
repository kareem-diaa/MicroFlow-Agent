"""The Today and Approvals screens. They only show numbers that the API returned, each with its source and date."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

import streamlit as st

from frontend import design as d
from frontend.words import Words

Api = Callable[..., tuple]
WAITING_MESSAGE = "pending_owner_approval"


def go(page: str) -> None:
    """Open another page. The menu reads this before it is drawn."""
    st.session_state["goto"] = page
    st.rerun()


def show(w: Words, *parts: str) -> None:
    st.markdown(d.block("".join(parts), w.lang), unsafe_allow_html=True)


def mine(actions: list[dict], applications: list[dict], perms: set[str]) -> int:
    """How many decisions this person can take now."""
    count = sum(a["status"] == WAITING_MESSAGE for a in actions) if "actions:approve" in perms else 0
    status = {"pending_owner_approval": "financing:approve", "pending_advisor_review": "financing:review"}
    return count + sum(status.get(a["status"]) in perms for a in applications)


def prepare(call: Api, w: Words, params: dict) -> None:
    with st.spinner(w("preparing")):
        result, err = call("POST", "/api/agent/run", params={**params, "language": w.lang})
    if err:
        st.error(err)
    else:
        st.session_state.agent = result
        go("approvals")


# ---------------------------------------------------------------------------
# Today
# ---------------------------------------------------------------------------
def _headline(w: Words, fc: dict, risky: bool) -> str:
    weeks = fc["scenarios"]["base"]
    dry = next((r for r in weeks if r["closing_balance"] < 0), None)
    if dry is None:
        return w("thin") if risky else w("enough", weeks=len(weeks))
    amount = w.money(-dry["closing_balance"])
    return w("short_now", amount=amount) if dry is weeks[0] else w("short_later", day=w.day(dry["week_start"], year=False), amount=amount)


def _level(w: Words, fc: dict) -> str:
    weeks = fc["scenarios"]["base"]
    balances = [r["closing_balance"] for r in weeks]
    low = min(range(len(weeks)), key=balances.__getitem__)
    summary = w("level_dry", count=sum(b < 0 for b in balances), weeks=len(weeks), low=w.money(balances[low]), day=w.day(weeks[low]["week_start"]))
    approved = any(r.get("approved_financing") for r in weeks)
    return (d.sub(w("level_after" if approved else "level", weeks=len(weeks)))
            + d.level_chart(balances, [w.day(r["week_start"], year=False) for r in weeks], fc["cash_buffer_target"], summary)
            + d.source(w("level_key", safe=w.money(fc["cash_buffer_target"]), day=w.day(fc["as_of"]))))


def _plan_text(w: Words, plan: dict) -> str:
    if not plan["needed"]:
        return d.lead(w("no_plan"))
    p, before, f = plan["plan"], plan["before"], plan["fallback"]
    text = d.sub(w("way_out", cost=w.money(p["total_cost"])) if p["total_cost"] else w("way_out_free"))
    text += d.lead(w("plan_effect", low=w.money(p["lowest_balance"]), before=w.pct(before["shortfall_risk"]), after=w.pct(p["shortfall_risk"])))
    if not plan["meets_target"]:
        text += d.lead(w("plan_unsafe"))
    if f["needed"] and f["found"]:
        text += d.lead(w("plan_fallback", first=w("sell_more") if f["also_sell"] else "", day=w.day(f["decide_by"]), loan=w.money(f["loan"]), cost=w.money(f["total_cost"])))
    elif f["needed"]:
        text += d.lead(w("no_fallback"))
    return text + d.source(w("plan_source", day=w.day(plan["as_of"])))


def _overdue(w: Words, invoices: list[dict], as_of: str) -> str:
    today, late = date.fromisoformat(as_of), {}
    for inv in invoices:
        days = (today - date.fromisoformat(inv["due_date"])).days
        if inv["status"] == "open" and days > 0:
            amount, oldest, count = late.get(inv["buyer_name"], (0.0, 0, 0))
            late[inv["buyer_name"]] = (amount + inv["amount"], max(oldest, days), count + 1)
    if not late:
        return d.sub(w("no_overdue"))
    top = sorted(late.items(), key=lambda x: -x[1][0])[:4]
    return (d.sub(w("overdue", amount=w.money(sum(v[0] for v in late.values()))))
            + d.rows([(name, w("overdue_row", amount=w.money(amount), days=days)) for name, (amount, days, _) in top])
            + d.source(w("overdue_source", count=sum(v[2] for v in late.values()), day=w.day(as_of))))


def _empty(call: Api, w: Words, perms: set[str]) -> None:
    show(w, d.title(w("empty_title")), d.lead(w("empty")))
    if "data:upload" not in perms:
        return
    with st.container(horizontal=True):
        if st.button(w("load_demo"), type="primary", key="load_demo"):
            with st.spinner(w("loading")):
                _, err = call("POST", "/api/demo/load-samples")
            if err:
                st.error(err)
            else:
                st.rerun()
        if st.button(w("add_files"), key="add_files"):
            st.session_state["goto_more"] = "data"
            go("more")


def today(call: Api, w: Words, params: dict, perms: set[str], actions: list[dict], applications: list[dict]) -> None:
    fc, err = call("POST", "/api/forecast-cashflow", params=params)
    if err:
        if err.startswith("409"):
            _empty(call, w, perms)
        else:
            st.warning(err)
        return
    plan, err = call("GET", "/api/rescue-plan", params=params)
    if err:
        st.warning(err)
        return
    first = fc["scenarios"]["base"][0]
    coming = first["inflow_open_invoices"] + first["inflow_instant_payments"] + first["inflow_future_sales"] + first.get("approved_financing", 0.0)
    show(w, d.title(_headline(w, fc, plan["needed"])),
         d.lead(w("this_week", now=w.money(fc["start_balance"]), out=w.money(first["outflow_fixed"] + first["outflow_variable"]), coming=w.money(coming))),
         d.source(w("bank_source", day=w.day_before(fc["as_of"]))), _level(w, fc))
    left, right = st.columns(2, gap="large")
    with left:
        show(w, _plan_text(w, plan))
        with st.container(horizontal=True):
            waiting = mine(actions, applications, perms)
            if waiting:
                if st.button(w("review", count=waiting), type="primary", key="review"):
                    go("approvals")
            elif plan["needed"] and not actions and not applications and "agent:run" in perms:
                if st.button(w("prepare"), type="primary", key="prepare"):
                    prepare(call, w, params)
            elif actions or applications:
                show(w, d.lead(w("all_decided")))
            if plan["needed"] and st.button(w("see_plan"), key="see_plan"):
                go("plan")
    with right:
        invoices, err = call("GET", "/api/invoices", params=params)
        if not err:
            show(w, _overdue(w, invoices, fc["as_of"]))


# ---------------------------------------------------------------------------
# Approvals
# ---------------------------------------------------------------------------
def _name(w: Words, action: dict) -> str:
    """The API title is English ("Reminder to Nile Hotel"); keep the customer's name and say the rest in the user's language."""
    return w(action["kind"], name=action["title"].split(" to ", 1)[-1])


def _decide(call: Api, options: list[tuple[str, str]], key: str) -> None:
    """Buttons for one decision. `options` are (label, API path); the first one is the main action."""
    for n, (label, path) in enumerate(options):
        if st.button(label, key=f"{key}{n}", type="primary" if n == 0 else "secondary"):
            _, err = call("POST", path)
            if err:
                st.error(err)
            else:
                st.rerun()


def _message_buttons(w: Words, a: dict) -> list[tuple[str, str]]:
    return [(w("approve"), f"/api/agent/actions/{a['id']}/approve"), (w("reject"), f"/api/agent/actions/{a['id']}/reject")]


def _supplier(call: Api, w: Words, a: dict, plan: dict | None, can: bool) -> None:
    step = next((x for x in (plan or {}).get("actions", []) if x["type"] == "extend_supplier_terms"), None)
    with st.container(key="card"):
        left, right = st.columns([1.2, 1], gap="large")
        with left:
            show(w, d.sub(w("supplier")), d.message(a["message"]), d.source(w("written_on", day=w.day(a["created_at"]))))
            with st.container(horizontal=True):
                if can:
                    _decide(call, _message_buttons(w, a), f"m{a['id']}_")
                else:
                    show(w, d.lead(w("waits_owner")))
        with right:
            facts = [(w("cost_you"), w.money(0.0))]
            if step:
                label = w("later_each_week_2") if step["weeks"] == 2 else w("later_each_week", weeks=step["weeks"])
                facts.append((label, w.money(step["weekly_amount"])))
            if plan and plan.get("plan_b"):
                facts.append((w("if_refuse"), w.money(plan["plan_b"]["total_cost"])))
            show(w, d.sub(w("if_agree")), d.rows(facts), d.source(w("plan_source", day=w.day(plan["as_of"]))) if plan else "")


def _message_row(call: Api, w: Words, a: dict, can: bool) -> None:
    with st.container(key=f"row{a['id']}"):
        what, amount, buttons = st.columns([3, 1.6, 1.9], vertical_alignment="center")
        with what:
            show(w, f"<b>{d.esc(a['title'].split(' to ', 1)[-1])}</b>", d.source(w("written_on", day=w.day(a["created_at"]))))
        with amount:
            show(w, f"<b>{d.esc(w.money(a['amount']))}</b>" if a["amount"] else "")
        with buttons, st.container(horizontal=True):
            if can:
                _decide(call, _message_buttons(w, a), f"m{a['id']}_")
            else:
                show(w, d.source(w("waits_owner")))
        with st.expander(w("read")):
            show(w, d.message(a["message"]))


def _application(call: Api, w: Words, a: dict, perms: set[str]) -> None:
    with st.container(key=f"rowa{a['id']}"):
        left, right = st.columns([1.2, 1], gap="large")
        with left:
            show(w, d.sub(f"{w(a['product'])} {w('with_provider', provider=a['provider'])}"),
                 d.lead(w("advisor_first" if a["status"] == "pending_advisor_review" else "owner_next")))
            with st.container(horizontal=True):
                if a["status"] == "pending_advisor_review" and "financing:review" in perms:
                    path = f"/api/financing/applications/{a['id']}/advisor-review?approve="
                    _decide(call, [(w("support"), path + "true"), (w("not_support"), path + "false")], f"a{a['id']}_")
                elif a["status"] == "pending_owner_approval" and "financing:approve" in perms:
                    path = f"/api/financing/applications/{a['id']}/"
                    _decide(call, [(w("approve_send"), path + "approve"), (w("reject"), path + "reject")], f"a{a['id']}_")
        with right:
            show(w, d.rows([(w("you_get"), w.money(a["funds_unlocked"])), (w("total_cost"), w.money(a["total_cost"]))]),
                 d.source(w("written_on", day=w.day(a["created_at"]))))


def approvals(call: Api, w: Words, params: dict, perms: set[str], actions: list[dict], applications: list[dict]) -> None:
    waiting = [a for a in actions if a["status"] == WAITING_MESSAGE]
    money = [a for a in applications if a["status"].startswith("pending")]
    can, count = "actions:approve" in perms, mine(actions, applications, perms)
    others = len(waiting) + len(money) - count
    show(w, d.title(w("wait_you", count=count) if count else w("wait_nobody")), d.lead(w("wait_other", count=others)) if others else "",
         d.lead(w("rule" if can else "rule_other")))
    if not actions and not applications:
        show(w, d.lead(w("nothing_yet")))
        if "agent:run" in perms and st.button(w("prepare"), type="primary", key="prepare"):
            prepare(call, w, params)
        return
    supplier = [a for a in waiting if a["kind"] == "supplier_terms_request"]
    if supplier:
        plan, _ = call("GET", "/api/rescue-plan", params=params)
        for a in supplier[:1]:
            _supplier(call, w, a, plan, can)
    offers = [a for a in waiting if a["kind"] == "early_payment_offer"]
    reminders = [a for a in waiting if a not in supplier and a not in offers] + supplier[1:]
    if reminders:
        show(w, d.sub(w("reminders", count=len(reminders), amount=w.money(sum(a["amount"] or 0 for a in reminders)))))
        for a in sorted(reminders, key=lambda a: -(a["amount"] or 0)):
            _message_row(call, w, a, can)
    if offers:
        show(w, d.sub(w("offers", count=len(offers))))
        for a in offers:
            _message_row(call, w, a, can)
    if money:
        show(w, d.sub(w("money")))
        for a in money:
            _application(call, w, a, perms)
    done = [(_name(w, a), w(a["status"])) for a in actions if a["status"] != WAITING_MESSAGE]
    for a in applications:
        if a not in money:
            ref = (a.get("provider_response") or {}).get("reference")
            done.append((f"{w(a['product'])} {w('with_provider', provider=a['provider'])}", w(a["status"]) + (f"، {w('answer_ref', ref=ref)}" if ref and w.lang == "ar" else f", {w('answer_ref', ref=ref)}" if ref else "")))
    if done:
        with st.expander(w("decided", count=len(done))):
            show(w, d.rows(done))
    show(w, d.source(w("sandbox")))
