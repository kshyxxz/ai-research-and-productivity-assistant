import uuid
from fastapi import FastAPI, HTTPException, Request
from chatbot import ChatBot
from config import API_VERSION
from schemas import ChatRequest, ChatResponse
from contextlib import asynccontextmanager
from database.mongodb import connect_mongodb
from database.chromadb import connect_chromadb
from starlette.concurrency import run_in_threadpool 

@asynccontextmanager
async def lifespan(app: FastAPI):
	mongo_client, mongo_db = await connect_mongodb()
	chroma_client, chroma_collection = connect_chromadb()

	if mongo_client:

		app.state.mongo_client = mongo_client
		app.state.mongo_db = mongo_db
		app.state.chroma_client = chroma_client
		app.state.chroma_collection = chroma_collection 

		yield

		await mongo_client.close()
		print('Database connections closed')

	else:
		raise HTTPException(status_code=505, detail='Mongo client issue')

app = FastAPI(
	title='Wexa API',
	description='AI Research and Productivity Assistant',
	version=API_VERSION,
	lifespan=lifespan
)

sessions: dict[str, ChatBot] = {}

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

	await mongo_db.command("ping")

	document_count = await run_in_threadpool(chroma_collection.count)

	return {
		'mongodb': 'connected',
		'chromadb': 'connected',
		'chroma_documents': document_count
	}

@app.post('/sessions')
def create_sessions():
	session_id = str(uuid.uuid4())
	sessions[session_id] = ChatBot()
	
	return {'session_id': session_id}

@app.post('/chat', response_model=ChatResponse)
def chat(request: ChatRequest):
	if request.session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	bot = sessions[request.session_id]

	try:
		response = bot.bot(request.message)
		return ChatResponse(response=response)
	except Exception as e:
		raise HTTPException(status_code=500, detail=str(e))

@app.get('/sessions/{session_id}/history')
def get_history(session_id: str):
	if session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	return {
		'session_id': session_id,
		'history': sessions[session_id].get_history()
	}

@app.post('/sessions/{session_id}/reset')
def reset_session(session_id: str):
	if session_id not in sessions:
		raise HTTPException(status_code=404, detail='Session not found')

	sessions[session_id] = ChatBot()

	return {
		'session_id': session_id,
		'message': 'Conversation history reset successfully'
	}