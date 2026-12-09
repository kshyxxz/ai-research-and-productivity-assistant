import os
from src.config import MONGODB_URI, MONGODB_DATABASE
from pymongo import AsyncMongoClient

async def connect_mongodb():
	client = AsyncMongoClient(MONGODB_URI)
	try:
		await client.admin.command('ping')

		if MONGODB_DATABASE is None:
			raise ValueError("MONGODB_DATABASE is not configured")

		db = client[MONGODB_DATABASE]

		print(f"Connected to MongoDB database: {MONGODB_DATABASE}")
		return client, db
	
	except Exception as e:
		print(f"Error connecting to MongoDB: {e}")
		await client.close()
		return None, None
