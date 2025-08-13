"""
map8.py

이 스크립트는 절차적 생성(Procedural Generation) 기술을 사용하여
랜덤한 TRPG 던전 맵을 생성합니다. 생성된 맵은 다양한 형식으로 저장되어
게임 마스터(GM)나 LLM이 활용할 수 있도록 합니다.

주요 생성 단계:
1.  **방 생성 (Room Generation)**: 지정된 개수와 크기의 방들을 서로 겹치지 않게 배치합니다.
2.  **복도 연결 (Corridor Connection)**: 모든 방이 연결되도록 최소 신장 트리(MST) 알고리즘을
    기반으로 복도를 생성하고, 추가적으로 몇 개의 복도를 더해 순환 구조를 만듭니다.
3.  **높이 및 지형 생성 (Height & Terrain)**: Perlin 노이즈와 유사한 기법으로 지형의 높낮이를
    표현하고, 다리, 장애물 같은 지형적 특성을 추가합니다.
4.  **특성 배치 (Feature Placement)**: 입구, 출구, 함정, 보물, 비밀 단서, 몬스터 등
    다양한 게임 요소를 맵 곳곳에 전략적으로 배치합니다.
5.  **경로 보장 (Pathfinding)**: BFS(너비 우선 탐색) 알고리즘을 사용하여 입구에서 출구까지
    도달 가능한 경로가 반드시 존재하도록 높이를 조정하고 보장합니다.
6.  **데이터 출력 (Data Export)**: 생성된 맵 정보를 4가지 형식으로 저장합니다.
    - `dungeon_map_v8.png`: 사람이 보기 좋은 쿼터뷰 이미지
    - `dungeon_text_map.txt`: 콘솔이나 텍스트 환경에서 볼 수 있는 문자 지도
    - `dungeon_data.json`: 모든 좌표와 특성 정보가 담긴 구조화된 데이터
    - `dungeon_description.txt`: LLM이 쉽게 이해하고 분석할 수 있는 자연어 설명
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import LinearSegmentedColormap
import matplotlib as mpl
import heapq
from collections import deque
import itertools
import json
import random

# 한글 폰트 설정 (Windows: 'Malgun Gothic', macOS: 'AppleGothic')
plt.rcParams['font.family'] = 'Malgun Gothic'
plt.rcParams['axes.unicode_minus'] = False

# --- 상수 정의 ---

# 지형 및 게임 요소(Feature)를 나타내는 상수 값들
FEATURE_NONE = 0
FEATURE_TRAP = 2
# ... (기타 상수 생략)
FEATURE_MONSTER_BOSS = 1

# 각 상수 값에 해당하는 이름 매핑 (JSON 출력용)
FEATURE_NAMES = {
    FEATURE_NONE: "일반",
    # ... (이름 매핑 생략)
}

# 몬스터 유형별 상세 정보 (이름, 능력치, 심볼 등)
MONSTER_TYPES = {
    # ... (몬스터 데이터 생략)
}


# --- 던전 생성 함수 ---

def generate_dungeon(width, height, room_count=8, room_min=8, room_max=15, min_room_distance=4, corridor_width_options=[1, 2], extra_connection_prob=0.3):
    """
    무작위로 방을 배치하고, 모든 방이 연결되도록 복도를 생성하여 던전의 기본 구조를 만듭니다.
    """
    # ... (구현 생략)
    pass

def create_corridor(dungeon, x1, y1, x2, y2, width):
    """두 방의 중심점을 잇는 복도를 그립니다."""
    # ... (구현 생략)
    pass

def generate_monsters(dungeon, rooms, feature_map, entrance, exit_coords, monster_density=0.15, boss_room_prob=0.7):
    """
    생성된 던전 구조 위에 몬스터를 배치합니다.
    방의 크기, 보물 위치, 입/출구와의 거리 등을 고려하여 다양한 종류의 몬스터를 배치합니다.
    """
    # ... (몬스터 배치 로직 생략)
    pass

def generate_height_map(dungeon, rooms, corridors, **kwargs):
    """
    던전 구조 위에 높이 정보를 추가하고, 함정, 다리, 보물 등 다양한 지형 특성을 배치합니다.
    """
    # ... (구현 생략)
    pass

def select_entrance_exit(dungeon, rooms, height_map, feature_map):
    """
    던전 내에서 서로 가장 멀리 떨어진 두 방을 찾아 각각 입구와 출구로 지정합니다.
    이를 통해 플레이어가 던전을 충분히 탐험하도록 유도합니다.
    """
    # ... (구현 생략)
    pass

def find_path_bfs(dungeon, height_map, feature_map, entrance, exit_coords, max_height_diff=4):
    """
    너비 우선 탐색(BFS)을 사용하여 입구에서 출구까지 이동 가능한 경로가 있는지 확인합니다.
    이때, 타일 간의 높이 차이가 너무 커서 지나갈 수 없는 경우를 고려합니다.
    """
    # ... (구현 생략)
    pass

def adjust_heights_for_path(dungeon, height_map, problematic_points, max_height_diff=4):
    """경로가 막힌 지점의 높이를 조정하여 길을 만듭니다."""
    # ... (구현 생략)
    pass

def ensure_path_exists(dungeon, height_map, feature_map, entrance, exit_coords, max_attempts=10, max_height_diff=4):
    """
    `find_path_bfs`와 `adjust_heights_for_path`를 반복적으로 호출하여
    입구와 출구 사이에 반드시 경로가 존재하도록 보장합니다.
    """
    # ... (구현 생략)
    pass

# --- 데이터 변환 및 출력 함수 ---

def convert_dungeon_to_text_map(dungeon, height_map, feature_map, rooms):
    """생성된 던전 데이터를 사람이 쉽게 알아볼 수 있는 텍스트 문자로 변환합니다."""
    # ... (구현 생략)
    pass

def convert_dungeon_to_json(dungeon, height_map, feature_map, rooms, path, entrance, exit_coords, monsters=None):
    """
    생성된 던전의 모든 정보를 구조화된 JSON 형식으로 변환합니다.
    이 데이터는 다른 프로그램이나 시스템에서 활용하기에 용이합니다.
    """
    # ... (구현 생략)
    pass

def create_llm_readable_description(dungeon, height_map, feature_map, rooms, path, entrance, exit_coords, monsters=None):
    """
    던전의 특징을 요약하여 LLM이 이해하기 쉬운 자연어 텍스트로 생성합니다.
    LLM이 이 설명을 바탕으로 던전 탐험 가이드를 만들거나 상황을 묘사하는 데 사용될 수 있습니다.
    """
    # ... (구현 생략)
    pass

# ================== 메인 실행 부분 ==================

if __name__ == "__main__":
    # 이 스크립트를 직접 실행하면 새로운 던전을 생성하고 결과물들을 파일로 저장합니다.
    
    # 1. 던전 생성 파라미터 설정
    width, height = 70, 60
    # ... (기타 파라미터)

    # 2. 경로가 보장된 던전이 생성될 때까지 여러 번 시도
    final_dungeon, final_path, final_monsters = None, None, None
    for attempt in range(5):
        # ... (던전 생성 및 경로 보장 로직 호출)
        pass
    
    if final_path is None:
        print("오류: 유효한 던전 생성에 실패했습니다.")
        exit()

    # 3. 생성된 던전 데이터를 다양한 형식으로 변환 및 저장
    text_map = convert_dungeon_to_text_map(...)
    json_data = convert_dungeon_to_json(...)
    llm_description = create_llm_readable_description(...)

    with open('dungeon_text_map.txt', 'w', encoding='utf-8') as f: f.write(text_map)
    with open('dungeon_data.json', 'w', encoding='utf-8') as f: f.write(json_data)
    with open('dungeon_description.txt', 'w', encoding='utf-8') as f: f.write(llm_description)

    # 4. Matplotlib을 사용하여 던전 맵을 이미지 파일로 시각화
    fig, ax = plt.subplots(...)
    # ... (타일 렌더링 로직)
    plt.savefig('dungeon_map_v8.png', dpi=150)
    plt.show()