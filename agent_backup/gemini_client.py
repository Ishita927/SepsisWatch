# # # from google import genai
# # # from google.genai import types

# # # from app.config import settings
# # # from app.agent.prompts import SYSTEM_PROMPT
# # # from app.agent.report_schema import LLMReport

# # # _client = None


# # # def get_client():
# # #     global _client
# # #     if _client is None:
# # #         if not settings.gemini_api_key:
# # #             raise RuntimeError("GEMINI_API_KEY is not set in backend/.env")
# # #         _client = genai.Client(
# # #             api_key=settings.gemini_api_key,
# # #             http_options=types.HttpOptions(timeout=90_000),  # milliseconds
# # #         )
# # #     return _client


# # # def generate_llm_report(user_prompt: str) -> LLMReport:
# # #     resp = get_client().models.generate_content(
# # #         model=settings.gemini_model,
# # #         contents=user_prompt,
# # #         config=types.GenerateContentConfig(
# # #             system_instruction=SYSTEM_PROMPT,
# # #             response_mime_type="application/json",
# # #             response_schema=LLMReport,
# # #             temperature=0.2,
# # #             max_output_tokens=8192,
# # #         ),
# # #     )
# # #     if isinstance(resp.parsed, LLMReport):
# # #         return resp.parsed
# # #     if resp.text:
# # #         return LLMReport.model_validate_json(resp.text)
# # #     reason = resp.candidates[0].finish_reason if resp.candidates else "unknown"
# # #     raise RuntimeError(f"Gemini returned no usable JSON (finish_reason={reason})")


# # """Thin wrapper around the google-genai SDK: structured JSON output, retries, friendly errors."""
# # import json
# # import logging
# # import time

# # from app.config import settings

# # log = logging.getLogger("sepsiswatch.gemini")


# # class GeminiError(RuntimeError):
# #     pass


# # class GeminiNotConfigured(GeminiError):
# #     pass


# # def _friendly(e) -> str:
# #     code = getattr(e, "code", None)
# #     msg = getattr(e, "message", None) or str(e)
# #     if code in (401, 403) or "API key" in msg:
# #         return "Gemini rejected the API key. Check GEMINI_API_KEY in .env."
# #     if code == 404:
# #         return f"Gemini model not found. Check GEMINI_MODEL (run: python -m scripts.list_gemini_models). {msg[:160]}"
# #     if code == 429:
# #         return "Gemini quota or rate limit exceeded. Wait a minute and try again, or check your plan."
# #     return f"Gemini API error {code}: {msg[:300]}"


# # class GeminiClient:
# #     def __init__(self, api_key: str | None = None, model: str | None = None, timeout_s: int | None = None):
# #         self.api_key = api_key or settings.gemini_api_key
# #         if not self.api_key:
# #             raise GeminiNotConfigured("GEMINI_API_KEY is not set in .env")
# #         self.model = model or settings.gemini_model
# #         from google import genai
# #         from google.genai import types

# #         timeout_ms = int((timeout_s or settings.gemini_timeout_seconds) * 1000)
# #         self.client = genai.Client(api_key=self.api_key, http_options=types.HttpOptions(timeout=timeout_ms))
# #         self.last_usage: dict | None = None

# #     @staticmethod
# #     def _variants(system: str, schema: dict, prompt: str):
# #         mime = "application/json"
# #         return [
# #             # 1. JSON-Schema structured output (works with Pydantic schemas)
# #             ({"system_instruction": system, "response_mime_type": mime, "response_json_schema": schema}, prompt),
# #             # 2. newer SDK style
# #             ({"system_instruction": system, "response_format": {"text": {"mime_type": mime, "schema": schema}}}, prompt),
# #             # 3. JSON mode only; the schema is described in the prompt (validation still applies)
# #             ({"system_instruction": system, "response_mime_type": mime},
# #              prompt + "\n\nReturn ONLY JSON matching this JSON Schema:\n" + json.dumps(schema)),
# #         ]

# #     def _call(self, contents: str, config: dict) -> str:
# #         from google.genai import errors

# #         for attempt in range(3):
# #             try:
# #                 resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)
# #             except errors.APIError as e:
# #                 if getattr(e, "code", None) in (429, 500, 502, 503, 504) and attempt < 2:
# #                     wait = 2 * (2 ** attempt)
# #                     log.warning("Gemini %s, retrying in %ss", e.code, wait)
# #                     time.sleep(wait)
# #                     continue
# #                 raise
# #             um = getattr(resp, "usage_metadata", None)
# #             if um is not None:
# #                 self.last_usage = {k: getattr(um, k, None) for k in
# #                                    ("prompt_token_count", "candidates_token_count", "total_token_count")}
# #             text = getattr(resp, "text", None)
# #             if not text:
# #                 cands = getattr(resp, "candidates", None) or []
# #                 reason = getattr(cands[0], "finish_reason", None) if cands else None
# #                 raise GeminiError(f"Gemini returned no text (finish_reason={reason}).")
# #             return text
# #         raise GeminiError("Gemini request failed after retries.")

# #     def generate_json(self, system: str, prompt: str, schema: dict) -> str:
# #         from google.genai import errors

