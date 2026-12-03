import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Float, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.db.database import Base


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuid.uuid4())


class Conversation(Base):
    __tablename__ = "cgpt_conversations"

    id = Column(String(64), primary_key=True, default=new_uuid)
    title = Column(String(255), nullable=False, default="New Material Session")
    active_material_id = Column(String(64), nullable=True)
    active_formula = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "cgpt_messages"

    id = Column(String(64), primary_key=True, default=new_uuid)
    conversation_id = Column(String(64), ForeignKey("cgpt_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False)  # 'user' | 'assistant' | 'system'
    content = Column(Text, nullable=False)
    attachments_json = Column(JSON, nullable=True)       # Uploaded image/file metadata
    scientific_payload_json = Column(JSON, nullable=True) # Resolved material, properties, 3D ref, XRD, comparisons
    follow_ups_json = Column(JSON, nullable=True)
    model_used = Column(String(128), nullable=True)
    tokens_used = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    conversation = relationship("Conversation", back_populates="messages")


class MaterialCache(Base):
    __tablename__ = "material_cache"

    material_id = Column(String(64), primary_key=True)
    formula = Column(String(128), index=True, nullable=False)
    reduced_formula = Column(String(128), index=True, nullable=True)
    source_database = Column(String(64), nullable=False)
    payload_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PredictionRecord(Base):
    __tablename__ = "prediction_records"

    id = Column(String(64), primary_key=True, default=new_uuid)
    formula = Column(String(128), index=True, nullable=False)
    reduced_formula = Column(String(128), index=True, nullable=True)
    model_version = Column(String(64), nullable=False)
    predictions_json = Column(JSON, nullable=False)
    is_ood = Column(Boolean, default=False)
    ood_distance = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    version = Column(String(64), primary_key=True)
    model_family = Column(String(128), nullable=False)
    metrics_json = Column(JSON, nullable=False)
    trained_at = Column(DateTime(timezone=True), default=utcnow)


class UploadedAsset(Base):
    __tablename__ = "uploaded_assets"

    id = Column(String(64), primary_key=True, default=new_uuid)
    filename = Column(String(255), nullable=False)
    asset_type = Column(String(32), nullable=False)  # 'image' | 'xrd_csv' | 'cif'
    content_type = Column(String(128), nullable=True)
    storage_path = Column(String(512), nullable=False)
    analysis_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(String(64), primary_key=True, default=new_uuid)
    formula = Column(String(128), nullable=False)
    material_id = Column(String(64), nullable=True)
    format = Column(String(16), nullable=False)  # 'pdf' | 'md' | 'json'
    storage_path = Column(String(512), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

