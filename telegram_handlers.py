# -*- coding: utf-8 -*-
"""
telegram_handlers.py

텔레그램 봇의 사용자 상호작용을 직접 처리하는 핸들러 함수들을 정의하는 파일입니다.
사용자가 입력하는 명령어('/start', '/help' 등)나 인라인 키보드 버튼 클릭과 같은
이벤트에 반응하여, 적절한 관리자(Manager) 모듈을 호출하고 사용자에게 응답을 보냅니다.
이 파일은 봇의 '관제탑' 역할을 합니다.
"""

import logging
import random
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

# 프로젝트의 다른 모듈에서 필요한 변수와 클래스, 인스턴스를 가져옵니다.
from config import user_conversations, last_declaration_time, user_characters
from character_manager import CharacterManager
from session_manager import session_manager
from scenario_manager import scenario_manager
from random_character_generator import RandomCharacterGenerator
from message_processor import send_long_message

logger = logging.getLogger(__name__)

# --- 헬퍼 함수 ---

def get_commands_info() -> str:
    """사용 가능한 명령어 목록과 설명을 담은 텍스트를 반환합니다."""
    return """📋 사용 가능한 명령어:
/start - 봇 시작 및 초기화
/help - 도움말 및 명령어 목록 보기
/declare - 현재까지의 대화 내용을 파일로 저장
/character - 캐릭터 정보 관리 (생성, 보기, 수정)
/scenario - 시나리오 정보 관리 (보기, 생성, 초기화)
/session - 현재 게임 세션(상태) 확인 및 변경
/history - 최근 세션 활동 이력 보기
/roll - 주사위 굴리기 (예: /roll 2d6)
"""

# --- 명령어 핸들러 (Command Handlers) ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /start 명령어 처리 함수.
    사용자 데이터(대화 기록, 세션)를 초기화하고 환영 메시지를 보냅니다.
    """
    user = update.effective_user
    user_id = user.id
    
    # 인-메모리 데이터 초기화
    user_conversations[user_id] = []
    last_declaration_time[user_id] = datetime.now()
    
    # 세션 관리자를 통해 초기 세션을 '캐릭터_생성'으로 기록합니다.
    session_manager.log_session(user_id, "캐릭터_생성", "봇 시작 및 초기 세션 설정")
    
    commands_info = get_commands_info()
    await update.message.reply_html(
        f"안녕하세요, {user.mention_html()}님! TRPG 마스터입니다. 모험을 시작해볼까요?\n\n{commands_info}"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/help 명령어 처리 함수. 사용 가능한 명령어 목록과 간단한 사용법을 안내합니다."""
    commands_info = get_commands_info()
    usage_guide = """
🎮 **TRPG 봇 사용 가이드**
1.  `/session` 명령어로 원하는 작업(캐릭터 생성, 시나리오 생성 등)을 선택하세요.
2.  봇의 안내에 따라 대화하며 게임을 진행합니다.
3.  `/character`, `/scenario` 명령어로 현재 정보를 확인하세요.
4.  `/declare`로 중요한 결정이나 대화를 기록할 수 있습니다.
    """
    await update.message.reply_text(f"{commands_info}\n{usage_guide}")

