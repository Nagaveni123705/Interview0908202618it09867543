"""Interview Success Hub: run with  python -m streamlit run app.py"""
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src import storage, tools
from src.agent import InterviewAgent
from src.models import STAGES, ApplicationRecord, StarStory

load_dotenv()
st.set_page_config(page_title="Interview Success Hub", page_icon="🎯", layout="wide")
storage.ensure_storage_exists()

# ---------------- sidebar ----------------
with st.sidebar:
    st.header("🎯 Interview Hub")
    mode = st.selectbox("AI mode", ["Demo (No API Key)", "Gemini (Google AI)"])
    key = st.text_input("Gemini API key", type="password") if mode.startswith("Gemini") else ""
    if st.button("Load draft stories"):
        from scripts.seed_samples import DRAFTS
        for s in DRAFTS:
            storage.add_story(s)
        st.success("Draft stories loaded. Edit the TODOs in the Story Bank tab.")
    if st.button("Reset all my data"):
        storage.reset_all()
        st.session_state.clear()
        st.rerun()
    st.caption("Intent Routing picks the right tool. The Guardrail Check blocks numbers that are not in your resume or stories.")

provider = "gemini" if mode.startswith("Gemini") and key else "demo"
sig = (provider, key)
if st.session_state.get("sig") != sig:
    st.session_state.agent = InterviewAgent(provider=provider, api_key=key or None)
    st.session_state.sig = sig
    st.session_state.chat = []
agent: InterviewAgent = st.session_state.agent
st.session_state.setdefault("last_trace", [])

# ---------------- KPIs ----------------
rep = tools.readiness_report()
c = st.columns(5)
c[0].metric("Active applications", rep["active"])
c[1].metric("Interviews (7 days)", rep["upcoming"])
c[2].metric("Avg mock score", f"{rep['avg_score']}/5")
c[3].metric("Weakest area", rep["weakest_area"])
c[4].metric("Follow-ups due", rep["followups_due"])

left, right = st.columns([3, 2])
t_jd, t_tailor, t_audit, t_chat, t_story, t_app, t_pack, t_read = left.tabs(
    ["📄 JD & Resume", "✍️ Tailor Resume", "✅ Audit & Verify", "💬 Coach / Mock", "📚 Story Bank", "📋 Applications", "🧠 Technical Pack", "📈 Readiness"])

with t_jd:
    jd_file = st.file_uploader("Upload JD (txt, pdf, docx)", type=["txt", "pdf", "docx"], key="jdf")
    jd_text = st.text_area("Or paste job description", height=180, key="jd_text")
    if jd_file:
        jd_text = tools.extract_text(jd_file.name, jd_file.getvalue())
    rf = st.file_uploader("Upload resume (txt, pdf, docx)", type=["txt", "pdf", "docx"], key="rf")
    saved = storage.load_resume_text()
    resume_text = st.text_area("Or paste resume text", value=saved, height=180, key="resume_text")
    if rf:
        resume_text = tools.extract_text(rf.name, rf.getvalue())
    st.session_state.ctx = (jd_text, resume_text)
    cols = st.columns(3)
    for col, label, msg in zip(cols, ["Analyze JD", "Check resume vs JD", "Draft cover letter"],
                               ["analyze this JD", "check my resume against the JD", "write a cover letter"]):
        if col.button(label):
            res = agent.process(msg, jd_text, resume_text)
            st.session_state.last = res
            st.session_state.last_trace = res.trace
    res = st.session_state.get("last")
    if res:
        st.error(res.error) if not res.success else st.markdown(res.reply)
        if res.success and res.intent == "resume_gap":
            st.progress(res.payload["gap"]["ats_score"] / 100)

