# -*- coding: utf-8 -*-
"""
random_character_generator.py

TRPG 캐릭터를 무작위로 생성하는 기능을 담당하는 모듈입니다.
이름, 클래스, 능력치, 장비 등 캐릭터의 모든 요소를 랜덤하게 조합하여
완전한 캐릭터 시트 데이터를 생성합니다. 사용자가 빠르게 게임을 시작하고 싶을 때
유용하게 사용될 수 있습니다.

주요 기능:
- 무작위 이름, 클래스, 가치관 생성
- D&D 4d6 룰에 따른 능력치 점수 생성 및 배정
- 클래스에 맞는 기본 장비 자동 생성
- 모든 정보를 조합하여 `character_manager`와 호환되는 캐릭터 데이터 딕셔너리 생성
"""

import random
from datetime import datetime
from config import CLASS_DEFAULTS, CHARACTER_TEMPLATE
from copy import deepcopy
import json

class RandomCharacterGenerator:
    """
    랜덤 캐릭터 생성을 위한 모든 정적 메서드를 포함하는 클래스입니다.
    이 클래스는 인스턴스화되지 않고, 각 메서드는 클래스 레벨에서 직접 호출됩니다.
    """
    
    # --- 데이터 목록 ---
    # 캐릭터 생성에 사용될 무작위 데이터 목록입니다.
    
    FIRST_NAMES = ["아서", "리안", "엘더린", "소린", "타니아", "밀라", "카이", "제이드"]
    LAST_NAMES = ["스톰블레이드", "라이트우드", "다크섀도우", "윈드워커", "스톤하트"]
    CLASSES = ["전사", "도적", "마법사"]
    ALIGNMENTS = ["질서", "중립", "혼돈"]
    SKILLS = ["운동", "곡예", "은신", "손재주", "마법", "역사", "조사", "자연", "종교"]

    # --- 생성 메서드 ---

    @classmethod
    def generate_random_name(cls) -> str:
        """미리 정의된 목록에서 이름과 성을 무작위로 조합하여 반환합니다."""
        return f"{random.choice(cls.FIRST_NAMES)} {random.choice(cls.LAST_NAMES)}"
    
    @classmethod
    def generate_random_class(cls) -> str:
        """클래스 목록에서 하나를 무작위로 선택하여 반환합니다."""
        return random.choice(cls.CLASSES)
    
    @classmethod
    def generate_random_alignment(cls) -> str:
        """가치관 목록에서 하나를 무작위로 선택하여 반환합니다."""
        return random.choice(cls.ALIGNMENTS)
    
    @classmethod
    def roll_abilities(cls) -> list[int]:
        """
        D&D의 표준 방식(4d6, 가장 낮은 주사위 제외)으로 6개의 능력치 점수 묶음을 생성합니다.
        이 메서드는 능력치를 '배정'하지 않고, 굴려진 점수 리스트만 반환합니다.
        
        Returns:
            list[int]: 6개의 능력치 점수가 담긴 리스트.
        """
        scores = []
        for _ in range(6):
            rolls = [random.randint(1, 6) for _ in range(4)]
            scores.append(sum(sorted(rolls)[1:])) # 가장 낮은 주사위 1개를 버리고 합산
        return scores

    @classmethod
    def generate_random_abilities(cls) -> dict[str, int]:
        """
        `roll_abilities`를 사용하여 6개의 능력치 점수를 생성하고,
        각 능력치("근력", "민첩성" 등)에 무작위로 배정합니다.

        Returns:
            dict[str, int]: 각 능력치에 점수가 배정된 딕셔너리.
        """
        abilities = {}
        ability_names = ["근력", "민첩성", "건강", "지능", "지혜", "매력"]
        scores = cls.roll_abilities()
        random.shuffle(ability_names) # 능력치 이름을 섞어 무작위 배정
        
        for name, score in zip(ability_names, scores):
            abilities[name] = score
        return abilities
    
    @classmethod
    def generate_random_skills(cls, num_skills: int = 2) -> list[str]:
        """
        기능 목록에서 지정된 개수만큼의 기능을 무작위로 선택하여 반환합니다.
        
        Args:
            num_skills (int): 선택할 기능의 개수. 기본값은 2.

        Returns:
            list[str]: 무작위로 선택된 기능 이름 리스트.
        """
        return random.sample(cls.SKILLS, min(num_skills, len(cls.SKILLS)))
    
    @classmethod
    def generate_class_equipment(cls, character_class: str) -> tuple[list[str], str]:
        """
        선택된 클래스에 따라 적절한 무기와 갑옷을 무작위로 생성합니다.
        
        Args:
            character_class (str): 캐릭터의 클래스 ("전사", "마법사", "도적").

        Returns:
            tuple[list[str], str]: (무기 리스트, 갑옷 이름)
        """
        # 클래스별 기본 장비 목록
        equipment_options = {
            "전사": {
                "weapons": [["롱소드", "숏소드"], ["그레이트액스", "배틀액스"]],
                "armor": ["체인메일", "스케일메일", "플레이트아머"]
            },
            "마법사": {
                "weapons": [["쿼터스태프"], ["단검"]],
                "armor": ["로브", "가죽 갑옷"]
            },
            "도적": {
                "weapons": [["레이피어", "숏소드"], ["단검", "슬링"]],
                "armor": ["가죽 갑옷", "스터디드 레더"]
            }
        }

        # 클래스가 목록에 없으면 기본값으로 '전사' 장비 사용
        options = equipment_options.get(character_class, equipment_options["전사"])

        # 각 무기 그룹에서 하나씩 랜덤 선택
        chosen_weapons = [random.choice(group) for group in options["weapons"]]
        chosen_armor = random.choice(options["armor"])

        return chosen_weapons, chosen_armor
    
    @classmethod
    def create_full_random_character(cls, assigned_player: str = None) -> dict:
        """
        이 클래스의 모든 생성 메서드를 호출하여 완전한 랜덤 캐릭터 데이터를 생성합니다.
        `character_manager`와 동일한 데이터 구조를 가진 딕셔너리를 반환합니다.

        Args:
            assigned_player (str, optional): 이 캐릭터를 담당할 플레이어의 이름. Defaults to None.

        Returns:
            dict: 완전한 캐릭터 정보가 담긴 딕셔너리.
        """
        # 1. 기본 정보 랜덤 생성
        name = cls.generate_random_name()
        character_class = cls.generate_random_class()
        abilities = cls.generate_random_abilities()
        
        # 2. 생성된 정보를 바탕으로 파생 정보 계산
        modifiers = cls.calculate_modifiers(abilities)
        derived_stats = cls.calculate_derived_stats(character_class, modifiers)
        
        # 3. 캐릭터 시트 템플릿에 데이터 채우기
        character_data = deepcopy(CHARACTER_TEMPLATE)
        character_data.update({
            "이름": name,
            "클래스": character_class,
            "가치관": cls.generate_random_alignment(),
            "플레이어": assigned_player or "미지정",
            "능력치": abilities,
            "수정치": modifiers,
            "기능": cls.generate_random_skills(),
            "생성일": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "마지막수정일": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        character_data.update(derived_stats) # 파생 능력치 정보 추가

        # 4. 장비 설정
        weapons, armor = cls.generate_class_equipment(character_class)
        character_data["장비"]["무기"] = weapons
        character_data["장비"]["갑옷"] = armor
        
        return character_data
    
    # --- 계산 헬퍼 메서드 ---
    # 이 메서드들은 character_manager.py의 메서드와 유사하지만,
    # 랜덤 생성 과정에서 독립적으로 사용하기 위해 여기에 별도로 존재합니다.

    @classmethod
    def calculate_modifiers(cls, attributes: dict) -> dict:
        """
        능력치 점수에 따른 수정치를 계산합니다. (공식: (점수 - 10) / 2, 내림)
        예: 능력치 14 -> 수정치 +2, 능력치 9 -> 수정치 -1

        Args:
            attributes (dict): {"근력": 14, "민첩성": 12, ...} 형태의 능력치 딕셔너리.

        Returns:
            dict: {"근력": 2, "민첩성": 1, ...} 형태의 수정치 딕셔너리.
        """
        modifiers = {}
        for attr, value in attributes.items():
            if isinstance(value, int): # 값이 정수인 경우에만 계산
                modifiers[attr] = (value - 10) // 2
        return modifiers
    
    @classmethod
    def calculate_derived_stats(cls, character_class: str, modifiers: dict) -> dict:
        """
        클래스와 수정치를 바탕으로 HP, AC 등 파생 능력치를 계산합니다.
        `config.py`의 `CLASS_DEFAULTS`를 참조하여 클래스별 기본값을 가져옵니다.
        
        Args:
            character_class (str): 캐릭터의 클래스.
            modifiers (dict): 능력치 수정치 딕셔너리.

        Returns:
            dict: 계산된 파생 능력치 (체력, 장갑클래스 등) 딕셔너리.
        """
        cls_defaults = CLASS_DEFAULTS.get(character_class, {})
        
        # 체력(HP) 계산: (클래스별 체력 주사위 최대값) + (건강 수정치)
        hit_dice_val = int(cls_defaults.get("체력주사위", "d8")[1:]) # 'd8' -> 8
        max_hp = hit_dice_val + modifiers.get("건강", 0)
        
        # 장갑 클래스(AC) 및 행동순서(Initiative) 계산
        ac = 10 + modifiers.get("민첩성", 0) # 기본 AC
        initiative = 1 + modifiers.get("민첩성", 0) + cls_defaults.get("행동순서_보너스", 0)
        
        return {
            "체력": {"최대": max_hp, "현재": max_hp, "체력주사위": cls_defaults.get("체력주사위")},
            "장갑클래스": ac,
            "기본공격보너스": cls_defaults.get("기본공격보너스"),
            "행동순서": initiative,
            "언어": ["공용어"], # 기본 언어
            "행운점수": {"최대": cls_defaults.get("행운점수"), "현재": cls_defaults.get("행운점수")}
        }

# 이 파일이 직접 실행될 때 예시 캐릭터를 생성하여 출력합니다.
# 모듈의 기능을 테스트하거나 사용 예시를 보여주기 위함입니다.
if __name__ == "__main__":
    print("=== 랜덤 캐릭터 생성 테스트 ===")
    random_char = RandomCharacterGenerator.create_full_random_character("테스트 플레이어")
    
    # 생성된 캐릭터 데이터를 보기 좋게 JSON 형식으로 출력
    print(json.dumps(random_char, indent=2, ensure_ascii=False))

    print("\n=== 생성된 캐릭터 요약 ===")
    print(f"이름: {random_char['이름']}")
    print(f"클래스: {random_char['클래스']}")
    print(f"체력: {random_char['체력']['현재']}/{random_char['체력']['최대']}")
    print(f"AC: {random_char['장갑클래스']}")
    print(f"능력치: {random_char['능력치']}")
    print(f"장비: {random_char['장비']['무기']}, {random_char['장비']['갑옷']}")