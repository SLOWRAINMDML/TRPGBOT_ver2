# -*- coding: utf-8 -*-
"""
message_processor.py

이 모듈은 사용자의 일반 텍스트 메시지를 처리하는 중앙 허브 역할을 합니다.
명령어가 아닌 모든 대화는 이 곳의 `handle_message` 함수로 전달됩니다.

주요 기능:
- **세션 기반 분기 처리**: `session_manager`를 통해 현재 사용자의 세션(상태)을
  확인하고, '캐릭터 생성', '시나리오 생성', '모험 진행' 등 각 상태에 맞는
  서로 다른 로직을 수행합니다.
- **컨텍스트 종합 및 최적화**: LLM에게 요청을 보내기 전, 캐릭터 시트, 시나리오 정보,
  최근 대화 기록 등 다양한 정보를 종합하여 하나의 '문맥(context)'으로 만듭니다.
  이때 LLM의 토큰 제한을 넘지 않도록 `optimize_context_parts`와 같은 함수를
  사용하여 문맥의 크기를 동적으로 조절합니다.
- **LLM 호출 오케스트레이션**: 준비된 문맥과 사용자 입력을 `trpgbot_ragmd_sentencetr.py`
  모듈의 함수(RAG 또는 일반 생성)로 전달하여 최종 응답을 생성하도록 요청합니다.
- **자동 세션 전환**: 특정 세션(예: 캐릭터 생성)이 완료되면, 다음 단계의 세션으로
  자동으로 전환시키는 로직을 포함합니다.
"""

import logging
import re
import os
import json
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes

# 다른 모듈에서 필요한 클래스와 인스턴스를 가져옵니다.
from config import user_conversations, user_characters
from character_manager import CharacterManager
from session_manager import session_manager, SESSION_TYPES
from scenario_manager import scenario_manager, ScenarioStage
from trpgbot_ragmd_sentencetr import find_similar_chunks, generate_answer_with_rag, generate_answer_without_rag
import time

try:
    from npc_manager import npc_manager
except ImportError:
    npc_manager = None

logger = logging.getLogger(__name__)

# --- 상수 정의 ---
TELEGRAM_MAX_MESSAGE_LENGTH = 4096  # 텔레그램 메시지 최대 길이
SAFE_MESSAGE_LENGTH = 4000          # 안전 마진을 둔 길이
LLM_MAX_CONTEXT_LENGTH = 8000       # LLM에 전달할 문맥의 최대 길이
LLM_SAFE_CONTEXT_LENGTH = 7000      # 안전 마진을 둔 문맥 길이

# --- 유틸리티 함수 ---

def truncate_text_safely(text: str, max_length: int, preserve_end: bool = False) -> str:
    """LLM 컨텍스트나 로그의 텍스트가 너무 길 경우 안전하게 자릅니다."""
    # ... (구현 생략)
    pass

def check_context_size(context_parts: list, max_total_length: int) -> dict:
    """LLM에 보낼 전체 컨텍스트의 크기를 확인합니다."""
    # ... (구현 생략)
    pass

def optimize_context_parts(context_parts: list, max_total_length: int) -> list:
    """
    LLM의 토큰 제한을 초과하지 않도록 컨텍스트의 각 부분의 크기를 동적으로 조절합니다.
    캐릭터 정보 > 시나리오 정보 > 대화 요약 순으로 중요도를 두어 중요한 정보가
    잘리지 않도록 합니다.
    """
    # ... (구현 생략)
    pass

def split_long_message(text: str, max_length: int = SAFE_MESSAGE_LENGTH) -> list[str]:
    """텔레그램의 메시지 길이 제한에 맞춰 긴 텍스트를 여러 개의 청크로 분할합니다."""
    # ... (구현 생략)
    pass

async def send_long_message(message, text: str, prefix: str = "[마스터]"):
    """분할된 긴 메시지를 순차적으로 전송합니다."""
    # ... (구현 생략)
    pass

# ... (기타 헬퍼 함수 생략)


