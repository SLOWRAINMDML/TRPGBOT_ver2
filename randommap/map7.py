"""
map7.py

이 스크립트는 map6.py에서 더 나아가, 지형 특성 생성 로직을 더욱 세분화하고
시각화 렌더링 순서를 개선한 버전입니다. 최종 버전인 map8.py로 가기 전의
마지막 개발 단계에 해당합니다.

주요 개선점 (map6 대비):
1.  **함정(Trap) 확률 세분화**:
    - `trap_prob_base`: 방의 가장자리나 일반적인 통로에 적용되는 기본 함정 확률.
    - `trap_prob_corridor_center`: 상대적으로 안전해야 할 복도 중앙 부분에 적용되는
      더 낮은 함정 확률. 이를 통해 플레이어가 좁고 외진 길을 지날 때 더 큰 긴장감을
      느끼도록 유도합니다.
2.  **가장자리(Edge) 감지 개선**: 타일이 벽에 인접해 있는지 판단하는 로직을
    대각선 방향까지 포함하도록 개선하여, 특성(함정, 비밀 힌트 등)이 더 적절한
    위치에 배치되도록 했습니다.
3.  **시각화 렌더링 순서 개선**: 타일을 그리는 순서를 `(y + x, h)` 기준으로 정렬하여
    아이소메트릭 뷰에서 타일들이 더 자연스럽게 겹쳐 보이도록 수정했습니다.
    (높은 타일이 낮은 타일을 가리는 효과 개선)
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
FEATURE_TREASURE = 8

# --- 던전 생성 및 복도 연결 함수 (map6와 동일) ---
def generate_dungeon(width, height, **kwargs):
    # 이 부분의 코드는 이전 버전과 거의 동일합니다.
    dungeon = np.zeros((height, width), dtype=int)
    rooms = []
    for _ in range(200):
        if len(rooms) >= kwargs.get('room_count', 8): break
        w, h = np.random.randint(kwargs.get('room_min', 8), kwargs.get('room_max', 15)), np.random.randint(kwargs.get('room_min', 8), kwargs.get('room_max', 15))
        x, y = np.random.randint(1, width - w - 1), np.random.randint(1, height - h - 1)
        if not any(not (x+w+kwargs.get('min_room_distance',4)<=rx or rx+rw+kwargs.get('min_room_distance',4)<=x or y+h+kwargs.get('min_room_distance',4)<=ry or ry+rh+kwargs.get('min_room_distance',4)<=y) for rx,ry,rw,rh in rooms):
            dungeon[y:y+h, x:x+w] = 1; rooms.append((x,y,w,h))
    if len(rooms) < 2: return dungeon, rooms, []

    room_centers = [(r[0]+r[2]//2, r[1]+r[3]//2) for r in rooms]
    edges = sorted([(abs(c1[0]-c2[0])+abs(c1[1]-c2[1]),i,j) for i,c1 in enumerate(room_centers) for j,c2 in enumerate(room_centers) if i<j])
    connected, corridors, mst_edges = {0}, [], []
    for _,i,j in edges:
        if len(connected) == len(rooms): break
        if (i in connected) ^ (j in connected):
            connected.add(i); connected.add(j); mst_edges.append((_,i,j))
            points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(kwargs.get('corridor_width_options',[1,2])))
            if points: corridors.append(points)
    remaining_edges = [e for e in edges if e not in mst_edges]
    np.random.shuffle(remaining_edges)
    for _,i,j in remaining_edges[:int(len(remaining_edges)*kwargs.get('extra_connection_prob',0.3))]:
        points = create_corridor(dungeon, room_centers[i], room_centers[j], np.random.choice(kwargs.get('corridor_width_options',[1,2])))
        if points: corridors.append(points)
    return dungeon, rooms, corridors

def create_corridor(dungeon, p1, p2, width):
    # ... (로직 생략)
    points=[]; x1,y1=p1; x2,y2=p2; h,w=dungeon.shape
    for cy in range(min(y1,y2), max(y1,y2)+1):
        for offset in range(width):
            if 0<=x1+offset<w: dungeon[cy,x1+offset]=1; points.append((cy,x1+offset))
    for cx in range(min(x1,x2), max(x1,x2)+1):
        for offset in range(width):
            if 0<=y2+offset<h: dungeon[y2+offset,cx]=1; points.append((y2+offset,cx))
    return list(set(points))

# --- 높이 및 지형 특성 생성 함수 ---
def generate_height_map(dungeon, rooms, corridors, smoothness=3, max_height=15, 
                        corridor_height_range=(1, 4), obstacle_prob=0.05, obstacle_height_range=(1, 3),
                        trap_prob_base = 0.015, trap_prob_corridor_center=0.005,
                        secret_hint_prob = 0.1, treasure_prob = 0.015):
    """지형 특성 생성 로직, 특히 함정 확률을 세분화하여 적용합니다."""
    height, width = dungeon.shape
    noise = np.random.rand(height, width)
    for _ in range(smoothness): noise = (noise + np.roll(noise, 1, axis=0) + np.roll(noise, -1, axis=0) + np.roll(noise, 1, axis=1) + np.roll(noise, -1, axis=1)) / 5
    height_map = (noise * max_height).astype(int) * (dungeon == 1)
    feature_map = np.zeros_like(dungeon, dtype=int)

    # 1. 방/복도 높이 및 기본 특성 설정
    # ... (로직 생략)
    room_heights = np.random.randint(1,max_height+1,size=len(rooms))
    for i,(x,y,w,h) in enumerate(rooms):
        for ry in range(y,y+h):
            for rx in range(x,x+w):
                if dungeon[ry,rx]==1: height_map[ry,rx]=max(1,room_heights[i]+np.random.randint(-1,2))
    all_corridor_points = set(itertools.chain.from_iterable(corridors))
    for r,c in all_corridor_points:
        if not any(rx<c<rx+rw-1 and ry<r<ry+rh-1 for rx,ry,rw,rh in rooms):
            height_map[r,c]=max(height_map[r,c],np.random.randint(*corridor_height_range))
            if np.random.rand()<obstacle_prob and all(dungeon[r+dr,c+dc] for dr,dc in [(-1,0),(1,0),(0,-1),(0,1)]):
                height_map[r,c]+=np.random.randint(*obstacle_height_range); feature_map[r,c]=FEATURE_OBSTACLE
            elif feature_map[r,c]==FEATURE_NONE and (r+1<height and (dungeon[r+1,c]==0 or height_map[r,c]-height_map[r+1,c]>5)):
                feature_map[r,c]=FEATURE_BRIDGE

    # 2. 보물, 함정, 비밀 힌트 배치
    for y, x in np.argwhere(dungeon == 1):
        if feature_map[y, x] != FEATURE_NONE: continue

        # 보물 배치 (방 내부)
        is_in_room_interior = any(rx<x<rx+rw-1 and ry<y<ry+rh-1 for rx,ry,rw,rh in rooms)
        if is_in_room_interior and np.random.rand() < treasure_prob:
            feature_map[y, x] = FEATURE_TREASURE
            continue

        # 함정/비밀 힌트 배치
        live_neighbors = sum(dungeon[y+dy, x+dx] for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)] if 0<=y+dy<height and 0<=x+dx<width)
        is_on_edge = any(dungeon[y+dy, x+dx]==0 for dy,dx in itertools.product([-1,0,1],repeat=2) if 0<=y+dy<height and 0<=x+dx<width)

        if live_neighbors == 1: # 막다른 길
             if np.random.rand() < secret_hint_prob: feature_map[y, x] = FEATURE_SECRET_HINT
        elif live_neighbors >= 2: # 통로 또는 방 가장자리
            # 복도 중앙(이웃 2, 벽X)은 낮은 함정 확률, 그 외는 기본 확률 적용
            current_trap_prob = trap_prob_corridor_center if live_neighbors == 2 and not is_on_edge else trap_prob_base
            if np.random.rand() < current_trap_prob: feature_map[y, x] = FEATURE_TRAP

    return np.maximum(height_map, 1) * (dungeon == 1), feature_map

# --- 입/출구 및 경로 관련 함수 (map6와 동일) ---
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

from map6 import ensure_path_exists

# --- 메인 실행 로직 ---
if __name__ == "__main__":
    # 1. 던전 생성
    # ... (파라미터 설정 및 함수 호출)
    dungeon, rooms, corridors = generate_dungeon(70, 60, room_count=7)
    height_map, feature_map = generate_height_map(dungeon, rooms, corridors, trap_prob_base=0.015, trap_prob_corridor_center=0.005, treasure_prob=0.02)
    entrance, exit_coords = select_entrance_exit(dungeon, rooms, height_map, feature_map)
    height_map, feature_map, path = ensure_path_exists(dungeon, height_map, feature_map, entrance, exit_coords)
    if not path: exit("경로 생성 실패")

    # 2. 시각화
    fig, ax = plt.subplots(figsize=(24, 20), dpi=150)
    ax.set_aspect('equal'); ax.axis('off')
    # ... (시각화 코드 생략, map6와 유사)
    ax.add_patch(Polygon([(-35*1.5, 30*0.75), (0,0), (35*1.5, 30*0.75), (0, 60*0.75)], facecolor='#404040', alpha=0.15))
    cmap = LinearSegmentedColormap.from_list('custom', ['#2c3e50', '#3498db', '#1abc9c', '#f1c40f', '#e67e22', '#e74c3c'])
    tiles = [{'x':x,'y':y,'h':height_map[y,x],'f':feature_map[y,x],'iso_x':(x-y)*0.75,'iso_y':(x+y)*0.375} for y,x in np.argwhere(dungeon==1)]
    tiles.sort(key=lambda t: (t['y']+t['x'], t['h'])) # 렌더링 순서 개선
    
    for tile in tiles:
        h,f,iso_x,iso_y = tile['h'],tile['f'],tile['iso_x'],tile['iso_y']
        top_y = iso_y - h*0.4
        coords = [(iso_x,top_y),(iso_x+0.75,top_y+0.375),(iso_x,top_y+0.75),(iso_x-0.75,top_y+0.375)]
        color = cmap(h/max(1,height_map.max()))
        if h>0:
            ax.add_patch(Polygon([coords[3],(coords[3][0],iso_y+0.375),(iso_x,iso_y+0.75),coords[2]],facecolor=tuple(c*0.5 for c in color[:3])))
            ax.add_patch(Polygon([coords[2],(iso_x,iso_y+0.75),(coords[1][0],iso_y+0.375),coords[1]],facecolor=tuple(c*0.7 for c in color[:3])))
        face_color,edge_color,lw,text,text_color = color,'black',0.5,None,'white'
        if f==FEATURE_BRIDGE: face_color,text,text_color='#D2B48C','B','black'
        elif f==FEATURE_ENTRANCE: face_color,text,text_color='lime','E','black'
        elif f==FEATURE_EXIT: face_color,text,text_color='red','X','black'
        elif f==FEATURE_PATH: face_color='yellow'
        elif f==FEATURE_TRAP: edge_color,text,text_color='red','T','red'
        elif f==FEATURE_SECRET_HINT: edge_color,text,text_color='blue','?','blue'
        elif f==FEATURE_OBSTACLE: edge_color,text,text_color='gray','O','dimgray'
        elif f==FEATURE_TREASURE: face_color,text,text_color='gold','$','black'
        ax.add_patch(Polygon(coords,facecolor=face_color,edgecolor=edge_color,linewidth=lw))
        if f==FEATURE_EXIT: ax.add_patch(Polygon(coords,facecolor='none',edgecolor='yellow',linewidth=2.5))
        if text: ax.text(iso_x,top_y+0.375,text,ha='center',va='center',fontsize=7,color=text_color,weight='bold',bbox=dict(boxstyle='circle,pad=0.1',fc='white',alpha=0.7))
    
    ax.set_title('쿼터뷰 던전 맵 v7 (함정 빈도/렌더링 개선)', fontsize=18, pad=25)
    plt.tight_layout()
    plt.savefig('dungeon_map_v7.png', dpi=150)
    plt.show()