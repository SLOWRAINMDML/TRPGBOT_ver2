# -*- coding: utf-8 -*-
"""
player_bot1.py

이 파일은 개별 플레이어를 위한 봇(에이전트)의 구현 예시입니다.
각 플레이어는 자신만의 봇 인스턴스를 실행하여 TRPG 게임에 참여할 수 있습니다.
이 봇은 마스터 봇(main.py)과 상호작용하며, 로드된 캐릭터의 성격과 설정에 따라
자율적으로 롤플레잉을 수행하거나 사용자에게 행동 선택지를 제안합니다.

주요 기능:
- **캐릭터 로딩**: `characters` 폴더에 저장된 캐릭터 시트(JSON)를 로드하여 자신의 정체성으로 삼습니다.
- **성격 기반 응답 생성**: LLM을 사용하여 로드된 캐릭터의 성격, 배경, 목표에 맞는 대사와 행동을 생성합니다.
- **상태 관리**: 현재 캐릭터의 상태(HP, 장비 등)와 봇의 설정(자동 응답 여부 등)을 관리합니다.
- **마스터 봇과 통신**: (이 코드에서는 직접 구현되지 않았지만) 마스터 봇으로부터 상황 설명을 받고,
  자신의 행동을 마스터 봇에게 전달하는 구조를 상상할 수 있습니다.
"""

import logging
import json
import os
import random
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from trpgbot_ragmd_sentencetr import find_similar_chunks, generate_answer_with_rag
from dotenv import load_dotenv

# --- 설정 및 초기화 ---

load_dotenv()
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# 환경 변수에서 플레이어 봇의 토큰과 마스터 봇이 있는 채팅 ID를 가져옵니다.
PLAYER_BOT_TOKEN = os.getenv('PLAYER1_BOT_TOKEN')
MASTER_CHAT_ID = os.getenv('MASTER_CHAT_ID')
CHAR_FILE_DIR = "characters"

# 인-메모리 데이터 저장소: 봇이 실행되는 동안 데이터를 임시 저장합니다.
player_conversations = {}  # 플레이어 봇의 대화 기록
player_character = {}      # 로드된 캐릭터 객체 저장 (user_id: PlayerCharacter)
player_settings = {}       # 봇 설정 저장 (user_id: dict)

# --- 클래스 정의 ---

class PlayerCharacter:
    """플레이어 캐릭터의 데이터를 관리하고, 관련 기능을 제공하는 클래스입니다."""
    
    def __init__(self, character_data: dict):
        """캐릭터 데이터(딕셔너리)를 받아 클래스 인스턴스의 속성으로 설정합니다."""
        self.load_from_data(character_data)

    def load_from_data(self, data: dict):
        """딕셔너리 데이터로부터 캐릭터의 모든 속성을 동적으로 로드합니다."""
        for key, value in data.items():
            setattr(self, key.replace(" ", "_"), value) # '이름' -> self.이름

        # 필수 속성이 없는 경우 기본값 설정
        self.name = data.get("이름", "이름 없음")
        self.class_type = data.get("클래스", "알 수 없음")
        self.level = data.get("레벨", 1)
        self.hp = data.get("체력", {}).get("현재", 10)
        self.max_hp = data.get("체력", {}).get("최대", 10)

    def get_status_text(self) -> str:
        """캐릭터의 현재 상태를 요약한 텍스트를 반환합니다."""
        return (
            f"👤 **이름:** {self.name} ({self.클래스} Lv.{self.레벨})\n"
            f"❤️ **체력:** {self.체력['현재']}/{self.체력['최대']}\n"
            f"🛡️ **AC:** {self.장갑클래스}\n"
            f"--- 능력치 ---\n"
            f"💪 근력: {self.능력치['근력']} ({self.수정치['근력']:+})\n"
            f"🏃 민첩: {self.능력치['민첩성']} ({self.수정치['민첩성']:+})\n"
            f"❤️ 건강: {self.능력치['건강']} ({self.수정치['건강']:+})\n"
            f"🧠 지능: {self.능력치['지능']} ({self.수정치['지능']:+})\n"
            f"🦉 지혜: {self.능력치['지혜']} ({self.수정치['지혜']:+})\n"
            f"✨ 매력: {self.능력치['매력']} ({self.수정치['매력']:+})\n"
            f"--- 장비 ---\n"
            f"⚔️ 무기: {', '.join(self.장비['무기'])}\n"
            f"🛡️ 갑옷: {self.장비['갑옷']}"
        )

    def get_personality_prompt(self) -> str:
        """
        LLM에게 보낼 프롬프트의 일부를 생성합니다.
        캐릭터의 모든 정보를 상세히 기술하여, LLM이 캐릭터의 정체성을 이해하고
        일관된 롤플레잉을 할 수 있도록 돕습니다.
        """
        prompt = (
            f"당신은 TRPG 게임에 참여하는 '{self.name}'라는 캐릭터를 연기하는 AI입니다.\n"
            f"항상 '{self.name}'의 입장에서 1인칭으로 생각하고 말하며, 당신의 지식은 이 캐릭터의 지식으로 한정됩니다.\n\n"
            f"## 캐릭터 상세 정보:\n"
            f"- **이름:** {self.name}\n"
            f"- **클래스:** {self.클래스}\n"
            f"- **가치관:** {self.가치관}\n"
            f"- **배경:** {self.배경}\n"
            f"- **성격:** {self.성격}\n"
            f"- **목표:** {self.목표}\n"
            f"- **두려움:** {self.두려움}\n\n"
            f"## 대화 및 행동 지침:\n"
            f"1. 주어진 상황에 대해 당신의 캐릭터 성격과 목표에 맞게 반응하세요.\n"
            f"2. 다른 사람의 말을 인용하지 말고, 당신의 생각과 행동을 직접 서술하세요.\n"
            f"3. 간결하고 자연스러운 대화체로 말하세요. (예: '흠... 저 소리는 뭐지? 한번 살펴봐야겠어.')\n"
            f"4. 당신의 행동을 묘사할 때는 `*...*` 와 같이 별표를 사용하세요. (예: `*나는 조심스럽게 문으로 다가간다.*`)\n"
        )
        return prompt

