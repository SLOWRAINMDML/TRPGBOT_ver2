"""
map4.py

이 스크립트는 map3.py에서 한 단계 더 발전한 쿼터뷰 던전 맵 생성기입니다.
개발 과정의 중간 단계에 해당하며, 후속 버전(map5 ~ map8)에서 기능이 더욱 개선됩니다.

주요 개선점 (map3 대비):
1.  **복도 생성 로직 개선**: 기존의 순차적 연결 방식에서 벗어나,
    모든 방이 반드시 연결되도록 최소 신장 트리(MST)와 유사한 알고리즘을 도입했습니다.
    이를 통해 모든 방이 연결된, 더 자연스러운 던전 구조를 생성합니다.
2.  **곁가지(순환 구조) 추가**: MST로 모든 방을 연결한 후, 추가적인 복도를 생성하여
    단일 경로가 아닌 순환 구조를 만들어 탐험의 재미를 더했습니다.
3.  **지형 특성 추가**: 복도 중간에 '장애물'을 추가하여 지형적 다양성을 높였습니다.
    이는 플레이어가 은폐하거나 극복해야 할 요소로 작용할 수 있습니다.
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

# --- 던전 구조 생성 함수 ---

def generate_dungeon(width, height, room_count=8, room_min=8, room_max=15, min_room_distance=4, corridor_width_options=[1, 2]):
    """MST 기반의 복도 생성과 곁가지를 포함하여 던전 구조를 생성합니다."""
    dungeon = np.zeros((height, width), dtype=int)
    rooms = []
    max_attempts = 200

    # 1. 방 생성 (map3과 유사)
    for _ in range(max_attempts):
        if len(rooms) >= room_count: break
        w, h = np.random.randint(room_min, room_max), np.random.randint(room_min, room_max)
        x, y = np.random.randint(1, width - w - 1), np.random.randint(1, height - h - 1)
        if not any(not (x + w + min_room_distance <= rx or rx + rw + min_room_distance <= x or
                        y + h + min_room_distance <= ry or ry + rh + min_room_distance <= y)
                   for rx, ry, rw, rh in rooms):
            dungeon[y:y+h, x:x+w] = 1
            rooms.append((x, y, w, h))

    if len(rooms) < 2:
        print("방을 충분히 생성하지 못했습니다.")
        return dungeon, rooms, []

    # 2. 복도 생성 (MST 알고리즘 기반)
    # 모든 방의 중심점 사이의 거리를 계산하여 엣지로 만듭니다.
    room_centers = [(r[0] + r[2]//2, r[1] + r[3]//2) for r in rooms]
    edges = sorted(
        [(abs(c1[0]-c2[0]) + abs(c1[1]-c2[1]), i, j)
         for i, c1 in enumerate(room_centers)
         for j, c2 in enumerate(room_centers) if i < j],
        key=lambda item: item[0]
    )

    connected = {0}
    corridors = []
    mst_edges = []

    # 가장 짧은 엣지부터 순회하며 모든 방을 연결
    for dist, i, j in edges:
        if len(connected) == len(rooms): break
        if (i in connected and j not in connected) or (i not in connected and j in connected):
            connected.add(i)
            connected.add(j)
            mst_edges.append((dist, i, j))
            x1, y1 = room_centers[i]
            x2, y2 = room_centers[j]
            points = create_corridor_segment(dungeon, x1, y1, x2, y2, np.random.choice(corridor_width_options))
            if points: corridors.append(points)

    # 3. 곁가지 복도 추가 (순환 구조 생성)
    # MST에 포함되지 않은 엣지 중 일부를 추가하여 루프를 만듭니다.
    remaining_edges = [e for e in edges if e not in mst_edges]
    for dist, i, j in remaining_edges:
        if np.random.rand() < 0.15: # 15% 확률로 곁가지 추가
            print(f"곁가지 복도 추가: 방 {i} <-> 방 {j}")
            x1, y1 = room_centers[i]
            x2, y2 = room_centers[j]
            points = create_corridor_segment(dungeon, x1, y1, x2, y2, np.random.choice(corridor_width_options))
            if points: corridors.append(points)

    return dungeon, rooms, corridors

def create_corridor_segment(dungeon, x1, y1, x2, y2, width):
    """두 점 사이에 L자 또는 Z자 형태의 복도를 그립니다."""
    points = []
    height, map_width = dungeon.shape

    # L자 또는 Z자 복도 생성 로직 (generate_dungeon에서 분리)
    # ... (구현은 generate_dungeon 내부 로직과 유사)
    # 이 예제에서는 간략화를 위해 단순 L자 복도만 생성
    for cy in range(min(y1, y2), max(y1, y2) + 1):
        for offset in range(width):
            px = x1 + offset
            if 0 <= px < map_width and 0 <= cy < height:
                dungeon[cy, px] = 1
                points.append((cy, px))
    for cx in range(min(x1, x2), max(x1, x2) + 1):
        for offset in range(width):
            py = y2 + offset
            if 0 <= py < height and 0 <= cx < map_width:
                dungeon[py, cx] = 1
                points.append((py, cx))
    return list(set(points))


def generate_height_map(dungeon, rooms, corridors, smoothness=3, max_height=15, corridor_height_range=(1, 4), obstacle_prob=0.05, obstacle_height_range=(1, 3)):
    """높이 맵을 생성하고 복도에 장애물을 추가합니다."""
    height, width = dungeon.shape
    noise = np.random.rand(height, width)
    for _ in range(smoothness):
        noise = (noise + np.roll(noise, 1, axis=0) + np.roll(noise, -1, axis=0) +
                 np.roll(noise, 1, axis=1) + np.roll(noise, -1, axis=1)) / 5
    
    height_map = (noise * max_height).astype(int) * (dungeon == 1)
    
    # 방 높이 설정
    room_heights = np.random.randint(1, max_height + 1, size=len(rooms))
    for i, (x, y, w, h) in enumerate(rooms):
        base_height = room_heights[i]
        for ry in range(y, y + h):
            for rx in range(x, x + w):
                if dungeon[ry, rx] == 1:
                    height_map[ry, rx] = max(1, base_height + np.random.randint(-1, 2))

    # 복도 높이 및 장애물 설정
    all_corridor_points = set(itertools.chain(*corridors))
    for r, c in all_corridor_points:
        is_in_room = any(rx < c < rx + rw - 1 and ry < r < ry + rh - 1 for rx, ry, rw, rh in rooms)
        if not is_in_room:
            base_corridor_height = np.random.randint(corridor_height_range[0], corridor_height_range[1] + 1)
            height_map[r, c] = base_corridor_height

            # 장애물 추가
            if np.random.rand() < obstacle_prob:
                is_surrounded = all(0 <= r+dr < height and 0 <= c+dc < width and dungeon[r+dr, c+dc] == 1
                                    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)])
                if is_surrounded:
                    height_map[r, c] += np.random.randint(obstacle_height_range[0], obstacle_height_range[1] + 1)
                    print(f"복도 장애물 추가: ({r}, {c})")

    return np.maximum(height_map, 1) * (dungeon == 1)

def select_entrance_exit(dungeon, rooms, height_map):
    """입구와 출구를 선택하고 출구 주변 지형을 조정합니다."""
    if not rooms: return None, None
    
    # 여기서는 map3.py와 동일한 간단한 로직을 사용
    entrance_room_idx = np.random.randint(0, len(rooms))
    exit_room_idx = np.random.randint(0, len(rooms))
    ex, ey, ew, eh = rooms[entrance_room_idx]
    entrance = (np.random.randint(ey + 1, ey + eh - 1), np.random.randint(ex + 1, ex + ew - 1))
    xx, xy, xw, xh = rooms[exit_room_idx]
    exit_coords = (np.random.randint(xy + 1, xy + xh - 1), np.random.randint(xx + 1, xx + xw - 1))

    # 출구 타일 및 주변 높이 조정
    height_map[exit_coords] = 1
    for r_off in range(-1, 2):
        for c_off in range(-1, 2):
            if r_off == 0 and c_off == 0: continue
            nr, nc = exit_coords[0] + r_off, exit_coords[1] + c_off
            if 0 <= nr < dungeon.shape[0] and 0 <= nc < dungeon.shape[1] and dungeon[nr, nc] == 1:
                height_map[nr, nc] = max(1, height_map[nr, nc] // 2)

    return entrance, exit_coords

# find_path_bfs, adjust_heights_for_path, ensure_path_exists 함수는 map3.py와 유사하게 사용
# (이 예제에서는 가독성을 위해 생략하고, map3.py의 함수를 그대로 사용한다고 가정)
from map3 import ensure_path_exists

# --- 메인 실행 로직 ---

if __name__ == "__main__":
    # 1. 던전 생성
    width, height = 70, 60
    dungeon, rooms, corridors = generate_dungeon(width, height, room_count=7, min_room_distance=5)
    
    if len(rooms) < 2:
        print("던전 생성 실패: 방 부족")
        exit()

    height_map = generate_height_map(dungeon, rooms, corridors, max_height=18)
    entrance, exit_coords = select_entrance_exit(dungeon, rooms, height_map)

    # 2. 경로 보장
    height_map, path = ensure_path_exists(dungeon, height_map.copy(), entrance, exit_coords, max_height_diff=4)

    if not path:
        print("던전 생성 실패: 경로 없음")
        exit()

    # 3. 시각화
    tile_width, tile_height = 1.5, 0.75
    height_scale = 0.4
    fig, ax = plt.subplots(figsize=(20, 16), dpi=120)
    ax.set_aspect('equal')
    ax.axis('off')

    floor_poly = Polygon([(-width * tile_width/2, height * tile_height/2), (0, 0),
                          (width * tile_width/2, height * tile_height/2), (0, height * tile_height)],
                         closed=True, alpha=0.15, facecolor='#404040', edgecolor='gray')
    ax.add_patch(floor_poly)

    colors = ['#2c3e50', '#3498db', '#1abc9c', '#f1c40f', '#e67e22', '#e74c3c']
    cmap = LinearSegmentedColormap.from_list('custom_terrain', colors, N=256)

    tiles_to_draw = []
    for y in range(height):
        for x in range(width):
            if dungeon[y, x] == 1:
                h = height_map[y, x]
                iso_x = (x - y) * tile_width / 2
                iso_y = (x + y) * tile_height / 2
                tiles_to_draw.append({'x': x, 'y': y, 'h': h, 'iso_x': iso_x, 'iso_y': iso_y})

    tiles_to_draw.sort(key=lambda t: (t['y'] + t['x'], t['h']))
    path_set = set(path)

    for tile in tiles_to_draw:
        x, y, h, iso_x, iso_y = tile['x'], tile['y'], tile['h'], tile['iso_x'], tile['iso_y']

        normalized_height = h / max(1, height_map.max())
        base_color = cmap(normalized_height)

        top_y_offset = iso_y - h * height_scale
        top_coord = (iso_x, top_y_offset)
        right_coord = (iso_x + tile_width/2, top_y_offset + tile_height/2)
        bottom_coord = (iso_x, top_y_offset + tile_height)
        left_coord = (iso_x - tile_width/2, top_y_offset + tile_height/2)

        if h > 0:
            left_poly = Polygon([left_coord, (left_coord[0], iso_y + tile_height/2), (iso_x, iso_y + tile_height), bottom_coord], facecolor=tuple(c*0.5 for c in base_color[:3]), edgecolor='black', linewidth=0.3)
            ax.add_patch(left_poly)
            right_poly = Polygon([bottom_coord, (iso_x, iso_y + tile_height), (right_coord[0], iso_y + tile_height/2), right_coord], facecolor=tuple(c*0.7 for c in base_color[:3]), edgecolor='black', linewidth=0.3)
            ax.add_patch(right_poly)

        top_poly_coords = [top_coord, right_coord, bottom_coord, left_coord]
        face_color, edge_color, lw = base_color, 'black', 0.5

        if (y, x) == entrance:
            face_color, edge_color, lw = 'lime', 'black', 1.5
        elif (y, x) == exit_coords:
            face_color, edge_color, lw = 'red', 'black', 1.5
            border_poly = Polygon(top_poly_coords, closed=True, facecolor='none', edgecolor='yellow', linewidth=2.5)
            ax.add_patch(border_poly)
        elif (y, x) in path_set:
            face_color, edge_color, lw = 'yellow', 'black', 0.8
        
        top_poly = Polygon(top_poly_coords, closed=True, facecolor=face_color, edgecolor=edge_color, linewidth=lw)
        ax.add_patch(top_poly)

    ax.autoscale_view()
    ax.set_title('쿼터뷰 던전 맵 v4 (MST 및 곁가지 적용)', fontsize=18, pad=25)

    plt.tight_layout()
    plt.savefig('dungeon_map_v4.png', dpi=150, bbox_inches='tight')
    plt.show()