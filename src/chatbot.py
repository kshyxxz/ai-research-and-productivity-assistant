import time
from config import GROQ_API_KEY, BASE_URL, MODEL_NAME, TOKENIZER_NAME, MAX_PROMPT_TOKENS, MAX_TOTAL_TOKENS, MAX_HISTORY_MESSAGES, SUMMARIZE_EVERY, SYSTEM_PROMPT
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam
from transformers import AutoTokenizer

class ChatBot:
	def __init__(self) -> None:
		self.llm = OpenAI(
			api_key=GROQ_API_KEY,
			base_url=BASE_URL
		)

		self.messages: list[ChatCompletionMessageParam] = [
			{
				'role': 'system',
				'content': SYSTEM_PROMPT
			}
		]

		self.total_tokens = 0
		self.input_tokens = 0
		self.output_tokens = 0

		self.iterations = 0

	def trim_messages(self, max_number=4):
		if len(self.messages) < max_number + 1:
			return 
		
		system_messages = [m for m in self.messages if m['role'] == 'system']
		other_messages = [m for m in self.messages if m['role'] != 'system']

		trimmed_messages = other_messages[-max_number:]

		self.messages = [*system_messages, *trimmed_messages]

	def summarize_messages(self):
		if self.iterations % SUMMARIZE_EVERY != 0:
			return

		system_messages = [m for m in self.messages if m['role'] == 'system']
		other_messages = [m for m in self.messages if m['role'] != 'system']

		early_messages, last_messages = (other_messages[0:MAX_HISTORY_MESSAGES], other_messages[MAX_HISTORY_MESSAGES:])

		response = self.llm.chat.completions.create(
			model=MODEL_NAME,
			messages=[
				{
					'role': 'system',
					'content': 'Summarize these messages concisely, keeping key facts and decisions.'
				}, *early_messages
			]	
		)

		summarized_message: ChatCompletionMessageParam = {
			'role': 'system',
			'content': f'''This is a summary of the five early messages:
			{response.choices[0].message.content}
			'''
		}

		self.messages = [*system_messages, summarized_message, *last_messages]

		print('Summarization was successful.')

	def bot(self, message):
		self.messages.append({
			'role':'user',
			'content': message
		})
		
		response = self.llm.chat.completions.create(
			model=MODEL_NAME,
			messages=self.messages,
			stream=True
		)

		response_text = ''

		for chunk in response:
			if chunk.choices:
				delta = chunk.choices[0].delta.content
				if delta:
					print(delta, end='', flush=True)
					response_text += delta
					time.sleep(0.05)

			if chunk.usage:
				self.total_tokens += chunk.usage.total_tokens
				self.input_tokens += chunk.usage.prompt_tokens
				self.output_tokens += chunk.usage.completion_tokens

		self.messages.append({
			'role':'assistant',
			'content': response_text
		})

		self.trim_messages()
		self.summarize_messages()

		return response_text

	def chat(self):
		encoding = AutoTokenizer.from_pretrained(TOKENIZER_NAME)
		while True:

			self.iterations += 1

			user_input = input("Ask something ( type 'q' to terminate ) : ").strip().lower()

			if user_input == 'q':
				print('Good luck!')
				break

			token_count = len(encoding.encode(user_input))
			print(token_count)

			if token_count > MAX_PROMPT_TOKENS:
				print('Your prompt exceeded the limit. Try a shorter one, please!')
				continue

			if self.total_tokens > MAX_TOTAL_TOKENS:
				print('Unfortunately, you exceeded the total token limit for today.')
				break

			self.bot(user_input)

	def report(self, INPUT_TOKEN_COST, OUTPUT_TOKEN_COST):
		for message in self.messages:
			print(message)
		print(f'Consumed tokens: {self.total_tokens}')

		print(f'Cost: ${(self.input_tokens * INPUT_TOKEN_COST + self.output_tokens * OUTPUT_TOKEN_COST) / 1_000_000}/M tokens.')

	def get_history(self):
		return self.messages.copy()