with t_tailor:
    st.caption("Rewrites your resume to the JD using ONLY what is already true: reorders, adopts the JD's wording for things you already did, and never invents skills or numbers.")
    jd_text, resume_text = st.session_state.get("ctx", ("", ""))
    if st.button("Tailor my resume to this JD"):
        res = agent.process("tailor my resume", jd_text, resume_text)
        st.session_state.last_trace = res.trace
        if res.success:
            st.session_state.tailor_ok = True
            st.session_state.approved = []
        else:
            st.session_state.tailor_ok = False
            st.error(res.error)
    if st.session_state.get("tailor_ok") and agent.jd:
        stories_now = storage.load_stories()
        tr = tools.tailor_resume(agent.resume_text, agent.jd, stories_now, st.session_state.get("approved", []))
        a, b = st.columns(2)
        a.metric("ATS match before", f"{tr.ats_before}/100")
        b.metric("ATS match after", f"{tr.ats_after}/100")
        st.markdown("**What changed**\n" + "\n".join(f"- {c}" for c in tr.changes))
        if tr.suggested_additions:
            st.markdown("**Optional bullets from your own stories. Tick only what is true:**")
            picks = [x for i, x in enumerate(tr.suggested_additions) if st.checkbox(x, key=f"add{i}")]
            if st.button("Apply ticked bullets"):
                st.session_state.approved = list(st.session_state.get("approved", [])) + picks
                st.rerun()
        if tr.do_not_claim:
            st.warning("Missing from your resume and not backed by your stories. Add ONLY if it is true: " + ", ".join(tr.do_not_claim))
        if tr.unsupported_numbers:
            st.error("Check these numbers, they are not in your resume or stories: " + ", ".join(tr.unsupported_numbers))
        final = st.text_area("Tailored resume (edit freely)", tr.text, height=420)
        st.session_state.tailored_text = final
        st.info("This is a DRAFT. Use the **Audit & Verify** tab to check grammar, structure and evidence and to confirm every claim before sending.")
        d1, d2 = st.columns(2)
        d1.download_button("Download draft .docx", tools.resume_to_docx_bytes(final), "draft_resume.docx")
        d2.download_button("Download draft .txt", final.encode("utf-8"), "draft_resume.txt")

with t_audit:
    from src import audit as audit_mod
    jd_text, resume_text = st.session_state.get("ctx", ("", ""))
    original = agent.resume_text or resume_text
    options = ["Original resume"] + (["Tailored draft (from Tailor tab)"] if st.session_state.get("tailored_text") else [])
    which = st.radio("Audit which version?", options, horizontal=True)
    base = original if which == "Original resume" else st.session_state.tailored_text
    if st.session_state.get("audit_src") != (which, base):
        st.session_state.audit_src = (which, base)
        st.session_state.audit_text = base
        st.session_state.confirmed = []
    def _apply_fix():
        new, ch = audit_mod.autofix(st.session_state.audit_text)
        st.session_state.audit_text = new
        st.session_state.fix_note = ch
    def _apply_proofread():
        new, note = audit_mod.llm_proofread(st.session_state.audit_text, agent.api_key, agent.model)
        st.session_state.audit_text = new
        st.session_state.fix_note = [note]
    if not st.session_state.get("audit_text", "").strip():
        st.info("Paste your resume in the JD & Resume tab first.")
    else:
        st.text_area("Text being audited (edit and it re-checks)", key="audit_text", height=300)
        b1, b2 = st.columns(2)
        b1.button("Apply safe auto-fixes (spacing, casing, bullets)", on_click=_apply_fix)
        if agent.mode == "gemini":
            b2.button("Proofread with Gemini (guarded)", on_click=_apply_proofread)
        for n in st.session_state.pop("fix_note", []):
            st.success(n)
        stories_now = storage.load_stories()
        orig_arg = original if which != "Original resume" else None
        probe = audit_mod.audit_resume(st.session_state.audit_text, agent.jd, stories_now, orig_arg)
        ids = [c.id for c in probe.claims]
        st.subheader("Claims register: confirm every claim is true and you can explain it")
        confirmed = []
        for c in probe.claims:
            tag = " 🔴 NEW" if c.source == "NEW" else ""
            if st.checkbox(f"[{c.kind}] {c.text}  (source: {c.source}){tag}", key=f"cf{c.id}"):
                confirmed.append(c.id)
        ack = st.checkbox("I have reviewed every warning below", key="warn_ack")
        arep = audit_mod.audit_resume(st.session_state.audit_text, agent.jd, stories_now, orig_arg, confirmed, ack)
        if arep.ready:
            st.success("READY TO SEND: no blocking issues, all claims confirmed, warnings reviewed.")
        else:
            st.error(f"NOT READY: {arep.blocking} blocking issue(s), {arep.unconfirmed_claims} unconfirmed claim(s)"
                     + (f", {arep.warnings} warning(s) not yet reviewed." if arep.warnings and not ack else "."))
        m = st.columns(4)
        for col, k in zip(m, ["grammar", "structure", "evidence", "truthfulness"]):
            col.metric(k.title(), f"{arep.scores[k]}/100")
        for sev, icon in (("blocking", "🔴"), ("warning", "🟡"), ("info", "🔵")):
            group = [i for i in arep.issues if i.severity == sev]
            if group:
                with st.expander(f"{icon} {sev.title()} ({len(group)})", expanded=(sev == "blocking")):
                    for i in group:
                        st.markdown(f"**[{i.category}]** {i.message}" + (f"  \n`{i.line}`" if i.line else "") + (f"  \n➡️ {i.fix}" if i.fix else ""))
        for n in arep.notes:
            st.caption(n)
        st.caption("Limits: spelling and grammar checks are rule-based and may miss or wrongly flag things. Read the final text aloud once. Nothing here can prove a claim is true; that is why you confirm each one.")
        if arep.ready:
            fin = st.session_state.audit_text
            d1, d2 = st.columns(2)
            d1.download_button("Download VERIFIED .docx", tools.resume_to_docx_bytes(fin), "verified_resume.docx")
            d2.download_button("Download VERIFIED .txt", fin.encode("utf-8"), "verified_resume.txt")
        else:
            st.button("Download locked until READY", disabled=True)

