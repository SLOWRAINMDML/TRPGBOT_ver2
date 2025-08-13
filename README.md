# TRPG AI Dungeon Master (ver 2.0)

TRPG(Tabletop Role-Playing Game)를 위한 AI 기반 게임 마스터(GM) 및 플레이어 봇 프로젝트입니다. 이 시스템은 동적으로 시나리오를 생성하고, 생성된 시나리오를 바탕으로 게임을 진행하며, 각 플레이어의 행동에 따라 유연하게 반응하는 것을 목표로 합니다.

주요 기술 스택으로는 `python-telegram-bot`, `google-generativeai` (Gemini), 그리고 RAG(Retrieval-Augmented Generation)를 위한 `supabase` 및 `faiss`가 사용됩니다.

## ✨ 주요 기능

- **🤖 동적 시나리오 생성**: 사용자가 원하는 테마를 입력하면, AI가 개요, 배경, 주요 갈등, NPC, 에피소드 등으로 구성된 완전한 TRPG 시나리오를 동적으로 생성합니다.
- **🧠 RAG 기반 기억 및 응답**: 생성된 시나리오와 캐릭터 정보를 Vector DB에 저장하여, 대화의 맥락과 배경 스토리를 '기억'하고 일관성 있는 응답을 생성합니다.
- **👤 멀티 에이전트 시뮬레이션**: GM 역할을 하는 마스터 봇과 개별 플레이어 역할을 하는 플레이어 봇들의 상호작용을 시뮬레이션할 수 있습니다 (`multi_bot_test.py`).
- **🗺️ 절차적 던전 생성**: `randommap` 디렉토리의 스크립트를 통해 쿼터뷰 스타일의 2.5D 랜덤 던전 맵을 생성하고, 이미지와 텍스트 데이터로 출력합니다.
- **💬 텔레그램 기반 플레이**: 텔레그램 봇을 통해 사용자와 직접 상호작용하며 게임을 진행합니다.

## ⚙️ 아키텍처 개요

이 프로젝트는 여러 모듈이 유기적으로 상호작용하여 동작합니다. 전체적인 데이터 및 제어 흐름은 다음과 같습니다.

```mermaid
graph TD
    subgraph "입력 계층 (Telegram)"
        A[사용자 입력] --> B(telegram_handlers.py);
    end

    subgraph "처리 계층 (Core Logic)"
        B --명령어 처리--> C{message_processor.py};
        C --"LLM 요청"--> D[trpgbot_ragmd_sentencetr.py];
        C --"세션/상태 관리"--> E[Managers];
    end

    subgraph "지능 계층 (AI & RAG)"
        D --"LLM API 호출"--> F[Google Gemini API];
        D --"Vector DB 검색"--> G[Supabase / FAISS];
    end

    subgraph "데이터 및 상태 관리"
        E --> H(session_manager.py);
        E --> I(character_manager.py);
        E --> J(scenario_manager.py);
        E --> K(npc_manager.py);

        I --> L[캐릭터 데이터 (JSON)];
        J --> M[시나리오 데이터 (JSON)];
        K --> N[NPC 데이터 (JSON)];
    end

    F --> D;
    G --> D;
    D --> C;
    E --> C;
    C --> B;
```

## 📚 모듈 설명

프로젝트의 각 주요 파일은 다음과 같은 역할을 담당합니다. (자세한 내용은 각 파일의 한글 주석을 참고하세요.)

