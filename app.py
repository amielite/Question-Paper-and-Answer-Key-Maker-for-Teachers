"""ExamForge: upload study material, get an exam paper. Run with:  streamlit run app.py"""
import os
import uuid
from pathlib import Path

import streamlit as st
from pypdf import PdfReader

import bank
import exporter
import generator as gen

st.set_page_config(page_title="ExamForge | AI Exam Paper Generator", page_icon="📝", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'style.css').read_text()}</style>", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("questions", [])
ss.setdefault("material", "")
ss.setdefault("flash", None)
TYPE_LABEL = {"mcq": "MCQ", "short": "Short", "long": "Long"}


# ---------------------------------------------------------------- helpers
def keys(qid):
    return {"q": f"{qid}_q", "a": f"{qid}_a", "d": f"{qid}_d", "m": f"{qid}_m", "o": [f"{qid}_o{i}" for i in range(4)]}


def init_keys(q, force=False):
    k = keys(q["id"])
    vals = {k["q"]: q["question"], k["a"]: q["answer"], k["d"]: q["difficulty"], k["m"]: q["marks"]}
    vals.update({k["o"][i]: q["options"][i] for i in range(len(q["options"]))})
    for key, v in vals.items():
        if force or key not in ss:
            ss[key] = v


def sync_all():
    """Copy edited widget values back into the question dicts."""
    for q in ss.questions:
        k = keys(q["id"])
        if k["q"] not in ss:
            continue
        q["question"], q["answer"] = ss[k["q"]], ss[k["a"]]
        q["difficulty"], q["marks"] = ss[k["d"]], int(ss[k["m"]])
        if q["type"] == "mcq":
            q["options"] = [ss[x] for x in k["o"]]


def cb_delete(qid):
    sync_all()
    ss.questions = [q for q in ss.questions if q["id"] != qid]


def cb_regen(qid):
    sync_all()
    q = next(x for x in ss.questions if x["id"] == qid)
    try:
        new = gen.regenerate_question(api_key, model, ss.material, q, ss.questions)
        q.update({k: new[k] for k in ("question", "options", "answer")})
        init_keys(q, force=True)
        ss.flash = ("success", "Question regenerated.")
    except Exception as e:  # noqa: BLE001
        ss.flash = ("error", f"Could not regenerate: {e}")


def cb_save_bank(qid):
    sync_all()
    q = next(x for x in ss.questions if x["id"] == qid)
    n = bank.save([q], ss.get("subject", "General"))
    ss.flash = ("success", "Saved to question bank." if n else "Already in the question bank.")


def cb_add_blank(qtype):
    q = gen._clean({"question": "New question: edit me", "options": ["", "", "", ""], "answer": "A" if qtype == "mcq" else ""},
                   qtype=qtype, marks=1, difficulty="medium")
    ss.questions.append(q)


def total_marks():
    return sum(int(q["marks"]) for q in ss.questions)


def meta():
    return {"school": ss.get("school", ""), "exam": ss.get("exam", "Examination"), "subject": ss.get("subject", ""),
            "duration": ss.get("duration", 60), "total_marks": total_marks()}


def badge(q):
    return (f"<span class='badge b-type'>{TYPE_LABEL[q['type']]}</span>"
            f"<span class='badge b-{q['difficulty']}'>{q['difficulty']}</span>"
            f"<span class='badge b-marks'>{q['marks']} mark{'s' if q['marks'] != 1 else ''}</span>")


