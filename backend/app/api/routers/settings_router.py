"""设置相关接口：模型配置的读写与连通性测试。

安全要点：请求体里的 key 只在内存里用，响应一律是掩码（见 core/llm_config_store.mask_key）。
"""

from fastapi import APIRouter, HTTPException

from app.api.schemas.settings_schemas import (
    LlmSettingsIn,
    LlmSettingsOut,
    LlmTestIn,
    LlmTestOut,
)
from app.services.settings.llm_settings_service import (
    SettingsValidationError,
    describe_llm_settings,
    save_llm_settings,
    test_llm_settings,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/llm", response_model=LlmSettingsOut)
def read_llm_settings() -> LlmSettingsOut:
    return LlmSettingsOut(**describe_llm_settings())


@router.put("/llm", response_model=LlmSettingsOut)
def update_llm_settings(payload: LlmSettingsIn) -> LlmSettingsOut:
    try:
        return LlmSettingsOut(**save_llm_settings(payload.model_dump(exclude_unset=True)))
    except SettingsValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/llm/test", response_model=LlmTestOut)
def test_llm_settings_endpoint(payload: LlmTestIn) -> LlmTestOut:
    try:
        return LlmTestOut(**test_llm_settings(payload.model_dump(exclude_unset=True)))
    except SettingsValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
