"""
build_index.py — Converts scraped text into vectors and stores them in ChromaDB.

WHAT THIS FILE TEACHES YOU:
- What "embeddings" actually are (text → numbers that represent meaning)
- How ChromaDB works as a vector database
- Why semantic search is better than keyword search for Q&A

HOW EMBEDDINGS WORK:
Imagine every piece of text has a "location" in a giant multi-dimensional space.
Texts with similar meanings are located near each other.
"H1B visa requirements" and "what do you need for H1B" end up in almost
the same location — even though the words are different.
This is why AI search is so powerful vs. old keyword search.

RUN THIS SECOND: python scripts/build_index.py
"""

import json
import os
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

# ChromaDB is our local vector database
import chromadb
from chromadb.config import Settings

# SentenceTransformers converts text to vectors locally — no API needed
from sentence_transformers import SentenceTransformer

console = Console()

# ---------------------------------------------------------------------------
# EMBEDDING MODEL
# We use "all-MiniLM-L6-v2" — it's small (80MB), fast, and surprisingly good.
# It will auto-download the first time you run this (~30 seconds).
# The model runs entirely on your local machine — no data sent anywhere.
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Chroma collection name — think of this like a table name in a database
COLLECTION_NAME = "immigration_docs"


def load_scraped_data() -> list[dict]:
    """Load the JSON file created by scraper.py"""
    data_path = Path("data/scraped_content.json")
    
    if not data_path.exists():
        console.print("[red]Error: data/scraped_content.json not found.[/red]")
        console.print("[yellow]Please run: python scripts/scraper.py first[/yellow]")
        exit(1)
    
    with open(data_path, "r", encoding="utf-8") as f:
        documents = json.load(f)
    
    console.print(f"[green]✓[/green] Loaded [bold]{len(documents)}[/bold] text chunks")
    return documents


def build_vector_index(documents: list[dict]):
    """
    The main function — converts documents to vectors and stores in ChromaDB.
    
    STEP BY STEP:
    1. Load the sentence-transformer embedding model
    2. Initialize ChromaDB (creates files in ./vectorstore/)
    3. For each document chunk:
       a. Convert the text to a vector (list of 384 numbers)
       b. Store the vector + original text + metadata in ChromaDB
    4. Done — the vectorstore folder now contains your searchable index
    """

    # Step 1: Load embedding model
    console.print(f"\n[bold]Loading embedding model:[/bold] {EMBEDDING_MODEL}")
    console.print("[dim](First run downloads ~80MB — subsequent runs are instant)[/dim]")
    
    model = SentenceTransformer(EMBEDDING_MODEL)
    console.print("[green]✓[/green] Embedding model ready\n")

    # Step 2: Initialize ChromaDB
    # PersistentClient saves the database to disk so you don't rebuild every time
    vectorstore_path = Path("vectorstore")
    vectorstore_path.mkdir(exist_ok=True)
    
    client = chromadb.PersistentClient(path=str(vectorstore_path))
    
    # Delete existing collection if rebuilding (useful when you re-scrape)
    try:
        client.delete_collection(COLLECTION_NAME)
        console.print("[dim]Cleared existing index[/dim]")
    except Exception:
        pass  # Collection didn't exist yet, that's fine
    
    # Create fresh collection
    collection = client.create_collection(
        name=COLLECTION_NAME,
        # Cosine similarity — measures the "angle" between vectors
        # Perfect for semantic text search
        metadata={"hnsw:space": "cosine"}
    )

    # Step 3: Embed and store documents in batches
    # We process in batches of 50 to avoid memory issues
    BATCH_SIZE = 50
    total_batches = (len(documents) + BATCH_SIZE - 1) // BATCH_SIZE

    console.print(f"[bold]Building vector index...[/bold]")
    console.print(f"[dim]{len(documents)} chunks → {total_batches} batches[/dim]\n")

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        
        task = progress.add_task("Embedding documents...", total=len(documents))

        for batch_start in range(0, len(documents), BATCH_SIZE):
            batch = documents[batch_start : batch_start + BATCH_SIZE]

            # Extract just the text content for embedding
            texts = [doc["content"] for doc in batch]

            # THIS IS THE KEY STEP:
            # model.encode() runs the text through the neural network
            # and returns a 384-dimensional vector for each text.
            # Similar texts will have vectors that "point in similar directions"
            embeddings = model.encode(texts, show_progress_bar=False)

            # Prepare data for ChromaDB
            # ChromaDB needs: ids, embeddings, documents (text), and optional metadata
            ids = [
                f"doc_{batch_start + i}_{doc['category']}_{doc['chunk_index']}"
                for i, doc in enumerate(batch)
            ]
            
            metadatas = [
                {
                    "title": doc["title"],
                    "url": doc["url"],
                    "category": doc["category"],
                    "chunk_index": doc["chunk_index"],
                }
                for doc in batch
            ]

            # Add to ChromaDB
            collection.add(
                ids=ids,
                embeddings=embeddings.tolist(),  # Convert numpy array to list
                documents=texts,
                metadatas=metadatas,
            )

            progress.advance(task, len(batch))

    # Verify it worked
    count = collection.count()
    console.print(f"\n[bold green]✅ Index built successfully![/bold green]")
    console.print(f"[bold]{count}[/bold] vectors stored in [bold]./vectorstore/[/bold]")
    console.print("\n[dim]Next step: Run [bold]python chat.py[/bold] to start chatting![/dim]")


def main():
    console.print("\n[bold blue]🇺🇸 Immigration Bot — Index Builder[/bold blue]\n")
    
    documents = load_scraped_data()
    build_vector_index(documents)


if __name__ == "__main__":
    main()
