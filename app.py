"""Hugging Face Gradio SDK entry point; local Compose keeps using FastAPI."""

from app.hf_app import launch


if __name__ == "__main__":
    launch()
