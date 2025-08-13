# TRPG Bot을 Flowise로 재구축하기 위한 가이드

## 1. 개요

이 문서는 기존의 Python 기반 TRPG 봇을 Flowise 플랫폼에서 재구축(re-creation)하는 방법에 대한 아키텍처 가이드입니다.

Python 코드를 직접 마이그레이션하는 대신, Flowise의 시각적, 모듈식 접근 방식을 활용하여 봇의 핵심 기능을 다시 설계하고 구현하는 것을 목표로 합니다. Flowise는 LLM 기반 애플리케이션을 위한 로우코드/노코드 플랫폼으로, 복잡한 에이전트와 워크플로우를 시각적으로 구성할 수 있게 해줍니다.

### Flowise 사용의 이점

- **시각적 관리**: 전체 봇의 로직과 프롬프트를 한눈에 파악하고 수정하기 용이합니다.
- **빠른 프로토타이핑**: 코드 변경 없이 노드를 연결하고 프롬프트를 수정하며 빠르게 아이디어를 테스트할 수 있습니다.
- **확장성**: Flowise는 다양한 LLM, 데이터베이스, API와의 통합을 기본적으로 지원하여 기능 확장이 용이합니다.
- **상태 및 메모리 관리**: 채팅 기록, 버퍼 메모리 등 상태 관리를 위한 내장 기능을 제공합니다.

## 2. 제안 아키텍처 (Architecture)

TRPG 봇의 복잡한 상호작용을 Flowise에서 구현하기 위해, **"GM(게임 마스터) 에이전트"**와 **"플레이어 에이전트"**라는 두 가지 주요 흐름(Flow)을 중심으로 설계합니다.

- **GM 에이전트 (Agentflow)**: 게임의 전체 흐름을 관리하는 메인 에이전트입니다. 시나리오 진행, NPC 행동 결정, 플레이어 에이전트 호출 등의 역할을 수행합니다.
- **플레이어 에이전트 (Chatflow)**: 각 플레이어의 행동과 대사를 생성하는 에이전트입니다. 자신의 캐릭터 설정(성격, 배경 등)에 기반하여 응답합니다.

아래는 제안하는 전체 아키텍처 다이어그램입니다.

```mermaid
graph TD
    subgraph "외부 (Telegram)"
        User_Input[사용자 입력]
    end

    subgraph "Flowise Platform"
        subgraph "GM Agent (Agentflow)"
            A[LLM Chain: GM 역할]
            B{Router: 세션 관리}
            C[Tool: 플레이어 에이전트 호출]
            D[Tool: 시나리오/캐릭터 DB 조회]

            A --> B
            B --"시나리오 생성"--> D
            B --"게임 진행"--> C
            C --> Player_Agent
            D --> A
        end

        subgraph "Player Agent (Chatflow)"
            Player_Agent[LLM Chain: 캐릭터 연기]
            E[Prompt: 캐릭터 성격 주입]
            F[RAG Retriever]

            E --> Player_Agent
            F --> Player_Agent
        end

        subgraph "데이터 저장소"
            G[Vector Store: Supabase/Faiss]
            H[Database: 캐릭터/시나리오 정보]

            F --> G
            D --> H
        end
    end

    User_Input --> A
    Player_Agent --> User_Input
```

## 3. 핵심 모듈 매핑

기존 Python 프로젝트의 각 모듈은 Flowise의 다음과 같은 노드와 기능으로 매핑될 수 있습니다.

