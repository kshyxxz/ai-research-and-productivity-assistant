import uuid
from fastapi import FastAPI, HTTPException
from chatbot import ChatBot
from config import API_VERSION
from schemas import ChatRequest, ChatResponse

app = FastAPI(
	title='Wexa API',
	description='AI Research and Productivity Assistant',
	version=API_VERSION
)

sessions: dict[str, ChatBot] = {}

@app.get('/')
def home():
	return {'messsage': 'Welcome to Wexa API!'}

@app.get('/health')
def health_check():
	return {'status': 'healthy'}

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