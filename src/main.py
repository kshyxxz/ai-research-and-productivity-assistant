from chatbot import ChatBot
from config import INPUT_TOKEN_COST, OUTPUT_TOKEN_COST

def main():
	bot = ChatBot()
	bot.chat()
	bot.report(INPUT_TOKEN_COST, OUTPUT_TOKEN_COST)

if __name__ == "__main__":
	main()