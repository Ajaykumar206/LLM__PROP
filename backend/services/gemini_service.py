import base64
import json
import os
import re
from typing import Dict, Any, Generator, List, Optional
import httpx
from backend.utils.config import settings
from backend.utils.logging_config import logger


class GeminiService:
    """
    Multimodal Google Gemini API client supporting streaming SSE chat,
    multi-turn history, image understanding, and model fallback.
    """

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self):
        self.config = settings.get_llm_config()

    @property
    def api_key(self) -> str:
        return (os.environ.get("GEMINI_API_KEY") or settings.GEMINI_API_KEY or "").strip()

    @property
    def openai_key(self) -> str:
        return (os.environ.get("OPENAI_API_KEY") or settings.OPENAI_API_KEY or "").strip()

    def is_configured(self) -> bool:
        return len(self.api_key) > 10 or len(self.openai_key) > 10

    def _generate_openai_chat(
        self,
        system_instruction: str,
        history: List[Dict[str, str]],
        user_prompt: str,
        images: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.25,
        max_tokens: int = 2048,
    ) -> Optional[Dict[str, Any]]:
        key = self.openai_key
        if len(key) <= 10:
            return None
        try:
            from openai import OpenAI
            client = OpenAI(api_key=key, timeout=25.0)
            messages: List[Dict[str, Any]] = [{"role": "system", "content": system_instruction}]
            for msg in history[-10:]:
                role = "assistant" if msg.get("role") == "assistant" else "user"
                txt = (msg.get("content") or "").strip()
                if txt:
                    messages.append({"role": role, "content": txt[:4000]})
            if images:
                user_content: List[Dict[str, Any]] = []
                for im in images:
                    b64 = base64.b64encode(im["bytes"]).decode("utf-8")
                    mime = im.get("mime_type", "image/png")
                    user_content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
                user_content.append({"type": "text", "text": user_prompt})
                messages.append({"role": "user", "content": user_content})
            else:
                messages.append({"role": "user", "content": user_prompt})

            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = (resp.choices[0].message.content or "").strip()
            if text:
                tokens = getattr(resp.usage, "total_tokens", None) if resp.usage else None
                return {"text": text, "model": "OpenAI (gpt-4o-mini)", "tokens_used": tokens}
        except Exception as e:
            logger.warning(f"OpenAI fallback failed: {e}")
        return None

    def _candidate_models(self, prefer_pro: bool = False) -> List[str]:
        if prefer_pro:
            raw = [
                self.config.get("reasoning_model", "gemini-3-flash-preview"),
                "gemini-3-flash-preview",
                "gemini-3.1-flash-lite-preview",
                "gemini-3.1-flash-lite",
            ]
        else:
            raw = [
                self.config.get("model", "gemini-3-flash-preview"),
                "gemini-3-flash-preview",
                "gemini-3.1-flash-lite-preview",
                "gemini-3.1-flash-lite",
                "gemini-3.8-flash",
                self.config.get("fallback_model", "gemini-flash-latest"),
            ]
        seen = []
        for m in raw:
            if m and m not in seen:
                seen.append(m)
        return seen

    def _build_contents(
        self,
        history: List[Dict[str, str]],
        user_prompt: str,
        images: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        contents: List[Dict[str, Any]] = []
        for msg in history[-10:]:
            role = "model" if msg.get("role") == "assistant" else "user"
            txt = (msg.get("content") or "").strip()
            if txt:
                contents.append({"role": role, "parts": [{"text": txt[:4000]}]})

        parts: List[Dict[str, Any]] = []
        if images:
            for im in images:
                b64 = base64.b64encode(im["bytes"]).decode("utf-8")
                parts.append({
                    "inline_data": {
                        "mime_type": im.get("mime_type", "image/png"),
                        "data": b64,
                    }
                })
        parts.append({"text": user_prompt})
        contents.append({"role": "user", "parts": parts})
        return contents

    def generate_chat(
        self,
        system_instruction: str,
        history: List[Dict[str, str]],
        user_prompt: str,
        images: Optional[List[Dict[str, Any]]] = None,
        prefer_pro: bool = False,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        if not self.is_configured():
            return None

        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": self._build_contents(history, user_prompt, images),
            "generationConfig": {
                "temperature": float(temperature if temperature is not None else self.config.get("temperature", 0.25)),
                "maxOutputTokens": int(max_tokens or self.config.get("max_output_tokens", 4096)),
            },
        }

        if len(self.api_key) > 10:
            for model_name in self._candidate_models(prefer_pro=prefer_pro):
                url = f"{self.BASE_URL}/{model_name}:generateContent?key={self.api_key}"
                try:
                    with httpx.Client(timeout=20.0) as client:
                        resp = client.post(url, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            cands = data.get("candidates", [])
                            if cands:
                                parts = cands[0].get("content", {}).get("parts", [])
                                text = "".join(p.get("text", "") for p in parts).strip()
                                if text:
                                    tokens = data.get("usageMetadata", {}).get("totalTokenCount")
                                    return {"text": text, "model": f"Google Gemini ({model_name})", "tokens_used": tokens}
                        else:
                            logger.warning(f"Gemini ({model_name}) status={resp.status_code}")
                            if resp.status_code in (401, 403):
                                break
                except Exception as e:
                    logger.warning(f"Gemini ({model_name}) request failed: {e}")

        return self._generate_openai_chat(
            system_instruction=system_instruction,
            history=history,
            user_prompt=user_prompt,
            images=images,
            temperature=float(temperature if temperature is not None else self.config.get("temperature", 0.25)),
            max_tokens=int(max_tokens or self.config.get("max_output_tokens", 4096)),
        )

    def stream_chat(
        self,
        system_instruction: str,
        history: List[Dict[str, str]],
        user_prompt: str,
        images: Optional[List[Dict[str, Any]]] = None,
        prefer_pro: bool = False,
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Streams text tokens from Gemini streamGenerateContent?alt=sse.
        Yields dicts: {"type": "chunk", "text": "..."} or {"type": "meta", "model": "...", "tokens_used": ...}.
        """
        if not self.is_configured():
            return

        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": self._build_contents(history, user_prompt, images),
            "generationConfig": {
                "temperature": float(self.config.get("temperature", 0.25)),
                "maxOutputTokens": int(self.config.get("max_output_tokens", 4096)),
            },
        }

        gemini_auth_failed = False
        if len(self.api_key) > 10:
            for model_name in self._candidate_models(prefer_pro=prefer_pro):
                url = f"{self.BASE_URL}/{model_name}:streamGenerateContent?alt=sse&key={self.api_key}"
                try:
                    got_any = False
                    tokens_used = None
                    with httpx.Client(timeout=25.0) as client:
                        with client.stream("POST", url, json=payload) as resp:
                            if resp.status_code != 200:
                                logger.warning(f"Gemini stream ({model_name}) status={resp.status_code}")
                                if resp.status_code in (401, 403):
                                    gemini_auth_failed = True
                                    break
                                continue
                            for line in resp.iter_lines():
                                if not line or not line.startswith("data:"):
                                    continue
                                raw_json = line[5:].strip()
                                if not raw_json or raw_json == "[DONE]":
                                    continue
                                try:
                                    chunk = json.loads(raw_json)
                                except json.JSONDecodeError:
                                    continue
                                usage = chunk.get("usageMetadata", {})
                                if usage.get("totalTokenCount"):
                                    tokens_used = usage["totalTokenCount"]
                                cands = chunk.get("candidates", [])
                                if cands:
                                    parts = cands[0].get("content", {}).get("parts", [])
                                    for p in parts:
                                        t = p.get("text", "")
                                        if t:
                                            got_any = True
                                            yield {"type": "chunk", "text": t}
                    if got_any:
                        yield {"type": "meta", "model": f"Google Gemini ({model_name})", "tokens_used": tokens_used}
                        return
                except Exception as e:
                    logger.warning(f"Gemini stream ({model_name}) exception: {e}")

        # Fallback to non-streaming generateContent / OpenAI if SSE stream failed
        if gemini_auth_failed or len(self.api_key) <= 10:
            sync_res = self._generate_openai_chat(
                system_instruction=system_instruction,
                history=history,
                user_prompt=user_prompt,
                images=images,
                temperature=float(self.config.get("temperature", 0.25)),
                max_tokens=int(self.config.get("max_output_tokens", 4096)),
            )
        else:
            sync_res = self.generate_chat(
                system_instruction=system_instruction,
                history=history,
                user_prompt=user_prompt,
                images=images,
                prefer_pro=prefer_pro,
            )
        if sync_res and sync_res.get("text"):
            yield {"type": "chunk", "text": sync_res["text"]}
            yield {"type": "meta", "model": sync_res["model"], "tokens_used": sync_res.get("tokens_used")}

    def analyze_images_json(self, prompt: str, images: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        res = self.generate_chat(
            system_instruction="You are a precise scientific computer-vision JSON extractor. Output ONLY valid JSON.",
            history=[],
            user_prompt=prompt,
            images=images,
            temperature=0.1,
            max_tokens=2048,
        )
        if not res:
            return None
        txt = res["text"].strip()
        # Strip markdown fences if present
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
        try:
            parsed = json.loads(txt)
            return {"parsed": parsed, "model": res["model"], "tokens_used": res.get("tokens_used")}
        except Exception:
            # Try extracting first {...} block
            m = re.search(r"\{[\s\S]*\}", txt)
            if m:
                try:
                    return {"parsed": json.loads(m.group(0)), "model": res["model"], "tokens_used": res.get("tokens_used")}
                except Exception:
                    pass
        return None

    def generate_scientific_explanation(self, prompt: str) -> Optional[Dict[str, Any]]:
        """Backward-compatible wrapper."""
        return self.generate_chat(
            system_instruction="You are CrystalGPT, an expert computational materials scientist and crystallographer.",
            history=[],
            user_prompt=prompt,
        )


gemini_service = GeminiService()
