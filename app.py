
import os
import html
import tempfile
import streamlit as st
from dotenv import load_dotenv

from utils.audio_processor import process_input
from core.transcriber import transcribe_all
from core.summarizer import summarize, generate_title
from core.extractor import (
    extract_action_items,
    extract_key_decisions,
    extract_questions
)
from core.rag_engine import build_rag_chain, ask_question

load_dotenv()

# ==================================================
# PAGE CONFIG
# ==================================================

st.set_page_config(
    page_title="MeetMind | AI Meeting Intelligence",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================================================
# CUSTOM CSS
# ==================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --bg: #0b1020;
    --surface: #131b2e;
    --surface2: #19243a;
    --border: #263550;
    --purple: #9274ff;
    --cyan: #45d6df;
    --text: #edf1ff;
    --muted: #94a3b8;
}

.stApp {
    background: var(--bg);
    color: var(--text);
    font-family: 'Inter', sans-serif;
}

[data-testid="stSidebar"] {
    background: #10182a;
    border-right: 1px solid var(--border);
}

.block-container {
    max-width: 1250px;
    padding-top: 2rem;
    padding-bottom: 4rem;
}

h1, h2, h3 {
    color: var(--text) !important;
    font-family: 'Inter', sans-serif !important;
}

p, label {
    color: var(--muted);
}

.hero {
    padding: 32px;
    border-radius: 20px;
    background: linear-gradient(120deg, #20264c, #172c42);
    border: 1px solid #35436a;
    margin-bottom: 28px;
}

.hero h1 {
    font-size: 36px;
    font-weight: 800;
    margin-bottom: 8px;
}

.hero p {
    color: #bac7e6;
    font-size: 15px;
}

.eyebrow {
    color: var(--cyan);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    margin-bottom: 12px;
}

.panel {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 15px;
    padding: 22px;
    margin-bottom: 16px;
}

.metric-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 20px;
    min-height: 110px;
}

.metric-label {
    color: var(--muted);
    font-size: 12px;
    margin-bottom: 12px;
}

.metric-value {
    color: var(--text);
    font-size: 22px;
    font-weight: 700;
}