with t_chat:
    st.caption("Try: 'give me 10 questions', 'start a mock interview', 'tell me about yourself', 'how am I doing', 'I applied to Acme for Risk Analyst'.")
    for who, msg in st.session_state.chat:
        st.chat_message(who).markdown(msg)
    prompt = st.chat_input("Message the coach, or answer the current mock question")
    if prompt:
        jd_text, resume_text = st.session_state.get("ctx", ("", ""))
        res = agent.process(prompt, jd_text, resume_text)
        st.session_state.chat += [("user", prompt), ("assistant", res.reply if res.success else f"⚠️ {res.error}")]
        st.session_state.last_trace = res.trace
        st.rerun()

with t_story:
    stories = storage.load_stories()
    for s in stories:
        with st.expander(f"{s.title}  ({s.id})"):
            vals = {f: st.text_area(f.title(), getattr(s, f), key=f"{s.id}{f}") for f in ("situation", "task", "action", "result", "metrics")}
            if st.button("Save", key=f"save{s.id}"):
                storage.add_story(s.model_copy(update=vals))
                st.success("Saved")
            if st.button("Delete", key=f"del{s.id}"):
                storage.delete_story(s.id)
                st.rerun()
            st.caption("Spoken STAR draft: " + tools.build_star_answer(s.model_copy(update=vals)))
    with st.form("new_story"):
        title = st.text_input("New story title")
        skills = st.text_input("Skills (comma separated)")
        if st.form_submit_button("Add story") and title:
            storage.add_story(StarStory(id=storage.new_id("S"), title=title,
                                        skills=[x.strip() for x in skills.split(",") if x.strip()]))
            st.rerun()

with t_app:
    df = storage.load_applications()
    st.dataframe(df, width="stretch")
    with st.form("new_app"):
        a, b, d1, d2 = st.columns(4)
        co, ti = a.text_input("Company"), b.text_input("Title")
        iv, fu = d1.text_input("Interview date (YYYY-MM-DD)"), d2.text_input("Follow-up date (YYYY-MM-DD)")
        if st.form_submit_button("Add application") and co and ti:
            storage.add_application(ApplicationRecord(id=storage.new_id("APP"), company=co, title=ti,
                                                      interview_date=iv, follow_up_date=fu))
            st.rerun()
    if len(df):
        s1, s2 = st.columns(2)
        pick = s1.selectbox("Application", df["id"])
        stage = s2.selectbox("Stage", STAGES)
        if st.button("Update stage"):
            storage.update_stage(pick, stage)
            st.rerun()
    st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"), "applications.csv")
    st.download_button("Download Excel", storage.export_applications_to_excel_bytes(), "applications.xlsx")

with t_pack:
    from src.question_pack import PACK
    for p in PACK:
        with st.expander(f"{p['topic']}: {p['question']}"):
            st.markdown("\n".join(f"- {k}" for k in p["key_points"]))
            st.caption("Tie your answer to one of your own stories; do not claim experience you do not have.")

with t_read:
    st.write(rep["summary_text"])
    hist = storage.load_mock_history()
    if len(hist):
        hist["overall_score"] = hist["overall_score"].astype(float)
        st.line_chart(hist.reset_index()["overall_score"])
        st.bar_chart(hist["weakest_area"].value_counts())

right.subheader("🧠 Live Agent Trace")
for stp in st.session_state.last_trace:
    with right.expander(f"Step {stp.step_number}: {stp.phase}"):
        st.write(stp.detail)
        if stp.data:
            st.json(stp.data)
