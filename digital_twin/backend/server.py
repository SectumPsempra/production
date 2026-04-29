from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
import os
from dotenv import load_dotenv
from typing import Optional, List, Dict
import json
import uuid
from datetime import datetime
from context import prompt

# Load environment variables
load_dotenv()

app = FastAPI()

# Configure CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# OpenRouter client (uses the OpenAI-compatible API)
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)
MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-haiku")

# Memory storage configuration
USE_GCS = os.getenv("USE_GCS", "false").lower() == "true"
GCS_BUCKET = os.getenv("GCS_BUCKET", "")
MEMORY_DIR = os.getenv("MEMORY_DIR", "../memory")

# Initialize GCS client if needed (uses Application Default Credentials in Cloud Run)
if USE_GCS:
    from google.cloud import storage as gcs_lib
    gcs_client = gcs_lib.Client()


# Request/Response models
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str


# Memory management functions
def get_memory_key(session_id: str) -> str:
    return f"{session_id}.json"


def load_conversation(session_id: str) -> List[Dict]:
    """Load conversation history from storage"""
    if USE_GCS:
        try:
            bucket = gcs_client.bucket(GCS_BUCKET)
            blob = bucket.blob(get_memory_key(session_id))
            if blob.exists():
                return json.loads(blob.download_as_text())
            return []
        except Exception as e:
            print(f"GCS load error: {e}")
            return []
    else:
        file_path = os.path.join(MEMORY_DIR, get_memory_key(session_id))
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                return json.load(f)
        return []


def save_conversation(session_id: str, messages: List[Dict]):
    """Save conversation history to storage"""
    if USE_GCS:
        bucket = gcs_client.bucket(GCS_BUCKET)
        blob = bucket.blob(get_memory_key(session_id))
        blob.upload_from_string(
            json.dumps(messages, indent=2),
            content_type="application/json",
        )
    else:
        os.makedirs(MEMORY_DIR, exist_ok=True)
        file_path = os.path.join(MEMORY_DIR, get_memory_key(session_id))
        with open(file_path, "w") as f:
            json.dump(messages, f, indent=2)


def call_openrouter(conversation: List[Dict], user_message: str) -> str:
    """Call OpenRouter with conversation history"""
    messages = [{"role": "system", "content": prompt()}]

    # Add conversation history (last 50 messages for context window)
    for msg in conversation[-50:]:
        messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append({"role": "user", "content": user_message})

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_tokens=2000,
        temperature=0.7,
    )
    return response.choices[0].message.content


@app.get("/")
async def root():
    return {
        "message": "AI Digital Twin API (Powered by OpenRouter)",
        "memory_enabled": True,
        "storage": "GCS" if USE_GCS else "local",
        "ai_model": MODEL,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "use_gcs": USE_GCS,
        "model": MODEL,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        session_id = request.session_id or str(uuid.uuid4())
        conversation = load_conversation(session_id)

        assistant_response = call_openrouter(conversation, request.message)

        conversation.append(
            {"role": "user", "content": request.message, "timestamp": datetime.now().isoformat()}
        )
        conversation.append(
            {
                "role": "assistant",
                "content": assistant_response,
                "timestamp": datetime.now().isoformat(),
            }
        )

        save_conversation(session_id, conversation)

        return ChatResponse(response=assistant_response, session_id=session_id)

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in chat endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/conversation/{session_id}")
async def get_conversation(session_id: str):
    """Retrieve conversation history"""
    try:
        conversation = load_conversation(session_id)
        return {"session_id": session_id, "messages": conversation}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
