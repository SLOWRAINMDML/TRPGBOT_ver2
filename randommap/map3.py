"""
map3.py

이 스크립트는 쿼터뷰 스타일의 2.5D 던전 맵을 절차적으로 생성하는 초기 버전입니다.
후속 버전(map4, map5, ..., map8)에서 기능이 확장 및 개선되었으므로,
이 스크립트는 개발 과정의 일부로 참고용으로만 사용되는 것이 좋습니다.

주요 기능 (초기 버전):
1.  **방 생성**: 무작위 크기와 위치의 방들을 서로 겹치지 않게 배치합니다.
2.  **복도 연결**: 생성된 방들을 순서대로 직선 복도로 연결합니다. (모든 방이 연결되지 않을 수 있음)
3.  **높이 생성**: Perlin 노이즈와 유사한 기법으로 지형의 높낮이를 표현합니다.
4.  **경로 보장**: 입구와 출구 사이에 이동 가능한 경로가 존재하도록 BFS를 사용하여 확인하고,
    경로가 막힌 경우 해당 지점의 높이를 조정하여 길을 만듭니다.
5.  **시각화**: Matplotlib을 사용하여 생성된 맵을 쿼터뷰 이미지로 렌더링합니다.
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import LinearSegmentedColormap
from collections import deque

# 한글 폰트 설정 (Windows: 'Malgun Gothic', macOS: 'AppleGothic')
plt.rcParams['font.family'] = 'Malgun Gothic'
plt.rcParams['axes.unicode_minus'] = False

# --- 던전 구조 생성 함수 ---

def generate_dungeon(width, height, room_count=8, room_min=8, room_max=15, min_room_distance=3):
    """무작위 방과 이를 잇는 복도를 생성하여 던전의 기본 구조를 만듭니다."""
    dungeon = np.zeros((height, width), dtype=int)
    rooms = []
    max_attempts = 100
    
    # 1. 방 생성 (서로 겹치지 않도록 간격 유지)
    for _ in range(max_attempts):
        if len(rooms) >= room_count:
            break

        w, h = np.random.randint(room_min, room_max), np.random.randint(room_min, room_max)
        x, y = np.random.randint(1, width - w - 1), np.random.randint(1, height - h - 1)
        
        # 다른 방과 너무 가까운지 확인
        is_too_close = any(
            not (x + w + min_room_distance <= rx or rx + rw + min_room_distance <= x or
                 y + h + min_room_distance <= ry or ry + rh + min_room_distance <= y)
            for rx, ry, rw, rh in rooms
        )
        
        if not is_too_close:
            dungeon[y:y+h, x:x+w] = 1
            rooms.append((x, y, w, h))
            
    # 2. 방 연결 (단순한 복도 생성)
    # 각 방을 이전 방과 순차적으로 연결합니다.
    for i in range(1, len(rooms)):
        x1, y1, w1, h1 = rooms[i-1]
        x2, y2, w2, h2 = rooms[i]
        cx1, cy1 = x1 + w1//2, y1 + h1//2
        cx2, cy2 = x2 + w2//2, y2 + h2//2
        
        # 복도 너비를 2로 설정
        corridor_width = 2

        # 수직-수평 또는 수평-수직으로 복도 생성
        if np.random.rand() < 0.5:
            # 수직 복도
            for r_y in range(min(cy1, cy2), max(cy1, cy2) + 1):
                for offset in range(corridor_width):
                    if 0 <= cx1 + offset < width:
                        dungeon[r_y, cx1 + offset] = 1
            # 수평 복도
            for r_x in range(min(cx1, cx2), max(cx1, cx2) + 1):
                 for offset in range(corridor_width):
                    if 0 <= cy2 + offset < height:
                        dungeon[cy2 + offset, r_x] = 1
        else:
            # 수평 복도
            for r_x in range(min(cx1, cx2), max(cx1, cx2) + 1):
                for offset in range(corridor_width):
                    if 0 <= cy1 + offset < height:
                        dungeon[cy1 + offset, r_x] = 1
            # 수직 복도
            for r_y in range(min(cy1, cy2), max(cy1, cy2) + 1):
                for offset in range(corridor_width):
                    if 0 <= cx2 + offset < width:
                        dungeon[r_y, cx2 + offset] = 1
    
    return dungeon, rooms

def generate_height_map(dungeon, rooms, smoothness=5, max_height=15):
    """Perlin 노이즈와 유사한 기법으로 지형의 높이 정보를 생성합니다."""
    # 1. 무작위 노이즈 생성 후 부드럽게 처리
    noise = np.random.rand(*dungeon.shape)
    for _ in range(smoothness):
        noise = (noise + np.roll(noise, 1, axis=0) + np.roll(noise, -1, axis=0) +
                 np.roll(noise, 1, axis=1) + np.roll(noise, -1, axis=1)) / 5
    
    height_map = (noise * max_height).astype(int) * (dungeon == 1)
    
    # 2. 각 방에 무작위 기본 높이 할당
    room_heights = np.random.randint(1, max_height + 1, size=len(rooms))
    for i, (x, y, w, h) in enumerate(rooms):
        base_height = room_heights[i]
        for ry in range(y, y+h):
            for rx in range(x, x+w):
                if dungeon[ry, rx] == 1:
                    is_edge = (rx == x or rx == x+w-1 or ry == y or ry == y+h-1)
                    height_map[ry, rx] = base_height + (np.random.randint(-1, 2) // 2 if is_edge else 0)
    
    # 3. 복도 높이를 상대적으로 낮게 조정
    for y in range(1, dungeon.shape[0]-1):
        for x in range(1, dungeon.shape[1]-1):
            if dungeon[y, x] == 1:
                is_in_room_interior = any(
                    rx+1 <= x < rx+rw-1 and ry+1 <= y < ry+rh-1 for rx, ry, rw, rh in rooms
                )
                if not is_in_room_interior:
                    height_map[y, x] = np.random.randint(1, 4)
    
    return np.maximum(height_map, 0)

def select_entrance_exit(dungeon, rooms):
    """던전의 입구와 출구를 무작위로 선택합니다."""
    # 입구가 될 방과 출구가 될 방을 무작위로 선택
    entrance_room_idx = np.random.randint(0, len(rooms))
    exit_room_idx = np.random.randint(0, len(rooms))
    
    # 선택된 방 내부에서 랜덤한 좌표를 입/출구로 지정
    ex, ey, ew, eh = rooms[entrance_room_idx]
    entrance_pos = (np.random.randint(ey+1, ey+eh-1), np.random.randint(ex+1, ex+ew-1))
    
    xx, xy, xw, xh = rooms[exit_room_idx]
    exit_pos = (np.random.randint(xy+1, xy+xh-1), np.random.randint(xx+1, xx+xw-1))
    
    return entrance_pos, exit_pos

# --- 경로 탐색 및 보장 함수 ---

def find_path_bfs(dungeon, height_map, entrance, exit_pos, max_height_diff=3):
    """너비 우선 탐색(BFS)으로 높이 차이를 고려하여 경로를 찾습니다."""
    height, width = dungeon.shape
    queue = deque([(entrance, [entrance])]) # (현재위치, 현재까지의 경로)
    visited = {entrance}
    
    while queue:
        (y, x), path = queue.popleft()
        
        if (y, x) == exit_pos:
            return path, None # 경로 찾음
        
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            ny, nx = y + dy, x + dx
            
            if (0 <= ny < height and 0 <= nx < width and
                dungeon[ny, nx] == 1 and (ny, nx) not in visited):
                
                # 이동 가능한 높이 차이인지 확인
                if abs(height_map[ny, nx] - height_map[y, x]) <= max_height_diff:
                    visited.add((ny, nx))
                    new_path = list(path)
                    new_path.append((ny, nx))
                    queue.append(((ny, nx), new_path))

    # 경로를 찾지 못한 경우, 길을 막는 지점들을 찾음
    problematic_points = []
    for r, c in visited:
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if (0 <= nr < height and 0 <= nc < width and
                dungeon[nr, nc] == 1 and (nr, nc) not in visited):

                diff = abs(height_map[nr, nc] - height_map[r, c])
                if diff > max_height_diff:
                    problematic_points.append(((r, c), (nr, nc), diff))
    
    return None, problematic_points

def adjust_heights_for_path(height_map, problematic_points, max_height_diff=3):
    """경로가 막힌 지점의 높이를 조정하여 길을 만듭니다."""
    print(f"경로를 막는 {len(problematic_points)}개 지점의 높이를 조정합니다...")
    for (y1, x1), (y2, x2), diff in problematic_points:
        h1, h2 = height_map[y1, x1], height_map[y2, x2]
        adjustment = (diff - max_height_diff + 1) // 2
        
        if h1 < h2:
            height_map[y1, x1] = min(h1 + adjustment, h2)
            height_map[y2, x2] = max(1, h2 - adjustment)
        else:
            height_map[y2, x2] = min(h2 + adjustment, h1)
            height_map[y1, x1] = max(1, h1 - adjustment)
    return height_map

def ensure_path_exists(dungeon, height_map, entrance, exit_pos, max_attempts=5, max_height_diff=3):
    """최대 `max_attempts`번 시도하여 입/출구 경로를 보장합니다."""
    for attempt in range(max_attempts):
        print(f"경로 확인 시도 #{attempt + 1}...")
        path, problematic_points = find_path_bfs(dungeon, height_map, entrance, exit_pos, max_height_diff)
        
        if path:
            print(f"경로 발견! (길이: {len(path)})")
            return height_map, path
        
        if problematic_points:
            height_map = adjust_heights_for_path(height_map, problematic_points, max_height_diff)
        else:
            print("경로 및 조정 지점 없음. 중단합니다.")
            break
    
    print("경로 보장에 실패했습니다.")
    return height_map, None

# --- 메인 실행 로직 ---

if __name__ == "__main__":
    # 1. 던전 생성
    width, height = 60, 50
    dungeon, rooms = generate_dungeon(width, height, room_count=6, min_room_distance=3)
    height_map = generate_height_map(dungeon, rooms, max_height=12)

    # 2. 입/출구 선택 및 경로 보장
    entrance, exit_pos = select_entrance_exit(dungeon, rooms)
    print(f"입구: {entrance}, 출구: {exit_pos}")
    height_map, path = ensure_path_exists(dungeon, height_map, entrance, exit_pos)

    # 3. 쿼터뷰 시각화
    tile_width, tile_height = 1.5, 0.75
    height_scale = 0.5
    fig, ax = plt.subplots(figsize=(16, 12), dpi=100)
    ax.set_aspect('equal')
    ax.axis('off')

    # 바닥면 렌더링
    floor_poly = Polygon([
        (-width * tile_width/2, height * tile_height/2), (0, 0),
        (width * tile_width/2, height * tile_height/2), (0, height * tile_height)
    ], closed=True, alpha=0.2, facecolor='lightgray', edgecolor='gray')
    ax.add_patch(floor_poly)

    # 높이에 따른 커스텀 컬러맵
    colors = [(0.2, 0.5, 0.7), (0.3, 0.7, 0.3), (0.7, 0.8, 0.2), (0.8, 0.4, 0.2)]
    cmap = LinearSegmentedColormap.from_list('custom_terrain', colors, N=256)

    # 렌더링할 타일 정보 수집 및 정렬
    tiles_to_draw = []
    for y in range(height):
        for x in range(width):
            if dungeon[y, x] == 1:
                h = height_map[y, x]
                iso_x = (x - y) * tile_width / 2
                iso_y = (x + y) * tile_height / 2
                tiles_to_draw.append({'x': x, 'y': y, 'h': h, 'iso_x': iso_x, 'iso_y': iso_y})
    
    # 렌더링 순서 정렬 (y+x, 높이 기준)
    tiles_to_draw.sort(key=lambda t: (t['y'] + t['x'], t['h']))
    path_set = set(path) if path else set()

    # 타일 렌더링
    for tile in tiles_to_draw:
        x, y, h = tile['x'], tile['y'], tile['h']
        iso_x, iso_y = tile['iso_x'], tile['iso_y']

        normalized_height = h / max(1, height_map.max())
        base_color = cmap(normalized_height)
        
        top_y_offset = iso_y - h * height_scale
        top_coord = (iso_x, top_y_offset)
        right_coord = (iso_x + tile_width/2, top_y_offset + tile_height/2)
        bottom_coord = (iso_x, top_y_offset + tile_height)
        left_coord = (iso_x - tile_width/2, top_y_offset + tile_height/2)

        # 타일 측면 렌더링
        left_side_color = tuple(c*0.4 for c in base_color[:3]) + (base_color[3],)
        right_side_color = tuple(c*0.6 for c in base_color[:3]) + (base_color[3],)

        left_poly = Polygon([left_coord, (left_coord[0], iso_y + tile_height/2), (iso_x, iso_y + tile_height), bottom_coord], facecolor=left_side_color, edgecolor='white', linewidth=0.5)
        ax.add_patch(left_poly)
        right_poly = Polygon([bottom_coord, (iso_x, iso_y + tile_height), (right_coord[0], iso_y + tile_height/2), right_coord], facecolor=right_side_color, edgecolor='lightgray', linewidth=0.5)
        ax.add_patch(right_poly)

        # 타일 윗면 렌더링 (경로, 입/출구에 따라 색상 변경)
        if (y, x) == entrance:
            face_color, edge_color, lw = 'green', 'black', 1.5
        elif (y, x) == exit_pos:
            face_color, edge_color, lw = 'red', 'black', 1.5
        elif (y, x) in path_set:
            face_color, edge_color, lw = 'yellow', 'black', 0.7
        else:
            face_color, edge_color, lw = base_color, 'black', 0.5

        top_poly = Polygon([top_coord, right_coord, bottom_coord, left_coord], facecolor=face_color, edgecolor=edge_color, linewidth=lw)
        ax.add_patch(top_poly)

    ax.autoscale_view()
    ax.set_title('쿼터뷰 던전 맵 (초기 버전)', fontsize=16, pad=20)

    plt.tight_layout()
    plt.savefig('dungeon_map_v3.png', dpi=120, bbox_inches='tight')
    plt.show()