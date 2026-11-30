from fastapi import APIRouter, HTTPException , Query , Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.db	import	DbSession
from app.deps import	CurrentUser
from app.models	import	Conversation,	User
from app.schemas import	ConversationCreate,	ConversationDetail,	ConversationOut
import logging 
import time

from fastapi import Request
from app.config import settings
from app.llm import generate
from app.models import ChatMessage
from app.schemas import Message,SendMessage,SendResponse,Usage

log = logging.getLogger("gateway.conversations")
router = APIRouter(prefix="/conversations", tags=["conversations"])

async def get_owned_conversation(db, conversation_id: int , user:User , with_messages:bool = False):
    stmt =select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user.id,
    )
    if with_messages:
        stmt = stmt.options(selectinload(Conversation.messages))
    conversation = await db.scalar(stmt)
    if conversation is None:
        raise HTTPException(status_code=404 , detail="Conversation not found")
    return conversation

@router.post("" , response_model=ConversationOut, status_code=201)
async def create_conversation(data: ConversationCreate , user: CurrentUser, db : DbSession):
    conversation = Conversation(user_id = user.id , title=data.title)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation

@router.get("", response_model=list[ConversationOut])
async	def	list_conversations(
    user:	CurrentUser,
    db:	DbSession,
    limit:	int	=	Query(20,	ge=1,	le=100),
    offset:	int	=	Query(0,	ge=0),
):
    stmt	=	(
        select(Conversation)
        .where(Conversation.user_id	==	user.id)
        .order_by(Conversation.id.desc())
        .limit(limit)
        .offset(offset)
    )
    rows	=	await	db.scalars(stmt)
    return	rows.all()

@router.get("/{conversation_id}",	response_model=ConversationDetail)
async	def	read_conversation(conversation_id:	int,	user:	CurrentUser,	db:	DbSession):
	return	await	get_owned_conversation(db,	conversation_id,	user,	with_messages=True)

@router.delete("/{conversation_id}",	status_code=204)
async	def	delete_conversation(conversation_id:	int,	user:	CurrentUser,	db:	DbSession):
    conversation	=	await	get_owned_conversation(db,	conversation_id,	user,	with_messages=True)
    await	db.delete(conversation)
    await	db.commit()
    return	Response(status_code=204)	


def built_history(stored, new_text: str): # sends conversation to gemini
     recent = stored[-settings.max_history_messages:]
     if recent and recent[0].role == "assistant":
          recent = recent[1:]
     history = [Message(role=m.role , text=m.text) for m in recent]
     history.append(Message(role="user",text=new_text))
     return history

@router.post("/{conversation_id}/messages", response_model=SendResponse)
async def send_message(
    conversation_id : int,
    data : SendMessage, 
    request : Request,
    user : CurrentUser,
    db : DbSession,
):
    conversation = await get_owned_conversation(db, conversation_id,user, with_messages=True)
    history = built_history(conversation.messages,data.text)

    start = time.perf_counter()
    reply, t_in ,t_out =await generate(history,data.system, data.temperature)
    ms = int((time.perf_counter()-start)*1000)

    if not conversation.messages and conversation.title == "New chat":
        conversation.title = data.text[:50]

    db.add_all([
        ChatMessage(conversation_id = conversation.id, role = "user", text = data.text),
        ChatMessage(
            conversation_id = conversation.id, role = "assistant", text=reply,
            input_tokens= t_in , output_tokens=t_out,
        ),
    ])
    await db.commit()

    log.info("message_saved",	extra={"extra_data":	{
        "request_id":	request.state.request_id,	"user_id":	user.id,
        "conversation_id":	conversation.id,
        "input_tokens":	t_in,	"output_tokens":	t_out,	"latency_ms":	ms,
    }})
    return	SendResponse(
        reply=reply,
        usage=Usage(input_tokens=t_in,	output_tokens=t_out,	total_tokens=t_in	+	t_out),
        latency_ms=ms,
	)