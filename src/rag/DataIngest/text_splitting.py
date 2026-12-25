
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

model = SentenceTransformer("all-MiniLM-L6-v2")

sentences = [
    "I love programming.",
    "I enjoy writing code.",
    "I like eating pizza."
]

# Convert sentences into embeddings
embeddings = model.encode(sentences)

# Calculate and display pairwise similarity
similarity = cosine_similarity(embeddings)

print("Sentence similarities (higher means more similar):")
for i in range(len(sentences)):
    for j in range(i + 1, len(sentences)):
        print(f'"{sentences[i]}" vs "{sentences[j]}": {similarity[i, j]:.2f}')