# #         variants = self._variants(system, schema, prompt)
# #         last = None
# #         for i, (config, contents) in enumerate(variants):
# #             try:
# #                 return self._call(contents, config)
# #             except errors.APIError as e:
# #                 # 400 on the first variants usually means "this config style is not supported"
# #                 if getattr(e, "code", None) == 400 and "API key" not in str(e) and i < len(variants) - 1:
# #                     last = e
# #                     log.warning("Gemini rejected config variant %s; trying the next one", i + 1)
# #                     continue
# #                 raise GeminiError(_friendly(e)) from e
# #             except (TypeError, ValueError) as e:       # this SDK version does not know the config field
# #                 last = e
# #                 continue
# #         raise GeminiError(f"No structured-output configuration worked with this SDK/model: {last}")


# """Thin wrapper around the google-genai SDK: structured JSON output, retries, friendly errors."""
# import json
# import logging
# import time

# from app.agent.settings import agent_settings as settings

# log = logging.getLogger("sepsiswatch.gemini")


# class GeminiError(RuntimeError):
#     pass


# class GeminiNotConfigured(GeminiError):
#     pass


# def _friendly(e) -> str:
#     code = getattr(e, "code", None)
#     msg = getattr(e, "message", None) or str(e)
#     if code in (401, 403) or "API key" in msg:
#         return "Gemini rejected the API key. Check GEMINI_API_KEY in .env."
#     if code == 404:
#         return f"Gemini model not found. Check GEMINI_MODEL (run: python -m scripts.list_gemini_models). {msg[:160]}"
#     if code == 429:
#         return "Gemini quota or rate limit exceeded. Wait a minute and try again, or check your plan."
#     return f"Gemini API error {code}: {msg[:300]}"


# class GeminiClient:
#     def __init__(self, api_key: str | None = None, model: str | None = None, timeout_s: int | None = None):
#         self.api_key = api_key or settings.gemini_api_key
#         if not self.api_key:
#             raise GeminiNotConfigured("GEMINI_API_KEY is not set in .env")
#         self.model = model or settings.gemini_model
#         from google import genai
#         from google.genai import types

#         timeout_ms = int((timeout_s or settings.gemini_timeout_seconds) * 1000)
#         self.client = genai.Client(api_key=self.api_key, http_options=types.HttpOptions(timeout=timeout_ms))
#         self.last_usage: dict | None = None

#     @staticmethod
#     def _variants(system: str, schema: dict, prompt: str):
#         mime = "application/json"
#         return [
#             # 1. JSON-Schema structured output (works with Pydantic schemas)
#             ({"system_instruction": system, "response_mime_type": mime, "response_json_schema": schema}, prompt),
#             # 2. newer SDK style
#             ({"system_instruction": system, "response_format": {"text": {"mime_type": mime, "schema": schema}}}, prompt),
#             # 3. JSON mode only; the schema is described in the prompt (validation still applies)
#             ({"system_instruction": system, "response_mime_type": mime},
#              prompt + "\n\nReturn ONLY JSON matching this JSON Schema:\n" + json.dumps(schema)),
#         ]

#     def _call(self, contents: str, config: dict) -> str:
#         from google.genai import errors

#         for attempt in range(3):
#             try:
#                 resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)
#             except errors.APIError as e:
#                 if getattr(e, "code", None) in (429, 500, 502, 503, 504) and attempt < 2:
#                     wait = 2 * (2 ** attempt)
#                     log.warning("Gemini %s, retrying in %ss", e.code, wait)
#                     time.sleep(wait)
#                     continue
#                 raise
#             um = getattr(resp, "usage_metadata", None)
#             if um is not None:
#                 self.last_usage = {k: getattr(um, k, None) for k in
#                                    ("prompt_token_count", "candidates_token_count", "total_token_count")}
#             text = getattr(resp, "text", None)
#             if not text:
#                 cands = getattr(resp, "candidates", None) or []
#                 reason = getattr(cands[0], "finish_reason", None) if cands else None
#                 raise GeminiError(f"Gemini returned no text (finish_reason={reason}).")
#             return text
#         raise GeminiError("Gemini request failed after retries.")

#     def generate_json(self, system: str, prompt: str, schema: dict) -> str:
#         from google.genai import errors

#         variants = self._variants(system, schema, prompt)
#         last = None
#         for i, (config, contents) in enumerate(variants):
#             try:
#                 return self._call(contents, config)
#             except errors.APIError as e:
#                 # 400 on the first variants usually means "this config style is not supported"
#                 if getattr(e, "code", None) == 400 and "API key" not in str(e) and i < len(variants) - 1:
#                     last = e
#                     log.warning("Gemini rejected config variant %s; trying the next one", i + 1)
#                     continue
#                 raise GeminiError(_friendly(e)) from e
#             except (TypeError, ValueError) as e:       # this SDK version does not know the config field
#                 last = e
#                 continue
#         raise GeminiError(f"No structured-output configuration worked with this SDK/model: {last}")

from google import genai
from google.genai import types

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.report_schema import LLMReport
from app.config import settings

_client = None


def get_client():
    global _client
    if _client is None:
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in backend/.env")
        _client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=150_000),   # milliseconds
        )
    return _client


def generate_llm_report(user_prompt: str) -> LLMReport:
    if not settings.gemini_model:
        raise RuntimeError("GEMINI_MODEL is not set in backend/.env")
    resp = get_client().models.generate_content(
        model=settings.gemini_model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=LLMReport,
            temperature=0.2,
            max_output_tokens=16384,
        ),
    )
    if isinstance(resp.parsed, LLMReport):
        return resp.parsed
    if resp.text:
        return LLMReport.model_validate_json(resp.text)
    reason = resp.candidates[0].finish_reason if resp.candidates else "unknown"
    raise RuntimeError(f"Gemini returned no usable JSON (finish_reason={reason})")