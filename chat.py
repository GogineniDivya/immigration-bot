"""
chat.py — The main chat interface for the Immigration Bot.

WHAT THIS FILE TEACHES YOU:
- How RAG (Retrieval-Augmented Generation) works end-to-end
- How to write a system prompt that shapes AI behavior
- How to implement conversation memory (multi-turn chat)
- How to do semantic search with ChromaDB
- How to call the Groq API (Llama 3.1 70B)

THE RAG FLOW FOR EVERY QUESTION:
1. User types a question
2. Question → embedding vector (same model as build_index.py)
3. ChromaDB finds the 5 most similar document chunks
4. We build a prompt: [system instructions] + [retrieved chunks] + [chat history] + [question]
5. Send prompt to Groq (Llama 3.1 70B)
6. Display the answer with source citations

RUN THIS: python chat.py
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich import print as rprint

import chromadb
from sentence_transformers import SentenceTransformer
from groq import Groq

# Load environment variables from .env file
load_dotenv()

console = Console()

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = "all-MiniLM-L6-v2"   # Must match what build_index.py used
COLLECTION_NAME = "immigration_docs"
GROQ_MODEL = "llama-3.1-70b-versatile"  # Free on Groq, very capable
TOP_K_RESULTS = 5                        # How many chunks to retrieve per question
MAX_HISTORY_TURNS = 6                    # How many previous messages to remember

# ---------------------------------------------------------------------------
# SYSTEM PROMPT — This is the "personality" and "rules" for the AI
# This is one of the most important parts of building a good AI assistant.
# Spend time on this when building your own bots.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are a knowledgeable US immigration assistant. You help people 
understand US visa processes, immigration laws, and their rights.

RULES YOU MUST ALWAYS FOLLOW:
1. ONLY answer using the provided source documents. Never make up facts.
2. ALWAYS end your answer with a "Sources:" section listing the URLs you used.
3. If the documents don't contain enough information to answer, say so honestly 
   and suggest the user visit USCIS.gov or consult an immigration attorney.
4. ALWAYS include this disclaimer for complex legal questions:
   "⚠️ This is general information only, not legal advice. For your specific 
   situation, please consult a qualified immigration attorney."
5. Use simple, plain English. Avoid legal jargon when possible.
6. If someone asks about an emergency (detention, deportation), prioritize 
   providing the ACLU hotline: 1-800-354-0365

TONE: Be warm, clear, and reassuring. Immigration questions are often stressful.
"""


def check_setup():
    """Make sure the user has run scraper.py and build_index.py first."""
    errors = []
    
    if not os.getenv("GROQ_API_KEY"):
        errors.append("❌ GROQ_API_KEY not found in .env file")
        errors.append("   Get a free key at: https://console.groq.com")
    
    if not Path("vectorstore").exists():
        errors.append("❌ Vector index not found")
        errors.append("   Run: python scripts/scraper.py")
        errors.append("   Then: python scripts/build_index.py")
    
    if errors:
        console.print("\n[bold red]Setup incomplete:[/bold red]")
        for error in errors:
            console.print(f"  {error}")
        sys.exit(1)


def load_components():
    """
    Load all the components we need.
    Returns the embedding model, ChromaDB collection, and Groq client.
    """
    console.print("[dim]Loading embedding model...[/dim]", end="")
    embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    console.print("[green] ✓[/green]")

    console.print("[dim]Connecting to vector database...[/dim]", end="")
    chroma_client = chromadb.PersistentClient(path="vectorstore")
    collection = chroma_client.get_collection(COLLECTION_NAME)
    doc_count = collection.count()
    console.print(f"[green] ✓[/green] [dim]({doc_count} documents indexed)[/dim]")

    console.print("[dim]Connecting to Groq (Llama 3.1 70B)...[/dim]", end="")
    groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    console.print("[green] ✓[/green]")

    return embedding_model, collection, groq_client


def retrieve_relevant_chunks(
    question: str,
    embedding_model: SentenceTransformer,
    collection,
    top_k: int = TOP_K_RESULTS
) -> list[dict]:
    """
    THE HEART OF RAG — Find the most relevant document chunks for a question.
    
    HOW IT WORKS:
    1. Convert the question to a vector using the same model we used for documents
    2. ChromaDB compares this vector against all stored document vectors
    3. Returns the top_k most similar documents (measured by cosine similarity)
    
    The magic: "What happens if I lose my H1B job?" and 
    "H-1B termination grace period" will match — even with completely 
    different words — because they're semantically similar.
    """
    # Convert question to vector
    question_embedding = embedding_model.encode([question])[0].tolist()

    # Search ChromaDB for most similar chunks
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )

    # Package results into a clean list
    chunks = []
    for i in range(len(results["documents"][0])):
        chunks.append({
            "content": results["documents"][0][i],
            "title": results["metadatas"][0][i]["title"],
            "url": results["metadatas"][0][i]["url"],
            "category": results["metadatas"][0][i]["category"],
            # Distance 0 = identical, 1 = completely different
            # We convert to similarity: 1 - distance
            "similarity": round(1 - results["distances"][0][i], 3),
        })

    return chunks


