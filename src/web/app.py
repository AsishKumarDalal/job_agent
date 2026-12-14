"""Streamlit UI: login, per-user run history, both graph pauses, brief downloads.

Input: browser form data. Output: brief display plus brief.json/brief.md downloads.
Run: .venv/bin/python -m streamlit run src/web/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Streamlit Cloud installs requirements.txt but not `pip install -e .`, so
# src/ (home of talent_scout) is not importable there. Add it explicitly;
# locally this is a harmless duplicate of the editable install.
_SRC = str(Path(__file__).resolve().parents[1])
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import streamlit as st
from langgraph.types import Command

from talent_scout.config import load_settings
from talent_scout.graph import build_graph
from talent_scout.schemas import MarketBrief
from talent_scout.state import initial_state, new_run_id
from talent_scout.storage.db import connect_app_db, init_schema
from talent_scout.storage.runs import append_event, get_run, insert_run, list_runs, update_run
from talent_scout.storage.users import get_or_create_user
from talent_scout.utils.render import render_markdown


def _load_local_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass
    try:
        for key, value in st.secrets.items():
            if isinstance(value, str):
                import os

                os.environ.setdefault(str(key), value)
    except Exception:
        # No secrets file locally is normal; Render provides real env vars.
        pass


@st.cache_resource
def _graph():
    return build_graph()


def _conn():
    settings = load_settings()
    conn = connect_app_db(settings.app_db_path())
    init_schema(conn)
    return conn


def _config():
    return {"configurable": {"thread_id": st.session_state.run_id}}


def _handle_result(result: dict) -> None:
    run_id = st.session_state.get("run_id")
    if not run_id:
        return
    conn = _conn()
    try:
        interrupts = result.get("__interrupt__") if isinstance(result, dict) else None
        if interrupts:
            payload = interrupts[0].value
            st.session_state.pending = payload
            plan = payload.get("search_plan") if isinstance(payload, dict) else None
            update_run(
                conn,
                run_id,
                status="awaiting_user",
                pending_interrupt=payload,
                plan=plan,
            )
            append_event(conn, run_id, "paused", {"type": payload.get("type") if isinstance(payload, dict) else "pause"})
            return

        st.session_state.pending = None
        brief = result.get("brief") if isinstance(result, dict) else None
        if brief is not None:
            update_run(conn, run_id, status="done", brief=brief, pending_interrupt={})
            append_event(conn, run_id, "finished", {})
            st.session_state.brief_json = brief.model_dump_json()
        else:
            update_run(conn, run_id, status="failed", error="Graph finished without a brief.")
            append_event(conn, run_id, "failed", {})
    finally:
        conn.close()


_PROGRESS_DONE = {
    "intake": "Read and evaluated your request",
    "clarify": "Got your answers",
    "plan_search": "Planned the job search",
    "approve_plan": "Search plan approved",
    "fetch": "Searched job boards and fetched matching jobs",
    "clean": "Cleaned postings and removed duplicates",
    "evaluate_coverage": "Checked whether enough jobs were found",
    "broaden": "Widened the search",
    "resize_analysis": "Prepared postings for analysis",
    "analyse_batch": "Analysed a batch of postings",
    "merge": "Combined batch results and calculated statistics",
    "resize_brief": "Summarised the findings",
    "write_brief": "Wrote the market brief",
    "finalize": "Finished the run",
}

_PROGRESS_NEXT = {
    "clarify": "Planning your job search…",
    "plan_search": "Waiting for your approval of the search plan…",
    "approve_plan": "Searching job boards and fetching matching jobs…",
    "fetch": "Cleaning postings and removing duplicates…",
    "clean": "Checking whether enough relevant jobs were found…",
    "broaden": "Searching again with a wider search…",
    "resize_analysis": "Analysing postings in batches…",
    "analyse_batch": "Analysing postings in batches…",
    "merge": "Summarising the findings…",
    "resize_brief": "Writing your market brief…",
    "write_brief": "Finishing your brief…",
    "finalize": "Done — your brief is ready.",
}

_PROGRESS_REPEAT_OK = {"fetch", "broaden", "evaluate_coverage"}


def _initial_progress_label(payload) -> str:
    if payload is None:
        return "Resuming your run…"
    if isinstance(payload, Command):
        pending = st.session_state.get("pending") or {}
        if isinstance(pending, dict) and pending.get("type") == "plan_approval":
            return "Saving your plan decision…"
        return "Checking your answers…"
    return "Reading and evaluating your request…"


def _next_progress_label(node: str, update) -> str:
    if node == "intake":
        if isinstance(update, dict) and update.get("needs_clarification"):
            return "Asking for a few details…"
        return "Planning your job search…"
    if node == "evaluate_coverage":
        if isinstance(update, dict) and update.get("status") == "fetching":
            return "Too few matches — widening the search…"
        return "Preparing postings for analysis…"
    return _PROGRESS_NEXT.get(node, "Working…")


def _interrupt_progress_label(chunk: dict) -> str:
    interrupts = chunk.get("__interrupt__") or []
    first = interrupts[0] if interrupts else None
    value = getattr(first, "value", first)
    if isinstance(value, dict) and value.get("type") == "plan_approval":
        return "Paused — please review the search plan."
    return "Paused — please answer a few questions."


def _run_graph(payload) -> None:
    """Stream graph updates so a long run shows live progress instead of an
    endless spinner. ``payload`` may be an initial state, a Command(resume=...)
    for a paused run, or None to continue pending checkpoint tasks after an
    interrupted/stopped run."""
    run_id = st.session_state.get("run_id")
    graph = _graph()
    config = _config()
    conn = _conn()
    snapshot = None
    seen_done: set[str] = set()
    try:
        with st.status(_initial_progress_label(payload), expanded=True) as status:
            for chunk in graph.stream(payload, config=config, stream_mode="updates"):
                if not isinstance(chunk, dict) or not chunk:
                    continue
                node = next(iter(chunk))
                if node == "__interrupt__":
                    status.update(label=_interrupt_progress_label(chunk))
                    continue
                update = chunk.get(node)
                if node not in seen_done or node in _PROGRESS_REPEAT_OK:
                    seen_done.add(node)
                    done_text = _PROGRESS_DONE.get(node)
                    if done_text:
                        status.write(f"✓ {done_text}")
                status.update(
                    label=_next_progress_label(node, update),
                    state="complete" if node == "finalize" else "running",
                )
                if run_id:
                    update_run(conn, run_id, status="running", last_node=node)
            snapshot = graph.get_state(config)
    except Exception as exc:
        if run_id:
            update_run(conn, run_id, status="failed", error=str(exc))
            append_event(conn, run_id, "failed", {"error": str(exc)})
        st.error(f"Run failed: {exc}")
        return
    finally:
        conn.close()

    result = dict(snapshot.values or {}) if snapshot is not None else {}
    if snapshot is not None and snapshot.interrupts:
        result["__interrupt__"] = list(snapshot.interrupts)
    _handle_result(result)


def _invoke_initial(raw_text: str) -> None:
    run_id = new_run_id()
    st.session_state.run_id = run_id
    st.session_state.pending = None
    st.session_state.brief_json = None
    conn = _conn()
    try:
        insert_run(conn, run_id, int(st.session_state.user_id), raw_text)
    finally:
        conn.close()
    _run_graph(initial_state(raw_text))


def _resume(resume_payload) -> None:
    run_id = st.session_state.get("run_id")
    if not run_id:
        return
    conn = _conn()
    try:
        update_run(conn, run_id, status="running")
        append_event(conn, run_id, "resumed", {})
    finally:
        conn.close()
    _run_graph(Command(resume=resume_payload))


def _continue_run(run_id: str) -> None:
    """Continue a run whose checkpoint has pending tasks (browser closed,
    server restarted, or run stopped mid-way). Unlike _resume, there is no
    interrupt to answer, so we pass None and LangGraph continues the tasks."""
    st.session_state.run_id = run_id
    st.session_state.pending = None
    st.session_state.brief_json = None
    conn = _conn()
    try:
        update_run(conn, run_id, status="running")
        append_event(conn, run_id, "resumed", {"mode": "continue_pending_tasks"})
    finally:
        conn.close()
    _run_graph(None)


def _stop_run() -> None:
    run_id = st.session_state.get("run_id")
    if not run_id:
        return
    conn = _conn()
    try:
        update_run(conn, run_id, status="cancelled")
        append_event(conn, run_id, "cancelled", {})
    finally:
        conn.close()
    st.session_state.pending = None


def _login_screen() -> None:
    st.title("Talent Market Scout")
    st.caption("Log in or create an account with any username and password.")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login / Create account")
    if submitted:
        conn = _conn()
        try:
            user_id = get_or_create_user(conn, username, password)
        except ValueError as exc:
            st.error(str(exc))
            return
        finally:
            conn.close()
        st.session_state.user_id = user_id
        st.session_state.username = username.strip()
        st.rerun()


def _new_request_form() -> None:
    st.subheader("New hiring request")
    with st.form("new_request"):
        role = st.text_input("Role", placeholder="Data Analyst")
        location = st.text_input("Location", placeholder="Bangalore")
        seniority = st.text_input("Seniority (optional)", placeholder="Senior")
        work_mode = st.selectbox("Work mode", ["", "remote", "hybrid", "on-site"])
        currency = st.selectbox("Currency (optional)", ["", "INR", "USD", "EUR", "GBP"])
        submitted = st.form_submit_button("Start run")
    if submitted:
        if not role.strip() or not location.strip():
            st.error("Role and location are required.")
            return
        parts = [role.strip(), location.strip()]
        if seniority.strip():
            parts.append(seniority.strip())
        if work_mode:
            parts.append(work_mode)
        if currency:
            parts.append(currency)
        _invoke_initial(", ".join(parts))
        st.rerun()


def _clarification_form(payload: dict) -> None:
    st.subheader("A few details first")
    if payload.get("error"):
        st.error(str(payload["error"]))
    answers: dict[str, str] = {}
    for question in payload.get("questions") or []:
        qid = question.get("id") if isinstance(question, dict) else "q"
        qtext = question.get("question") if isinstance(question, dict) else str(question)
        answers[qid] = st.text_input(qtext, key=f"ans_{qid}")
    if st.button("Continue", type="primary"):
        _resume(answers)
        st.rerun()


def _plan_form(payload: dict) -> None:
    st.subheader("Approve the search plan")
    if payload.get("error"):
        st.error(str(payload["error"]))
    if payload.get("why"):
        st.write(str(payload["why"]))
    plan = payload.get("search_plan") or {}
    titles = st.text_input("Job titles (comma separated)", ", ".join(plan.get("title_variants") or []))
    location = st.text_input("Location", plan.get("location") or "")
    country = st.text_input("Country code", plan.get("country_code") or "in")
    max_days = st.number_input("Max days old", min_value=1, max_value=365, value=int(plan.get("max_days_old") or 30))
    target = st.number_input("Target postings", min_value=1, value=int(plan.get("target_postings") or 60))
    col1, col2 = st.columns(2)
    if col1.button("Approve plan", type="primary"):
        _resume({"action": "approve"})
        st.rerun()
    if col2.button("Save edited plan"):
        edited = {
            "title_variants": [t.strip() for t in titles.split(",") if t.strip()],
            "location": location.strip(),
            "country_code": country.strip().lower(),
            "max_days_old": int(max_days),
            "target_postings": int(target),
            "sort_by": plan.get("sort_by") or "date",
        }
        _resume({"action": "edit", "search_plan": edited})
        st.rerun()


def _brief_view(brief: MarketBrief) -> None:
    st.markdown(render_markdown(brief))
    st.download_button(
        "Download brief.json",
        data=brief.model_dump_json(indent=2),
        file_name="brief.json",
        mime="application/json",
    )
    st.download_button(
        "Download brief.md",
        data=render_markdown(brief),
        file_name="brief.md",
        mime="text/markdown",
    )


def _current_run_area() -> None:
    pending = st.session_state.get("pending")
    brief_json = st.session_state.get("brief_json")
    if pending:
        if pending.get("type") == "plan_approval":
            _plan_form(pending)
        else:
            _clarification_form(pending)
        if st.button("Stop this run"):
            _stop_run()
            st.rerun()
        return
    if brief_json:
        _brief_view(MarketBrief.model_validate_json(brief_json))


def _runs_list() -> None:
    st.subheader("My Runs")
    conn = _conn()
    try:
        rows = list_runs(conn, int(st.session_state.user_id))
    finally:
        conn.close()
    if not rows:
        st.caption("No runs yet.")
        return
    for row in rows:
        with st.expander(f"{row['created_at'][:10]} · {row['status']} · {row['request_text']}"):
            st.write(f"Last step: {row['last_node'] or '—'}")
            if row["error_text"]:
                st.error(row["error_text"])
            col1, col2 = st.columns(2)
            if row["brief_json"] and col1.button("Open brief", key=f"open_{row['id']}"):
                st.session_state.run_id = row["id"]
                st.session_state.pending = None
                st.session_state.brief_json = row["brief_json"]
                st.rerun()
            payload = None
            if row["pending_interrupt_json"]:
                try:
                    payload = json.loads(row["pending_interrupt_json"])
                except Exception:
                    payload = None
            if payload and row["status"] == "awaiting_user":
                # Paused at an interrupt: show its form, then Command(resume=...)
                if col2.button("Resume", key=f"resume_{row['id']}"):
                    st.session_state.run_id = row["id"]
                    st.session_state.pending = payload
                    st.session_state.brief_json = None
                    st.rerun()
            elif row["status"] in ("started", "running", "cancelled", "failed"):
                # No live interrupt, but the checkpoint may hold pending tasks
                # (browser closed / server restarted / stopped mid-run).
                if col2.button("Continue", key=f"continue_{row['id']}"):
                    _continue_run(row["id"])
                    st.rerun()


def main() -> None:
    _load_local_env()
    st.set_page_config(page_title="Talent Market Scout", layout="wide")
    if not st.session_state.get("user_id"):
        _login_screen()
        return

    st.sidebar.write(f"Signed in as **{st.session_state.get('username')}**")
    if st.sidebar.button("Log out"):
        for key in ["user_id", "username", "run_id", "pending", "brief_json"]:
            st.session_state.pop(key, None)
        st.rerun()

    _new_request_form()
    _current_run_area()
    st.divider()
    _runs_list()


if __name__ == "__main__":
    main()