sync_all()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### ⚙️ Gemini settings")
    api_key = st.text_input("API key", value=os.getenv("GEMINI_API_KEY", ""), type="password",
                            help="Get a free key at aistudio.google.com. Or set the GEMINI_API_KEY environment variable.")
    model = st.text_input("Model", value=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    st.caption("Your key stays in this session and is only sent to Google's Gemini API.")
    st.markdown("---")
    st.markdown("**Flow**\n\n1. Create  →  2. Edit  →  3. Export  →  4. Reuse from bank")

# ---------------------------------------------------------------- hero
st.markdown("""
<div class="hero">
  <h1>📝 ExamForge</h1>
  <p>Upload study material. Get a balanced, ready-to-print exam paper with an answer key.</p>
  <div class="chips"><span>PDF or pasted text</span><span>MCQ · Short · Long</span>
  <span>Easy · Medium · Hard balance</span><span>Edit · Regenerate</span><span>PDF paper + key</span><span>Question bank</span></div>
</div>""", unsafe_allow_html=True)

if ss.flash:
    getattr(st, ss.flash[0])(ss.flash[1])
    ss.flash = None

tab_create, tab_edit, tab_export, tab_bank = st.tabs(["① Create", "② Edit paper", "③ Export PDF", "④ Question bank"])

# ---------------------------------------------------------------- 1. CREATE
with tab_create:
    left, right = st.columns([1.1, 1])
    with left:
        st.markdown("#### Study material")
        up = st.file_uploader("Upload a PDF", type=["pdf"])
        pasted = st.text_area("…or paste the chapter text", height=210, placeholder="Paste the chapter text here")
        c1, c2 = st.columns(2)
        c1.text_input("School / College name", key="school", placeholder="Optional")
        c2.text_input("Exam title", key="exam", value="Unit Test 1")
        c3, c4 = st.columns(2)
        c3.text_input("Subject", key="subject", value="General")
        c4.number_input("Duration (minutes)", 10, 300, 60, step=5, key="duration")
    with right:
        st.markdown("#### Paper blueprint")
        a, b, c = st.columns(3)
        n_mcq = a.number_input("MCQs", 0, 50, 10)
        n_short = b.number_input("Short", 0, 30, 5)
        n_long = c.number_input("Long", 0, 15, 2)
        a, b, c = st.columns(3)
        m_mcq = a.number_input("Marks / MCQ", 1, 10, 1)
        m_short = b.number_input("Marks / short", 1, 20, 3)
        m_long = c.number_input("Marks / long", 1, 30, 5)
        total = n_mcq * m_mcq + n_short * m_short + n_long * m_long
        st.markdown(f"<div class='card'><b>Total marks: {total}</b> &nbsp;·&nbsp; {n_mcq + n_short + n_long} questions</div>",
                    unsafe_allow_html=True)

        st.markdown("**Difficulty balance**")
        presets = {"Balanced (30 / 50 / 20)": (30, 50, 20), "Easy-leaning (50 / 35 / 15)": (50, 35, 15),
                   "Challenging (15 / 40 / 45)": (15, 40, 45), "Custom": None}
        choice = st.selectbox("Preset", list(presets), label_visibility="collapsed")
        if presets[choice] is None:
            e = st.slider("Easy %", 0, 100, 30)
            md = st.slider("Medium %", 0, 100 - e, min(50, 100 - e))
            ratios = (e, md, 100 - e - md)
            st.caption(f"Hard = {100 - e - md}%")
        else:
            ratios = presets[choice]
        ratio_d = dict(zip(gen.LEVELS, ratios))

    go = st.button("✨ Generate exam paper", type="primary", use_container_width=True)
    if go:
        material = pasted.strip()
        if up is not None:
            try:
                material = "\n".join((p.extract_text() or "") for p in PdfReader(up).pages).strip() or material
            except Exception as e:  # noqa: BLE001
                st.error(f"Could not read the PDF: {e}")
        if len(material) < 200:
            st.error("Please upload a PDF or paste at least a few paragraphs of text (scanned PDFs without text won't work).")
        elif not api_key:
            st.error("Add your Gemini API key in the sidebar.")
        elif total == 0:
            st.error("Choose at least one question.")
        else:
            plan = gen.build_plan({"mcq": n_mcq, "short": n_short, "long": n_long},
                                  {"mcq": m_mcq, "short": m_short, "long": m_long}, ratio_d)
            try:
                with st.spinner("Gemini is writing your questions…"):
                    qs = gen.generate_paper(api_key, model, material, plan)
                for old in ss.questions:  # drop stale widget state
                    for key in [keys(old["id"])[x] for x in ("q", "a", "d", "m")] + keys(old["id"])["o"]:
                        ss.pop(key, None)
                ss.questions, ss.material = qs, material
                for q in qs:
                    init_keys(q)
                st.success(f"Created {len(qs)} questions. Open the **Edit paper** tab to review them.")
            except Exception as e:  # noqa: BLE001
                st.error(f"Generation failed: {e}")

# ---------------------------------------------------------------- 2. EDIT
with tab_edit:
    if not ss.questions:
        st.info("No paper yet. Generate one in the Create tab, or add questions from the question bank.")
    else:
        counts = {l: sum(q["difficulty"] == l for q in ss.questions) for l in gen.LEVELS}
        n = len(ss.questions)
        st.markdown(
            f"""<div class='stats'>
            <div class='stat'><b>{n}</b><span>Questions</span></div>
            <div class='stat'><b>{total_marks()}</b><span>Total marks</span></div>
            <div class='stat'><b>{sum(q['type'] == 'mcq' for q in ss.questions)}</b><span>MCQs</span></div>
            <div class='stat'><b>{sum(q['type'] != 'mcq' for q in ss.questions)}</b><span>Written</span></div></div>
            <div class='card'><b>Paper balance</b>
              <div class='balance'>{''.join(f"<div class='{l}' style='width:{counts[l] / n * 100:.1f}%'></div>" for l in gen.LEVELS)}</div>
              <div class='legend'>{''.join(f"<span><i class='dot' style='background:{c}'></i>{l.title()} {counts[l]}</span>"
                                           for l, c in zip(gen.LEVELS, ('#22c55e', '#f59e0b', '#ef4444')))}</div></div>""",
            unsafe_allow_html=True)

        order = {t: i for i, t in enumerate(gen.TYPES)}
        ss.questions.sort(key=lambda q: order[q["type"]])
        for num, q in enumerate(ss.questions, 1):
            init_keys(q)
            k = keys(q["id"])
            preview = (ss[k["q"]] or "")[:80]
            with st.expander(f"Q{num} · {TYPE_LABEL[q['type']]} · {ss[k['d']]} · {ss[k['m']]}m — {preview}"):
                st.markdown(badge(q), unsafe_allow_html=True)
                st.text_area("Question", key=k["q"], height=90)
                if q["type"] == "mcq":
                    cols = st.columns(2)
                    for i in range(4):
                        cols[i % 2].text_input(f"Option {'ABCD'[i]}", key=k["o"][i])
                    st.selectbox("Correct option", list("ABCD"), key=k["a"])
                else:
                    st.text_area("Model answer / marking points", key=k["a"], height=110)
                d1, d2, d3, d4, d5 = st.columns([1, 1, 1, 1, 1])
                d1.selectbox("Difficulty", gen.LEVELS, key=k["d"])
                d2.number_input("Marks", 1, 50, key=k["m"])
                d3.button("🔄 Regenerate", key=f"r{q['id']}", on_click=cb_regen, args=(q["id"],), disabled=not ss.material,
                          help=None if ss.material else "Regenerate needs the original study material from this session.",
                          use_container_width=True)
                d4.button("💾 To bank", key=f"b{q['id']}", on_click=cb_save_bank, args=(q["id"],), use_container_width=True)
                d5.button("🗑️ Delete", key=f"x{q['id']}", on_click=cb_delete, args=(q["id"],), use_container_width=True)

        st.markdown("**Add a blank question**")
        b1, b2, b3, _ = st.columns([1, 1, 1, 2])
        b1.button("➕ MCQ", on_click=cb_add_blank, args=("mcq",), use_container_width=True)
        b2.button("➕ Short", on_click=cb_add_blank, args=("short",), use_container_width=True)
        b3.button("➕ Long", on_click=cb_add_blank, args=("long",), use_container_width=True)

# ---------------------------------------------------------------- 3. EXPORT
with tab_export:
    if not ss.questions:
        st.info("Nothing to export yet.")
    else:
        sync_all()
        empty = [i for i, q in enumerate(ss.questions, 1) if not q["question"].strip()
                 or (q["type"] == "mcq" and not all(o.strip() for o in q["options"]))]
        if empty:
            st.warning(f"Question(s) {', '.join(map(str, empty))} have empty text or options. Fix them in the Edit tab.")
        m = meta()
        st.markdown(f"<div class='card'><b>{m['exam']}</b> · {m['subject']} · {m['duration']} min · "
                    f"<b>{m['total_marks']} marks</b></div>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        safe = "".join(ch if ch.isalnum() else "_" for ch in m["exam"]) or "exam"
        c1.download_button("⬇️ Download question paper (PDF)", exporter.paper_pdf(m, ss.questions),
                           file_name=f"{safe}_paper.pdf", mime="application/pdf", type="primary", use_container_width=True)
        c2.download_button("⬇️ Download answer key (PDF)", exporter.answer_key_pdf(m, ss.questions),
                           file_name=f"{safe}_answer_key.pdf", mime="application/pdf", use_container_width=True)
        st.markdown("#### Preview")
        num = 0
        for t, head in exporter.SECTIONS:
            grp = [q for q in ss.questions if q["type"] == t]
            if grp:
                st.markdown(f"**{head}**")
            for q in grp:
                num += 1
                st.markdown(f"<div class='card'>{badge(q)}<br><b>Q{num}.</b> {q['question']}"
                            + ("".join(f"<br>&nbsp;&nbsp;({'ABCD'[i]}) {o}" for i, o in enumerate(q['options'])))
                            + "</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------- 4. BANK
with tab_bank:
    st.markdown("#### Question bank")
    f1, f2, f3, f4 = st.columns(4)
    subj = f1.selectbox("Subject", [""] + bank.subjects(), format_func=lambda x: x or "All")
    typ = f2.selectbox("Type", ["", *gen.TYPES], format_func=lambda x: TYPE_LABEL.get(x, "All"))
    lvl = f3.selectbox("Level", ["", *gen.LEVELS], format_func=lambda x: x.title() or "All")
    txt = f4.text_input("Search text")
    if ss.questions and st.button("💾 Save the whole current paper to the bank"):
        sync_all()
        st.success(f"Added {bank.save(ss.questions, ss.get('subject', 'General'))} new question(s) to the bank.")
    rows = bank.search(subj, typ, lvl, txt)
    st.caption(f"{len(rows)} question(s)")
    for r in rows:
        with st.container(border=True):
            st.markdown(f"{badge(r)} <span class='badge b-marks'>{r['subject']}</span><br>{r['question']}",
                        unsafe_allow_html=True)
            x1, x2, _ = st.columns([1, 1, 4])
            if x1.button("➕ Add to paper", key=f"add{r['bank_id']}"):
                sync_all()
                nq = {k: r[k] for k in ("type", "difficulty", "marks", "question", "options", "answer")}
                nq["id"] = uuid.uuid4().hex[:8]
                ss.questions.append(nq)
                st.toast("Added to the current paper")
            if x2.button("🗑️ Remove", key=f"del{r['bank_id']}"):
                bank.delete(r["bank_id"])
                st.rerun()
