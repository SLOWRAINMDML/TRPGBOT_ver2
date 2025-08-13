"""
trpgbot_ragmd_sentencetr.py

이 파일은 봇의 AI 두뇌 역할을 담당하는 핵심 모듈입니다.
주요 기능은 다음과 같습니다:
1.  **RAG (Retrieval-Augmented Generation)**:
    -   지식 베이스(마크다운 파일)를 텍스트 조각(청크)으로 분할합니다.
    -   `SentenceTransformer` 모델을 사용하여 각 청크를 벡터(임베딩)로 변환합니다.
    -   이 벡터들을 `Supabase` 벡터 데이터베이스에 저장합니다.
    -   사용자 질문이 들어오면, 질문을 임베딩하여 DB에서 가장 유사한 내용의 청크들을 검색합니다.
2.  **LLM (Large Language Model) 연동**:
    -   `Google Gemini` 모델을 사용하여 사용자에게 응답할 텍스트를 생성합니다.
    -   RAG를 통해 검색된 내용을 문맥(context)으로 함께 제공하여, 지식 베이스에 근거한 정확한 답변을 생성합니다 (`generate_answer_with_rag`).
    -   필요에 따라 검색된 문맥 없이, 순수하게 LLM의 생성 능력만을 사용하기도 합니다 (`generate_answer_without_rag`).
"""

import os
import google.generativeai as genai
from supabase import create_client, Client
from langchain_text_splitters import RecursiveCharacterTextSplitter
from dotenv import load_dotenv
import traceback
from sentence_transformers import SentenceTransformer
import threading
import time

# --- 설정 (Configuration) ---

# .env 파일에서 환경 변수(API 키 등)를 로드합니다.
load_dotenv()

# Supabase 데이터베이스 연결 정보
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_KEY")
# Google AI API 키
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

# RAG에 사용될 Supabase 테이블 및 벡터 검색 함수의 이름
TABLE_NAME = "sentencetransformermdrules"
MATCH_FUNCTION_NAME = "match_sentencetransformermdrules_documents"

# 텍스트 임베딩에 사용할 Sentence Transformer 모델 이름
# 'all-mpnet-base-v2'는 768차원의 벡터를 생성하며, 범용적으로 성능이 우수합니다.
SENTENCE_TRANSFORMER_MODEL = "all-mpnet-base-v2"
# 텍스트 생성에 사용할 Google Gemini 모델 이름
GENERATION_MODEL = "gemini-2.5-flash"

# LLM 응답 생성 시 사용될 파라미터
LLM_TEMPERATURE = 1.3  # 창의성 조절 (높을수록 다양하고 창의적인 답변)
LLM_TOP_P = 0.8        # 답변의 다양성 조절
LLM_TOP_K = 40         # 답변 생성 시 고려할 단어 후보 수
LLM_MAX_TOKENS = 8192  # 생성할 답변의 최대 길이

# --- 초기화 (Initialization) ---
try:
    # Supabase 클라이언트 초기화
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    print("Supabase 클라이언트 초기화 성공")

    # Google AI 클라이언트 초기화
    genai.configure(api_key=GOOGLE_API_KEY)
    print(f"Google AI (LLM: {GENERATION_MODEL}) 클라이언트 초기화 성공")
    
    # Sentence Transformer 모델 로드 (시간이 다소 소요될 수 있음)
    sentence_model = SentenceTransformer(SENTENCE_TRANSFORMER_MODEL)
    print(f"Sentence Transformer 모델 ({SENTENCE_TRANSFORMER_MODEL}) 초기화 성공")

except Exception as e:
    print(f"초기화 중 심각한 오류 발생: {e}")
    print(traceback.format_exc())
    exit()

# --- RAG 데이터 처리 함수 ---

def read_markdown_file(md_path: str) -> str:
    """마크다운 파일에서 텍스트를 읽어옵니다."""
    try:
        with open(md_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"오류: RAG 지식 베이스 파일 '{md_path}'를 찾을 수 없습니다.")
        return ""
    except Exception as e:
        print(f"마크다운 파일 읽기 중 오류 발생: {e}")
        return ""

def split_text(text: str, chunk_size: int = 1500, chunk_overlap: int = 400) -> list[str]:
    """LangChain의 RecursiveCharacterTextSplitter를 사용하여 텍스트를 의미있는 단위의 청크로 분할합니다."""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
    )
    return [chunk for chunk in text_splitter.split_text(text) if chunk.strip()]