def build_prompt_with_context(
    question: str,
    chunks: list[dict],
    chat_history: list[dict]
) -> list[dict]:
    """
    Build the full message list to send to the LLM.
    
    THE PROMPT STRUCTURE:
    [System message] — tells the LLM how to behave
    [User message 1] — earlier question (from history)
    [Assistant message 1] — earlier answer (from history)
    ... more history ...
    [User message N] — current question WITH retrieved context injected
    
    WHY WE INJECT CONTEXT INTO THE USER MESSAGE:
    The LLM doesn't have internet access. We're giving it the relevant
    information it needs to answer, pulled from our ChromaDB index.
    This is the "Augmented Generation" part of RAG.
    """
    
    # Format retrieved chunks as readable context
    context_text = ""
    for i, chunk in enumerate(chunks, 1):
        context_text += f"\n--- Source {i}: {chunk['title']} ---\n"
        context_text += f"URL: {chunk['url']}\n"
        context_text += f"{chunk['content']}\n"

    # The current message includes retrieved context + the actual question
    current_user_message = f"""Based on the following official immigration documents, please answer the question.

OFFICIAL SOURCES:
{context_text}

USER QUESTION: {question}

Remember to cite the source URLs in your answer."""

    # Build the full message list
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # Add conversation history (limited to last N turns to stay within token limits)
    messages.extend(chat_history[-MAX_HISTORY_TURNS:])
    
    # Add current question with context
    messages.append({"role": "user", "content": current_user_message})

    return messages


def ask_question(
    question: str,
    embedding_model: SentenceTransformer,
    collection,
    groq_client: Groq,
    chat_history: list[dict]
) -> tuple[str, list[dict]]:
    """
    Full RAG pipeline for one question.
    Returns the answer and the retrieved chunks (for displaying sources).
    """
    
    # Step 1: Retrieve relevant chunks
    chunks = retrieve_relevant_chunks(question, embedding_model, collection)
    
    # Step 2: Build the prompt
    messages = build_prompt_with_context(question, chunks, chat_history)
    
    # Step 3: Call Groq API (Llama 3.1 70B)
    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.1,    # Low temperature = more factual, less creative
        max_tokens=1500,    # Max length of response
    )
    
    answer = response.choices[0].message.content
    return answer, chunks


def display_welcome():
    """Show a nice welcome screen."""
    console.print(Panel.fit(
        "[bold blue]🇺🇸 US Immigration Q&A Bot[/bold blue]\n\n"
        "Ask me about visas, green cards, rights, and immigration processes.\n"
        "Powered by [bold]Llama 3.1 70B[/bold] + [bold]USCIS/ACLU official sources[/bold]\n\n"
        "[dim]Type [bold]quit[/bold] to exit | [bold]sources[/bold] to see last sources | "
        "[bold]clear[/bold] to reset chat[/dim]",
        border_style="blue"
    ))
    console.print()
    
    console.print("[bold]Try asking:[/bold]")
    console.print("  • What is the H1B visa and who qualifies?")
    console.print("  • I lost my job on H1B, what are my options?")
    console.print("  • What rights do I have if ICE comes to my door?")
    console.print("  • Can I work while my green card is pending?")
    console.print("  • What's the difference between H4 and H4 EAD?")
    console.print()


def main():
    """Main chat loop."""
    
    # Check everything is set up
    check_setup()
    
    # Welcome screen
    display_welcome()
    
    # Load AI components
    console.print("[bold]Initializing...[/bold]")
    embedding_model, collection, groq_client = load_components()
    console.print()

    # Chat history — stored as list of {role, content} dicts
    # This is how we give the bot "memory" of the conversation
    chat_history = []
    last_chunks = []  # Store last retrieved chunks for 'sources' command

    # ---------------------------------------------------------------------------
    # MAIN CHAT LOOP
    # ---------------------------------------------------------------------------
    while True:
        try:
            # Get user input
            question = Prompt.ask("\n[bold green]You[/bold green]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not question:
            continue

        # Handle special commands
        if question.lower() == "quit":
            console.print("[dim]Goodbye! Good luck with your immigration journey.[/dim]")
            break

        if question.lower() == "clear":
            chat_history = []
            console.clear()
            display_welcome()
            console.print("[dim]Chat history cleared.[/dim]")
            continue

        if question.lower() == "sources":
            if last_chunks:
                console.print("\n[bold]Sources from last answer:[/bold]")
                seen_urls = set()
                for chunk in last_chunks:
                    if chunk["url"] not in seen_urls:
                        console.print(f"  • [link={chunk['url']}]{chunk['title']}[/link]")
                        console.print(f"    [dim]{chunk['url']}[/dim]")
                        seen_urls.add(chunk["url"])
            else:
                console.print("[dim]No sources yet — ask a question first.[/dim]")
            continue

        # Get answer from RAG pipeline
        console.print("\n[dim]Searching knowledge base...[/dim]")
        
        try:
            answer, chunks = ask_question(
                question, embedding_model, collection, groq_client, chat_history
            )
            last_chunks = chunks
            
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            console.print("[yellow]Check your GROQ_API_KEY in the .env file[/yellow]")
            continue

        # Display the answer
        console.print()
        console.print(Panel(
            Markdown(answer),
            title="[bold blue]🤖 Immigration Bot[/bold blue]",
            border_style="blue",
            padding=(1, 2)
        ))

        # Show which sources were retrieved (debug/transparency info)
        console.print(
            f"[dim]Retrieved {len(chunks)} sources | "
            f"Top match: '{chunks[0]['title']}' "
            f"(similarity: {chunks[0]['similarity']})[/dim]"
        )

        # Add this exchange to chat history so the bot remembers it
        # We store the clean question (not the context-injected version)
        chat_history.append({"role": "user", "content": question})
        chat_history.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()
