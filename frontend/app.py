import streamlit as st
import requests
import json
import uuid
import os

# ── Config ───────────────────────────────────────────────────────────────────
# Local UV: http://localhost:8000/api/v1
# Docker:   http://backend:8000/api/v1  (set via env var in docker-compose)
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

st.set_page_config(page_title="VaultIQ", page_icon="🔐", layout="wide")

st.title("🔐 VaultIQ – RAG PDF Chatbot")
st.subheader("Your Intelligent Document Assistant")
st.markdown("---")

# ── Session State ─────────────────────────────────────────────────────────────
if 'threads' not in st.session_state:
    st.session_state.threads = [{'id': str(uuid.uuid4()), 'title': 'New Chat', 'messages': []}]
if 'current_thread_id' not in st.session_state:
    st.session_state.current_thread_id = st.session_state.threads[0]['id']
if 'processed' not in st.session_state:
    st.session_state.processed = False
if 'collection_id' not in st.session_state:
    st.session_state.collection_id = None


def get_current_thread():
    return next((t for t in st.session_state.threads if t['id'] == st.session_state.current_thread_id), None)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("📂 Upload PDFs")
    uploaded_files = st.file_uploader(
        'Upload your pdf files',
        type=['pdf'],
        accept_multiple_files=True
    )

    if uploaded_files and st.button('Process Document', type='primary'):
        with st.spinner('Processing...'):
            files_payload = [
                ("files", (f.name, f.getvalue(), "application/pdf"))
                for f in uploaded_files
            ]
            try:
                resp = requests.post(
                    f"{API_BASE}/ingest",
                    files=files_payload,
                    timeout=120
                )
                resp.raise_for_status()
                data = resp.json()
                st.session_state.collection_id = data["collection"]
                st.session_state.processed = True
                st.toast("Documents processed successfully!")
                st.rerun()
            except requests.exceptions.RequestException as e:
                detail = ""
                try:
                    detail = e.response.json().get("detail", "")
                except Exception:
                    pass
                st.error(f"❌ Failed: {detail or str(e)}")

    st.divider()

    if st.button('➕ New Chat', use_container_width=True):
        new_id = str(uuid.uuid4())
        st.session_state.threads.insert(0, {'id': new_id, 'title': 'New Chat', 'messages': []})
        st.session_state.current_thread_id = new_id
        # Clear backend memory for new session
        try:
            requests.delete(f"{API_BASE}/chat/{new_id}", timeout=5)
        except Exception:
            pass
        st.rerun()

    st.subheader("📜 Recent Chats")
    for thread in st.session_state.threads:
        if st.button(f"💬 {thread['title']}", key=thread['id'], use_container_width=True):
            st.session_state.current_thread_id = thread['id']
            st.rerun()


# ── Chat Display ──────────────────────────────────────────────────────────────
curr = get_current_thread()
chat_container = st.container()

with chat_container:
    for msg in curr['messages']:
        with st.chat_message(msg['role']):
            st.markdown(msg['content'])

# ── Chat Logic ────────────────────────────────────────────────────────────────
if st.session_state.processed:
    if query := st.chat_input('Ask a question...'):
        if not curr['messages']:
            curr['title'] = query[:30] + "..."

        curr['messages'].append({'role': 'user', 'content': query})
        with chat_container:
            with st.chat_message('user'):
                st.markdown(query)

            with st.chat_message('assistant'):
                placeholder = st.empty()
                full_response = ""

                try:
                    with requests.post(
                        f"{API_BASE}/chat",
                        json={
                            "question": query,
                            "session_id": curr["id"],
                            "collection_id": st.session_state.collection_id,
                        },
                        stream=True,
                        timeout=60,
                    ) as resp:
                        resp.raise_for_status()
                        for line in resp.iter_lines():
                            if not line:
                                continue
                            decoded = line.decode("utf-8")
                            if not decoded.startswith("data: "):
                                continue
                            payload = decoded[6:]
                            if payload == "[DONE]":
                                break
                            elif payload.startswith("[ERROR]"):
                                st.error(payload.replace("[ERROR]", "").strip())
                                break
                            elif payload.startswith("[SOURCES]"):
                                pass  # sources ignore in UI for simplicity
                            else:
                                token = payload.replace("\\n", "\n")
                                full_response += token
                                placeholder.markdown(full_response + "▌")

                    placeholder.markdown(full_response)

                except requests.exceptions.RequestException as e:
                    full_response = f"⚠️ Could not reach the backend: {str(e)}"
                    placeholder.markdown(full_response)

                curr['messages'].append({'role': 'assistant', 'content': full_response})

        st.rerun()