| 파일명 | 설명 |
| :--- | :--- |
| `main.py` | 마스터 봇(GM)을 실행하는 메인 스크립트입니다. 텔레그램 핸들러를 초기화하고 봇을 시작합니다. |
| `telegram_handlers.py` | 사용자의 텔레그램 명령어 (`/start`, `/create`, `/status` 등)를 받아 처리하고 적절한 함수를 호출합니다. |
| `message_processor.py` | 사용자의 일반 메시지를 받아 현재 세션 상태에 따라 어떤 작업을 수행할지 결정하는 핵심 컨트롤러입니다. |
| `trpgbot_ragmd_sentencetr.py` | RAG(검색 증강 생성)를 담당하는 모듈입니다. Vector DB에서 관련 정보를 검색하고, 이를 바탕으로 LLM 프롬프트를 구성하여 답변을 생성합니다. |
| `character_manager.py` | 플레이어 캐릭터의 생성, 조회, 수정 등 캐릭터 시트와 관련된 모든 데이터를 관리합니다. |
| `scenario_manager.py` | TRPG 시나리오(개요, 에피소드, NPC 등)의 생성 및 진행 상태를 관리합니다. |
| `session_manager.py` | 사용자의 현재 대화 상태(예: '캐릭터 생성 중', '모험 진행 중')를 추적하고 관리합니다. |
| `npc_manager.py` | 시나리오에 등장하는 NPC들의 정보를 생성하고 관리합니다. |
| `config.py` | 프로젝트 전반에서 사용되는 상수, 템플릿, API 키 설정 등을 포함합니다. |
| `multi_bot_test.py` | 마스터 봇과 여러 플레이어 봇 간의 상호작용을 테스트하는 시뮬레이션 스크립트입니다. |
| `player_bot*.py` | 개별 플레이어 역할을 수행하는 에이전트 봇의 구현 예시입니다. |
| `randommap/map8.py` | 절차적 생성 기술을 사용하여 2.5D 던전 맵을 생성하고, 이미지 및 JSON 데이터로 출력합니다. |
| `FLOWISE_MIGRATION.md` | 이 프로젝트의 아키텍처를 로우코드 플랫폼인 **Flowise**로 재구축하기 위한 상세 가이드입니다. |


## 🚀 설치 및 실행

### 1. 환경 설정

프로젝트 루트 디렉토리에 `.env` 파일을 생성하고, 아래 내용을 참고하여 API 키와 토큰을 입력하세요. (`.env_sample1` 파일을 복사하여 사용)

```
# Telegram Bot Token from BotFather
BOT_TOKEN="텔레그램_마스터_봇_토큰"
PLAYER1_BOT_TOKEN="플레이어1_봇_토큰"
PLAYER2_BOT_TOKEN="플레이어2_봇_토큰"
PLAYER3_BOT_TOKEN="플레이어3_봇_토큰"

# Google AI (Gemini) API Key
GEMINI_API_KEY="구글_AI_스튜디오에서_발급받은_API_키"

# Supabase (Vector DB)
SUPABASE_URL="Supabase_프로젝트_URL"
SUPABASE_KEY="Supabase_프로젝트_KEY"

# Test Chat ID
MASTER_CHAT_ID="마스터봇과_플레이어봇들이_대화할_텔레그램_채팅방_ID"
TEST_CHAT_ID="테스트용_텔레그램_채팅방_ID"
```

### 2. 종속성 설치

이 프로젝트는 `requirements.txt` 파일을 포함하고 있지 않습니다. 아래 명령어를 사용하여 주요 라이브러리를 설치하세요.

```bash
pip install python-telegram-bot psutil numpy matplotlib python-dotenv google-generativeai supabase sentence-transformers faiss-cpu
```
> **참고**: `torch` 라이브러리는 `sentence-transformers` 설치 시 자동으로 설치됩니다. 만약 GPU 환경이라면 `faiss-gpu`와 `torch`의 GPU 버전을 설치하여 성능을 향상시킬 수 있습니다.

### 3. 실행 방법

#### 마스터 봇 (GM) 실행

게임 마스터 역할을 수행하는 메인 봇을 실행합니다.
```bash
python main.py
```

#### 플레이어 봇 실행

각 플레이어는 자신만의 봇을 실행할 수 있습니다. 별도의 터미널에서 각각 실행하세요.
```bash
python player_bot1.py
python player_bot2.py
python player_bot3.py
```

#### 멀티봇 상호작용 테스트

코드를 수정하지 않고 봇들의 전체 상호작용을 테스트하려면 아래 스크립트를 실행하세요.
```bash
python multi_bot_test.py
```

## 🌐 Flowise로 재구축하기

이 Python 프로젝트의 복잡한 로직을 시각적인 로우코드 플랫폼인 **Flowise**에서 재구성하는 방법에 대한 상세 가이드를 별도로 작성했습니다.

- **[자세한 내용 보기: FLOWISE_MIGRATION.md](./FLOWISE_MIGRATION.md)**

이 가이드는 현재 코드의 각 모듈을 Flowise의 어떤 노드와 기능으로 대체할 수 있는지, 그리고 전체적인 아키텍처를 어떻게 설계해야 하는지에 대한 청사진을 제공합니다.
