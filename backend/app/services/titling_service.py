import asyncio
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings
from app.services.conversation_service import rename_conversation, get_conversation
from app.prompts import get_titling_prompt

titling_model = ChatGoogleGenerativeAI(
    model=settings.GEMINI_MODEL,
    temperature=0.2,
    api_key=settings.GOOGLE_API_KEY
)

async def generate_and_save_title(conv_id: str, user_prompt: str, assistant_reply: str) -> str:
    """
    Generates a concise 3-to-5 word title for a conversation based on the initial exchange.
    Updates the database record if the conversation is still titled 'New Thread'.
    """
    conv = await get_conversation(conv_id)
    if not conv:
        return "New Thread"
    
    # Only auto-title if it's currently a default title
    if conv.title and conv.title != "New Thread":
        return conv.title

    prompt = get_titling_prompt(
        user_prompt=user_prompt,
        assistant_reply=assistant_reply
    )

    try:
        response = await titling_model.ainvoke([HumanMessage(content=prompt)])
        raw_text = ""
        if isinstance(response.content, str):
            raw_text = response.content
        elif isinstance(response.content, list):
            raw_text = "".join(
                [p.get("text", "") if isinstance(p, dict) else str(p) for p in response.content]
            )
        raw_title = raw_text.strip().strip('"').strip("'")
        
        # Clean title to 60 chars max
        clean_title = raw_title[:60] if raw_title else (user_prompt[:32] + "...")
        await rename_conversation(conv_id, clean_title)
        return clean_title
    except Exception as e:
        print(f"Auto-titling failed for {conv_id}: {e}")
        fallback_title = user_prompt[:32] + ("..." if len(user_prompt) > 32 else "")
        await rename_conversation(conv_id, fallback_title)
        return fallback_title
