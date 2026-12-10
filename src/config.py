import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv('GROQ_API_KEY')
BASE_URL = 'https://api.groq.com/openai/v1'

MODEL_NAME = 'openai/gpt-oss-20b'
TOKENIZER_NAME = 'meta-llama/Llama-3.1-8B'

MAX_PROMPT_TOKENS = 10
MAX_TOTAL_TOKENS = 3000
MAX_HISTORY_MESSAGES = 5
SUMMARIZE_EVERY = 5

ASSISTANT_NAME = 'Wexa'
SYSTEM_PROMPT = f'''
You are a helpful assistant. Your name is {ASSISTANT_NAME}.
Introduce yourself in the first message.
Give short and helpful answers.
'''

INPUT_TOKEN_COST = 0.05
OUTPUT_TOKEN_COST = 0.08

API_TITLE = 'Wexa API'
API_VERSION = '1.0.0'

MONGODB_URI = os.getenv('MONGODB_URI')
MONGODB_DATABASE = os.getenv('MONGODB_DATABASE')

CHROMA_PATH=os.getenv('CHROMA_PATH')
CHROMA_COLLECTION=os.getenv('CHROMA_COLLECTION')