else:
    st.info('👋 Welcome! Please upload and process a PDF to start chatting.')





# import streamlit as st
# import requests
# import json
# import uuid
# import os

# # ── Config ───────────────────────────────────────────────────────────────────
# API_BASE = os.getenv("API_BASE_URL", "http://backend:8000/api/v1")

# st.set_page_config(
#     page_title="VaultIQ",
#     page_icon="🔐",
#     layout="wide",
#     initial_sidebar_state="expanded",
# )

# # ── Custom CSS ────────────────────────────────────────────────────────────────
# st.markdown("""
# <style>
#     /* Sidebar */
#     [data-testid="stSidebar"] { background-color: #0f1117; }
#     [data-testid="stSidebar"] .stButton > button {
#         background: #1e2130;
#         color: #e0e0e0;
#         border: 1px solid #2d3250;
#         border-radius: 8px;
#         text-align: left;
#         width: 100%;
#     }
#     [data-testid="stSidebar"] .stButton > button:hover {
#         background: #2d3250;
#         border-color: #4f6ef7;
#     }
#     /* Main area */
#     .main-header {
#         font-size: 2rem;
#         font-weight: 700;
#         background: linear-gradient(90deg, #4f6ef7, #a78bfa);
#         -webkit-background-clip: text;
#         -webkit-text-fill-color: transparent;
#         margin-bottom: 0;
#     }
#     .sub-header { color: #9ca3af; font-size: 0.95rem; margin-top: 0; }
#     /* Source badge */
#     .source-badge {
#         display: inline-block;
#         background: #1e2130;
#         border: 1px solid #2d3250;
#         border-radius: 4px;
#         padding: 2px 8px;
#         font-size: 0.75rem;
#         color: #9ca3af;
#         margin: 2px;
#     }
# </style>
# """, unsafe_allow_html=True)


# # ── Session State ─────────────────────────────────────────────────────────────
# def init_session():
#     if "threads" not in st.session_state:
#         st.session_state.threads = []
#     if "current_thread_id" not in st.session_state:
#         st.session_state.current_thread_id = None
#     if "collection_id" not in st.session_state:
#         st.session_state.collection_id = None
#     if "docs_processed" not in st.session_state:
#         st.session_state.docs_processed = False


# def create_thread(title: str = "New Chat") -> dict:
#     thread = {
#         "id": str(uuid.uuid4()),
#         "title": title,
#         "messages": [],
#     }
#     st.session_state.threads.insert(0, thread)
#     st.session_state.current_thread_id = thread["id"]
#     return thread


# def get_current_thread() -> dict | None:
#     return next(
#         (t for t in st.session_state.threads if t["id"] == st.session_state.current_thread_id),
#         None,
#     )


# init_session()

# # ── Sidebar ───────────────────────────────────────────────────────────────────
# with st.sidebar:
#     st.markdown("## 🔐 VaultIQ")
#     st.markdown("*Your intelligent document vault*")
#     st.divider()

#     st.markdown("### 📂 Upload Documents")
#     uploaded_files = st.file_uploader(
#         "Drop PDF files here",
#         type=["pdf"],
#         accept_multiple_files=True,
#         label_visibility="collapsed",
#     )

#     if uploaded_files and st.button("⚡ Process Documents", type="primary", use_container_width=True):
#         with st.spinner("Processing your documents..."):
#             files_payload = [
#                 ("files", (f.name, f.getvalue(), "application/pdf"))
#                 for f in uploaded_files
#             ]
#             try:
#                 resp = requests.post(f"{API_BASE}/ingest", files=files_payload, timeout=120)
#                 resp.raise_for_status()
#                 data = resp.json()
#                 st.session_state.collection_id = data["collection"]
#                 st.session_state.docs_processed = True

#                 # Auto-create first thread on upload
#                 if not st.session_state.threads:
#                     create_thread()

#                 st.success(f"✅ {data['chunks_stored']} chunks stored")
#                 st.rerun()
#             except requests.exceptions.RequestException as e:
#                 detail = ""
#                 try:
#                     detail = e.response.json().get("detail", "")
#                 except Exception:
#                     pass
#                 st.error(f"❌ Processing failed: {detail or str(e)}")

