# -*- coding: utf-8 -*-
"""
character_manager.py

이 모듈은 TRPG 캐릭터와 관련된 모든 데이터를 관리하는 핵심 로직을 담고 있습니다.
캐릭터의 생성, 저장, 로드, 수정, 그리고 규칙에 따른 자동 계산(파생 능력치) 등을
처리하는 클래스 메서드들을 제공합니다. 또한, LLM을 활용하여 사용자의 자연어
입력에서 캐릭터 정보를 추출하는 기능도 포함합니다.
"""

import os
import json
import logging
import traceback
import re
import random
from datetime import datetime
from copy import deepcopy
import google.generativeai as genai

# 프로젝트의 다른 모듈에서 필요한 설정과 클래스를 가져옵니다.
from config import (
    CHARACTER_DIR, CHARACTER_TEMPLATE, CLASS_DEFAULTS,
    CREATION_SEQUENCE, user_characters
)
from random_character_generator import RandomCharacterGenerator
from trpgbot_ragmd_sentencetr import GENERATION_MODEL

logger = logging.getLogger(__name__)

class CharacterManager:
    """
    캐릭터 정보 관리를 위한 모든 기능을 제공하는 정적 메서드의 모음입니다.
    - CRUD: 캐릭터 데이터 생성(Create), 읽기(Read), 업데이트(Update), 삭제(Delete).
    - 규칙 기반 계산: 능력치 수정치, HP, AC 등 파생 능력치를 자동 계산합니다.
    - 상태 관리: 캐릭터 생성 과정을 추적하고 다음 필요한 단계를 안내합니다.
    - LLM 연동: 자연어 처리로 캐릭터 정보를 추출하고 업데이트합니다.
    """

    @classmethod
    def initialize(cls):
        """
        봇 시작 시 CharacterManager를 초기화합니다.
        캐릭터 데이터가 저장될 디렉토리를 생성하고, 기존에 저장된 모든 캐릭터 정보를
        메모리로 로드하여 빠르게 접근할 수 있도록 합니다.
        """
        os.makedirs(CHARACTER_DIR, exist_ok=True)
        cls.load_all_characters()

    @classmethod
    def load_all_characters(cls):
        """
        'characters' 디렉토리에 있는 모든 캐릭터 JSON 파일을 읽어
        전역 변수인 `user_characters` 딕셔너리에 로드합니다.
        """
        global user_characters
        if not os.path.exists(CHARACTER_DIR):
            return

        for filename in os.listdir(CHARACTER_DIR):
            if filename.endswith('.json'):
                try:
                    # 파일 이름에서 user_id를 추출합니다 (예: "character_12345.json")
                    user_id = int(filename.split('_')[1].split('.')[0])
                    character_data = cls.load_character(user_id)
                    if character_data:
                        user_characters[user_id] = character_data
                except (ValueError, IndexError):
                    # 파일 이름 형식이 맞지 않는 경우 건너뜁니다.
                    continue

    @classmethod
    def get_character_file_path(cls, user_id):
        """사용자 ID에 해당하는 캐릭터 파일의 전체 경로를 반환합니다."""
        return os.path.join(CHARACTER_DIR, f"character_{user_id}.json")

    @classmethod
    def save_character(cls, user_id, character_data):
        """
        캐릭터 정보를 메모리(user_characters)와 파일(JSON)에 모두 저장합니다.
        파일 저장 후, `fix_null_values_in_characters`를 호출하여
        데이터 무결성을 유지하고 파생 능력치를 재계산합니다.
        """
        global user_characters
        user_characters[user_id] = character_data

        with open(cls.get_character_file_path(user_id), 'w', encoding='utf-8') as f:
            json.dump(character_data, f, ensure_ascii=False, indent=2)

        # 캐릭터 저장 후 자동으로 null 값 채우기 및 파생 능력치 재계산
        return cls.fix_null_values_in_characters(user_id)

    @classmethod
    def load_character(cls, user_id):
        """특정 사용자의 캐릭터 정보를 JSON 파일에서 로드합니다."""
        character_path = cls.get_character_file_path(user_id)
        if not os.path.exists(character_path):
            return None

        try:
            with open(character_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            logger.error(f"캐릭터 파일 로드 오류 (JSON 형식 손상): {character_path}")
            return None

    @classmethod
    def init_character_creation(cls, user_id):
        """
        새로운 캐릭터 생성을 시작합니다.
        `CHARACTER_TEMPLATE`을 복사하여 초기 캐릭터 데이터를 만들고,
        생성일과 기본 소지금을 설정한 후 저장합니다.
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # deepcopy를 사용하여 원본 템플릿이 변경되지 않도록 합니다.
        character_data = deepcopy(CHARACTER_TEMPLATE)
        character_data["생성일"] = now
        character_data["마지막수정일"] = now

        # 캐릭터 생성 시 기본 소지금(은화)을 4d6 굴림으로 설정합니다.
        character_data["장비"]["소지금"]["은화"] = sum([random.randint(1, 6) for _ in range(4)])

        return cls.save_character(user_id, character_data)

    @classmethod
    def update_character_field(cls, user_id, field, value):
        """
        캐릭터 시트의 특정 필드를 업데이트합니다.
        '능력치'나 '클래스'와 같이 다른 값에 영향을 주는 필드가 업데이트되면
        관련된 파생 능력치들을 연쇄적으로 재계산합니다.
        """
        character_data = cls.load_character(user_id)
        if not character_data:
            return None

        # 필드 종류에 따라 다른 처리
        if field == "능력치":
            character_data["능력치"] = value
            character_data["수정치"] = cls.calculate_modifiers(value)
            character_data = cls.update_derived_attributes(character_data)
        elif "." in field:
            # 중첩된 딕셔너리 필드 업데이트 (예: "체력.최대")
            parts = field.split(".")
            target = character_data
            for part in parts[:-1]:
                target = target.setdefault(part, {})
            target[parts[-1]] = value
        else:
            character_data[field] = value
            # 클래스가 변경되면, CLASS_DEFAULTS에 따라 관련 능력치를 업데이트합니다.
            if field == "클래스" and value in CLASS_DEFAULTS:
                cls_defaults = CLASS_DEFAULTS[value]
                character_data["체력"]["체력주사위"] = cls_defaults["체력주사위"]
                character_data["행운점수"]["최대"] = cls_defaults["행운점수"]
                character_data["행운점수"]["현재"] = cls_defaults["행운점수"]
                character_data["기본공격보너스"] = cls_defaults["기본공격보너스"]
                character_data["장비"]["착용가능갑옷"] = cls_defaults["착용가능갑옷"]

        character_data["마지막수정일"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return cls.save_character(user_id, character_data)

    @classmethod
    def calculate_modifiers(cls, attributes):
        """
        D&D 규칙에 따라 능력치 점수에 해당하는 수정치(보너스)를 계산합니다.
        예: 능력치 12 -> 수정치 0, 능력치 15 -> 수정치 +1
        """
        modifiers = {}
        for attr, value in attributes.items():
            value = int(value) if isinstance(value, str) else value
            if value is None:
                modifiers[attr] = None
            elif value <= 3: modifiers[attr] = -3
            elif value <= 5: modifiers[attr] = -2
            elif value <= 8: modifiers[attr] = -1
            elif value <= 12: modifiers[attr] = 0
            elif value <= 15: modifiers[attr] = 1
            elif value <= 17: modifiers[attr] = 2
            else: modifiers[attr] = 3
        return modifiers

    @classmethod
    def update_derived_attributes(cls, character_data):
        """
        기본 능력치(근력, 민첩 등)나 클래스가 변경되었을 때,
        이에 의존하는 파생 능력치(HP, AC, 행동순서 등)를 다시 계산합니다.
        """
        # 필수 정보(클래스, 건강 수정치)가 없으면 계산을 건너뜁니다.
        if not character_data.get("클래스") or not character_data.get("수정치", {}).get("건강"):
            return character_data

        # 1레벨 최대 체력(HP) 계산
        hit_dice = character_data["체력"]["체력주사위"]
        max_hp = {"d6": 6, "d8": 8, "d10": 10}.get(hit_dice, 8)
        max_hp += character_data["수정치"]["건강"]
        character_data["체력"]["최대"] = max(max_hp, 1)  # 최소 HP는 1
        character_data["체력"]["현재"] = character_data["체력"]["최대"]

        # 장갑 클래스(AC) 및 행동 순서 계산
        if "민첩성" in character_data.get("수정치", {}):
            dex_mod = character_data["수정치"]["민첩성"]
            character_data["장갑클래스"] = 10 + dex_mod
            cls_bonus = CLASS_DEFAULTS.get(character_data["클래스"], {}).get("행동순서_보너스", 0)
            character_data["행동순서"] = 1 + dex_mod + cls_bonus

        # 추가 언어 개수 계산
        if "지능" in character_data.get("수정치", {}):
            int_bonus = character_data["수정치"]["지능"]
            languages = ["공용어"]
            if int_bonus > 0:
                languages.append(f"추가 언어 {int_bonus}개 선택 가능")
            character_data["언어"] = languages

        return character_data

    @classmethod
    def fix_null_values_in_characters(cls, user_id):
        """
        캐릭터 데이터의 비어있는(null) 필드를 자동으로 채우고 계산합니다.
        주로 캐릭터 생성 과정에서 모든 정보가 입력된 후 최종적으로 데이터를 정리할 때 사용됩니다.
        """
        character_data = cls.load_character(user_id)
        if not character_data:
            return None

        # 현재 생성 중인 캐릭터와 이미 완성된 모든 캐릭터에 대해 모두 실행
        all_chars_to_fix = [character_data] + character_data.get("완성된_캐릭터들", [])

        for i, char in enumerate(all_chars_to_fix):
            if not char.get("클래스"): continue

            # 수정치 재계산
            if char.get("능력치") and all(char["능력치"].values()):
                char["수정치"] = cls.calculate_modifiers(char["능력치"])

            # 클래스 기본값 적용
            if char["클래스"] in CLASS_DEFAULTS:
                cls_defaults = CLASS_DEFAULTS[char["클래스"]]
                for key, value in cls_defaults.items():
                    # 복잡한 구조의 필드들을 순회하며 빈 값을 채웁니다.
                    if key == "체력주사위" and not char["체력"]["체력주사위"]:
                        char["체력"]["체력주사위"] = value
                    elif key == "행운점수" and not char["행운점수"]["최대"]:
                        char["행운점수"]["최대"] = value
                        char["행운점수"]["현재"] = value
                    elif key == "기본공격보너스" and not char["기본공격보너스"]:
                        char["기본공격보너스"] = value
                    elif key == "착용가능갑옷" and not char["장비"]["착용가능갑옷"]:
                        char["장비"]["착용가능갑옷"] = value

            # 모든 기본값 적용 후 파생 능력치 최종 업데이트
            if i == 0: # 현재 생성중인 메인 캐릭터 데이터
                character_data = cls.update_derived_attributes(char)
            else: # 완성된 캐릭터 리스트의 데이터
                character_data["완성된_캐릭터들"][i-1] = cls.update_derived_attributes(char)

        # 최종적으로 정리된 데이터를 파일에 저장합니다.
        # 이 함수는 save_character 내부에서 호출되므로, 무한 루프를 막기 위해 직접 파일에 씁니다.
        with open(cls.get_character_file_path(user_id), 'w', encoding='utf-8') as f:
            json.dump(character_data, f, ensure_ascii=False, indent=2)
        return character_data


    @classmethod
    def is_character_creation_complete(cls, character_data):
        """
        캐릭터 생성을 위해 필요한 최소한의 정보가 모두 채워졌는지 확인합니다.
        (이름, 클래스, 가치관, 모든 능력치)
        """
        if not character_data: return False
        required_fields = ["이름", "클래스", "가치관"]
        if not all(character_data.get(field) for field in required_fields):
            return False

        abilities = character_data.get("능력치", {})
        if not all(abilities.get(stat) for stat in ["근력", "민첩성", "건강", "지능", "지혜", "매력"]):
            return False

        return True

    @classmethod
    def get_next_empty_field(cls, character_data):
        """
        캐릭터 생성 과정에서 다음에 채워야 할 빈 필드가 무엇인지 `CREATION_SEQUENCE` 순서에 따라 찾아 반환합니다.
        """
        for field in CREATION_SEQUENCE:
            if field == "능력치":
                if not all(character_data.get("능력치", {}).values()):
                    return field
            elif not character_data.get(field):
                return field
        return None  # 모든 필수 필드가 채워짐

    @classmethod
    def parse_attributes_input(cls, input_text):
        """
        "근력:15, 민첩성:12" 와 같은 형식의 문자열 입력을 파싱하여
        능력치 딕셔너리로 변환합니다.
        """
        attributes = {}
        for attr_str in input_text.split(','):
            try:
                key, value = attr_str.strip().split(':', 1)
                attributes[key.strip()] = int(value.strip())
            except (ValueError, AttributeError):
                continue
        return attributes

    @classmethod
    def format_character_sheet(cls, character_data):
        """
        캐릭터 데이터(딕셔너리)를 사람이 읽기 좋은 문자열 형태로 변환합니다.
        텔레그램 메시지로 전송될 캐릭터 시트의 내용을 생성합니다.
        """
        if not character_data:
            return "캐릭터 정보가 없습니다."

        # 멀티플레이어 세션일 경우, 완성된 캐릭터 목록을 먼저 보여줍니다.
        if "완성된_캐릭터들" in character_data and character_data["완성된_캐릭터들"]:
            # ... (이하 목록 포맷팅 로직)
            completed_characters = character_data["완성된_캐릭터들"]
            player_count = character_data["세션_정보"]["플레이어_수"]
            completed_count = character_data["세션_정보"]["완성된_캐릭터_수"]
            current_index = character_data["세션_정보"]["현재_캐릭터_인덱스"]
            
            sheet = [f"📋 캐릭터 목록 (총 {player_count}명 중 {completed_count}명 완성)\n"]
            for i, char in enumerate(completed_characters, 1):
                player_info = f" (플레이어: {char.get('플레이어', '미지정')})"
                sheet.append(f"🧙 캐릭터 {i}: {char['이름']} ({char['클래스']}){player_info}")
                sheet.append(f"  가치관: {char['가치관']}")
                sheet.append("  능력치:")
                for attr, value in char["능력치"].items():
                    mod = char.get("수정치", {}).get(attr, 0)
                    mod_str = f"({'+' if mod > 0 else ''}{mod})" if mod != 0 else ""
                    sheet.append(f"    {attr}: {value} {mod_str}")
                sheet.append("")

            if completed_count < player_count:
                sheet.append(f"🚧 현재 작업 중인 캐릭터 ({current_index+1}번째):")
                sheet.append(f"  이름: {character_data.get('이름', '미설정')}")
                sheet.append(f"  클래스: {character_data.get('클래스', '미설정')}")
                next_field = cls.get_next_empty_field(character_data)
                if next_field:
                    sheet.append(f"  ⚠️ 다음 설정할 항목: '{next_field}'")
            
            return "\n".join(sheet)

        # 싱글 플레이어 또는 생성 중인 캐릭터의 상세 시트 포맷팅
        sheet = [
            f"📝 캐릭터 시트: {character_data.get('이름', '이름 없음')}",
            f"클래스: {character_data.get('클래스', '없음')} {character_data.get('레벨', 1)}레벨",
            f"가치관: {character_data.get('가치관', '중립')}",
            f"플레이어: {character_data.get('플레이어', '미지정')}\n"
        ]
        
        attributes = character_data.get('능력치', {})
        modifiers = character_data.get('수정치', {})
        sheet.append("🎯 능력치:")
        for attr in ["근력", "민첩성", "건강", "지능", "지혜", "매력"]:
            value = attributes.get(attr, '미설정')
            mod = modifiers.get(attr, '')
            mod_str = f"({'+' if mod > 0 else ''}{mod})" if mod != '' and mod != 0 else ""
            sheet.append(f"  {attr}: {value} {mod_str}")
        sheet.append("")
        
        hp = character_data.get('체력', {})
        sheet.append("⚔️ 전투 능력:")
        sheet.append(f"  HP: {hp.get('현재', '?')}/{hp.get('최대', '?')} ({hp.get('체력주사위', '?')})")
        sheet.append(f"  AC(장갑): {character_data.get('장갑클래스', '?')}")
        sheet.append(f"  행동순서: +{character_data.get('행동순서', '?')}\n")
        
        # ... (이하 다른 정보 포맷팅)
        
        if not cls.is_character_creation_complete(character_data):
            next_field = cls.get_next_empty_field(character_data)
            sheet.append(f"⚠️ 캐릭터 생성 진행 중: '{next_field}' 항목을 설정해주세요.")
        
        return "\n".join(sheet)


    @classmethod
    def extract_info_using_llm(cls, text, user_id):
        """
        LLM(Gemini)을 사용하여 사용자의 자연어 대화에서 캐릭터 정보를 추출합니다.
        정교한 프롬프트를 구성하여 LLM이 JSON 형식으로 정보를 반환하도록 유도하고,
        그 결과를 파싱하여 캐릭터 데이터를 업데이트합니다.
        """
        try:
            character_data = cls.load_character(user_id) or cls.init_character_creation(user_id)
            player_count, _, current_index = character_data.get("세션_정보", {}).values()

            character_sheet = cls.format_character_sheet(character_data)
            
            # LLM에 전달할 프롬프트. 현재 캐릭터 상태와 사용자 대화를 포함하여
            # 문맥에 맞는 정보 추출을 요청합니다.
            prompt = f"""
# 지시사항
당신은 TRPG 캐릭터 시트 관리를 돕는 AI입니다. 플레이어의 대화에서 캐릭터 정보를 추출해 주세요.
이 세션에는 여러 플레이어가 있을 수 있으며, 현재는 {player_count} 중 {current_index + 1}번째 캐릭터의 정보를 생성하고 있습니다.

## 현재 캐릭터 시트
{character_sheet}

## 플레이어 대화
"{text}"

## 작업
1. 위 대화에서 캐릭터 시트에 추가할 수 있는 정보가 있는지 분석하세요.
2. 다음 카테고리에 맞는 정보만 추출하세요: 이름, 클래스, 레벨, 가치관, 능력치(근력/민첩성/건강/지능/지혜/매력), 기능, 무기, 갑옷, 소지품
3. 특히 자연어로 표현된 능력치를 식별하세요. 예: "힘은 15야", "민첩이 18이고", "지능 능력치는 12입니다" 등
4. 정보가 있으면 JSON 형식으로 반환하세요. 정보가 없으면 빈 JSON을 반환하세요.
5. 플레이어 수가 언급된 경우 이를 포함하세요. 예: "플레이어는 3명이야", "3명의 캐릭터를 만들자" 등
6. 추측하지 말고 명확하게 언급된 정보만 추출하세요.
7. "랜덤 캐릭터" 또는 "무작위 캐릭터" 생성 요청이 있으면 `{"랜덤_캐릭터": true}` 와 같이 반환하세요.

## 반환 형식 예시
```json
{{
  "플레이어_수": 3,
  "이름": "아서스",
  "클래스": "전사"
}}
```

## 응답:
"""
            
            model = genai.GenerativeModel(GENERATION_MODEL)
            response = model.generate_content(prompt)
            response_text = response.text
            
            # LLM의 응답에서 JSON 부분만 정확히 추출합니다.
            json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
            if not json_match: return []

            extracted_info = json.loads(json_match.group(1))
            if not extracted_info: return []

            # "랜덤 캐릭터" 생성 요청 처리
            if extracted_info.get("랜덤_캐릭터"):
                cls.generate_random_character(user_id)
                return ["랜덤 캐릭터 생성"]

            # "완료" 요청 처리
            if extracted_info.get("완료_요청"):
                if cls.is_character_creation_complete(character_data):
                    cls.increment_completed_character(user_id)
                    return ["캐릭터 생성 완료"]
                return []

            # 추출된 정보로 캐릭터 데이터 업데이트
            updated_fields = []
            if "플레이어_수" in extracted_info:
                cls.set_player_count(user_id, extracted_info["플레이어_수"])
                updated_fields.append("플레이어_수")

            for field in ["이름", "클래스", "레벨", "가치관", "기능"]:
                if extracted_info.get(field) and not character_data.get(field):
                    cls.update_character_field(user_id, field, extracted_info[field])
                    updated_fields.append(field)

            # ... (이하 능력치, 장비 등 다른 필드 업데이트 로직)

            return updated_fields
                
        except Exception as e:
            logger.error(f"LLM을 통한 캐릭터 정보 추출 중 오류: {e}\n{traceback.format_exc()}")
            return []

    @classmethod
    def is_player_count_set(cls, user_id):
        """세션에 참여할 총 플레이어 수가 설정되었는지 확인합니다."""
        character_data = cls.load_character(user_id)
        return character_data and character_data.get("세션_정보", {}).get("플레이어_수", 0) > 0

    @classmethod
    def set_player_count(cls, user_id, count):
        """플레이어 수를 설정하거나 업데이트합니다."""
        character_data = cls.load_character(user_id) or cls.init_character_creation(user_id)
        character_data.setdefault("세션_정보", {})["플레이어_수"] = int(count)
        return cls.save_character(user_id, character_data)

    @classmethod
    def is_character_creation_complete_for_all(cls, user_id):
        """설정된 플레이어 수만큼 모든 캐릭터 생성이 완료되었는지 확인합니다."""
        character_data = cls.load_character(user_id)
        if not character_data or "세션_정보" not in character_data: return False
        
        session_info = character_data["세션_정보"]
        return session_info["완성된_캐릭터_수"] >= session_info["플레이어_수"]

    @classmethod
    def increment_completed_character(cls, user_id):
        """
        하나의 캐릭터 생성이 완료되었을 때 호출됩니다.
        완성된 캐릭터를 `완성된_캐릭터들` 목록에 추가하고,
        다음 캐릭터 생성을 위해 현재 작업 중인 캐릭터 정보를 초기화합니다.
        """
        character_data = cls.load_character(user_id)
        if not character_data or "세션_정보" not in character_data: return False

        if cls.is_character_creation_complete(character_data):
            # 현재 캐릭터 정보를 복사하여 '완성된_캐릭터들' 리스트에 추가
            current_character = {k: v for k, v in character_data.items() if k not in ["세션_정보", "완성된_캐릭터들"]}
            character_data.setdefault("완성된_캐릭터들", []).append(current_character)

            # 세션 정보 업데이트
            session_info = character_data["세션_정보"]
            session_info["완성된_캐릭터_수"] += 1
            session_info["현재_캐릭터_인덱스"] += 1

            # 다음 캐릭터 생성을 위해 현재 작업 영역 초기화
            if session_info["완성된_캐릭터_수"] < session_info["플레이어_수"]:
                # 템플릿의 일부만 가져와서 초기화
                new_char_template = {k: deepcopy(v) for k, v in CHARACTER_TEMPLATE.items() if k not in ["세션_정보", "완성된_캐릭터들"]}
                for key, value in new_char_template.items():
                    character_data[key] = value

        return cls.save_character(user_id, character_data)

    @classmethod
    def get_current_character_index(cls, user_id):
        """현재 생성 중인 캐릭터가 몇 번째인지 인덱스를 반환합니다."""
        character_data = cls.load_character(user_id)
        return character_data.get("세션_정보", {}).get("현재_캐릭터_인덱스", 0)

    @classmethod
    def get_player_count_and_completed(cls, user_id):
        """총 플레이어 수와 현재까지 완성된 캐릭터 수를 반환합니다."""
        character_data = cls.load_character(user_id)
        if not character_data or "세션_정보" not in character_data: return 1, 0
        
        session_info = character_data["세션_정보"]
        return session_info["플레이어_수"], session_info["완성된_캐릭터_수"]

    @classmethod
    def generate_random_character(cls, user_id, assigned_player=None):
        """
        `RandomCharacterGenerator`를 사용하여 모든 정보가 채워진
        랜덤 캐릭터를 생성하고 저장합니다.
        """
        character_data = cls.load_character(user_id) or cls.init_character_creation(user_id)
        
        random_char = RandomCharacterGenerator.create_full_random_character(assigned_player)
        
        # 기존 세션 정보와 완성된 캐릭터 목록은 유지합니다.
        random_char["세션_정보"] = character_data.get("세션_정보")
        random_char["완성된_캐릭터들"] = character_data.get("완성된_캐릭터들", [])
        
        cls.save_character(user_id, random_char)
        return random_char 