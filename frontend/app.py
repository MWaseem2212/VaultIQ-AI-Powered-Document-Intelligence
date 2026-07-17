import streamlit as st
import requests
import json
import uuid
import os

# ── Config ───────────────────────────────────────────────────────────────────
# Local UV: http://localhost:8000/api/v1
# Docker:   http://backend:8000/api/v1  (set via env var in docker-compose)
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

st.set_page_config(page_title="DocuMind AI", page_icon="🔐", layout="wide")

st.title("🔐 DocuMind AI – RAG PDF Chatbot")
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
