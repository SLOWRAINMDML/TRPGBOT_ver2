# -*- coding: utf-8 -*-
"""
main.py

이 프로젝트의 메인 실행 파일(Entry Point)입니다.
텔레그램 봇 애플리케이션을 생성하고, 필요한 핸들러들을 등록하며,
봇을 시작하는 역할을 합니다. 로컬 환경에서의 실행과 서버리스 환경(예: Vercel)에서의
실행을 모두 고려하여 작성되었습니다.
"""

import logging
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler

# 프로젝트 설정 및 주요 모듈 임포트
from config import BOT_TOKEN
from character_manager import CharacterManager
from telegram_handlers import (
    start, help_command, declare, character, scenario, session,
    show_session_history, roll_dice_command, button_callback, fill_scenario, reset_scenario
)
from message_processor import handle_message

# --- 로깅 설정 ---
# 봇의 활동, 정보, 오류 등을 기록하기 위한 로깅 시스템을 설정합니다.
# 이를 통해 봇의 동작을 추적하고 문제를 진단할 수 있습니다.
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- 초기화 함수 ---

def initialize_bot():
    """
    봇이 시작되기 전에 수행해야 할 초기화 작업을 담당합니다.
    예: 필요한 디렉토리 생성, 데이터베이스 연결, 초기 데이터 로드 등
    """
    # 캐릭터 데이터가 저장될 디렉토리를 확인하고, 기존 캐릭터 정보를 메모리에 로드합니다.
    CharacterManager.initialize()

def create_application() -> Application:
    """
    텔레그램 봇 애플리케이션 인스턴스를 생성하고,
    사용자의 입력(명령어, 메시지, 버튼 클릭)을 처리할 핸들러들을 등록합니다.
    """
    # 봇 시작 전 필수 작업들을 수행합니다.
    initialize_bot()
    
    # `python-telegram-bot` 라이브러리의 Application 객체를 생성합니다.
    # 봇 토큰은 `config.py`를 통해 안전하게 관리됩니다.
    application = Application.builder().token(BOT_TOKEN).build()

    # --- 핸들러 등록 ---
    # 사용자의 다양한 입력에 어떤 함수가 반응할지를 정의합니다.

    # 1. 명령어 핸들러 (CommandHandler): 사용자가 '/명령어' 형식으로 입력했을 때 실행됩니다.
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("declare", declare))
    application.add_handler(CommandHandler("character", character))
    application.add_handler(CommandHandler("scenario", scenario))
    application.add_handler(CommandHandler("fill_scenario", fill_scenario))
    application.add_handler(CommandHandler("reset_scenario", reset_scenario))
    application.add_handler(CommandHandler("session", session))
    application.add_handler(CommandHandler("hist", show_session_history))
    application.add_handler(CommandHandler("roll", roll_dice_command))
    
    # 2. 콜백 쿼리 핸들러 (CallbackQueryHandler): 사용자가 인라인 키보드 버튼을 눌렀을 때 실행됩니다.
    application.add_handler(CallbackQueryHandler(button_callback))

    # 3. 메시지 핸들러 (MessageHandler): 사용자가 명령어가 아닌 일반 텍스트 메시지를 보냈을 때 실행됩니다.
    # `filters.TEXT & ~filters.COMMAND`는 '명령어가 아닌 텍스트'를 의미합니다.
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    return application

# --- 애플리케이션 실행 ---

# 봇 애플리케이션의 전역 인스턴스를 생성합니다.
# 이 인스턴스는 로컬 실행과 서버리스 배포 양쪽에서 모두 사용됩니다.
application = create_application()

def main() -> None:
    """봇을 시작하고 실행하는 메인 함수입니다. 로컬 환경에서 테스트할 때 사용됩니다."""
    # `run_polling()`은 텔레그램 서버에 주기적으로 새로운 메시지가 있는지 물어보는 방식입니다.
    # 로컬 개발 및 테스트에 적합합니다.
    logger.info("봇을 폴링 모드로 시작합니다...")
    application.run_polling()

# 이 스크립트가 직접 실행되었을 때 (예: `python main.py`)
if __name__ == '__main__':
    main()
# 이 스크립트가 다른 파일에 의해 모듈로서 임포트되었을 때 (예: Vercel 서버리스 환경)
else:
    # 서버리스 환경에서는 `main()` 함수를 직접 호출하지 않고,
    # 생성된 `application` 인스턴스를 웹 프레임워크가 사용합니다.
    logger.info("서버리스 환경으로 임포트되었습니다.")