# -*- coding: utf-8 -*-
"""
scenario_manager.py

TRPG 게임의 시나리오를 생성, 관리하고 진행 상태를 추적하는 핵심 모듈입니다.
이 모듈의 가장 중요한 특징은 '점진적 생성 시스템'으로, LLM을 활용하여
시나리오의 빈 부분을 하나씩, 우선순위에 따라 채워나가는 방식입니다.
이를 통해 일관성 있고 깊이 있는 시나리오를 효율적으로 생성할 수 있습니다.
"""

import os
import json
import logging
from datetime import datetime
from enum import Enum

# NPC 매니저를 임포트하되, 파일이 없어도 오류가 나지 않도록 처리합니다.
try:
    from npc_manager import npc_manager
except ImportError:
    # npc_manager가 없으면 NPC 관련 기능이 제한됨을 경고합니다.
    # logger.warning("⚠️ NPC 매니저를 임포트할 수 없습니다. NPC 기능이 제한됩니다.")
    npc_manager = None

logger = logging.getLogger(__name__)

# --- Enum 클래스 정의 ---
# 시나리오의 상태를 명확하게 관리하기 위해 Enum을 사용합니다.

class ScenarioStage(Enum):
    """시나리오 '생성' 단계를 나타내는 Enum 입니다."""
    OVERVIEW = "개요"      # 시나리오의 기본 뼈대 (테마, 배경 등)
    EPISODES = "에피소드"  # 이야기의 주요 장(chapter)
    NPCS = "NPC"           # 등장인물
    HINTS = "힌트"         # 단서
    DUNGEONS = "던전"      # 탐험 장소
    COMPLETED = "완료"     # 모든 생성 단계 완료

class ScenarioProgress(Enum):
    """시나리오 '플레이 진행' 상태를 나타내는 Enum 입니다."""
    NOT_STARTED = "시작_전"
    IN_PROGRESS = "진행_중"
    COMPLETED = "완료"
    PAUSED = "일시정지"

# --- 메인 클래스 ---