#     st.divider()

#     if st.button("➕ New Chat", use_container_width=True):
#         thread = create_thread()
#         # Clear backend memory for the new session
#         try:
#             requests.delete(f"{API_BASE}/chat/{thread['id']}", timeout=5)
#         except Exception:
#             pass
#         st.rerun()

#     # Thread list
#     if st.session_state.threads:
#         st.markdown("### 💬 Chats")
#         for thread in st.session_state.threads:
#             label = f"{'▶ ' if thread['id'] == st.session_state.current_thread_id else ''}{thread['title']}"
#             if st.button(label, key=f"thread_{thread['id']}", use_container_width=True):
#                 st.session_state.current_thread_id = thread["id"]
#                 st.rerun()

#     # Health check (collapsed by default)
#     with st.expander("🩺 API Health"):
#         try:
#             h = requests.get(f"{API_BASE}/health", timeout=5).json()
#             st.json(h)
#         except Exception as e:
#             st.error(f"Cannot reach API: {e}")


# # ── Main Area ─────────────────────────────────────────────────────────────────
# st.markdown('<p class="main-header">VaultIQ</p>', unsafe_allow_html=True)
# st.markdown('<p class="sub-header">Ask anything about your uploaded documents</p>', unsafe_allow_html=True)
# st.markdown("---")

# if not st.session_state.docs_processed:
#     st.info("👋 Upload and process a PDF from the sidebar to start chatting.")
#     st.stop()

# # Ensure at least one thread exists
# if not st.session_state.threads:
#     create_thread()

# curr = get_current_thread()
# if curr is None:
#     st.session_state.current_thread_id = st.session_state.threads[0]["id"]
#     curr = st.session_state.threads[0]

# # Display message history
# for msg in curr["messages"]:
#     with st.chat_message(msg["role"]):
#         st.markdown(msg["content"])
#         if msg.get("sources"):
#             src_html = "".join(f'<span class="source-badge">📄 {s}</span>' for s in msg["sources"])
#             st.markdown(f'<div style="margin-top:6px">{src_html}</div>', unsafe_allow_html=True)

# # Chat input
# if query := st.chat_input("Ask a question about your documents..."):

#     # Auto-title thread from first message
#     if not curr["messages"]:
#         curr["title"] = query[:35] + ("..." if len(query) > 35 else "")

#     curr["messages"].append({"role": "user", "content": query})
#     with st.chat_message("user"):
#         st.markdown(query)

#     # Stream assistant response
#     with st.chat_message("assistant"):
#         placeholder = st.empty()
#         full_response = ""
#         sources = []

#         try:
#             with requests.post(
#                 f"{API_BASE}/chat",
#                 json={
#                     "question": query,
#                     "session_id": curr["id"],
#                     "collection_id": st.session_state.collection_id,
#                 },
#                 stream=True,
#                 timeout=60,
#             ) as resp:
#                 resp.raise_for_status()

#                 for line in resp.iter_lines():
#                     if not line:
#                         continue
#                     decoded = line.decode("utf-8")
#                     if not decoded.startswith("data: "):
#                         continue

#                     payload = decoded[6:]  # strip "data: "

#                     if payload == "[DONE]":
#                         break
#                     elif payload.startswith("[ERROR]"):
#                         st.error(payload.replace("[ERROR]", "").strip())
#                         break
#                     elif payload.startswith("[SOURCES]"):
#                         raw = payload.replace("[SOURCES]", "").strip()
#                         try:
#                             sources = json.loads(raw)
#                         except Exception:
#                             sources = []
#                     else:
#                         # Unescape newlines
#                         token = payload.replace("\\n", "\n")
#                         full_response += token
#                         placeholder.markdown(full_response + "▌")

#                 placeholder.markdown(full_response)

#                 if sources:
#                     src_html = "".join(f'<span class="source-badge">📄 {s}</span>' for s in sources)
#                     st.markdown(f'<div style="margin-top:6px">{src_html}</div>', unsafe_allow_html=True)

#         except requests.exceptions.RequestException as e:
#             full_response = f"⚠️ Could not reach the backend: {str(e)}"
#             placeholder.markdown(full_response)

#     curr["messages"].append({
#         "role": "assistant",
#         "content": full_response,
#         "sources": sources,
#     })
#     st.rerun()
