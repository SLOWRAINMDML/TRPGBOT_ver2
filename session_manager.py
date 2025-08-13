# -*- coding: utf-8 -*-
"""
session_manager.py

사용자의 TRPG 세션 상태를 관리하고, 모든 활동을 로그로 기록하는 모듈입니다.
이 모듈은 봇의 '기억'과 같은 역할을 하여, 사용자가 어떤 작업을 하고 있었는지
추적하고, 필요할 때 과거 기록을 조회할 수 있게 합니다.
"""

import os
import json
from datetime import datetime
import logging

# --- 로깅 설정 ---
# 봇의 활동을 콘솔에 출력하기 위한 기본 로깅 설정
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- 상수 정의 ---

# 봇에서 관리하는 세션의 종류를 정의합니다.
# 이 값들은 봇의 현재 상태를 나타내며, LLM 프롬프트 등을 조절하는 데 사용됩니다.
SESSION_TYPES = [
    "캐릭터_생성",
    "시나리오_생성",
    "모험_생성",
    "던전_생성",
    "파티_생성",
    "파티_결성",
    "모험_준비",
    "모험_진행",
    "던전_탐험",
    "증거수집",
    "의뢰_해결",
    "모험_정리"
]

# 로그 파일 관리를 위한 상수
MAX_LOG_CONTENT_LENGTH = 200  # 로그에 기록될 텍스트의 최대 길이 (너무 길면 잘라냄)
MAX_LOG_FILE_SIZE = 1024 * 1024  # 로그 파일의 최대 크기 (1MB). 초과 시 파일 정리
MAX_LOG_LINES = 1000  # 로그 파일의 최대 라인 수 (현재는 사용되지 않음)

# --- 헬퍼 함수 ---

def truncate_log_content(content: str, max_length: int = MAX_LOG_CONTENT_LENGTH) -> str:
    """
    로그에 기록될 내용이 너무 길 경우, 지정된 길이에 맞게 자르는 유틸리티 함수입니다.
    
    Args:
        content (str): 원본 로그 내용
        max_length (int): 최대 허용 길이
    
    Returns:
        str: 길이가 조절된 로그 내용
    """
    if len(content) <= max_length:
        return content
    
    # 줄바꿈 문자를 공백으로 바꿔 한 줄로 만듭니다.
    content_clean = content.replace('\n', ' ').replace('\r', ' ')
    
    if len(content_clean) <= max_length:
        return content_clean
    
    # 단어가 잘리지 않도록 마지막 공백을 기준으로 자릅니다.
    truncated = content_clean[:max_length-3]
    last_space = truncated.rfind(' ')
    if last_space > max_length * 0.8:  # 단어 경계가 너무 앞쪽에 있으면 그냥 자릅니다.
        truncated = truncated[:last_space]
    
    return truncated + "..."