class ScenarioManager:
    """
    TRPG 시나리오의 생성, 저장, 로드, 진행 관리를 총괄하는 클래스입니다.

    ✨ 점진적 LLM 생성 시스템:
    이 클래스의 핵심 기능은 LLM을 이용한 점진적 시나리오 생성입니다.
    한 번에 모든 것을 생성하도록 요청하는 대신, 시나리오의 가장 중요한 부분부터
    시작하여 빈 필드를 하나씩 찾아내고, 그 필드를 채우기 위한 문맥화된 프롬프트를
    생성하여 LLM에게 요청합니다. 이 과정을 반복하여 시나리오를 완성합니다.

    - **장점**:
      1.  **품질 향상**: 각 필드를 채울 때 이미 완성된 다른 정보를 컨텍스트로 제공하므로,
          전체적으로 일관성 있고 논리적인 시나리오가 생성됩니다.
      2.  **제어 용이성**: 필드별 우선순위를 두어 중요한 부분부터 생성할 수 있습니다.
      3.  **안정성**: LLM 호출이 실패하더라도 전체 생성 과정이 중단되지 않고,
          더미 데이터로 대체하거나 해당 부분만 건너뛸 수 있습니다.
    """
    
    def __init__(self):
        """ScenarioManager 초기화 시, 'scenarios' 디렉토리가 없으면 생성합니다."""
        self.ensure_directories()
        
    def ensure_directories(self):
        """시나리오 JSON 파일이 저장될 'scenarios' 디렉토리를 확인하고 생성합니다."""
        os.makedirs('scenarios', exist_ok=True)
        
    def get_scenario_file_path(self, user_id):
        """사용자 ID에 해당하는 시나리오 파일의 전체 경로를 반환합니다."""
        return f'scenarios/scenario_{user_id}.json'
        
    def init_scenario_creation(self, user_id):
        """
        새로운 시나리오 생성을 시작합니다. 빈 시나리오 템플릿을 생성하고
        초기 상태(개요 단계, 시작 전)를 설정하여 파일로 저장합니다.
        """
        scenario_data = {
            "user_id": user_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "current_stage": ScenarioStage.OVERVIEW.value,
            "progress": ScenarioProgress.NOT_STARTED.value,
            "scenario": {
                "title": "",
                "overview": {
                    "title": "", "theme": "", "setting": "",
                    "main_conflict": "", "objective": "", "rewards": ""
                },
                "episodes": [], "npcs": [], "hints": [], "dungeons": [], "sessions": []
            }
        }
        self.save_scenario(user_id, scenario_data)
        logger.info(f"사용자 {user_id}의 새 시나리오 파일 생성 완료")
        return scenario_data
        
    def load_scenario(self, user_id):
        """사용자의 시나리오 데이터를 JSON 파일에서 로드합니다."""
        file_path = self.get_scenario_file_path(user_id)
        if not os.path.exists(file_path):
            return None
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"시나리오 파일 로드 중 오류: {e}")
            return None
            
    def save_scenario(self, user_id, scenario_data):
        """시나리오 데이터를 JSON 파일로 저장합니다. 저장 시 마지막 수정 시간을 기록합니다."""
        file_path = self.get_scenario_file_path(user_id)
        try:
            scenario_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(scenario_data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"시나리오 데이터 저장 중 오류: {e}")
            return False
            
    def get_current_stage(self, user_id):
        """현재 시나리오 '생성'이 어느 단계에 있는지 반환합니다."""
        scenario_data = self.load_scenario(user_id)
        return scenario_data.get("current_stage", ScenarioStage.OVERVIEW.value) if scenario_data else ScenarioStage.OVERVIEW.value
        
    def set_current_stage(self, user_id, stage):
        """시나리오 '생성' 단계를 수동으로 설정합니다."""
        scenario_data = self.load_scenario(user_id)
        if scenario_data:
            scenario_data["current_stage"] = stage
            self.save_scenario(user_id, scenario_data)
            
    def get_next_stage(self, current_stage):
        """현재 생성 단계에 이어 다음 생성 단계를 반환합니다."""
        stage_flow = {
            ScenarioStage.OVERVIEW.value: ScenarioStage.EPISODES.value,
            ScenarioStage.EPISODES.value: ScenarioStage.NPCS.value,
            ScenarioStage.NPCS.value: ScenarioStage.HINTS.value,
            ScenarioStage.HINTS.value: ScenarioStage.DUNGEONS.value,
            ScenarioStage.DUNGEONS.value: ScenarioStage.COMPLETED.value
        }
        return stage_flow.get(current_stage, ScenarioStage.COMPLETED.value)
        
    def is_stage_complete(self, user_id, stage):
        """
        특정 생성 단계가 완료되었는지 (필수 정보가 채워졌는지) 확인합니다.
        예: '개요' 단계는 테마, 배경, 갈등, 목표가 모두 있어야 완료로 간주합니다.
        """
        scenario_data = self.load_scenario(user_id)
        if not scenario_data: return False
            
        scenario = scenario_data.get("scenario", {})
        if stage == ScenarioStage.OVERVIEW.value:
            overview = scenario.get("overview", {})
            return all(overview.get(key) for key in ["theme", "setting", "main_conflict", "objective"])
        elif stage == ScenarioStage.EPISODES.value:
            return len(scenario.get("episodes", [])) >= 3
        # ... (이하 다른 단계의 완료 조건)
        return False
        
    # ... (add_episode, add_npc 등 데이터 추가 메서드)

    def get_stage_prompt(self, stage):
        """
        각 시나리오 생성 단계에 맞는 안내 프롬프트를 반환합니다.
        사용자가 해당 단계에서 어떤 정보를 입력해야 할지 알려주는 역할을 합니다.
        """
        # ... (프롬프트 내용 생략)
        pass
        
    def get_scenario_context_for_mastering(self, user_id, current_session_type):
        """
        LLM이 게임 마스터 역할을 수행하는 데 필요한 모든 시나리오 정보를
        문맥(context)으로 정리하여 반환합니다.
        """
        # ... (컨텍스트 생성 로직 생략)
        pass
        
    # ... (update_session_progress, get_episode_status 등 진행상황 관리 메서드)
    
    # --- 점진적 생성 시스템의 핵심 메서드들 ---

    def find_empty_fields(self, user_id):
        """
        시나리오 데이터 전체를 스캔하여 비어있는 모든 필드를 찾아 딕셔너리로 반환합니다.
        이 함수는 '점진적 생성'의 시작점입니다.
        """
        # ... (빈 필드 탐색 로직 생략)
        pass
    
    def get_field_priority(self, category, field_name):
        """
        각 필드의 생성 우선순위를 반환합니다. 숫자가 낮을수록 우선순위가 높습니다.
        예: '테마'는 1순위, '보상'은 6순위.
        """
        # ... (우선순위 맵 생략)
        pass
    
    def find_next_most_important_gap(self, user_id):
        """
        `find_empty_fields`로 찾은 모든 빈칸들 중에서 `get_field_priority`를
        이용하여 현재 시점에서 채워야 할 가장 중요한 빈칸 '하나'를 찾아 반환합니다.
        """
        # ... (가장 중요한 빈칸 탐색 및 정렬 로직 생략)
        pass
    
    def generate_single_gap_prompt(self, user_id, gap_info):
        """
        `find_next_most_important_gap`에서 찾은 단일 빈칸을 채우기 위해
        LLM에게 보낼 맞춤형 프롬프트를 생성합니다. 이 프롬프트에는 이미 채워진
        다른 정보들이 포함되어 LLM이 문맥에 맞는 답변을 생성하도록 돕습니다.
        """
        # ... (프롬프트 생성 로직 생략)
        pass
    
    def update_single_gap(self, user_id, gap_info, value):
        """LLM이 생성한 값으로 시나리오의 특정 빈칸 하나를 업데이트합니다."""
        # ... (데이터 업데이트 로직 생략)
        pass
    
    def progressive_scenario_generation(self, user_id, max_iterations=50):
        """
        점진적 생성 과정을 총괄하는 메인 루프입니다.
        1. 가장 중요한 빈칸 찾기 (`find_next_most_important_gap`)
        2. 해당 빈칸을 채우기 위한 프롬프트 생성 (`generate_single_gap_prompt`)
        3. LLM 호출하여 값 생성 (`_call_llm_for_gap`)
        4. 생성된 값으로 데이터 업데이트 (`update_single_gap`)
        5. 모든 중요 필드가 채워지거나 최대 반복 횟수에 도달할 때까지 1-4 반복
        """
        # ... (메인 루프 로직 생략)
        pass
    
    def _call_llm_for_gap(self, prompt, gap_info):
        """
        LLM을 호출하여 빈칸에 들어갈 내용을 생성합니다.
        `trpgbot_ragmd_sentencetr.py`의 함수를 사용하며, 실패 시
        테스트를 위한 더미 응답(`_get_dummy_response`)을 반환하는 기능이 있습니다.
        """
        # ... (LLM 호출 및 예외 처리 로직 생략)
        pass

    # ... (나머지 헬퍼 및 테스트 함수들)

# 전역 인스턴스: 다른 파일에서 이 매니저를 쉽게 가져다 쓸 수 있도록 싱글톤으로 생성합니다.
scenario_manager = ScenarioManager()

# 이 파일이 직접 실행될 때 테스트 코드를 실행하기 위한 부분입니다.
if __name__ == "__main__":
    # ... (테스트용 코드 생략)
    pass