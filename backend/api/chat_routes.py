import json
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.db.database import get_db
from backend.db.models import Conversation, Message, UploadedAsset
from backend.services.chat_orchestrator import chat_orchestrator
from backend.utils.security import validate_and_save_upload

router = APIRouter(prefix="/chat", tags=["CrystalGPT Chat"])


class CreateConversationReq(BaseModel):
    title: Optional[str] = "New Material Session"


@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db)):
    convs = db.query(Conversation).order_by(Conversation.updated_at.desc()).limit(50).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "active_material_id": c.active_material_id,
            "active_formula": c.active_formula,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        }
        for c in convs
    ]


@router.post("/conversations")
def create_conversation(req: CreateConversationReq, db: Session = Depends(get_db)):
    conv = Conversation(title=(req.title or "New Material Session")[:250])
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {
        "id": conv.id,
        "title": conv.title,
        "active_material_id": conv.active_material_id,
        "active_formula": conv.active_formula,
        "messages": [],
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {
        "id": conv.id,
        "title": conv.title,
        "active_material_id": conv.active_material_id,
        "active_formula": conv.active_formula,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "attachments": m.attachments_json or [],
                "scientific_payload": m.scientific_payload_json,
                "follow_ups": m.follow_ups_json or [],
                "model_used": m.model_used,
                "tokens_used": m.tokens_used,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in conv.messages
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"status": "deleted", "id": conversation_id}


@router.post("/stream")
async def stream_chat_message(
    message: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    prefer_pro: bool = Form(False),
    images: List[UploadFile] = File(default=[]),
    data_file: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
):
    """
    Multimodal ChatGPT-like SSE streaming endpoint.
    Accepts natural language text, multiple images, and optional XRD/CIF files.
    """
    if not message.strip() and not images and not data_file:
        raise HTTPException(status_code=400, detail="Provide a message, image, or data file.")

    # Resolve or create conversation
    if conversation_id:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conv:
            conv = Conversation(id=conversation_id, title=message[:60] or "Material Session")
            db.add(conv)
            db.commit()
            db.refresh(conv)
    else:
        conv = Conversation(title=message.strip()[:60] or "Image / Data Analysis")
        db.add(conv)
        db.commit()
        db.refresh(conv)

    # Validate & store uploaded images
    image_inputs = []
    attachment_meta = []
    for img in images[:5]:
        if not img.filename:
            continue
        path, raw, ctype = await validate_and_save_upload(img, kind="image")
        asset = UploadedAsset(filename=img.filename, asset_type="image", content_type=ctype, storage_path=str(path))
        db.add(asset)
        image_inputs.append({"bytes": raw, "mime_type": ctype, "filename": img.filename})
        attachment_meta.append({"filename": img.filename, "type": "image", "content_type": ctype})

    xrd_input = None
    cif_input = None
    if data_file and data_file.filename:
        path, raw, ctype = await validate_and_save_upload(data_file, kind="data")
        fname_low = data_file.filename.lower()
        asset_kind = "cif" if fname_low.endswith(".cif") else "xrd_csv"
        asset = UploadedAsset(filename=data_file.filename, asset_type=asset_kind, content_type=ctype, storage_path=str(path))
        db.add(asset)
        if asset_kind == "cif":
            cif_input = {"bytes": raw, "filename": data_file.filename}
        else:
            xrd_input = {"bytes": raw, "filename": data_file.filename}
        attachment_meta.append({"filename": data_file.filename, "type": asset_kind})

    # Update title if default
    if conv.title == "New Material Session" and message.strip():
        conv.title = message.strip()[:60]

    # Persist user message
    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=message.strip(),
        attachments_json=attachment_meta,
    )
    db.add(user_msg)
    db.commit()

    # Load prior turn history explicitly for context-aware conversation
    prior_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.id != user_msg.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    history = [
        {"role": m.role, "content": m.content}
        for m in prior_msgs
        if m.role in ("user", "assistant")
    ]
    active_formula = conv.active_formula
    active_mat_id = conv.active_material_id
    conv_id = conv.id
    conv_title = conv.title

    def event_stream():
        yield f"data: {json.dumps({'type': 'conversation', 'conversation_id': conv_id, 'title': conv_title})}\n\n"
        final_payload = None
        final_text = ""
        final_model = "CrystalGPT"
        final_tokens = None
        final_followups = []

        try:
            for evt in chat_orchestrator.stream_response(
                user_text=message.strip(),
                history=history,
                active_formula=active_formula,
                active_material_id=active_mat_id,
                images=image_inputs or None,
                xrd_file=xrd_input,
                cif_file=cif_input,
                prefer_pro=prefer_pro,
            ):
                if evt["type"] == "scientific_payload":
                    final_payload = evt["payload"]
                    final_followups = evt.get("follow_ups", [])
                    yield f"data: {json.dumps({'type': 'scientific_payload', 'payload': final_payload, 'follow_ups': final_followups}, default=str)}\n\n"
                elif evt["type"] == "chunk":
                    yield f"data: {json.dumps({'type': 'chunk', 'text': evt['text']})}\n\n"
                elif evt["type"] == "done":
                    final_text = evt["full_text"]
                    final_model = evt.get("model_used", final_model)
                    final_tokens = evt.get("tokens_used")
                    final_payload = evt.get("scientific_payload", final_payload)
                    final_followups = evt.get("follow_ups", final_followups)

            # Save assistant response and update conversation active material
            from backend.db.database import db_session
            with db_session() as sdb:
                c_row = sdb.query(Conversation).filter(Conversation.id == conv_id).first()
                mat = (final_payload or {}).get("material")
                if c_row and mat:
                    c_row.active_material_id = mat.get("material_id")
                    c_row.active_formula = mat.get("formula")
                asst = Message(
                    conversation_id=conv_id,
                    role="assistant",
                    content=final_text,
                    scientific_payload_json=final_payload,
                    follow_ups_json=final_followups,
                    model_used=final_model,
                    tokens_used=final_tokens,
                )
                sdb.add(asst)

            yield f"data: {json.dumps({'type': 'done', 'model_used': final_model, 'tokens_used': final_tokens, 'follow_ups': final_followups})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(e)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
