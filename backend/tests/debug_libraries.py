
print("Testing library imports...", flush=True)

try:
    print("Importing pinecone...", flush=True)
    import pinecone
    print("Pinecone imported.", flush=True)
except ImportError as e:
    print(f"Error importing pinecone: {e}", flush=True)

try:
    print("Importing sentence_transformers...", flush=True)
    from sentence_transformers import SentenceTransformer
    print("sentence_transformers imported.", flush=True)
except ImportError as e:
    print(f"Error importing sentence_transformers: {e}", flush=True)

print("Library test finished.", flush=True)