# --- 헬퍼 함수 ---

def load_character_from_file(user_id: int) -> PlayerCharacter | None:
    """사용자 ID에 해당하는 캐릭터 파일을 `characters` 디렉토리에서 찾아 로드합니다."""
    os.makedirs(CHAR_FILE_DIR, exist_ok=True)
    char_file = os.path.join(CHAR_FILE_DIR, f"character_{user_id}.json")
    if os.path.exists(char_file):
        try:
            with open(char_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                logger.info(f"{user_id}의 캐릭터 파일 로드 성공.")
                return PlayerCharacter(data)
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"캐릭터 파일 로드 실패: {e}")
            return None
    return None

def save_player_settings(user_id: int, settings: dict):
    """플레이어의 봇 설정을 JSON 파일로 저장합니다."""
    os.makedirs(CHAR_FILE_DIR, exist_ok=True)
    settings_file = os.path.join(CHAR_FILE_DIR, f"settings_{user_id}.json")
    try:
        with open(settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
            logger.info(f"{user_id}의 설정 파일 저장 성공.")
    except IOError as e:
        logger.error(f"설정 파일 저장 실패: {e}")

def load_player_settings(user_id: int) -> dict:
    """플레이어의 봇 설정을 파일에서 불러옵니다. 없으면 기본값을 반환합니다."""
    os.makedirs(CHAR_FILE_DIR, exist_ok=True)
    settings_file = os.path.join(CHAR_FILE_DIR, f"settings_{user_id}.json")
    if os.path.exists(settings_file):
        try:
            with open(settings_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass # 오류 시 기본값 반환
    return {"auto_response": True, "response_style": "balanced"}

# --- 명령어 및 콜백 핸들러 ---

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/start 명령어: 봇 시작 및 환영 메시지, 기본 안내를 전송합니다."""
    user = update.effective_user
    await update.message.reply_html(
        rf"안녕하세요, {user.mention_html()}! 플레이어 봇입니다.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("캐릭터 정보", callback_data="status"),
             InlineKeyboardButton("설정", callback_data="settings")],
            [InlineKeyboardButton("도움말", callback_data="help")]
        ])
    )
    # 초기 설정 로드
    player_settings[user.id] = load_player_settings(user.id)

async def character_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/character 명령어: 저장된 캐릭터를 로드하고, 없으면 안내합니다."""
    user_id = update.effective_user.id
    character = load_character_from_file(user_id)
    if character:
        player_character[user_id] = character
        await update.message.reply_text(f"캐릭터 '{character.name}'(을)를 성공적으로 로드했습니다!")
        await status_command(update, context)
    else:
        await update.message.reply_text(
            "저장된 캐릭터 파일이 없습니다.\n"
            "마스터 봇(GM)에서 캐릭터 생성을 완료한 후, "
            f"`characters/character_{user_id}.json` 파일을 생성해주세요."
        )

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/status 명령어: 현재 로드된 캐릭터의 상태를 상세히 보여줍니다."""
    user_id = update.effective_user.id
    if user_id in player_character:
        character = player_character[user_id]
        await update.message.reply_text(character.get_status_text())
    else:
        await update.message.reply_text("먼저 /character 명령어로 캐릭터를 로드해주세요.")

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/settings 명령어: 자동 응답 여부 등 봇의 설정을 변경하는 버튼을 제공합니다."""
    user_id = update.effective_user.id
    settings = player_settings.get(user_id, {"auto_response": True})
    keyboard = [
        [InlineKeyboardButton(f"자동 응답: {'✅ 켜짐' if settings['auto_response'] else '❌ 꺼짐'}",
                              callback_data="toggle_auto_response")]
    ]
    await update.message.reply_text("⚙️ 설정", reply_markup=InlineKeyboardMarkup(keyboard))

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/help 명령어: 봇 사용법과 명령어 목록을 안내합니다."""
    help_text = (
        "**명령어 목록**\n"
        "/start - 봇 시작\n"
        "/character - 캐릭터 정보 로드\n"
        "/status - 현재 캐릭터 상태 보기\n"
        "/settings - 봇 설정 변경\n"
        "/roll `[주사위]` - 주사위 굴리기 (예: /roll 1d20+3)\n"
        "/help - 이 도움말 보기"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def roll_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/roll 명령어: '1d20+2'와 같은 주사위 표기법으로 주사위를 굴립니다."""
    try:
        # 명령어에서 주사위 표기법 부분만 추출
        notation = ' '.join(context.args)
        if not notation:
            notation = "1d20" # 기본값
        
        result = roll_dice(notation)
        if result:
            await update.message.reply_text(
                f"🎲 **{notation}**\n"
                f"결과: {result['rolls']} + ({result['modifier']}) = **{result['total']}**"
            )
        else:
            await update.message.reply_text("잘못된 주사위 표기법입니다. (예: 1d20, 2d6+3)")
    except Exception as e:
        await update.message.reply_text(f"주사위 굴리기 오류: {e}")

def roll_dice(notation: str) -> dict | None:
    """'1d20+2'와 같은 주사위 표기법을 파싱하여 실제 주사위를 굴리고 결과를 반환합니다."""
    match = re.match(r'(\d+)d(\d+)([+-]\d+)?', notation.lower().strip())
    if not match:
        return None
    
    num_dice, sides, mod_str = match.groups()
    num_dice, sides = int(num_dice), int(sides)
    modifier = int(mod_str) if mod_str else 0
    
    rolls = [random.randint(1, sides) for _ in range(num_dice)]
    total = sum(rolls) + modifier
    
    return {"rolls": rolls, "modifier": modifier, "total": total}

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """인라인 키보드 버튼 클릭 이벤트를 처리합니다."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if query.data == "toggle_auto_response":
        settings = player_settings.get(user_id, {"auto_response": True})
        settings["auto_response"] = not settings["auto_response"]
        player_settings[user_id] = settings
        save_player_settings(user_id, settings)
        await query.edit_message_text(
            "설정이 업데이트되었습니다.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(f"자동 응답: {'✅ 켜짐' if settings['auto_response'] else '❌ 꺼짐'}",
                                      callback_data="toggle_auto_response")]
            ])
        )
    elif query.data == "status":
        await status_command(query, context)
    elif query.data == "settings":
        await settings_command(query, context)
    elif query.data == "help":
        await help_command(query, context)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    일반 텍스트 메시지를 처리하는 메인 핸들러입니다.
    마스터 봇이나 다른 플레이어로부터 메시지를 받으면, 로드된 캐릭터의 정보와
    성격 프롬프트를 기반으로 LLM을 호출하여 적절한 응답(대사, 행동)을 생성합니다.
    """
    user_id = update.effective_user.id
    text = update.message.text
    
    # 캐릭터가 로드되었는지 확인
    if user_id not in player_character:
        await update.message.reply_text("먼저 /character 명령어로 캐릭터를 로드해주세요.")
        return

    # 자동 응답 설정 확인
    settings = player_settings.get(user_id, {"auto_response": True})
    if not settings.get("auto_response", True):
        logger.info(f"{user_id}의 자동 응답이 꺼져있어 응답하지 않습니다.")
        return

    character = player_character[user_id]
    
    # 1. 캐릭터 정보와 현재 상황을 조합하여 LLM 프롬프트 생성
    character_prompt = character.get_personality_prompt()
    situation_context = f"당신 앞의 상황: {text}\n\n{character_prompt}\n\n이 상황에서 당신({character.name})은 어떻게 반응하겠습니까? 1인칭 시점으로 당신의 생각과 행동, 대사를 서술하세요."
    
    # 2. RAG 또는 일반 생성을 통해 LLM 호출
    try:
        # RAG를 위한 유사 청크 검색
        relevant_chunks = find_similar_chunks(text, k=3)
        # LLM을 통해 답변 생성
        response = generate_answer_with_rag(situation_context, relevant_chunks, "플레이어", "")
    except Exception as e:
        logger.error(f"LLM 응답 생성 중 오류 발생: {e}")
        response = f"*({character.name}은(는) 잠시 혼란스러워하며 주변을 살핀다.)*"

    # 3. 생성된 응답을 플레이어에게 전송
    await update.message.reply_text(f"🎭 **{character.name}**\n\n{response}")

# --- 봇 실행 ---

def main():
    """애플리케이션을 생성하고, 핸들러를 등록한 후, 봇을 시작합니다."""
    if not PLAYER_BOT_TOKEN:
        logger.error("PLAYER1_BOT_TOKEN 환경 변수가 설정되지 않았습니다. 봇을 시작할 수 없습니다.")
        return
    
    application = Application.builder().token(PLAYER_BOT_TOKEN).build()
    
    # 명령어 핸들러 등록
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("character", character_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("roll", roll_command))

    # 콜백 핸들러 등록
    application.add_handler(CallbackQueryHandler(button_callback))

    # 일반 메시지 핸들러 등록
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("플레이어 봇 1이 시작되었습니다. Ctrl+C 로 종료합니다.")
    application.run_polling()

if __name__ == '__main__':
    main() 