"""
map5.py

이 스크립트는 map4.py를 기반으로 하여, 던전에 다양한 '지형 특성(feature)'을
추가하는 기능을 도입한 버전입니다. 개발 과정의 중요한 단계이며,
후속 버전에서 이 기능이 더욱 정교하게 발전합니다.

주요 개선점 (map4 대비):
1.  **지형 특성 맵(Feature Map) 도입**: `dungeon`이나 `height_map`과 별개로,
    각 타일의 특별한 속성을 저장하는 `feature_map`을 추가했습니다.
2.  **다양한 특성 추가**:
    - **함정 (Trap)**: 복도나 방 가장자리에 무작위로 배치됩니다.
    - **비밀 힌트 (Secret Hint)**: 막다른 길 끝에 배치되어 탐험 요소를 더합니다.
    - **다리 (Bridge)**: 아래가 비어 있거나 높이 차가 큰 좁은 길을 '다리'로 감지합니다.
    - **장애물 (Obstacle)**: 기존의 복도 장애물 개념을 특성 맵으로 관리합니다.
3.  **경로 시각화**: BFS로 찾은 입/출구 경로를 노란색으로 맵에 표시합니다.
4.  **특성 시각화**: 각 특성을 맵 위에 아이콘(텍스트)과 특별한 색상으로 렌더링하여
    한눈에 알아볼 수 있도록 개선했습니다. (예: 함정은 'T', 입구는 'E')
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import LinearSegmentedColormap
from collections import deque
import itertools

# 한글 폰트 설정
plt.rcParams['font.family'] = 'Malgun Gothic'
plt.rcParams['axes.unicode_minus'] = False

# --- 지형 특성 관련 상수 ---
FEATURE_NONE = 0
FEATURE_TRAP = 1
FEATURE_SECRET_HINT = 2
FEATURE_OBSTACLE = 3
FEATURE_BRIDGE = 4
FEATURE_ENTRANCE = 5
FEATURE_EXIT = 6
FEATURE_PATH = 7

# --- 던전 생성 및 복도 연결 함수 ---

def generate_dungeon(width, height, room_count=8, room_min=8, room_max=15, min_room_distance=4, corridor_width_options=[1, 2], extra_connection_prob=0.3):
    """MST와 추가 연결을 사용하여 방과 복도를 생성합니다. (map4와 로직 동일)"""
    dungeon = np.zeros((height, width), dtype=int)
    rooms = []
    # ... (방 생성 로직은 map4와 동일)
    for _ in range(200):
        if len(rooms) >= room_count: break
        w, h = np.random.randint(room_min, room_max), np.random.randint(room_min, room_max)
        x, y = np.random.randint(1, width - w - 1), np.random.randint(1, height - h - 1)
        if not any(not (x + w + min_room_distance <= rx or rx + rw + min_room_distance <= x or
                        y + h + min_room_distance <= ry or ry + rh + min_room_distance <= y)
                   for rx, ry, rw, rh in rooms):
            dungeon[y:y+h, x:x+w] = 1
            rooms.append((x, y, w, h))

    if len(rooms) < 2: return dungeon, rooms, []

    # 복도 생성 (MST + 곁가지)
    room_centers = [(r[0] + r[2]//2, r[1] + r[3]//2) for r in rooms]
    edges = sorted([(abs(c1[0]-c2[0]) + abs(c1[1]-c2[1]), i, j) for i, c1 in enumerate(room_centers) for j, c2 in enumerate(room_centers) if i < j])
    
    connected = {0}
    corridors, mst_edges = [], []
    for dist, i, j in edges:
        if len(connected) == len(rooms): break
        if (i in connected) ^ (j in connected):
            connected.add(i); connected.add(j)
            mst_edges.append((dist, i, j))
            points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(corridor_width_options))
            if points: corridors.append(points)
    
    # 추가 연결
    remaining_edges = [e for e in edges if e not in mst_edges]
    np.random.shuffle(remaining_edges)
    for dist, i, j in remaining_edges[:int(len(remaining_edges) * extra_connection_prob)]:
        points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(corridor_width_options))
        if points: corridors.append(points)

    return dungeon, rooms, corridors

def create_corridor(dungeon, p1, p2, width):
    """두 점 사이에 복도를 생성합니다. (map4와 로직 동일)"""
    x1, y1 = p1
    x2, y2 = p2
    # ... (L자 또는 Z자 복도 생성 로직)
    # 이 예제에서는 간략화를 위해 단순화된 로직을 유지합니다.
    points = []
    height, map_width = dungeon.shape
    for cy in range(min(y1, y2), max(y1, y2) + 1):
        for offset in range(width):
            if 0 <= x1 + offset < map_width:
                dungeon[cy, x1 + offset] = 1
                points.append((cy, x1 + offset))
    for cx in range(min(x1, x2), max(x1, x2) + 1):
        for offset in range(width):
            if 0 <= y2 + offset < height:
                dungeon[y2 + offset, cx] = 1
                points.append((y2 + offset, cx))
    return list(set(points))

# --- 높이 및 지형 특성 생성 함수 ---

def generate_height_map(dungeon, rooms, corridors, smoothness=3, max_height=15, corridor_height_range=(1, 4), obstacle_prob=0.05, obstacle_height_range=(1, 3)):
    """높이 맵과 함께 지형 특성 맵(feature_map)을 생성합니다."""
    height, width = dungeon.shape
    noise = np.random.rand(height, width)
    for _ in range(smoothness):
        noise = (noise + np.roll(noise, 1, axis=0) + np.roll(noise, -1, axis=0) +
                 np.roll(noise, 1, axis=1) + np.roll(noise, -1, axis=1)) / 5
    
    height_map = (noise * max_height).astype(int) * (dungeon == 1)
    feature_map = np.zeros_like(dungeon, dtype=int)
    
    # 1. 방 높이 설정
    room_heights = np.random.randint(1, max_height + 1, size=len(rooms))
    for i, (x, y, w, h) in enumerate(rooms):
        for ry in range(y, y + h):
            for rx in range(x, x + w):
                if dungeon[ry, rx] == 1:
                    is_edge = rx == x or rx == x + w - 1 or ry == y or ry == y + h - 1
                    height_map[ry, rx] = max(1, room_heights[i] + (np.random.randint(-1, 2) if is_edge else 0))

    # 2. 복도 높이 및 특성 (장애물, 다리) 설정
    all_corridor_points = set(itertools.chain.from_iterable(corridors))
    for r, c in all_corridor_points:
        if not any(rx < c < rx + rw - 1 and ry < r < ry + rh - 1 for rx, ry, rw, rh in rooms):
            height_map[r, c] = max(height_map[r,c], np.random.randint(*corridor_height_range))
            
            # 장애물
            if np.random.rand() < obstacle_prob and all(dungeon[r+dr, c+dc] for dr, dc in [(-1,0),(1,0),(0,-1),(0,1)]):
                height_map[r, c] += np.random.randint(*obstacle_height_range)
                feature_map[r, c] = FEATURE_OBSTACLE
            # 다리
            elif (r + 1 < height and dungeon[r+1, c] == 0) or \
                 (r + 1 < height and dungeon[r+1, c] == 1 and height_map[r, c] - height_map[r+1, c] > 5):
                feature_map[r, c] = FEATURE_BRIDGE

    # 3. 함정 및 비밀 힌트 배치
    trap_prob, secret_hint_prob = 0.02, 0.1
    for y, x in np.argwhere(dungeon == 1):
        if feature_map[y, x] != FEATURE_NONE: continue

        live_neighbors = sum(dungeon[y+dy, x+dx] for dy, dx in [(-1,0), (1,0), (0,-1), (0,1)])

        if live_neighbors == 1 and np.random.rand() < secret_hint_prob:
            feature_map[y, x] = FEATURE_SECRET_HINT
        elif live_neighbors >= 2 and np.random.rand() < trap_prob:
            is_on_edge = any(dungeon[y+dy, x+dx] == 0 for dy, dx in itertools.product([-1,0,1], repeat=2))
            if is_on_edge or live_neighbors == 2:
                feature_map[y, x] = FEATURE_TRAP

    return height_map, feature_map

# --- 입/출구 및 경로 관련 함수 ---

def select_entrance_exit(dungeon, rooms, height_map, feature_map):
    """입구와 출구를 선택하고 특성 맵에 기록합니다."""
    if not rooms: return None, None
    entrance_room_idx = np.random.randint(0, len(rooms))
    exit_room_idx = np.random.choice([i for i in range(len(rooms)) if i != entrance_room_idx]) if len(rooms) > 1 else entrance_room_idx
    
    ex, ey, ew, eh = rooms[entrance_room_idx]
    entrance = (np.random.randint(ey + 1, ey + eh - 1), np.random.randint(ex + 1, ex + ew - 1))
    xx, xy, xw, xh = rooms[exit_room_idx]
    exit_coords = (np.random.randint(xy + 1, xy + xh - 1), np.random.randint(xx + 1, xx + xw - 1))

    height_map[entrance], height_map[exit_coords] = max(1, height_map[entrance]), 1
    feature_map[entrance], feature_map[exit_coords] = FEATURE_ENTRANCE, FEATURE_EXIT
    return entrance, exit_coords

# find_path_bfs, adjust_heights, ensure_path_exists는 map4와 유사하나, feature_map을 함께 처리
# 이 예제에서는 간략화를 위해 생략
from map4 import find_path_bfs, adjust_heights_for_path, ensure_path_exists

# --- 메인 실행 로직 ---

if __name__ == "__main__":
    # 1. 던전 생성
    width, height, room_count = 70, 60, 7
    dungeon, rooms, corridors = generate_dungeon(width, height, room_count)
    if len(rooms) < 2: exit("던전 생성 실패: 방 부족")

    height_map, feature_map = generate_height_map(dungeon, rooms, corridors)
    entrance, exit_coords = select_entrance_exit(dungeon, rooms, height_map, feature_map)
    if not entrance: exit("던전 생성 실패: 입/출구 설정 오류")

    # 2. 경로 보장
    height_map, feature_map, path = ensure_path_exists(dungeon, height_map, feature_map, entrance, exit_coords, max_height_diff=4)
    if not path: exit("던전 생성 실패: 경로 없음")

    # 3. 시각화
    fig, ax = plt.subplots(figsize=(22, 18), dpi=150)
    ax.set_aspect('equal'); ax.axis('off')
    
    # ... (map4와 유사한 시각화 코드)
    # 바닥, 컬러맵 설정
    ax.add_patch(Polygon([(-width*1.5/2, height*0.75/2), (0,0), (width*1.5/2, height*0.75/2), (0, height*0.75)], facecolor='#404040', alpha=0.15))
    cmap = LinearSegmentedColormap.from_list('custom', ['#2c3e50', '#3498db', '#1abc9c', '#f1c40f', '#e67e22', '#e74c3c'])
    
    # 타일 정보 수집 및 정렬
    tiles = [{'x':x, 'y':y, 'h':height_map[y,x], 'f':feature_map[y,x], 'iso_x':(x-y)*0.75, 'iso_y':(x+y)*0.375}
             for y, x in np.argwhere(dungeon==1)]
    tiles.sort(key=lambda t: (t['y']+t['x'], t['h']))
    
    # 타일 렌더링
    for tile in tiles:
        h, f, iso_x, iso_y = tile['h'], tile['f'], tile['iso_x'], tile['iso_y']
        top_y = iso_y - h * 0.4
        coords = [(iso_x, top_y), (iso_x+0.75, top_y+0.375), (iso_x, top_y+0.75), (iso_x-0.75, top_y+0.375)]
        color = cmap(h / max(1, height_map.max()))
        
        # 옆면
        if h > 0:
            ax.add_patch(Polygon([coords[3], (coords[3][0], iso_y+0.375), (iso_x, iso_y+0.75), coords[2]], facecolor=tuple(c*0.5 for c in color[:3])))
            ax.add_patch(Polygon([coords[2], (iso_x, iso_y+0.75), (coords[1][0], iso_y+0.375), coords[1]], facecolor=tuple(c*0.7 for c in color[:3])))

        # 윗면 및 특성
        face_color, edge_color, lw, text = color, 'black', 0.5, None
        if f == FEATURE_ENTRANCE: face_color, text, text_color = 'lime', 'E', 'black'
        elif f == FEATURE_EXIT: face_color, text, text_color = 'red', 'X', 'black'
        elif f == FEATURE_PATH: face_color = 'yellow'
        elif f == FEATURE_TRAP: edge_color, text, text_color = 'red', 'T', 'red'
        elif f == FEATURE_SECRET_HINT: edge_color, text, text_color = 'blue', '?', 'blue'
        elif f == FEATURE_OBSTACLE: edge_color, text, text_color = 'gray', 'O', 'dimgray'
        elif f == FEATURE_BRIDGE: face_color, text, text_color = '#D2B48C', 'B', 'black'
        
        ax.add_patch(Polygon(coords, facecolor=face_color, edgecolor=edge_color, linewidth=lw))
        if text:
            ax.text(iso_x, top_y + 0.375, text, ha='center', va='center', fontsize=8, color=text_color, weight='bold')

    ax.set_title('쿼터뷰 던전 맵 v5 (지형 특성 추가)', fontsize=18, pad=25)
    plt.tight_layout()
    plt.savefig('dungeon_map_v5.png', dpi=150)
    plt.show()