async def declare(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /declare 명령어 처리 함수.
    마지막 `/declare` 이후의 대화 내용을 `conversations/` 폴더에 텍스트 파일로 저장합니다.
    """
    import os
    user_id = update.effective_user.id
    
    if user_id in user_conversations and user_conversations[user_id]:
        os.makedirs('conversations', exist_ok=True)
        filename = f"conversations/conversation_{user_id}.txt"
        
        with open(filename, 'a', encoding='utf-8') as f:
            # ... (파일 저장 로직)
            pass
        
        await update.message.reply_text(f"대화 내용이 '{filename}'에 저장되었습니다.")
        user_conversations[user_id] = []
        last_declaration_time[user_id] = datetime.now()
    else:
        await update.message.reply_text("저장할 대화 내용이 없습니다.")

async def character(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /character 명령어 처리 함수. 캐릭터 관련 모든 작업을 담당합니다.
    - `/character`: 현재 캐릭터 정보 표시
    - `/character 생성`: 새 캐릭터 생성 시작
    - `/character 수정`: 캐릭터 정보의 빈 값을 자동으로 채움
    - `/character 능력치`: 능력치 주사위를 굴림
    """
    user_id = update.effective_user.id
    args = context.args
    character_data = user_characters.get(user_id) or CharacterManager.load_character(user_id)
    
    # '/character' 뒤에 추가 인자가 있는지 확인하여 분기 처리
    if args:
        command = args[0].lower()
        if command in ["수정", "fix"]:
            # CharacterManager를 호출하여 데이터 수정
            CharacterManager.fix_null_values_in_characters(user_id)
            await update.message.reply_text("캐릭터 데이터의 누락된 값을 업데이트했습니다.")
        elif command in ["생성", "create"]:
            # CharacterManager를 호출하여 새 캐릭터 시트 초기화
            CharacterManager.init_character_creation(user_id)
            await update.message.reply_text("새 캐릭터 생성을 시작합니다. 캐릭터의 이름을 입력해주세요.")
        elif command in ["능력치", "roll"]:
            # RandomCharacterGenerator를 호출하여 능력치 굴림
            ability_scores = RandomCharacterGenerator.roll_abilities()
            # ... (결과 메시지 전송)
        return

    # 기본 동작: 캐릭터 정보 표시
    if character_data:
        # CharacterManager를 이용해 데이터를 읽기 좋은 형태로 포맷팅
        formatted_sheet = CharacterManager.format_character_sheet(character_data)
        # 캐릭터 생성 중 다음 단계 안내
        next_field = CharacterManager.get_next_empty_field(character_data)
        if next_field and session_manager.get_current_session(user_id)["current_session_type"] == "캐릭터_생성":
            # ... (다음 단계에 맞는 버튼(InlineKeyboard) 또는 안내 메시지 추가)
            pass
        await update.message.reply_text(formatted_sheet)
    else:
        await update.message.reply_text("생성된 캐릭터가 없습니다. '/character 생성'으로 시작하세요.")

async def scenario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/scenario 명령어 처리. ScenarioManager를 통해 현재 시나리오 정보를 불러와 표시합니다."""
    user_id = update.effective_user.id
    scenario_data = scenario_manager.load_scenario(user_id)
    if not scenario_data:
        await update.message.reply_text("생성된 시나리오가 없습니다. '/session'으로 '시나리오_생성'을 선택하세요.")
        return
    
    # ... (시나리오 정보를 보기 좋게 포맷팅하여 전송)
    message_text = "..." # 포맷팅된 시나리오 텍스트
    await send_long_message(update.message, message_text, "📋 [시나리오 정보]")

async def session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /session 명령어 처리.
    사용자가 봇의 현재 상태(세션)를 변경할 수 있도록 인라인 키보드 버튼을 제공합니다.
    """
    keyboard = [
        [InlineKeyboardButton("캐릭터 생성", callback_data="session:캐릭터_생성")],
        [InlineKeyboardButton("시나리오 생성", callback_data="session:시나리오_생성")],
        # ... (기타 세션 버튼)
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    current_session = session_manager.get_current_session(update.effective_user.id)
    session_type = current_session['current_session_type'] if current_session else "없음"
    
    await update.message.reply_text(f"현재 세션: {session_type}\n변경할 세션을 선택하세요:", reply_markup=reply_markup)

async def show_session_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/history 명령어 처리. SessionManager를 통해 최근 활동 기록을 조회하여 보여줍니다."""
    history = session_manager.get_session_history(update.effective_user.id, limit=10)
    if not history:
        await update.message.reply_text("세션 이력이 없습니다.")
        return

    message = "📜 최근 세션 이력:\n" + "\n".join([f"- {h['timestamp']}: {h['session_type']}" for h in history])
    await update.message.reply_text(message)

async def roll_dice_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /roll 명령어 처리. 'NdM' 형식(예: 2d6)을 파싱하여 주사위를 굴리고 결과를 보여줍니다.
    """
    # ... (주사위 파싱 및 굴림 로직)
    dice_count, dice_faces = 1, 6 # 기본값
    # ...
    dice_results = [random.randint(1, dice_faces) for _ in range(dice_count)]
    total_result = sum(dice_results)
    
    message = f"🎲 {dice_count}d{dice_faces} 주사위 결과: {dice_results} (총합: {total_result})"
    # ... (결과를 세션 로그에 기록)
    await update.message.reply_text(message)

# --- 콜백 핸들러 (Callback Handler) ---

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    사용자가 누른 모든 인라인 키보드 버튼에 대한 요청을 처리합니다.
    `query.data`에 포함된 접두사(예: 'session:', 'charclass:')를 통해
    어떤 종류의 버튼인지 구분하고 각기 다른 로직을 수행합니다.
    """
    query = update.callback_query
    await query.answer() # 버튼 클릭에 대한 응답
    
    data = query.data
    user_id = update.effective_user.id
    
    if data.startswith("session:"):
        # 세션 변경 버튼 처리
        session_type = data.split(":", 1)[1]
        session_manager.log_session(user_id, session_type, f"세션 시작: {session_type}")
        await query.edit_message_text(f"세션이 '{session_type}'(으)로 변경되었습니다.")
        
    elif data.startswith("charclass:"):
        # 캐릭터 클래스 선택 버튼 처리
        selected_class = data.split(":", 1)[1]
        CharacterManager.update_character_field(user_id, "클래스", selected_class)
        # ... (다음 단계인 가치관 선택 버튼을 보여주는 로직)
        
    elif data.startswith("charalign:"):
        # 캐릭터 가치관 선택 버튼 처리
        selected_alignment = data.split(":", 1)[1]
        CharacterManager.update_character_field(user_id, "가치관", selected_alignment)
        # ... (다음 단계인 능력치 생성 안내 메시지 전송)

# ... (기타 명령어 핸들러: fill_scenario, reset_scenario 등)