import chromadb
from src.config import CHROMA_PATH, CHROMA_COLLECTION

def connect_chromadb():

	if CHROMA_PATH is None or CHROMA_COLLECTION is None:
		raise ValueError("CHROMA_PATH or CHROMA_COLLECTION is not configured")
	
	try:
		client = chromadb.PersistentClient(path=CHROMA_PATH)
		
		collection = client.get_or_create_collection(name=CHROMA_COLLECTION, metadata={"description": "Research document embeddings"})

		print(f"Connected to ChromaDB: {CHROMA_COLLECTION}")
		return client, collection

	except Exception as e:
		print(f"Error connection to ChromaDB: {e}")
		return None, None