# --- 메인 메시지 처리 함수 ---

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    사용자의 모든 일반 텍스트 메시지를 처리하는 메인 함수입니다.
    """
    message = update.message
    user = update.effective_user
    text = message.text
    user_id = user.id
    
    # 1. 대화 기록 저장 및 로깅
    if user_id not in user_conversations:
        user_conversations[user_id] = []
    user_conversations[user_id].append(f"{user.username or user.first_name}: {text}")
    
    current_session = session_manager.get_current_session(user_id)
    session_type = current_session["current_session_type"] if current_session else "기타"
    
    session_manager.log_session(user_id, session_type, f"사용자 메시지: {text}")
    
    # 2. 세션 유형에 따른 분기 처리
    # 각 세션 상태에 따라 특별한 로직을 먼저 수행합니다.
    
    # 예: 캐릭터 생성 세션일 경우
    if session_type == "캐릭터_생성":
        # LLM을 이용해 대화에서 "이름은 아서", "클래스는 전사" 같은 정보를 추출하여 캐릭터 시트를 채웁니다.
        updated_fields = CharacterManager.extract_info_using_llm(text, user_id)
        if updated_fields:
            # 정보가 업데이트되었음을 사용자에게 알립니다.
            pass
        
        # 모든 캐릭터 생성이 완료되면 자동으로 다음 세션으로 전환합니다.
        if CharacterManager.is_character_creation_complete_for_all(user_id):
            # ... 다음 세션으로 전환하는 로직 ...
            return

    # 예: 시나리오 생성 세션일 경우
    elif session_type == "시나리오_생성":
        # 사용자가 "빈 부분 채워줘"라고 말하면 시나리오의 빈 필드를 자동으로 생성합니다.
        if "채워줘" in text:
            await auto_fill_scenario_gaps(user_id, message)
            return

        # ... 기타 시나리오 생성 관련 로직 ...

    # 3. LLM 호출을 위한 컨텍스트 구성
    # 모든 관련 정보를 종합하여 LLM에 전달할 프롬프트의 문맥을 만듭니다.
    context_parts = []
    
    # 캐릭터 정보 추가
    character_data = CharacterManager.load_character(user_id)
    if character_data:
        context_parts.append(f"플레이어 캐릭터 정보:\n{CharacterManager.format_character_sheet(character_data)}")
    
    # 시나리오 정보 추가
    scenario_context = scenario_manager.get_scenario_context_for_mastering(user_id, session_type)
    if scenario_context:
        context_parts.append(scenario_context)
    
    # ... (기타 요약 정보, 파일 내용 등 추가) ...
    
    # 4. 컨텍스트 최적화
    # LLM의 토큰 제한에 맞게 컨텍스트 크기를 조절합니다.
    optimized_context_parts = optimize_context_parts(context_parts, LLM_SAFE_CONTEXT_LENGTH)
    final_context = "\n\n".join(optimized_context_parts)
    
    # 5. LLM 호출 및 응답 생성
    # 세션 유형에 따라 RAG를 사용하거나 사용하지 않고 LLM을 호출합니다.
    if session_type == "시나리오_생성":
        # 시나리오 생성은 창의성이 중요하므로 RAG 없이 LLM의 생성 능력만 활용
        final_answer = generate_answer_without_rag(text, session_type, final_context)
    else:
        # 일반적인 질문은 RAG를 통해 지식 베이스를 참조하여 답변
        relevant_chunks = find_similar_chunks(text)
        if not relevant_chunks:
            final_answer = generate_answer_without_rag(text, session_type, final_context)
        else:
            final_answer = generate_answer_with_rag(text, relevant_chunks, session_type, final_context)

    # 6. 응답 전송
    # 생성된 답변을 사용자에게 전송하고, 대화 기록 및 로그에 추가합니다.
    user_conversations[user_id].append(f"마스터: {final_answer}")
    session_manager.log_session(user_id, session_type, f"마스터 응답: {final_answer}")
    
    await send_long_message(message, final_answer, "[마스터]")