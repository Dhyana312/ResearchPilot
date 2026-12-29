"""Normalized SQLAlchemy ORM models for ResearchPilot."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base
from utils.helpers import safe_json_loads


def utcnow() -> datetime:
    """Return timezone-naive UTC timestamp for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Association table between Paper and Author
paper_authors = Table(
    "paper_authors",
    Base.metadata,
    Column("paper_id", Integer, ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True),
    Column("author_id", Integer, ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    """Registered ResearchPilot user account supporting bcrypt email/password and Google OAuth."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(40), default="email", nullable=False)  # email | google
    google_sub: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    avatar_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    preferences_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    sessions: Mapped[List["UserSession"]] = relationship(
        "UserSession", back_populates="user", cascade="all, delete-orphan"
    )

    def to_safe_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "auth_provider": self.auth_provider,
            "avatar_url": self.avatar_url or "",
            "preferences": safe_json_loads(self.preferences_json, default={}),
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else "",
        }


class UserSession(Base):
    """Server-side persistent session storing ONLY the SHA-256 hash of the session token."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    remember_me: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="sessions")


class OAuthState(Base):
    """Short-lived single-use CSRF state token for Google OAuth 2.0 redirects."""

    __tablename__ = "oauth_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    state_token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(40), default="google", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PasswordResetToken(Base):
    """Single-use expiring password reset token (stored hashed)."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Author(Base):
    """Normalized academic author entity."""

    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    papers: Mapped[List["Paper"]] = relationship(
        "Paper",
        secondary=paper_authors,
        back_populates="authors",
    )

    def __repr__(self) -> str:
        return f"<Author id={self.id} name={self.name!r}>"


class Paper(Base):
    """Uploaded academic research paper and extracted document metadata."""

    __tablename__ = "papers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    authors_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    doi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    abstract: Mapped[str] = mapped_column(Text, default="", nullable=False)
    journal_or_venue: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    domain: Mapped[str] = mapped_column(String(200), default="General Research", nullable=False, index=True)
    keywords_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    # File metadata
    file_name: Mapped[str] = mapped_column(String(300), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Extracted text
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cleaned_text: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Processing status
    processing_status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False, index=True
    )  # pending | processing | completed | failed | needs_ocr
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    processing_log: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Pipeline flags
    is_indexed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_analyzed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Global research discovery metadata (additive, safe for existing rows)
    source_type: Mapped[str] = mapped_column(String(40), default="uploaded_pdf", nullable=False)
    source_databases: Mapped[str] = mapped_column(String(250), default="Uploaded PDF", nullable=False)
    external_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    pdf_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    citation_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_open_access: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    publication_type: Mapped[str] = mapped_column(String(100), default="Research Paper", nullable=False)

    # Timestamps
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    authors: Mapped[List["Author"]] = relationship(
        "Author",
        secondary=paper_authors,
        back_populates="papers",
    )
    notebook_links: Mapped[List["NotebookPaper"]] = relationship(
        "NotebookPaper",
        back_populates="paper",
        cascade="all, delete-orphan",
    )
    chunks: Mapped[List["PaperChunk"]] = relationship(
        "PaperChunk",
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PaperChunk.chunk_index",
    )
    analysis: Mapped[Optional["PaperAnalysis"]] = relationship(
        "PaperAnalysis",
        back_populates="paper",
        uselist=False,
        cascade="all, delete-orphan",
    )
    activities: Mapped[List["ResearchActivity"]] = relationship(
        "ResearchActivity",
        back_populates="paper",
        cascade="all, delete-orphan",
    )
    knowledge_entities: Mapped[List["KnowledgeEntity"]] = relationship(
        "KnowledgeEntity",
        back_populates="paper",
    )

    @property
    def authors_list(self) -> List[str]:
        if self.authors:
            return [a.name for a in self.authors]
        if self.authors_text:
            return [a.strip() for a in self.authors_text.split(",") if a.strip()]
        return []

    @property
    def keywords(self) -> List[str]:
        data = safe_json_loads(self.keywords_json, default=[])
        return data if isinstance(data, list) else []

    def __repr__(self) -> str:
        return f"<Paper id={self.id} title={self.title[:40]!r} status={self.processing_status}>"


class Notebook(Base):
    """User-created research notebook for organizing papers by topic or project."""

    __tablename__ = "notebooks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    color: Mapped[str] = mapped_column(String(20), default="#3457A4", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    paper_links: Mapped[List["NotebookPaper"]] = relationship(
        "NotebookPaper",
        back_populates="notebook",
        cascade="all, delete-orphan",
    )
    activities: Mapped[List["ResearchActivity"]] = relationship(
        "ResearchActivity",
        back_populates="notebook",
    )

    def __repr__(self) -> str:
        return f"<Notebook id={self.id} name={self.name!r}>"


class NotebookPaper(Base):
    """Join model associating papers with notebooks."""

    __tablename__ = "notebook_papers"
    __table_args__ = (UniqueConstraint("notebook_id", "paper_id", name="uq_notebook_paper"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notebook_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("notebooks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    paper_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    notebook: Mapped["Notebook"] = relationship("Notebook", back_populates="paper_links")
    paper: Mapped["Paper"] = relationship("Paper", back_populates="notebook_links")


class PaperChunk(Base):
    """Chunked passage extracted from a research paper for BM25, vector search, and RAG."""

    __tablename__ = "paper_chunks"
    __table_args__ = (UniqueConstraint("paper_id", "chunk_index", name="uq_paper_chunk_idx"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    section_name: Mapped[str] = mapped_column(String(200), default="Body", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    vector_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    paper: Mapped["Paper"] = relationship("Paper", back_populates="chunks")


class PaperAnalysis(Base):
    """Structured AI/NLP extraction and multi-format summaries for a paper."""

    __tablename__ = "paper_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("papers.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # 15 core structured extraction fields
    research_title: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    authors: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    publication_year: Mapped[str] = mapped_column(String(50), default="Not explicitly stated in the paper.", nullable=False)
    research_domain: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    research_objectives: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    research_methodology: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    algorithms_used_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    datasets_used_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    experimental_setup: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    main_findings: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    results_and_metrics: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    research_contributions: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    limitations: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)
    future_directions: Mapped[str] = mapped_column(Text, default="Not explicitly stated in the paper.", nullable=False)

    # Cached multi-format summaries
    summary_short: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary_detailed: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary_technical: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary_methodology: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary_findings: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary_limitations: Mapped[str] = mapped_column(Text, default="", nullable=False)

    extraction_method: Mapped[str] = mapped_column(String(40), default="nlp_fallback", nullable=False)
    raw_analysis_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    paper: Mapped["Paper"] = relationship("Paper", back_populates="analysis")

    @property
    def algorithms_used(self) -> List[str]:
        val = safe_json_loads(self.algorithms_used_json, default=[])
        return val if isinstance(val, list) else []

    @property
    def datasets_used(self) -> List[str]:
        val = safe_json_loads(self.datasets_used_json, default=[])
        return val if isinstance(val, list) else []

    @property
    def raw_analysis(self) -> Dict[str, Any]:
        val = safe_json_loads(self.raw_analysis_json, default={})
        return val if isinstance(val, dict) else {}


class PaperComparison(Base):
    """Saved multi-paper comparison report."""

    __tablename__ = "paper_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    paper_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    comparison_table_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    similarities_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    differences_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    ai_insights: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    @property
    def paper_ids(self) -> List[int]:
        val = safe_json_loads(self.paper_ids_json, default=[])
        return [int(x) for x in val] if isinstance(val, list) else []

    @property
    def comparison_table(self) -> List[Dict[str, Any]]:
        val = safe_json_loads(self.comparison_table_json, default=[])
        return val if isinstance(val, list) else []

    @property
    def similarities(self) -> List[str]:
        val = safe_json_loads(self.similarities_json, default=[])
        return val if isinstance(val, list) else []

    @property
    def differences(self) -> List[str]:
        val = safe_json_loads(self.differences_json, default=[])
        return val if isinstance(val, list) else []


class LiteratureReview(Base):
    """Generated structured literature review persisted in SQLite."""

    __tablename__ = "literature_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(350), nullable=False)
    topic: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    paper_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sections_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    references_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    generation_method: Mapped[str] = mapped_column(String(40), default="extractive", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    @property
    def paper_ids(self) -> List[int]:
        val = safe_json_loads(self.paper_ids_json, default=[])
        return [int(x) for x in val] if isinstance(val, list) else []

    @property
    def sections(self) -> List[Dict[str, Any]]:
        val = safe_json_loads(self.sections_json, default=[])
        return val if isinstance(val, list) else []

    @property
    def references(self) -> List[Dict[str, Any]]:
        val = safe_json_loads(self.references_json, default=[])
        return val if isinstance(val, list) else []


class ResearchActivity(Base):
    """Audit trail of research actions shown on the dashboard."""

    __tablename__ = "research_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    activity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    paper_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("papers.id", ondelete="SET NULL"), nullable=True
    )
    notebook_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("notebooks.id", ondelete="SET NULL"), nullable=True
    )
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    paper: Mapped[Optional["Paper"]] = relationship("Paper", back_populates="activities")
    notebook: Mapped[Optional["Notebook"]] = relationship("Notebook", back_populates="activities")


class KnowledgeEntity(Base):
    """Node in the persisted academic knowledge graph."""

    __tablename__ = "knowledge_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(350), nullable=False)
    entity_type: Mapped[str] = mapped_column(
        String(60), nullable=False, index=True
    )  # paper | author | algorithm | dataset | topic | methodology | domain
    normalized_key: Mapped[str] = mapped_column(String(450), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    paper_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("papers.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    paper: Mapped[Optional["Paper"]] = relationship("Paper", back_populates="knowledge_entities")
    outgoing_relationships: Mapped[List["KnowledgeRelationship"]] = relationship(
        "KnowledgeRelationship",
        foreign_keys="KnowledgeRelationship.source_entity_id",
        back_populates="source_entity",
        cascade="all, delete-orphan",
    )
    incoming_relationships: Mapped[List["KnowledgeRelationship"]] = relationship(
        "KnowledgeRelationship",
        foreign_keys="KnowledgeRelationship.target_entity_id",
        back_populates="target_entity",
        cascade="all, delete-orphan",
    )


class KnowledgeRelationship(Base):
    """Directed edge in the persisted academic knowledge graph."""

    __tablename__ = "knowledge_relationships"
    __table_args__ = (
        UniqueConstraint(
            "source_entity_id", "target_entity_id", "relation_type", name="uq_knowledge_edge"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("knowledge_entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("knowledge_entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    source_entity: Mapped["KnowledgeEntity"] = relationship(
        "KnowledgeEntity",
        foreign_keys=[source_entity_id],
        back_populates="outgoing_relationships",
    )
    target_entity: Mapped["KnowledgeEntity"] = relationship(
        "KnowledgeEntity",
        foreign_keys=[target_entity_id],
        back_populates="incoming_relationships",
    )
