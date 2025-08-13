# -*- coding: utf-8 -*-
"""
npc_manager.py

TRPG 시나리오에 등장하는 NPC(Non-Player Character)들을 생성하고 관리하는 모듈입니다.
LLM을 활용하여 시나리오의 테마와 배경에 맞는 NPC들을 동적으로 생성하고,
생성된 데이터를 파일로 저장 및 관리하는 역할을 담당합니다.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class NPCManager:
    """
    NPC 생성 및 관리를 위한 모든 기능을 제공하는 클래스입니다.
    - `generate_npcs_with_llm`: LLM을 호출하여 NPC 데이터를 생성합니다.
    - `save_npcs`/`load_npcs`: 생성된 NPC 데이터를 파일에 저장하고 불러옵니다.
    - `create_npcs_for_scenario`: 시나리오에 필요한 NPC들을 생성하는 전체 과정을 조율합니다.
    - `parse_npc_response`: LLM의 응답(주로 JSON 형식)을 파싱하고 유효성을 검증합니다.
    """
    
    def __init__(self):
        """NPCManager 초기화 시, 필요한 디렉토리가 없으면 생성합니다."""
        self.ensure_directories()
        
    def ensure_directories(self, user_id: Optional[int] = None):
        """
        NPC 데이터 저장을 위한 디렉토리 구조를 확인하고 생성합니다.
        사용자별로 데이터를 격리하기 위해 user_id에 따른 하위 디렉토리를 생성합니다.
        """
        base_dir = 'sessions'
        if user_id:
            user_dir = os.path.join(base_dir, f'user_{user_id}')
            npc_dir = os.path.join(user_dir, 'npcs')
            directories = [base_dir, user_dir, npc_dir]
        else:
            # 하위 호환성을 위한 기본 디렉토리
            directories = ['npcs', 'npcs/characters']

        for directory in directories:
            os.makedirs(directory, exist_ok=True)
            
    def get_npc_file_path(self, user_id: int) -> str:
        """사용자별로 모든 NPC 정보를 모아놓은 메인 JSON 파일의 경로를 반환합니다."""
        self.ensure_directories(user_id)
        return os.path.join('sessions', f'user_{user_id}', 'npcs.json')
        
    def get_character_file_path(self, user_id: int, npc_id: int) -> str:
        """개별 NPC의 상세 데이터를 저장하는 JSON 파일의 경로를 반환합니다."""
        self.ensure_directories(user_id)
        return os.path.join('sessions', f'user_{user_id}', f'npc_{npc_id}.json')
    
    def generate_npc_creation_prompt(self, scenario_info: Dict, npc_count: int = 5) -> str:
        """
        시나리오 정보를 바탕으로 LLM에게 NPC 생성을 요청할 프롬프트를 생성합니다.
        LLM이 안정적으로 JSON 형식의 데이터를 생성하도록 유도하는 것이 중요합니다.
        프롬프트는 간결하게 유지하여 토큰 제한 문제를 회피합니다.
        """
        overview = scenario_info.get("scenario", {}).get("overview", {})
        theme = overview.get("theme", "모험")
        setting = overview.get("setting", "판타지")
        
        # LLM이 JSON 형식으로만 응답하도록 명확하게 지시합니다.
        prompt = f"""
        주어진 테마와 배경에 맞는 NPC {npc_count}명을 생성해주세요.
        테마: {theme}
        배경: {setting}
        
        응답은 반드시 아래의 JSON 형식이어야 합니다. 다른 설명은 포함하지 마세요.

        {{
          "npcs": [
            {{
              "name": "NPC 이름",
              "role": "시나리오에서의 역할 (예: 의뢰인, 조력자, 적대자)",
              "race": "종족",
              "gender": "성별",
              "age": "나이",
              "appearance": "외모에 대한 상세 묘사",
              "personality": "성격 (3-4가지 핵심 키워드)",
              "background": "배경 이야기",
              "motivation": "행동 동기",
              "relationship_to_party": "플레이어 파티와의 관계",
              "important_information": "NPC가 알고 있는 중요한 정보",
              "abilities": "보유 능력이나 기술",
              "dialogue_style": "말투 특징",
              "location": "주로 머무는 장소",
              "plot_relevance": "이야기 전개에서의 중요도"
            }}
          ]
        }}
        """
        return prompt
    
    def generate_npcs_with_llm(self, scenario_info: Dict, npc_count: int = 5) -> Optional[List[Dict]]:
        """
        LLM을 호출하여 NPC 데이터를 생성합니다.
        LLM 응답의 유효성을 검사하고, 파싱에 실패할 경우 폴백(대체) NPC를 생성하여
        안정성을 확보합니다.
        """
        from trpgbot_ragmd_sentencetr import generate_answer_without_rag
        
        try:
            prompt = self.generate_npc_creation_prompt(scenario_info, npc_count)
            llm_response = generate_answer_without_rag(prompt, "NPC_생성", "")
            
            if self.is_llm_response_valid(llm_response):
                npc_data = self.parse_npc_response(llm_response)
                if npc_data:
                    logger.info(f"✅ LLM을 통해 {len(npc_data)}명의 NPC 생성 성공")
                    return npc_data

            logger.warning("⚠️ LLM 응답이 유효하지 않거나 파싱에 실패하여 폴백 NPC를 사용합니다.")
            return self.create_fallback_npc()
                
        except Exception as e:
            logger.error(f"❌ LLM NPC 생성 중 오류 발생: {e}")
            return self.create_fallback_npc()
    
    def is_llm_response_valid(self, llm_response: str) -> bool:
        """
        LLM의 응답이 유효한지 기본적인 검사를 수행합니다.
        (길이, 오류 메시지 포함 여부, JSON 형식 존재 여부 등)
        """
        if not llm_response or len(llm_response.strip()) < 20: return False

        error_indicators = ["finish_reason:", "응답이 너무 길어서", "안전 정책에 의해"]
        if any(indicator in llm_response for indicator in error_indicators): return False

        if "{" not in llm_response or "}" not in llm_response: return False
        if "name" not in llm_response or "role" not in llm_response: return False

        return True
            
    def parse_npc_response(self, llm_response: str) -> Optional[List[Dict]]:
        """
        LLM의 텍스트 응답에서 JSON 데이터를 추출하고 파싱합니다.
        다양한 JSON 형식을 시도하여 파싱 성공률을 높입니다.
        """
        try:
            # 1. ```json ... ``` 코드 블록에서 JSON 추출
            match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if match:
                json_str = match.group(1)
            # 2. 코드 블록이 없으면, 가장 큰 { ... } 블록을 추출
            elif "{" in llm_response and "}" in llm_response:
                json_str = llm_response[llm_response.find("{"):llm_response.rfind("}") + 1]
            else:
                return None

            parsed_data = json.loads(json_str)
            
            # 파싱된 데이터 구조에 따라 NPC 리스트 추출
            npcs = parsed_data.get("npcs", []) if isinstance(parsed_data, dict) else parsed_data if isinstance(parsed_data, list) else []
            
            # 각 NPC 데이터의 유효성 검증
            return [npc for npc in npcs if self.validate_npc_data(npc)]

        except (json.JSONDecodeError, AttributeError) as e:
            logger.error(f"❌ NPC 응답 파싱 실패: {e}")
            return None
    
    def create_fallback_npc(self) -> List[Dict]:
        """LLM 응답 실패 시 사용할 기본 NPC 데이터를 생성합니다."""
        logger.info("🔧 폴백(대체) NPC를 생성합니다.")
        return [{
            "name": "마을 촌장", "role": "의뢰인", "race": "인간", "gender": "남성",
            "age": "50대", "appearance": "근엄하지만 따뜻한 인상", "personality": "책임감이 강함",
            "background": "마을을 오랫동안 지켜온 인물", "motivation": "마을의 평화",
            "relationship_to_party": "우호적", "important_information": "최근 마을의 이상한 징조에 대해 알고 있음",
            "abilities": "리더십", "dialogue_style": "정중함", "location": "마을 회관", "plot_relevance": "퀘스트 제공"
        }]
    
    def validate_npc_data(self, npc: Dict) -> bool:
        """개별 NPC 데이터에 필수 필드가 모두 있는지 확인합니다."""
        required_fields = ["name", "role", "appearance", "personality"]
        return all(field in npc and npc[field] for field in required_fields)
    
    def save_npcs(self, user_id: int, npcs: List[Dict], scenario_info: Optional[Dict] = None) -> bool:
        """
        생성된 NPC 리스트를 파일에 저장합니다.
        - `npcs.json`: 모든 NPC의 요약 정보 저장
        - `npc_{id}.json`: 각 NPC의 상세 정보 개별 저장
        """
        try:
            collection_data = {
                "user_id": user_id, "created_at": datetime.now().isoformat(),
                "scenario_info": scenario_info, "npcs": npcs
            }
            with open(self.get_npc_file_path(user_id), 'w', encoding='utf-8') as f:
                json.dump(collection_data, f, ensure_ascii=False, indent=2)
            
            for i, npc in enumerate(npcs):
                npc_id = npc.get("id", i + 1)
                with open(self.get_character_file_path(user_id, npc_id), 'w', encoding='utf-8') as f:
                    json.dump(npc, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ {len(npcs)}명의 NPC 데이터 저장 완료.")
            return True
        except Exception as e:
            logger.error(f"❌ NPC 데이터 저장 중 오류: {e}")
            return False
    
    def load_npcs(self, user_id: int) -> Optional[List[Dict]]:
        """파일에 저장된 NPC 데이터를 불러옵니다."""
        npc_file = self.get_npc_file_path(user_id)
        if not os.path.exists(npc_file): return None
        
        try:
            with open(npc_file, 'r', encoding='utf-8') as f:
                return json.load(f).get("npcs", [])
        except Exception as e:
            logger.error(f"❌ NPC 데이터 로드 중 오류: {e}")
            return None
    
    def get_npc_summary(self, user_id: int) -> str:
        """저장된 NPC들의 요약 정보를 문자열로 반환합니다."""
        npcs = self.load_npcs(user_id)
        if not npcs: return "생성된 NPC가 없습니다."
        
        summary = [f"📊 생성된 NPC 목록 ({len(npcs)}명)\n"]
        for npc in npcs:
            summary.append(f"- **{npc.get('name', '이름없음')}**: {npc.get('role', '역할 미정')}, {npc.get('race', '종족 미정')}")
        return "\n".join(summary)
    
    def create_npcs_for_scenario(self, user_id: int, scenario_info: Dict, npc_count: int = 5, max_retries: int = 3) -> bool:
        """
        시나리오에 필요한 NPC들을 생성하는 전체 과정을 관리합니다.
        LLM 호출, 파싱, 저장을 포함하며, 실패 시 재시도 로직이 포함되어 있습니다.
        """
        for attempt in range(max_retries):
            logger.info(f"🔄 NPC 생성 시도 {attempt + 1}/{max_retries}...")
            npcs = self.generate_npcs_with_llm(scenario_info, npc_count)
            if npcs and self.save_npcs(user_id, npcs, scenario_info):
                return True
            logger.warning(f"⚠️ NPC 생성 실패, {2**(attempt+1)}초 후 재시도합니다.")
            import time
            time.sleep(2**(attempt+1))
        logger.error(f"❌ 최대 재시도 횟수({max_retries}) 초과, NPC 생성 실패.")
        return False
    
    def ensure_npcs_exist(self, user_id: int, scenario_info: Dict) -> bool:
        """
        사용자의 NPC 데이터가 이미 존재하는지 확인하고, 없으면 새로 생성합니다.
        `scenario_manager`에서 시나리오 단계 완료 여부를 확인할 때 사용됩니다.
        """
        if self.load_npcs(user_id):
            logger.info(f"✅ 사용자 {user_id}의 기존 NPC 데이터를 사용합니다.")
            return True
        
        logger.info(f"ℹ️ 사용자 {user_id}의 NPC 데이터가 없어 새로 생성합니다.")
        return self.create_npcs_for_scenario(user_id, scenario_info)

    def save_npc_append(self, user_id: int, npc: Dict, scenario_info: Optional[Dict] = None) -> bool:
        """
        기존 NPC 리스트에 새로운 NPC 한 명을 추가하여 저장합니다.
        (현재 코드에서는 `create_npcs_for_scenario`가 전체를 덮어쓰므로,
        이 함수는 점진적 NPC 생성 시 활용될 수 있습니다.)
        """
        try:
            collection_file = self.get_npc_file_path(user_id)
            npcs = self.load_npcs(user_id) or []
            npc["id"] = len(npcs) + 1
            npcs.append(npc)
            return self.save_npcs(user_id, npcs, scenario_info)
        except Exception as e:
            logger.error(f"❌ NPC 추가 저장 중 오류: {e}")
            return False

# 전역 인스턴스: 다른 모듈에서 쉽게 접근할 수 있도록 싱글톤으로 관리합니다.
npc_manager = NPCManager() 