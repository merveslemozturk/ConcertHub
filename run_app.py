"""Streamlit entry point; execute the app module on every Streamlit rerun."""

import runpy

runpy.run_module("app.app", run_name="__main__")
