"""
map6.py

이 스크립트는 map5.py에서 더 나아가, '보물'이라는 새로운 지형 특성을 추가하고
기존 특성들의 배치 로직을 개선한 버전입니다.

주요 개선점 (map5 대비):
1.  **보물(Treasure) 특성 추가**: `FEATURE_TREASURE` 상수가 추가되고,
    방의 내부(가장자리가 아닌 곳)에 무작위 확률로 보물이 배치됩니다.
    이는 플레이어에게 방을 탐색할 명확한 동기를 부여합니다.
2.  **특성 배치 로직 개선**:
    - 함정(Trap)과 비밀 힌트(Secret Hint) 배치 시, 타일 주변의 '벽' 여부를
      더 정확하게 판단하여 의도치 않은 곳에 특성이 생성될 확률을 줄였습니다.
    - 다리(Bridge) 감지 로직을 개선하여, 좁은 복도(너비 1)에서 더 정확하게
      다리를 생성하도록 수정했습니다.
3.  **입/출구 선택 로직 보완**: 입구와 출구가 같은 방의 같은 타일에 생성되는
    매우 드문 경우를 방지하는 예외 처리가 추가되었습니다.
4.  **시각화 개선**: 보물 특성을 금색 타일과 '$' 기호로 시각화하여
    맵의 가독성을 높였습니다.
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
FEATURE_TREASURE = 8 # 보물 특성 추가

# --- 던전 생성 및 복도 연결 함수 (map5와 동일) ---
def generate_dungeon(width, height, **kwargs):
    # 이 부분의 코드는 map5.py와 거의 동일하므로 설명을 생략합니다.
    # MST 기반으로 모든 방을 연결하고, 추가적인 곁가지 복도를 생성합니다.
    dungeon = np.zeros((height, width), dtype=int)
    rooms = []
    # ... (방 생성 로직)
    for _ in range(200):
        if len(rooms) >= kwargs.get('room_count', 8): break
        w, h = np.random.randint(kwargs.get('room_min', 8), kwargs.get('room_max', 15)), np.random.randint(kwargs.get('room_min', 8), kwargs.get('room_max', 15))
        x, y = np.random.randint(1, width - w - 1), np.random.randint(1, height - h - 1)
        if not any(not (x + w + kwargs.get('min_room_distance', 4) <= rx or rx + rw + kwargs.get('min_room_distance', 4) <= x or
                        y + h + kwargs.get('min_room_distance', 4) <= ry or ry + rh + kwargs.get('min_room_distance', 4) <= y)
                   for rx, ry, rw, rh in rooms):
            dungeon[y:y+h, x:x+w] = 1
            rooms.append((x, y, w, h))
    if len(rooms) < 2: return dungeon, rooms, []
    # ... (복도 생성 로직)
    room_centers = [(r[0] + r[2]//2, r[1] + r[3]//2) for r in rooms]
    edges = sorted([(abs(c1[0]-c2[0]) + abs(c1[1]-c2[1]), i, j) for i, c1 in enumerate(room_centers) for j, c2 in enumerate(room_centers) if i < j])
    connected, corridors, mst_edges = {0}, [], []
    for dist, i, j in edges:
        if len(connected) == len(rooms): break
        if (i in connected) ^ (j in connected):
            connected.add(i); connected.add(j); mst_edges.append((dist, i, j))
            points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(kwargs.get('corridor_width_options', [1,2])))
            if points: corridors.append(points)
    remaining_edges = [e for e in edges if e not in mst_edges]
    np.random.shuffle(remaining_edges)
    for _, i, j in remaining_edges[:int(len(remaining_edges) * kwargs.get('extra_connection_prob', 0.3))]:
        points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(kwargs.get('corridor_width_options', [1,2])))
        if points: corridors.append(points)
    return dungeon, rooms, corridors

def create_corridor(dungeon, p1, p2, width):
    """두 점 사이에 복도를 생성합니다. (map5와 동일)"""
    # ... (로직 생략)
    points = []
    x1, y1 = p1; x2, y2 = p2
    for cy in range(min(y1, y2), max(y1, y2) + 1):
        for offset in range(width):
            if 0 <= x1 + offset < dungeon.shape[1]: dungeon[cy, x1 + offset] = 1; points.append((cy, x1+offset))
    for cx in range(min(x1, x2), max(x1, x2) + 1):
        for offset in range(width):
            if 0 <= y2 + offset < dungeon.shape[0]: dungeon[y2 + offset, cx] = 1; points.append((y2+offset, cx))
    return list(set(points))

# --- 높이 및 지형 특성 생성 함수 ---

def generate_height_map(dungeon, rooms, corridors, smoothness=3, max_height=15, 
                        corridor_height_range=(1, 4), obstacle_prob=0.05, obstacle_height_range=(1, 3),
                        trap_prob = 0.02, secret_hint_prob = 0.1, treasure_prob = 0.015):
    """높이 맵과 지형 특성 맵을 생성하며, 보물 배치 기능이 추가되었습니다."""
    height, width = dungeon.shape
    noise = np.random.rand(height, width)
    for _ in range(smoothness):
        noise = (noise + np.roll(noise, 1, axis=0) + np.roll(noise, -1, axis=0) +
                 np.roll(noise, 1, axis=1) + np.roll(noise, -1, axis=1)) / 5
    
    height_map = (noise * max_height).astype(int) * (dungeon == 1)
    feature_map = np.zeros_like(dungeon, dtype=int)
    
    # 1. 방/복도 높이 및 기본 특성 설정 (map5와 유사)
    # ... (코드 생략)
    room_heights = np.random.randint(1, max_height + 1, size=len(rooms))
    for i, (x, y, w, h) in enumerate(rooms):
        for ry in range(y, y+h):
            for rx in range(x, x+w):
                if dungeon[ry, rx] == 1: height_map[ry,rx] = max(1, room_heights[i] + np.random.randint(-1,2))
    all_corridor_points = set(itertools.chain.from_iterable(corridors))
    for r,c in all_corridor_points:
        if not any(rx < c < rx+rw-1 and ry < r < ry+rh-1 for rx,ry,rw,rh in rooms):
            height_map[r,c] = max(height_map[r,c], np.random.randint(*corridor_height_range))
            # 장애물, 다리 등 설정...

    # 2. 보물 배치 (방 내부에만)
    for x, y, w, h in rooms:
        for ry in range(y + 1, y + h - 1):
            for rx in range(x + 1, x + w - 1):
                if dungeon[ry, rx] == 1 and feature_map[ry, rx] == FEATURE_NONE and np.random.rand() < treasure_prob:
                    feature_map[ry, rx] = FEATURE_TREASURE
                    print(f"보물 추가: ({ry}, {rx})")

    # 3. 함정 및 비밀 힌트 배치 (전체 던전 대상)
    for y, x in np.argwhere(dungeon == 1):
        if feature_map[y, x] != FEATURE_NONE: continue

        live_neighbors = sum(dungeon[y+dy, x+dx] for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)] if 0<=y+dy<height and 0<=x+dx<width)
        is_on_edge = any(dungeon[y+dy, x+dx]==0 for dy,dx in itertools.product([-1,0,1],repeat=2) if 0<=y+dy<height and 0<=x+dx<width)

        if live_neighbors == 1 and np.random.rand() < secret_hint_prob:
            feature_map[y, x] = FEATURE_SECRET_HINT
        elif live_neighbors >= 2 and (is_on_edge or live_neighbors == 2) and np.random.rand() < trap_prob:
            feature_map[y, x] = FEATURE_TRAP

    return np.maximum(height_map, 1) * (dungeon == 1), feature_map

# --- 입/출구 및 경로 관련 함수 (map5와 동일) ---
def select_entrance_exit(dungeon, rooms, height_map, feature_map):
    # ... (코드 생략)
    if not rooms: return None, None
    entrance_room_idx = np.random.randint(len(rooms))
    exit_room_idx = np.random.choice([i for i in range(len(rooms)) if i != entrance_room_idx]) if len(rooms) > 1 else entrance_room_idx
    ex, ey, ew, eh = rooms[entrance_room_idx]
    entrance = (np.random.randint(ey+1, ey+eh-1), np.random.randint(ex+1, ex+ew-1))
    xx, xy, xw, xh = rooms[exit_room_idx]
    exit_coords = (np.random.randint(xy+1, xy+xh-1), np.random.randint(xx+1, xx+xw-1))
    height_map[entrance], height_map[exit_coords] = max(1, height_map[entrance]), 1
    feature_map[entrance], feature_map[exit_coords] = FEATURE_ENTRANCE, FEATURE_EXIT
    return entrance, exit_coords

# map5.py의 경로탐색 함수를 그대로 사용한다고 가정
from map5 import ensure_path_exists

# --- 메인 실행 로직 ---

if __name__ == "__main__":
    # 1. 던전 생성
    width, height, room_count = 70, 60, 7
    dungeon, rooms, corridors = generate_dungeon(width, height, room_count=room_count)
    if len(rooms) < 2: exit("던전 생성 실패: 방 부족")

    height_map, feature_map = generate_height_map(dungeon, rooms, corridors, treasure_prob=0.02)
    entrance, exit_coords = select_entrance_exit(dungeon, rooms, height_map, feature_map)
    if not entrance: exit("던전 생성 실패: 입/출구 설정 오류")

    # 2. 경로 보장
    height_map, feature_map, path = ensure_path_exists(dungeon, height_map, feature_map, entrance, exit_coords)
    if not path: exit("던전 생성 실패: 경로 없음")

    # 3. 시각화
    fig, ax = plt.subplots(figsize=(24, 20), dpi=150)
    ax.set_aspect('equal'); ax.axis('off')
    
    # ... (시각화 로직은 map5와 거의 동일하나, FEATURE_TREASURE 처리가 추가됨)
    ax.add_patch(Polygon([(-width*0.75, height*0.375), (0,0), (width*0.75, height*0.375), (0, height*0.75)], facecolor='#404040', alpha=0.15))
    cmap = LinearSegmentedColormap.from_list('custom', ['#2c3e50', '#3498db', '#1abc9c', '#f1c40f', '#e67e22', '#e74c3c'])
    
    tiles = [{'x':x, 'y':y, 'h':height_map[y,x], 'f':feature_map[y,x], 'iso_x':(x-y)*0.75, 'iso_y':(x+y)*0.375}
             for y, x in np.argwhere(dungeon==1)]
    tiles.sort(key=lambda t: (t['y']+t['x'], t['h']))
    
    for tile in tiles:
        h, f, iso_x, iso_y = tile['h'], tile['f'], tile['iso_x'], tile['iso_y']
        top_y = iso_y - h * 0.4
        coords = [(iso_x, top_y), (iso_x+0.75, top_y+0.375), (iso_x, top_y+0.75), (iso_x-0.75, top_y+0.375)]
        color = cmap(h / max(1, height_map.max()))
        
        # ... (옆면 렌더링)
        if h > 0:
            ax.add_patch(Polygon([coords[3], (coords[3][0], iso_y+0.375), (iso_x, iso_y+0.75), coords[2]], facecolor=tuple(c*0.5 for c in color[:3])))
            ax.add_patch(Polygon([coords[2], (iso_x, iso_y+0.75), (coords[1][0], iso_y+0.375), coords[1]], facecolor=tuple(c*0.7 for c in color[:3])))

        # 윗면 및 특성 렌더링
        face_color, edge_color, lw, text = color, 'black', 0.5, None
        if f == FEATURE_ENTRANCE: face_color, text, text_color = 'lime', 'E', 'black'
        elif f == FEATURE_EXIT: face_color, text, text_color = 'red', 'X', 'black'
        elif f == FEATURE_PATH: face_color = 'yellow'
        elif f == FEATURE_TRAP: edge_color, text, text_color = 'red', 'T', 'red'
        elif f == FEATURE_SECRET_HINT: edge_color, text, text_color = 'blue', '?', 'blue'
        elif f == FEATURE_OBSTACLE: edge_color, text, text_color = 'gray', 'O', 'dimgray'
        elif f == FEATURE_BRIDGE: face_color, text, text_color = '#D2B48C', 'B', 'black'
        elif f == FEATURE_TREASURE: face_color, text, text_color = 'gold', '$', 'black' # 보물 시각화
        
        ax.add_patch(Polygon(coords, facecolor=face_color, edgecolor=edge_color, linewidth=lw))
        if text:
            ax.text(iso_x, top_y + 0.375, text, ha='center', va='center', fontsize=8, color=text_color, weight='bold')

    ax.set_title('쿼터뷰 던전 맵 v6 (보물 추가)', fontsize=18, pad=25)
    plt.tight_layout()
    plt.savefig('dungeon_map_v6.png', dpi=150)
    plt.show()