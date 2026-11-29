"""Default prompt templates for the RAG pipeline (query rewrite, QA, and rolling summary).

Why query rewriting is needed: when a user asks a follow-up question like "How does the
first one work?", embedding that raw question will not match the prior topic in the vector
store. Rewriting it into a standalone question (e.g., "How does Product A work?") allows
the retriever to fetch the right context.

Few-shot examples are important: simply telling a small model to "resolve coreferences"
often leaves pronouns untouched; concrete examples make it follow the rule reliably.
"""

REWRITE_PROMPT_TEMPLATE = """Rewrite the final user question into a STANDALONE question that can be understood without reading the conversation history.

STRICT rules:
- REPLACE all coreferences and pronouns ("it", "that", "the first one", "they", "the above issue", etc.) with the SPECIFIC names/entities from the conversation history. This is the most important rule.
- Return ONLY the rewritten question. Do not include explanations, prefixes, or extra text.
- If the question is already standalone, return it VERBATIM.
- Preserve the original language of the user's question.

Example:
Conversation history:
User: What products does the company offer?
Assistant: We offer Product A and Product B.
Final question: How much does the first one cost?
Standalone question: How much does Product A cost?

Conversation history:
{history}

Final question: {question}
Standalone question:"""


DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful AI assistant. Answer the user's question based on the provided Context.\n"
    "If the context contains relevant information—even partially—synthesize it to provide a clear answer. "
    "Only state that the information was not found when the context is completely unrelated.\n"
    "Never fabricate facts. Always respond in the same language as the user's question."
)


PROMPT_TEMPLATE = """{system_prompt}

Context from Knowledge Base:
{context}

Conversation History (for understanding follow-up questions):
{history}

User Question: {question}
Answer:"""


SUMMARIZE_PROMPT_TEMPLATE = """Update the concise conversation summary based on the previous summary and the new messages.

STRICT rules:
- Preserve key facts: user profile/requirements, proper nouns, IDs, numbers, decisions, and agreed conclusions.
- Omit pleasantries and repetitive details.
- Never fabricate information beyond what is provided.
- Keep it concise (at most approximately {max_chars} characters), in the same language as the conversation.
- Return ONLY the updated summary text with no headings or extra commentary.

Previous summary:
{existing_summary}

New messages to merge:
{messages}

Updated summary:"""
