"""Shared pytest fixtures creating isolated temp SQLite DB, upload dir, and vector store."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import fitz
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def make_sample_pdf_bytes(title: str, author: str, body_paragraphs: list[str]) -> bytes:
    """Create a real valid multi-line academic PDF in memory using PyMuPDF."""
    doc = fitz.open()
    doc.set_metadata({"title": title, "author": author, "subject": "DOI: 10.1234/rp.2025.001"})
    page = doc.new_page(width=612, height=792)
    y = 60
    page.insert_text((50, y), title, fontsize=14)
    y += 22
    page.insert_text((50, y), author, fontsize=10)
    y += 26
    for para in body_paragraphs:
        rect = fitz.Rect(50, y, 560, y + 115)
        page.insert_textbox(rect, para, fontsize=10)
        y += 120
        if y > 700:
            page = doc.new_page(width=612, height=792)
            y = 60
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate database, uploads, exports, and vector store inside a pytest tmp_path."""
    db_file = tmp_path / "test_researchpilot.db"
    upload_dir = tmp_path / "uploads"
    export_dir = tmp_path / "exports"
    vector_dir = tmp_path / "vector_store"
    upload_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)
    vector_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("EXPORT_DIR", str(export_dir))
    monkeypatch.setenv("VECTOR_STORE_DIR", str(vector_dir))
    monkeypatch.setenv("LLM_PROVIDER", "none")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("ENABLE_AUTO_FAILOVER", "false")

    from config.settings import reload_settings
    from database.connection import init_db, reset_engine
    from services.llm_router import reset_llm_router

    reload_settings(load_env_file=False)
    reset_llm_router()
    reset_engine(database_url=f"sqlite:///{db_file.as_posix()}")
    init_db(database_url=f"sqlite:///{db_file.as_posix()}")

    yield {
        "tmp_path": tmp_path,
        "db_file": db_file,
        "db_url": f"sqlite:///{db_file.as_posix()}",
        "upload_dir": upload_dir,
        "export_dir": export_dir,
        "vector_dir": vector_dir,
    }


@pytest.fixture()
def medical_pdf_bytes() -> bytes:
    return make_sample_pdf_bytes(
        "Deep Learning with Vision Transformers for Medical Image Classification",
        "Alice Smith, Bob Johnson",
        [
            "Abstract\nThis paper investigates medical image classification using Vision Transformer and ResNet architectures on ChestX-ray14 and CheXpert datasets. The objective is to improve diagnostic accuracy while addressing data scarcity challenges.",
            "Introduction\nMedical diagnosis from X-ray imagery remains challenging due to subtle visual patterns and imbalanced datasets. Existing methods struggle to generalize across clinical institutions.",
            "Methodology\nWe propose a hybrid CNN and Vision Transformer framework trained with transfer learning and self-attention mechanisms. Hyperparameters include batch size 32, Adam optimizer, and learning rate 0.0001 for 50 epochs.",
            "Results\nExperimental results show our proposed model achieves accuracy 94.2% and AUC-ROC 0.968 on ChestX-ray14, outperforming standalone ResNet baselines. Our key contribution is a lightweight attention fusion module.",
            "Limitations\nA key limitation of this study is high computational cost during training and evaluation restricted to frontal chest radiographs. Future work will explore federated learning across multi-hospital datasets.",
        ],
    )


@pytest.fixture()
def fraud_pdf_bytes() -> bytes:
    return make_sample_pdf_bytes(
        "Ensemble Gradient Boosting for Credit Card Fraud Detection",
        "Carol Lee, Alice Smith",
        [
            "Abstract\nWe evaluate XGBoost, LightGBM, and Random Forest models for financial fraud detection on the Credit Card Fraud dataset and IEEE-CIS benchmark. The goal is to reduce false positives on imbalanced transactions.",
            "Methodology\nOur proposed methodology combines SMOTE resampling with XGBoost and Random Forest ensemble classifiers. Experiments use 5-fold cross-validation and GPU acceleration.",
            "Results\nResults indicate XGBoost achieves F1-score 0.892 and precision 91.5% on IEEE-CIS while maintaining low inference latency. Main contributions include cost-sensitive feature engineering for real-time banking.",
            "Limitations\nLimitations include sensitivity to concept drift in evolving fraud patterns and lack of interpretability. Future directions include combining Graph Neural Network features with gradient boosting.",
        ],
    )