| Python 모듈 | Flowise 노드/기능 | 설명 |
| :--- | :--- | :--- |
| **LLM 호출** (`google-generativeai`) | **Chat Models** > `ChatGoogleGenerativeAI` | 봇의 핵심 지능을 담당하는 LLM을 연결합니다. |
| **RAG** (`trpgbot_ragmd_sentencetr.py`) | **Vector Stores** > `Supabase` / `Faiss`<br>**Retrievers** > `Vector Store Retriever`<br>**Chains** > `Retrieval QA Chain` | 캐릭터의 배경, 시나리오 정보 등을 Vector DB에 저장하고, 필요시 검색하여 LLM의 답변에 참고하도록 하는 RAG 파이프라인을 구성합니다. |
| **상태 관리** (`session_manager.py`, `character_manager.py`) | **Utilities** > `Get/Set Variable`<br>**Tools** > `Custom Tool`<br>**Databases** > `SQL Database Chain` | 간단한 세션 상태는 '변수' 노드로 관리하고, 복잡한 캐릭터 데이터 조회 및 수정은 '데이터베이스' 또는 '커스텀 툴'을 통해 처리합니다. |
| **에이전트 로직** (`message_processor.py`) | **Agentflow** + **Tools** | 전체적인 흐름은 Agentflow로 구성합니다. 각 기능(플레이어 호출, DB 조회)은 'Tool'로 만들어 Agent가 상황에 맞게 사용하도록 설계합니다. |
| **플레이어 봇** (`player_bot.py`) | 별도의 **Chatflow** | 각 플레이어 봇은 자신만의 캐릭터 프롬프트와 RAG를 가진 독립적인 Chatflow로 구성합니다. GM 에이전트는 이 Chatflow를 'Tool'로 호출합니다. |
| **시나리오 생성** (`scenario_manager.py`) | **Chains** > `LLM Chain` + **Prompts** | 시나리오의 각 단계(개요, 에피소드, NPC)를 별도의 LLM Chain으로 만들고, 이를 순차적으로 실행하여 전체 시나리오를 완성하는 워크플로우를 구성할 수 있습니다. |

## 4. 재구축 단계 (High-Level)

1.  **1단계: 데이터베이스 및 Vector Store 설정**
    - Flowise의 `Document Loaders`를 사용하여 기존 `characters`, `scenarios` 폴더의 JSON, TXT 파일들을 `Supabase` 또는 `Faiss` Vector Store에 업로드(Upsert)하는 Chatflow를 구성합니다.
    - 캐릭터의 스탯과 같은 정형 데이터는 별도의 SQL 데이터베이스에 저장하고, Flowise의 `SQL Database Chain`으로 연결할 준비를 합니다.

2.  **2단계: 플레이어 에이전트(Chatflow) 생성**
    - `Chat Prompt Template` 노드를 사용하여 `player_bot.py`의 `get_personality_prompt()`와 같이 캐릭터의 성격, 배경, 목표 등을 상세히 기술하는 프롬프트를 작성합니다.
    - `Vector Store Retriever`를 1단계에서 구축한 DB에 연결하여, 캐릭터가 자신의 배경 지식을 참고할 수 있도록 합니다.
    - `Conversational Retrieval QA Chain`을 사용하여 위 요소들을 `ChatGoogleGenerativeAI` 모델과 연결하여 플레이어 에이전트를 완성합니다.

3.  **3단계: GM 에이전트(Agentflow) 생성**
    - `Agentflow`를 새로 생성하고, GM의 역할을 정의하는 기본 프롬프트를 설정합니다.
    - **Tool 추가 (1):** 2단계에서 만든 '플레이어 에이전트' Chatflow를 `Chatflow Tool`로 추가합니다. 이를 통해 GM은 플레이어의 반응이 필요할 때 이 툴을 호출할 수 있습니다.
    - **Tool 추가 (2):** `SQL Database Chain` 또는 `Custom Tool`을 사용하여 시나리오 정보나 캐릭터 상태를 조회/수정하는 툴을 추가합니다.
    - **라우터(Router) 설정**: `If/Else` 노드나 'Multi-Prompt' 라우터를 사용하여 현재 게임의 세션(`session_type`)에 따라 다른 행동(시나리오 생성 vs 게임 진행)을 하도록 분기를 설정합니다.

4.  **4단계: 테스트 및 배포**
    - Flowise의 내장 채팅 인터페이스를 통해 GM 에이전트와 대화하며 전체 워크플로우가 의도대로 작동하는지 테스트합니다.
    - 테스트가 완료되면, Flowise의 API 엔드포인트를 사용하여 기존 `telegrambot.py`와 연결하거나, 임베디드 웹챗을 통해 외부에 공개할 수 있습니다.

## 5. 결론

이 가이드는 Python으로 구현된 복잡한 TRPG 봇을 Flowise의 시각적이고 모듈화된 환경으로 이전하는 청사진을 제공합니다. 이 접근 방식은 코드의 복잡성을 줄이고, 비개발자도 게임의 스토리나 캐릭터의 프롬프트를 쉽게 수정할 수 있게 하여 유지보수성과 확장성을 크게 향상시킬 수 있습니다.