def get_embedding(text: str) -> list[float] | None:
    """주어진 텍스트를 Sentence Transformer 모델을 사용하여 임베딩 벡터로 변환합니다."""
    if not text or text.isspace(): return None
    try:
        return sentence_model.encode(text).tolist()
    except Exception as e:
        print(f"임베딩 생성 중 오류: {e}")
        return None

def store_chunks_in_supabase(chunks: list[str]):
    """분할된 텍스트 청크들을 임베딩하여 Supabase 데이터베이스에 저장합니다."""
    print(f"총 {len(chunks)}개의 청크를 Supabase '{TABLE_NAME}' 테이블에 저장합니다...")
    for chunk in chunks:
        embedding = get_embedding(chunk)
        if embedding:
            try:
                supabase.table(TABLE_NAME).insert({
                    "content": chunk,
                    "embedding": embedding
                }).execute()
            except Exception as e:
                print(f"청크 저장 중 오류 발생: {e}")
    print("청크 저장 완료.")

# --- RAG 및 LLM 호출 함수 ---

def find_similar_chunks(query: str, match_count: int = 3, match_threshold: float = 0.7) -> list[tuple[float, str]]:
    """
    사용자 질문을 임베딩하고, Supabase DB에서 벡터 검색을 통해 가장 유사한 텍스트 청크를 찾습니다.
    네트워크 지연을 대비하여 타임아웃(15초) 기능이 포함되어 있습니다.
    """
    try:
        query_embedding = get_embedding(query)
        if not query_embedding: return []

        search_result = {"response": None, "error": None, "completed": False}

        def search_worker():
            try:
                response = supabase.rpc(MATCH_FUNCTION_NAME, {
                    'query_embedding': query_embedding,
                    'match_threshold': match_threshold,
                    'match_count': match_count
                }).execute()
                search_result["response"] = response
            except Exception as e:
                search_result["error"] = e
            finally:
                search_result["completed"] = True

        search_thread = threading.Thread(target=search_worker)
        search_thread.start()
        search_thread.join(timeout=15) # 15초 타임아웃

        if not search_result["completed"]:
            print("Supabase 검색 타임아웃")
            return []
        if search_result["error"]:
            print(f"Supabase 검색 오류: {search_result['error']}")
            return []

        response = search_result["response"]
        if response and response.data:
            return [(item.get('similarity', 0.0), item['content']) for item in response.data]
        return []
            
    except Exception as e:
        print(f"유사성 검색 중 오류 발생: {e}")
        return []

def generate_answer_without_rag(query: str, session_type: str = "기타", character_context: str = "") -> str:
    """
    RAG(검색) 과정 없이, 제공된 문맥(세션 정보, 캐릭터 정보)과 LLM의 자체 지식만으로 답변을 생성합니다.
    주로 창의적인 내용 생성이 필요하거나 RAG 검색이 불필요한 경우에 사용됩니다.
    """
    try:
        # LLM에게 전달할 프롬프트를 구성합니다. 역할, 세션 정보, 캐릭터 정보, 사용자 질문 등을 포함합니다.
        prompt = f"""
당신은 텍스트 기반 TRPG(테이블톱 롤플레잉 게임)의 게임마스터입니다. 

## 세션 정보
현재 세션: {session_type}

## 캐릭터 정보
{character_context}

## 사용자 질문
"{query}"

## 지침
1. 게임마스터로서 적절한 어조와 스타일로 대답하세요.
2. TRPG의 일반적인 지식과 창의성을 바탕으로 답변하세요.
3. 상황에 맞는 흥미로운 스토리텔링과 몰입감 있는 설명을 제공하세요.

## 응답:
"""
        model = genai.GenerativeModel(GENERATION_MODEL)
        generation_config = genai.types.GenerationConfig(
            temperature=LLM_TEMPERATURE, top_p=LLM_TOP_P, top_k=LLM_TOP_K, max_output_tokens=LLM_MAX_TOKENS
        )
        response = model.generate_content(prompt, generation_config=generation_config)
        
        # LLM 응답의 유효성을 확인하고 안전하게 텍스트를 추출합니다.
        if response.candidates and response.candidates[0].content.parts:
            # 응답이 비정상적으로 종료된 경우(안전 필터, 길이 제한 등)를 처리합니다.
            if response.candidates[0].finish_reason != 1: # 1: 정상(STOP)
                print(f"⚠️ LLM 응답 비정상 종료: {response.candidates[0].finish_reason}")
                return "응답 생성 중 문제가 발생했습니다. 다른 방식으로 질문해주세요."
            return response.candidates[0].content.parts[0].text
        return response.text # 폴백
            
    except Exception as e:
        print(f"LLM 답변 생성(no-RAG) 중 오류: {e}")
        return "죄송합니다, 응답을 생성하는 중에 오류가 발생했습니다."