.upload-panel {
    background: linear-gradient(145deg, #17243c, #151b31);
    border: 1px solid #35436a;
    border-radius: 18px;
    padding: 25px;
}

.stTextInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {
    background: var(--surface2) !important;
    color: white !important;
    border-color: var(--border) !important;
    border-radius: 9px !important;
}

.stButton button,
.stDownloadButton button {
    background: linear-gradient(100deg, #7957f5, #527de9);
    color: white;
    border: none;
    border-radius: 9px;
    font-weight: 700;
    min-height: 42px;
}

.stButton button:hover,
.stDownloadButton button:hover {
    border: 1px solid #a69aff;
    color: white;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 12px;
    background: transparent;
}

.stTabs [data-baseweb="tab"] {
    color: var(--muted);
    font-weight: 600;
}

[data-testid="stChatMessage"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
}

.status-card {
    background: var(--surface);
    padding: 12px 15px;
    border: 1px solid var(--border);
    border-radius: 10px;
    margin: 7px 0;
    font-size: 13px;
}

.footer {
    text-align: center;
    color: #71809c;
    font-size: 12px;
    margin-top: 50px;
}

hr {
    border-color: var(--border);
}

</style>
""", unsafe_allow_html=True)


# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "result": None,
    "chat_history": [],
    "history": [],
    "pipeline_steps": {},
    "page": "Dashboard"
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def show_metric(label, value, icon):

    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{icon} {label}</div>
        <div class="metric-value">{value}</div>
    </div>
    """, unsafe_allow_html=True)


def show_pipeline_status():

    steps = [
        ("audio", "Audio Processing", "🎧"),
        ("transcript", "Transcription", "📝"),
        ("title", "Title Generation", "🏷️"),
        ("summary", "Summarization", "✨"),
        ("extract", "Information Extraction", "🔍"),
        ("rag", "RAG Knowledge Engine", "🧠")
    ]

    for key, label, icon in steps:

        status = st.session_state.pipeline_steps.get(
            key, "pending"
        )

        if status == "done":
            symbol = "🟢"
            message = "Completed"

        elif status == "active":
            symbol = "🔵"
            message = "Processing..."

        else:
            symbol = "⚪"
            message = "Waiting"

        st.markdown(
            f"""
            <div class="status-card">
                {symbol} {icon} <b>{label}</b>
                <span style="float:right">{message}</span>
            </div>
            """,
            unsafe_allow_html=True
        )


def reset_workspace():

    st.session_state.result = None
    st.session_state.chat_history = []
    st.session_state.pipeline_steps = {}
    st.session_state.page = "Dashboard"


# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    st.markdown("""
    <div style="padding:15px 5px">
        <div style="font-size:27px;font-weight:800;color:#a993ff">
            ◈ MeetMind
        </div>
        <div style="font-size:11px;color:#94a3b8;letter-spacing:2px">
            AI MEETING INTELLIGENCE
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown("### Workspace")

    page = st.radio(
        "Navigation",
        ["Dashboard", "Meeting History", "Settings"],
        index=["Dashboard", "Meeting History", "Settings"].index(
            st.session_state.page
        ),
        label_visibility="collapsed"
    )

    st.session_state.page = page

    st.divider()

    st.markdown("### Current Meeting")

    if st.session_state.result:

        st.success("Analysis Ready")

        st.caption(
            st.session_state.result["title"]
        )

    else:

        st.caption("No active meeting analysis.")

    st.divider()

    st.markdown("### Pipeline Status")

    if st.session_state.pipeline_steps:
        show_pipeline_status()
    else:
        st.caption("Processing status will appear here.")

    st.divider()

    st.caption("MeetMind AI · Meeting Intelligence")


# ==================================================
# MAIN HERO
# ==================================================

st.markdown("""
<div class="hero">

    <div class="eyebrow">
        YOUR AI-POWERED WORKSPACE
    </div>

    <h1>Turn conversations into clarity.</h1>

    <p>
        Transform meetings into meaningful insights.
        Generate summaries, discover decisions,
        extract action items and chat with your meetings.
    </p>

</div>
""", unsafe_allow_html=True)


# ==================================================
# DASHBOARD
# ==================================================

if st.session_state.page == "Dashboard":

    # ----------------------------------------------
    # INPUT SECTION
    # ----------------------------------------------

    st.markdown("## Start a New Analysis")

    st.markdown("""
    <div class="upload-panel">
        <div style="font-size:24px">🎬</div>
        <h3>Your meeting, understood by AI.</h3>
        <p>
            Choose your source and let MeetMind
            generate your meeting intelligence report.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")

    source_type = st.radio(
        "Choose meeting source",
        [
            "Google Meet",
            "YouTube",
            "Upload Media"
        ],
        horizontal=True
    )

    source = None

    if source_type == "Google Meet":

        st.markdown("### 🔗 Google Meet Recording")

        source = st.text_input(
            "Google Meet URL",
            placeholder="https://meet.google.com/..."
            ,
            key="meet_url"
        )

        st.caption(
            "MeetMind will use your existing meeting bot "
            "to join and record the meeting."
        )

    elif source_type == "YouTube":

        st.markdown("### ▶ YouTube Video")

        source = st.text_input(
            "YouTube URL",
            placeholder="Paste your YouTube video link...",
            key="youtube_url"
        )

    else:

        st.markdown("### 📁 Upload Video / Audio")

        uploaded_file = st.file_uploader(
            "Choose your meeting recording",
            type=[
                "mp3",
                "wav",
                "mp4",
                "m4a",
                "mpeg",
                "mpga",
                "webm",
                "ogg",
                "flac"
            ],
            key="media_upload"
        )

        if uploaded_file:

            st.success(
                f"Selected: {uploaded_file.name}"
            )

    language = st.selectbox(
        "Transcript Language",
        ["english", "hinglish"],
        format_func=lambda x: (
            "English" if x == "english" else "Hinglish"
        )
    )

    st.write("")

    run_btn = st.button(
        "✦ Analyse Meeting",
        use_container_width=True
    )

    # ----------------------------------------------
    # PROCESSING PIPELINE
    # ----------------------------------------------

    if run_btn:

        if source_type in ["Google Meet", "YouTube"]:

            if not source or not source.strip():

                st.warning("Please enter a valid URL.")

                st.stop()

        elif source_type == "Upload Media":

            if not uploaded_file:

                st.warning("Please upload an audio/video file.")

                st.stop()

        # Save uploaded media to a temporary local file

        if source_type == "Upload Media":

            os.makedirs("uploads", exist_ok=True)

            suffix = os.path.splitext(
                uploaded_file.name
            )[1]

            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=suffix,
                dir="uploads"
            ) as temp_file:

                temp_file.write(
                    uploaded_file.getbuffer()
                )

                source = temp_file.name

        # Preserve previous meeting in history

        if st.session_state.result:

            previous = st.session_state.result

            st.session_state.history.append({
                "title": previous["title"],
                "summary": previous["summary"]
            })

        st.session_state.result = None
        st.session_state.chat_history = []
        st.session_state.pipeline_steps = {}

        status_area = st.status(
            "Preparing your meeting analysis...",
            expanded=True
        )

        def update_step(key, state):

            st.session_state.pipeline_steps[key] = state

        try:

            with status_area:

                # STEP 1: AUDIO PROCESSING

                st.write("🎧 Processing audio...")

                update_step("audio", "active")

                chunks = process_input(source)

                update_step("audio", "done")

                # STEP 2: TRANSCRIPTION

                st.write("📝 Generating transcript...")

                update_step("transcript", "active")

                transcript = transcribe_all(
                    chunks,
                    language
                )

                update_step("transcript", "done")

                # STEP 3: TITLE

                st.write("🏷️ Generating meeting title...")

                update_step("title", "active")

                title = generate_title(transcript)

                update_step("title", "done")

                # STEP 4: SUMMARY

                st.write("✨ Creating meeting summary...")

                update_step("summary", "active")

                summary = summarize(transcript)

                update_step("summary", "done")

                # STEP 5: INFORMATION EXTRACTION

                st.write("🔍 Extracting important information...")

                update_step("extract", "active")

                action_items = extract_action_items(
                    transcript
                )

                decisions = extract_key_decisions(
                    transcript
                )

                questions = extract_questions(
                    transcript
                )

                update_step("extract", "done")

                # STEP 6: RAG ENGINE

                st.write("🧠 Building RAG knowledge engine...")

                update_step("rag", "active")

                rag_chain = build_rag_chain(transcript)

                update_step("rag", "done")

                # SAVE RESULT

                st.session_state.result = {
                    "title": title,
                    "transcript": transcript,
                    "summary": summary,
                    "action_items": action_items,
                    "key_decisions": decisions,
                    "open_questions": questions,
                    "rag_chain": rag_chain
                }

                status_area.update(
                    label="Meeting analysis completed!",
                    state="complete",
                    expanded=False
                )

            st.rerun()

        except Exception as e:

            status_area.update(
                label="Analysis failed",
                state="error",
                expanded=True
            )

            st.error(f"Something went wrong: {e}")

    # ----------------------------------------------
    # RESULTS DASHBOARD
    # ----------------------------------------------

    if st.session_state.result:

        r = st.session_state.result

        st.divider()

        st.markdown("## Meeting Overview")

        safe_title = html.escape(
            str(r["title"])
        )

        st.markdown(f"""
        <div class="panel">

            <div style="color:#9274ff;font-size:11px;
                        font-weight:700;letter-spacing:2px">
                ANALYSIS REPORT
            </div>

            <div style="font-size:25px;font-weight:800;
                        color:#edf1ff;margin-top:12px">
                {safe_title}
            </div>

            <div style="color:#94a3b8;font-size:12px;
                        margin-top:10px">
                Your AI-generated meeting intelligence report
            </div>

        </div>
        """, unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)

        with col1:
            show_metric("Transcript", "Ready", "📝")

        with col2:
            show_metric("Summary", "Generated", "✨")

        with col3:
            show_metric("Knowledge Base", "Active", "🧠")

        st.write("")

        # RESULTS TABS

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "✨ Summary",
            "🎯 Action Items",
            "🔑 Decisions",
            "📝 Transcript",
            "💬 AI Chat"
        ])

        # SUMMARY

        with tab1:

            st.markdown("### Meeting Summary")

            st.markdown('<div class="panel">', unsafe_allow_html=True)

            st.write(r["summary"])

            st.markdown('</div>', unsafe_allow_html=True)

        # ACTION ITEMS

        with tab2:

            st.markdown("### Important Action Items")

            st.markdown('<div class="panel">', unsafe_allow_html=True)

            st.write(r["action_items"])

            st.markdown('</div>', unsafe_allow_html=True)

            st.caption(
                "Tasks and follow-ups identified from the meeting."
            )

        # DECISIONS AND QUESTIONS

        with tab3:

            st.markdown("### Key Decisions")

            st.markdown('<div class="panel">', unsafe_allow_html=True)

            st.write(r["key_decisions"])

            st.markdown('</div>', unsafe_allow_html=True)

            st.markdown("### Open Questions")

            st.markdown('<div class="panel">', unsafe_allow_html=True)

            st.write(r["open_questions"])

            st.markdown('</div>', unsafe_allow_html=True)

        # TRANSCRIPT

        with tab4:

            st.markdown("### Full Transcript")

            transcript = str(r["transcript"])

            st.download_button(
                "⬇ Download Transcript",
                data=transcript,
                file_name="meeting_transcript.txt",
                mime="text/plain"
            )

            st.text_area(
                "Transcript",
                value=transcript,
                height=450,
                disabled=True,
                label_visibility="collapsed"
            )

        # AI CHAT

        with tab5:

            st.markdown("### Chat with your Meeting")

            st.caption(
                "Ask questions based on your meeting transcript."
            )

            for msg in st.session_state.chat_history:

                with st.chat_message(msg["role"]):

                    st.markdown(msg["content"])

            user_input = st.chat_input(
                "Ask something about your meeting..."
            )

            if user_input:

                st.session_state.chat_history.append({
                    "role": "user",
                    "content": user_input
                })

                with st.chat_message("user"):
                    st.markdown(user_input)

                with st.chat_message("assistant"):

                    with st.spinner("Thinking..."):

                        try:

                            answer = ask_question(
                                r["rag_chain"],
                                user_input
                            )

                            st.markdown(answer)

                            st.session_state.chat_history.append({
                                "role": "assistant",
                                "content": answer
                            })

                        except Exception as e:

                            st.error(
                                f"Unable to generate answer: {e}"
                            )

                st.rerun()

            if st.session_state.chat_history:

                if st.button("Clear Conversation"):

                    st.session_state.chat_history = []

                    st.rerun()

        st.divider()

        if st.button(
            "↻ Analyse Another Meeting",
            use_container_width=True
        ):

            reset_workspace()

            st.rerun()


# ==================================================
# MEETING HISTORY
# ==================================================

elif st.session_state.page == "Meeting History":

    st.markdown("## Meeting History")

    st.caption(
        "Your previously analysed meetings in this session."
    )

    history = st.session_state.history.copy()

    if st.session_state.result:

        history.append({
            "title": st.session_state.result["title"],
            "summary": st.session_state.result["summary"]
        })

    if history:

        for i, meeting in enumerate(reversed(history), 1):

            with st.expander(
                f"🎧 {meeting['title']}"
            ):

                st.write(meeting["summary"])

    else:

        st.info(
            "No meeting history yet. Analyse your first meeting "
            "to see it here."
        )


# ==================================================
# SETTINGS
# ==================================================

elif st.session_state.page == "Settings":

    st.markdown("## Settings")

    st.caption("MeetMind workspace preferences.")

    st.markdown("### Application Information")

    st.markdown("""
    <div class="panel">
        <h3>◈ MeetMind</h3>
        <p>AI Meeting Intelligence Platform</p>
        <p>Built using Streamlit, Whisper, LangChain and RAG.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Supported Input Sources")

    st.write("🎥 Google Meet")
    st.write("▶ YouTube")
    st.write("📁 Audio / Video Upload")

    st.markdown("### Transcript Languages")

    st.write("English")
    st.write("Hinglish")


# ==================================================
# FOOTER
# ==================================================

st.markdown("""
<div class="footer">
    MEETMIND · AI MEETING INTELLIGENCE
    <br><br>
    Built with Streamlit, Whisper, LangChain and RAG
</div>
""", unsafe_allow_html=True)

