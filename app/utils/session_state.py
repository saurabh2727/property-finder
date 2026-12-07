import streamlit as st
import json
import pickle
import uuid
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd

# ── File-based session persistence ───────────────────────────────────────────

SESSION_DIR = Path(__file__).parent.parent.parent / "data" / "sessions"


def _session_dir() -> Path:
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    return SESSION_DIR


def _session_path(sid: str) -> Path:
    return _session_dir() / f"{sid}.pkl"


def _cleanup_old_sessions():
    """Delete session files older than 7 days (runs once per process startup)."""
    try:
        cutoff = datetime.now() - timedelta(days=7)
        for f in _session_dir().glob("*.pkl"):
            if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
                f.unlink(missing_ok=True)
    except Exception:
        pass


def save_to_file(sid: str) -> bool:
    """Persist key session data to disk keyed by session ID."""
    if not sid:
        return False
    try:
        data = {
            'saved_at': datetime.now().isoformat(),
            'workflow_step': st.session_state.get('workflow_step', 1),
            'profile_generated': st.session_state.get('profile_generated', False),
            'data_uploaded': st.session_state.get('data_uploaded', False),
            'analysis_complete': st.session_state.get('analysis_complete', False),
        }
        if st.session_state.get('customer_profile'):
            data['customer_profile'] = st.session_state.customer_profile
        if st.session_state.get('suburb_data') is not None:
            data['suburb_data'] = st.session_state.suburb_data
        if st.session_state.get('recommendations') is not None:
            data['recommendations'] = st.session_state.recommendations

        with open(_session_path(sid), 'wb') as f:
            pickle.dump(data, f)
        return True
    except Exception:
        return False


def restore_from_file(sid: str) -> bool:
    """Restore session data from disk. Returns True if data was found."""
    if not sid:
        return False
    path = _session_path(sid)
    if not path.exists():
        return False
    try:
        with open(path, 'rb') as f:
            data = pickle.load(f)

        if data.get('customer_profile'):
            st.session_state.customer_profile = data['customer_profile']
        if data.get('suburb_data') is not None:
            st.session_state.suburb_data = data['suburb_data']
        if data.get('recommendations') is not None:
            st.session_state.recommendations = data['recommendations']

        st.session_state.profile_generated = data.get('profile_generated', False)
        st.session_state.data_uploaded = data.get('data_uploaded', False)
        st.session_state.analysis_complete = data.get('analysis_complete', False)
        st.session_state.workflow_step = data.get('workflow_step', 1)
        return True
    except Exception:
        return False


# ── Session initialisation ────────────────────────────────────────────────────

def initialize_session_state():
    """Initialize session state variables with file-based persistence across browser refreshes."""

    # ── File-based session ID (persists in URL query param) ──
    if not st.session_state.get('_file_session_loaded', False):
        _cleanup_old_sessions()
        try:
            sid = st.query_params.get('sid')
        except Exception:
            sid = None

        if sid:
            restored = restore_from_file(sid)
            st.session_state.session_backup_available = restored
        else:
            sid = uuid.uuid4().hex[:16]
            try:
                st.query_params['sid'] = sid
            except Exception:
                pass

        st.session_state.session_file_id = sid
        st.session_state._file_session_loaded = True

    # ── Navigation ──
    if 'session_id' not in st.session_state:
        st.session_state.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 'home'
    if 'workflow_step' not in st.session_state:
        st.session_state.workflow_step = 1

    # ── API keys ──
    if 'user_openai_api_key' not in st.session_state:
        st.session_state.user_openai_api_key = None
    if 'api_key_tested' not in st.session_state:
        st.session_state.api_key_tested = False
    if 'api_key_load_attempted' not in st.session_state:
        st.session_state.api_key_load_attempted = False

    # ── Customer profile ──
    if 'customer_profile' not in st.session_state:
        st.session_state.customer_profile = {}
    if 'profile_generated' not in st.session_state:
        st.session_state.profile_generated = False

    # ── Suburb data ──
    if 'suburb_data' not in st.session_state:
        st.session_state.suburb_data = None
    if 'data_uploaded' not in st.session_state:
        st.session_state.data_uploaded = False

    # ── Multi-source data fetching ──
    if 'raw_fetched_datasets' not in st.session_state:
        st.session_state.raw_fetched_datasets = {}
    if 'fetch_status' not in st.session_state:
        st.session_state.fetch_status = {}
    if 'data_source_mode' not in st.session_state:
        st.session_state.data_source_mode = None
    if 'active_alt_form' not in st.session_state:
        st.session_state.active_alt_form = None
    if 'domain_api_key' not in st.session_state:
        try:
            from config.config import DOMAIN_API_KEY
            st.session_state.domain_api_key = DOMAIN_API_KEY
        except Exception:
            st.session_state.domain_api_key = None

    # ── ML model state ──
    if 'ml_recommender' not in st.session_state:
        st.session_state.ml_recommender = None
    if 'ml_results' not in st.session_state:
        st.session_state.ml_results = None

    # ── Analysis / recommendations ──
    if 'filtered_suburbs' not in st.session_state:
        st.session_state.filtered_suburbs = None
    if 'recommendations' not in st.session_state:
        st.session_state.recommendations = None
    if 'analysis_complete' not in st.session_state:
        st.session_state.analysis_complete = False

    # ── Reports ──
    if 'final_report' not in st.session_state:
        st.session_state.final_report = None

    # ── Legacy backup flags ──
    if 'session_backup_available' not in st.session_state:
        st.session_state.session_backup_available = False
    if 'last_activity' not in st.session_state:
        st.session_state.last_activity = datetime.now()


