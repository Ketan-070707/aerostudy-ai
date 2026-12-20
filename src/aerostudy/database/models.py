"""SQLAlchemy models. The schema itself is owned by the Alembic migrations in ``migrations/``."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class AppMeta(Base):
    """Key/value facts about this database (creation date, versions that opened it).

    Shown by the diagnostic screen; never contains personal data.
    """

    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(256))


class Document(Base):
    """One imported file. The original is copied, untouched, to ``documents/<stored_name>``."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    original_name: Mapped[str] = mapped_column(String(300), index=True)
    file_kind: Mapped[str] = mapped_column(String(16))  # FileKind value
    stored_name: Mapped[str] = mapped_column(String(100), unique=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))  # DocumentStatus value
    version: Mapped[int] = mapped_column(Integer, default=1)
    ocr_attempts: Mapped[int] = mapped_column(Integer, default=0)  # deferred OCR tries
    # Metadata (lot 2-C): proposed at import (documents.classify), editable; confirmed once
    # the user has validated or changed them.
    subject: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    doc_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # DocType value
    chapter: Mapped[str | None] = mapped_column(String(300), nullable=True)
    doc_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    previous_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )

    units: Mapped[list[DocumentUnit]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="DocumentUnit.position",
    )


class DocumentUnit(Base):
    """Text of one reference unit: a PDF page, a slide, a sheet, a Word section or a file."""

    __tablename__ = "document_units"
    __table_args__ = (UniqueConstraint("document_id", "position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)  # 1-based order inside the document
    unit_kind: Mapped[str] = mapped_column(String(16))  # UnitKind value
    unit_ref: Mapped[str] = mapped_column(String(300))  # page number, sheet name, heading…
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(8), default="text")  # "text" or "ocr"
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0 to 100
    chapter: Mapped[str | None] = mapped_column(String(300), nullable=True)
    math_zones: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON [[start, end, kind]]
    tables: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON [[[cell, …], …], …]

    document: Mapped[Document] = relationship(back_populates="units")


class ImportQueueItem(Base):
    """A file waiting to be imported: what is left here when the app closes is resumed."""

    __tablename__ = "import_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    path: Mapped[str] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # 1 while the file is being imported: still 1 at the next start means the application
    # stopped abnormally on it, so it is not retried (a file must never crash it in a loop).
    started: Mapped[int] = mapped_column(Integer, default=0)


class PdfAnnotation(Base):
    """A highlighted passage of a PDF page, with an optional note (lot 2-C2).

    Stored here, never in the PDF: the original stays untouched. Rectangles are fractions of
    the page (0 to 1, origin at the top left), so they fit any zoom.
    """

    __tablename__ = "pdf_annotations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page: Mapped[int] = mapped_column(Integer)  # from 0
    rects: Mapped[str] = mapped_column(Text)  # JSON [[x0, y0, x1, y1], ...]
    quote: Mapped[str] = mapped_column(Text, default="")  # text under the highlight
    note: Mapped[str] = mapped_column(Text, default="")
    color: Mapped[str] = mapped_column(String(16), default="yellow")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SearchSource(Base):
    """A document whose passages are in the search index, and the state they were cut from.

    ``digest`` is a hash of the document's units: when OCR or a new extraction changes them,
    the passages are cut again (lot 2-D).
    """

    __tablename__ = "search_sources"

    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    digest: Mapped[str] = mapped_column(String(64))
    indexed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SearchChunk(Base):
    """A passage of a unit (page, slide, sheet, section): it never spans two units, so it
    always knows its page. Also indexed by the FTS5 table ``search_fts`` (migration 0006)."""

    __tablename__ = "search_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    unit_position: Mapped[int] = mapped_column(Integer)  # DocumentUnit.position
    unit_kind: Mapped[str] = mapped_column(String(16))
    unit_ref: Mapped[str] = mapped_column(String(300))
    chapter: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Title of a section or name of a sheet: searched too, it is often not in the text.
    heading: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ordinal: Mapped[int] = mapped_column(Integer)  # 0-based order inside the unit
    text: Mapped[str] = mapped_column(Text)


class SearchVector(Base):
    """The embedding of a passage (float32, little endian), with the model that made it:
    vectors of another model are never compared (they are recomputed)."""

    __tablename__ = "search_vectors"

    chunk_id: Mapped[int] = mapped_column(
        ForeignKey("search_chunks.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str] = mapped_column(String(200), index=True)
    dimensions: Mapped[int] = mapped_column(Integer)
    vector: Mapped[bytes] = mapped_column(LargeBinary)


class Conversation(Base):
    """A conversation with the course assistant (lot 2-F), with its scope and mode."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    scope_kind: Mapped[str] = mapped_column(String(16), default="all")  # all, subject, document
    scope_value: Mapped[str] = mapped_column(String(300), default="")  # subject or document id
    mode: Mapped[str] = mapped_column(String(32), default="detailed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ConversationMessage(Base):
    """A question or an answer. Citations keep the passage's place from the database."""

    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))  # user, assistant
    content: Mapped[str] = mapped_column(Text)
    # JSON [{"n", "document_id", "chunk_id", "unit_kind", "unit_ref", "title"}]
    citations: Mapped[str] = mapped_column(Text, default="[]")
    # JSON {"out_of_courses", "uncited", "removed", "stopped", "no_passages"}
    flags: Mapped[str] = mapped_column(Text, default="{}")
    model: Mapped[str] = mapped_column(String(200), default="")
    # JSON {"prompt_tokens", "answer_tokens", "first_token_s", "total_s"}
    usage: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FlashDeck(Base):
    __tablename__ = "flash_decks"
    __table_args__ = (UniqueConstraint("subject", "chapter"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    subject: Mapped[str]
    chapter: Mapped[str]


class FlashCard(Base):
    __tablename__ = "flash_cards"
    source: Mapped[str | None] = mapped_column(Text)
    id: Mapped[int] = mapped_column(primary_key=True)
    deck_id: Mapped[int] = mapped_column(
        ForeignKey("flash_decks.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str]
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    image: Mapped[bytes | None]
    due: Mapped[datetime] = mapped_column(index=True)
    state: Mapped[str] = mapped_column(Text)


class FlashReview(Base):
    __tablename__ = "flash_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    card_id: Mapped[int] = mapped_column(
        ForeignKey("flash_cards.id", ondelete="CASCADE"), index=True
    )
    reviewed: Mapped[datetime]
    rating: Mapped[int]
    first: Mapped[bool]


class RevisionSheet(Base):
    __tablename__ = "revision_sheets"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    markdown: Mapped[str] = mapped_column(Text)


class ExamAnalysis(Base):
    __tablename__ = "exam_analyses"
    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    content: Mapped[str] = mapped_column(Text)


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    questions: Mapped[str] = mapped_column(Text)
    answers: Mapped[str] = mapped_column(Text)
    position: Mapped[int]
    deadline: Mapped[int]
    closed: Mapped[bool]
    version: Mapped[int]


class ExamReview(Base):
    __tablename__ = "exam_reviews"
    attempt: Mapped[int] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    points: Mapped[float | None]
    scheduled: Mapped[date | None]
    chapter: Mapped[str]
    method: Mapped[str]


class LearningAttempt(Base):
    __tablename__ = "learning_attempts"
    __table_args__ = (UniqueConstraint("exam_id", "position"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int | None] = mapped_column(ForeignKey("exam_attempts.id", ondelete="CASCADE"))
    position: Mapped[int | None]
    chapter: Mapped[str]
    topic: Mapped[str]
    answered: Mapped[datetime]
    fraction: Mapped[float | None]
    error: Mapped[str | None]
