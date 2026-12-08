"""Executes app.py against a stub of streamlit + the fake model server to catch NameErrors / wiring bugs.
(Real Streamlit rendering must still be checked once by eye.)"""
import sys, pathlib, runpy, types
from unittest.mock import MagicMock
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from fake_server import make_app, serve


class State(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v


class Stop(Exception):
    pass


def make_streamlit(extract_clicked, files):
    st = MagicMock()
    st.session_state = State()
    st.columns.side_effect = lambda n: [st for _ in range(n if isinstance(n, int) else len(n))]
    st.selectbox.side_effect = lambda label, options, **k: list(options)[0]
    st.radio.return_value = 1
    st.text_input.side_effect = lambda label, value="", **k: {"Model ID (exact)": "fake-model", "Base URL": "http://127.0.0.1:5104/v1"}.get(label, value)
    st.slider.return_value = 0.0
    st.number_input.side_effect = lambda label, *a, **k: a[2] if len(a) > 2 else 3000
    st.text_area.side_effect = lambda label, **k: "" if "key" not in k else st.session_state.get(k["key"], "")
    st.button.side_effect = lambda label, **k: bool(extract_clicked and str(label).startswith("Extract"))
    st.file_uploader.side_effect = lambda label, **k: files.get(k.get("key"))
    st.stop.side_effect = Stop
    st.download_button.return_value = False
    return st


def _run(extract_clicked, files):
    st = make_streamlit(extract_clicked, files)
    sys.modules["streamlit"] = st
    try:
        runpy.run_path(str(ROOT / "app.py"))
    except Stop:
        pass
    return st


def test_app_empty_then_full_flow():
    st = _run(False, {})
    assert st.info.called                                # prompts the user to add a source
    app = make_app(); serve(app, 5104)
    f = types.SimpleNamespace(name="q.pptx", getvalue=lambda: (ROOT / "tests/nota_questionnaire.pptx").read_bytes())
    st = _run(True, {"up_q": f})
    assert len(app.calls) == 1                           # only the questionnaire was sent
    assert st.session_state["run"]["initial_values"]["company_name"] == "Nota AI"
    assert st.download_button.call_count == 3            # pptx, pdf, json all built