# ── Save helpers (all persist to file) ───────────────────────────────────────

def _file_save():
    """Write current state to disk using the active session ID."""
    sid = st.session_state.get('session_file_id')
    if sid:
        save_to_file(sid)
    st.session_state.last_activity = datetime.now()
    st.session_state.session_backup_available = True


def save_customer_profile(profile_data):
    st.session_state.customer_profile = profile_data
    st.session_state.profile_generated = True
    _file_save()


def save_suburb_data(data):
    st.session_state.suburb_data = data
    st.session_state.data_uploaded = True
    _file_save()


def save_recommendations(recommendations):
    st.session_state.recommendations = recommendations
    st.session_state.analysis_complete = True
    _file_save()


def save_raw_dataset(source_key: str, df) -> None:
    """Stage a fetched dataset before merging into suburb_data."""
    if 'raw_fetched_datasets' not in st.session_state:
        st.session_state.raw_fetched_datasets = {}
    if 'fetch_status' not in st.session_state:
        st.session_state.fetch_status = {}
    st.session_state.raw_fetched_datasets[source_key] = df
    st.session_state.fetch_status[source_key] = "complete"


def get_raw_dataset(source_key: str):
    return st.session_state.get('raw_fetched_datasets', {}).get(source_key)


def set_fetch_status(source_key: str, status: str) -> None:
    if 'fetch_status' not in st.session_state:
        st.session_state.fetch_status = {}
    st.session_state.fetch_status[source_key] = status


def clear_raw_datasets() -> None:
    st.session_state.raw_fetched_datasets = {}
    st.session_state.fetch_status = {}


def update_workflow_step(step):
    st.session_state.workflow_step = step
    _file_save()


def reset_session_state():
    """Reset all session state variables and delete the session file."""
    sid = st.session_state.get('session_file_id')
    if sid:
        try:
            _session_path(sid).unlink(missing_ok=True)
        except Exception:
            pass

    keys_to_reset = [
        'customer_profile', 'profile_generated', 'suburb_data', 'data_uploaded',
        'filtered_suburbs', 'recommendations', 'analysis_complete', 'final_report',
        'session_backup', 'session_backup_available', 'session_file_id',
        '_file_session_loaded', 'chat_history',
    ]
    for key in keys_to_reset:
        if key in st.session_state:
            del st.session_state[key]

    st.session_state.workflow_step = 1
    st.session_state.current_page = 'home'
    try:
        st.query_params.clear()
    except Exception:
        pass


# ── Legacy backup (in-memory, kept for compatibility) ────────────────────────

def backup_session_data():
    """Legacy in-memory backup — delegates to file-based persistence."""
    _file_save()


def recover_session_data():
    """Legacy recovery — handled by initialize_session_state now."""
    sid = st.session_state.get('session_file_id')
    return restore_from_file(sid) if sid else False


# ── Utilities ─────────────────────────────────────────────────────────────────

def get_workflow_progress():
    total_steps = 5
    current_step = min(st.session_state.workflow_step, total_steps)
    return (current_step / total_steps) * 100


def get_session_status():
    return {
        'session_id': st.session_state.get('session_id', 'N/A'),
        'file_session_id': st.session_state.get('session_file_id', 'N/A'),
        'workflow_step': st.session_state.get('workflow_step', 1),
        'profile_generated': st.session_state.get('profile_generated', False),
        'data_uploaded': st.session_state.get('data_uploaded', False),
        'analysis_complete': st.session_state.get('analysis_complete', False),
        'backup_available': st.session_state.get('session_backup_available', False),
        'last_activity': st.session_state.get('last_activity', 'N/A'),
    }


def render_workflow_progress(current_step=None):
    """Render consistent 4-step workflow progress indicator."""
    if current_step is None:
        current_step = st.session_state.get('workflow_step', 1)

    steps = [
        {'number': 1, 'name': 'Customer Profile',
         'is_complete': st.session_state.get('profile_generated', False)},
        {'number': 2, 'name': 'Data Upload',
         'is_complete': st.session_state.get('data_uploaded', False)},
        {'number': 3, 'name': 'Analysis & Recommendations',
         'is_complete': st.session_state.get('recommendations') is not None},
        {'number': 4, 'name': 'Reports',
         'is_complete': st.session_state.get('final_report') is not None},
    ]

    progress_cols = st.columns(4)
    for idx, step in enumerate(steps):
        with progress_cols[idx]:
            step_num = step['number']
            is_current = (step_num == current_step)
            is_complete = step['is_complete']

            if is_complete:
                icon, style = '✅', ''
            elif is_current:
                icon, style = '🔄', '**'
            else:
                icon, style = '⏳', ''

            text = f"{icon} Step {step_num}: {step['name']}"
            if style:
                text = f"{style}{text}{style}"
            st.markdown(text)