def generate_answer_with_rag(query: str, similar_chunks: list, session_type: str = "기타", character_context: str = "") -> str:
    """
    Supabase에서 검색된 유사 청크들을 문맥(context)으로 활용하여 LLM 답변을 생성합니다.
    이를 통해 지식 베이스에 있는 내용을 기반으로 정확하고 상세한 답변이 가능해집니다.
    """
    try:
        context = "\n\n".join([f"--- 관련 정보 {i+1} ---\n{text}" for i, (_, text) in enumerate(similar_chunks)])
        
        prompt = f"""
당신은 텍스트 기반 TRPG(테이블톱 롤플레잉 게임)의 게임마스터입니다. 

## 세션 정보
현재 세션: {session_type}

## 캐릭터 정보
{character_context}

## 데이터베이스 조회 결과 (관련 규칙 또는 정보)
{context}

## 사용자 질문
"{query}"

## 지침
1. 게임마스터로서 적절한 어조와 스타일로 대답하세요.
2. **데이터베이스 조회 결과를 최우선으로 참고**하여 사용자 질문에 답변하세요.
3. 데이터베이스에 없는 정보는 TRPG 맥락에 맞게 창의적으로 대답하세요.
4. 답변은 명확하고 간결하게 제공하세요.

## 응답:
"""
        model = genai.GenerativeModel(GENERATION_MODEL)
        generation_config = genai.types.GenerationConfig(
            temperature=LLM_TEMPERATURE, top_p=LLM_TOP_P, top_k=LLM_TOP_K, max_output_tokens=LLM_MAX_TOKENS
        )
        response = model.generate_content(prompt, generation_config=generation_config)
        
        if response.candidates and response.candidates[0].content.parts:
            if response.candidates[0].finish_reason != 1:
                print(f"⚠️ RAG LLM 응답 비정상 종료: {response.candidates[0].finish_reason}")
                return "응답 생성 중 문제가 발생했습니다. 다른 방식으로 질문해주세요."
            return response.candidates[0].content.parts[0].text
        return response.text
            
    except Exception as e:
        print(f"RAG 답변 생성 중 오류 발생: {e}")
        return "죄송합니다, 응답을 생성하는 중에 오류가 발생했습니다."

# --- 스크립트 직접 실행 시 동작 (RAG 데이터베이스 구축용) ---
if __name__ == "__main__":
    """
    이 스크립트를 직접 실행하면 `울타리 너머 - 또 다른 모험으로 RAG 소스 데이터.md` 파일을
    읽어 Supabase 데이터베이스에 RAG를 위한 데이터를 구축합니다.
    규칙이나 설정 파일이 변경되었을 때 한 번씩 실행해주면 됩니다.
    """
    md_file_path = "울타리 너머 - 또 다른 모험으로 RAG 소스 데이터.md"
    if os.path.exists(md_file_path):
        print("=== RAG 데이터베이스 구축 시작 ===")
        md_text = read_markdown_file(md_file_path)
        if md_text:
            text_chunks = split_text(md_text)
            if text_chunks:
                print(f"기존 '{TABLE_NAME}' 테이블 데이터 삭제 중...")
                try:
                    supabase.table(TABLE_NAME).delete().neq('id', 0).execute()
                    print("기존 데이터 삭제 완료.")
                except Exception as e:
                    print(f"데이터 삭제 중 오류: {e}")
                
                store_chunks_in_supabase(text_chunks)
        print("=== RAG 데이터베이스 구축 완료 ===")
    else:
        print(f"오류: RAG 소스 파일 '{md_file_path}'를 찾을 수 없습니다.")