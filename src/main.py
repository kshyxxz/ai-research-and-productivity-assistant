import uuid
import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from chatbot import ChatBot
from config import API_VERSION
from schemas import ChatRequest, ChatResponse
from contextlib import asynccontextmanager
from database.mongodb import connect_mongodb
from database.chromadb import connect_chromadb
from chromadb.errors import ChromaError
from openai import APIConnectionError, APIError, APITimeoutError
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool 
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
	mongo_client, mongo_db = await connect_mongodb()

	if mongo_client is None or mongo_db is None:
		raise RuntimeError('MongoDB connection is not available')

	try:
		chroma_client, chroma_collection = connect_chromadb()
		if chroma_client is None or chroma_collection is None:
			raise RuntimeError('ChromaDB connection is not available')
	except Exception:
		await mongo_client.close()
		raise

	app.state.mongo_client = mongo_client
	app.state.mongo_db = mongo_db
	app.state.chroma_client = chroma_client
	app.state.chroma_collection = chroma_collection

	try:
		yield
	finally:
		await mongo_client.close()
		logger.info('Database connections closed')


app = FastAPI(
	title='Wexa API',
	description='AI Research and Productivity Assistant',
	version=API_VERSION,
	lifespan=lifespan
)

sessions: dict[str, ChatBot] = {}

@app.exception_handler(PyMongoError)
async def mongodb_error_handler(request: Request, exc: PyMongoError):
	logger.error(
		'MongoDB request failed for %s %s',
		request.method,
		request.url.path,
		exc_info=(type(exc), exc, exc.__traceback__)
	)
	return JSONResponse(
		status_code=503,
		content={'detail': 'Database service is temporarily unavailable.'}
	)

@app.exception_handler(ChromaError)
async def chromadb_error_handler(request: Request, exc: ChromaError):
	logger.error(
		'ChromaDB request failed for %s %s',
		request.method,
		request.url.path,
		exc_info=(type(exc), exc, exc.__traceback__)
	)
	return JSONResponse(
		status_code=503,
		content={'detail': 'Vector database service is temporarily unavailable.'}
	)

@app.exception_handler(APIError)
async def llm_error_handler(request: Request, exc: APIError):
	logger.exception('Language model request failed for %s %s', request.method, request.url.path)

	if isinstance(exc, APITimeoutError):
		status_code = 504
		detail = 'The language model provider timed out.'
	elif isinstance(exc, APIConnectionError) or getattr(exc, 'status_code', None) == 429:
		status_code = 503
		detail = 'The language model provider is temporarily unavailable.'
	else:
		status_code = 502
		detail = 'The language model provider returned an error.'

	return JSONResponse(status_code=status_code, content={'detail': detail})

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
	logger.error(
		'Unhandled request error for %s %s',
		request.method,
		request.url.path,
		exc_info=(type(exc), exc, exc.__traceback__)
	)
	return JSONResponse(
		status_code=500,
		content={'detail': 'An unexpected server error occurred.'}
	)

@app.get('/')
def home():
	return {'messsage': 'Welcome to Wexa API!'}

@app.get('/health')
def health_check():
	return {'status': 'healthy'}

@app.get('/health/databases')
async def database_health_check(request: Request):
	mongo_db = request.app.state.mongo_db
	chroma_collection = request.app.state.chroma_collection

	try:
		ping_result = await mongo_db.command("ping")
	except PyMongoError as e:
		raise HTTPException(
			status_code=503,
			detail={'mongodb': 'disconnected'}
		) from e

	if ping_result.get('ok') != 1:
		raise HTTPException(
			status_code=503,
			detail={'mongodb': 'disconnected'}
		)

	document_count = await run_in_threadpool(chroma_collection.count)

	return {
		'mongodb': 'connected',
		'chromadb': 'connected',
		'chroma_documents': document_count
	}

@app.post('/sessions')
async def create_sessions(request: Request):
	session_id = str(uuid.uuid4())
	current_time = datetime.now(timezone.utc)
	bot = ChatBot()

	await request.app.state.mongo_db.sessions.insert_one({
		'session_id': session_id,
		'title': f'Session {session_id}',
		'created_at': current_time,
		'updated_at': current_time
	})

	sessions[session_id] = bot
	
	return {'session_id': session_id}

@app.post('/chat', response_model=ChatResponse)
async def chat(request: ChatRequest, req: Request):
	if request.session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	bot = sessions[request.session_id]
	response = bot.bot(request.message)

	await req.app.state.mongo_db.conversations.insert_one({
		'session_id': request.session_id,
		'user_message': request.message,
		'assistant_response': response
	})

	await req.app.state.mongo_db.sessions.update_one(
		{'session_id': request.session_id},
		{'$set': {'updated_at': datetime.now(timezone.utc)}}
	)

	return ChatResponse(response=response)

@app.get('/sessions/{session_id}/history')
def get_history(session_id: str):
	if session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	return {
		'session_id': session_id,
		'history': sessions[session_id].get_history()
	}

@app.post('/sessions/{session_id}/reset')
async def reset_session(session_id: str, request: Request):
	if session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	await request.app.state.mongo_db.conversations.delete_many(
		{'session_id': session_id}
	)

	await request.app.state.mongo_db.sessions.update_one(
		{'session_id': session_id},
		{'$set': {'updated_at': datetime.now(timezone.utc)}}
	)

	sessions[session_id] = ChatBot()

	return {
		'session_id': session_id,
		'message': 'Conversation history reset successfully'
	}

@app.get('/sessions')
async def get_sessions(request: Request):
	sessions_cursor = request.app.state.mongo_db.sessions.find()
	sessions_list = await sessions_cursor.to_list(length=None)

	return {
		'sessions': [
			{
				'session_id': session['session_id'],
				'title': session['title'],
				'created_at': session['created_at'],
				'updated_at': session['updated_at']
			}
			for session in sessions_list
		]
	}

@app.delete('/sessions/{session_id}')
async def delete_session(session_id: str, request: Request):

    if session_id not in sessions:
        raise HTTPException(status_code=404, detail='Session not found')

    await request.app.state.mongo_db.sessions.delete_one({
        'session_id': session_id
    })

    await request.app.state.mongo_db.conversations.delete_many({
        'session_id': session_id
    })

    del sessions[session_id]

    return {
        'message': 'Session deleted successfully'
    }