def manage_log_file_size(log_file: str):
    """
    로그 파일이 너무 커지지 않도록 관리하는 함수입니다.
    파일 크기가 MAX_LOG_FILE_SIZE를 초과하면 오래된 로그를 삭제합니다.
    
    Args:
        log_file (str): 관리할 로그 파일의 경로
    """
    if not os.path.exists(log_file):
        return
    
    try:
        if os.path.getsize(log_file) > MAX_LOG_FILE_SIZE:
            logger.info(f"로그 파일 크기 초과, 정리 시작: {log_file}")
            
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # 파일의 최근 절반만 남기고 오래된 내용은 삭제합니다.
            keep_lines = lines[-(len(lines) // 2):]
            
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"# 로그 파일 정리됨 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.writelines(keep_lines)
            
            logger.info(f"로그 파일 정리 완료: {len(lines)} -> {len(keep_lines)} 줄")
            
    except Exception as e:
        logger.error(f"로그 파일 크기 관리 중 오류 발생: {e}")

# --- 메인 클래스 ---

class SessionManager:
    """
    TRPG의 세션 상태를 관리하고 모든 활동을 기록하는 클래스입니다.
    - `log_session`: 사용자의 모든 행동을 텍스트 로그 파일에 기록합니다.
    - `get_current_session`: 사용자의 현재 활동(세션)이 무엇인지 빠르게 조회합니다.
    - `get_session_history`: 과거 활동 기록을 조회합니다.
    """
    
    def __init__(self):
        """SessionManager 초기화 시, 'sessions' 디렉토리가 없으면 생성합니다."""
        os.makedirs('sessions', exist_ok=True)
        
    def log_session(self, user_id, session_type, content, session_id=None):
        """
        사용자의 활동을 로그 파일에 기록하고, 현재 세션 상태를 업데이트합니다.
        이 함수는 봇의 모든 주요 활동 지점에서 호출되어야 합니다.
        
        Args:
            user_id (str): 활동을 수행한 사용자의 ID
            session_type (str): 활동의 종류 (예: "캐릭터_생성", "모험_진행")
            content (str): 활동의 구체적인 내용
            session_id (str, optional): 특정 세션을 식별하기 위한 ID. 없으면 자동 생성.
            
        Returns:
            str: 해당 로그 항목에 대한 고유 세션 ID
        """
        if session_type not in SESSION_TYPES:
            session_type = "기타"
            
        now = datetime.now()
        timestamp = now.strftime("%Y%m%d%H%M%S")
        formatted_time = now.strftime("%Y-%m-%d %H:%M:%S")
        
        if not session_id:
            session_id = f"session_{user_id}_{timestamp}"
            
        log_file = f"sessions/session_log_{user_id}.txt"
        truncated_content = truncate_log_content(content)
        log_entry = f"{formatted_time}-{session_type}-{truncated_content}\n"
        
        # 로그를 추가하기 전에 파일 크기를 관리합니다.
        manage_log_file_size(log_file)
        
        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except Exception as e:
            logger.error(f"세션 로그 파일 쓰기 오류: {e}")
            
        # 현재 세션 상태를 별도의 파일에 즉시 업데이트합니다.
        self._update_current_session(user_id, session_id, session_type, timestamp)
            
        log_display_content = truncate_log_content(content, 30)
        logger.info(f"세션 로그 기록: {user_id}, {session_type}, {log_display_content}")
        return session_id
    
    def _update_current_session(self, user_id, session_id, session_type, timestamp):
        """
        사용자의 '현재' 세션 상태만 별도의 JSON 파일에 저장합니다.
        이를 통해 매번 전체 로그 파일을 읽지 않고도 현재 상태를 빠르게 알 수 있습니다.
        """
        status_file = f"sessions/session_status_{user_id}.json"
        status_data = {
            'user_id': user_id,
            'current_session_id': session_id,
            'current_session_type': session_type,
            'timestamp': timestamp,
            'last_updated': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        try:
            with open(status_file, 'w', encoding='utf-8') as f:
                json.dump(status_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"세션 상태 파일 저장 오류: {e}")
    
    def get_current_session(self, user_id):
        """
        사용자의 현재 세션 상태를 status JSON 파일에서 빠르게 조회합니다.
        
        Args:
            user_id (str): 조회할 사용자의 ID
            
        Returns:
            dict: 현재 세션 정보 (파일이 없거나 오류 발생 시 None)
        """
        status_file = f"sessions/session_status_{user_id}.json"
        
        if not os.path.exists(status_file):
            return None
            
        try:
            with open(status_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"세션 상태 파일 읽기 오류: {e}")
            return None
    
    def get_session_history(self, user_id, limit=10):
        """
        사용자의 최근 활동 이력을 로그 파일에서 조회합니다.
        
        Args:
            user_id (str): 조회할 사용자의 ID
            limit (int, optional): 가져올 최근 이력의 개수
            
        Returns:
            list: 세션 이력 딕셔너리의 리스트
        """
        log_file = f"sessions/session_log_{user_id}.txt"
        
        if not os.path.exists(log_file):
            return []
            
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            # 파일의 마지막 줄부터 읽어 최근 순으로 이력을 가져옵니다.
            lines.reverse()
            
            history = []
            for i, line in enumerate(lines):
                if i >= limit:
                    break

                # 로그 형식(시간-타입-내용)에 따라 파싱합니다.
                parts = line.strip().split('-', 2)
                if len(parts) >= 3:
                    history.append({
                        'timestamp': parts[0],
                        'session_type': parts[1],
                        'content': parts[2]
                    })
                
            return history
        except Exception as e:
            logger.error(f"세션 이력 조회 중 오류 발생: {e}")
            return []
    
    def clean_old_logs(self, user_id, days_to_keep=30):
        """
        지정된 기간보다 오래된 로그를 삭제하여 로그 파일을 관리합니다.
        
        Args:
            user_id (str): 정리할 사용자의 ID
            days_to_keep (int): 로그를 보관할 일수
        """
        log_file = f"sessions/session_log_{user_id}.txt"
        
        if not os.path.exists(log_file):
            return
            
        try:
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            keep_lines = []
            for line in lines:
                try:
                    # 로그 라인의 타임스탬프를 파싱하여 보관 여부를 결정합니다.
                    timestamp_str = line.split('-')[0]
                    log_date = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
                    
                    if log_date >= cutoff_date:
                        keep_lines.append(line)
                except:
                    # 파싱에 실패한 라인은 혹시 모르니 유지합니다.
                    keep_lines.append(line)
            
            if len(keep_lines) < len(lines):
                with open(log_file, 'w', encoding='utf-8') as f:
                    f.writelines(keep_lines)
                
                logger.info(f"오래된 로그 정리 완료: {len(lines)} -> {len(keep_lines)} 줄")
                
        except Exception as e:
            logger.error(f"오래된 로그 정리 중 오류 발생: {e}")
            
# SessionManager 클래스의 인스턴스를 전역 변수로 생성합니다.
# 이를 통해 프로젝트의 다른 파일에서 `from session_manager import session_manager`로
# 동일한 인스턴스를 가져와 사용할 수 있습니다 (싱글톤 패턴).
session_manager = SessionManager() 