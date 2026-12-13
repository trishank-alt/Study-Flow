import hashlib
import json
import math
import re
from typing import List, Dict, Optional
from app.ai.providers.provider import BaseLLMProvider


def _clean_passage_sentences(text: str) -> List[str]:
    """Normalize PDF/table artifacts and return complete, human-readable sentences."""
    cleaned = re.sub(r"\s*\|\s*", " — ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    # Split on sentence boundaries
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    sentences: List[str] = []
    for idx, part in enumerate(parts):
        p = part.strip(" —•-")
        if not p:
            continue
        # Drop an initial mid-sentence fragment from chunk overlap if later sentences exist
        if idx == 0 and len(parts) > 1 and (p[0].islower() or p.startswith(("—", "|", ",", ";"))):
            continue
        sentences.append(p)
    return sentences or [cleaned]


def _pick_readable_excerpt(text: str, query_terms: List[str], max_chars: int = 260) -> str:
    sentences = _clean_passage_sentences(text)
    if not sentences:
        return ""
    if query_terms:
        q_set = set(query_terms)
        scored = sorted(
            enumerate(sentences),
            key=lambda item: (
                sum(1 for w in re.findall(r"[a-z0-9]+", item[1].lower()) if w in q_set),
                -item[0],
            ),
            reverse=True,
        )
        ordered = [s for _, s in scored]
    else:
        ordered = sentences

    chosen: List[str] = []
    total = 0
    for sent in ordered:
        if total + len(sent) + (1 if chosen else 0) <= max_chars:
            chosen.append(sent)
            total += len(sent) + (1 if len(chosen) > 1 else 0)
        elif not chosen:
            # Trim cleanly on word boundary if single sentence exceeds max_chars
            words = sent[:max_chars].rsplit(" ", 1)[0]
            chosen.append((words or sent[:max_chars]).rstrip(" ,;:-") + "...")
            break
    return " ".join(chosen)


def _mock_embed_text(text: str, dims: int = 64) -> List[float]:
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    if not tokens:
        vec[0] = 1.0
        return vec
    features = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dims
        sign = 1.0 if (digest[2] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class MockProvider(BaseLLMProvider):
    def __init__(self, model_name: str = "mock-model"):
        self.model_name = model_name

    def embedding_model_name(self) -> Optional[str]:
        return "mock-hash-64"

    async def embed(self, texts: List[str]) -> Optional[List[List[float]]]:
        return [_mock_embed_text(t) for t in texts]

    async def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        prompt_lower = prompt.lower()

        # 0. Resource-Grounded Quiz Prompt (Checked first so PDF contents can't trigger other branches)
        if "source_scope" in prompt_lower and "citation_index" in prompt_lower:
            include_related = "include related" in prompt_lower or "60-70%" in prompt_lower
            questions = [
                {
                    "question": "According to your uploaded study material, which statement is directly supported by passage [1]?",
                    "options": [
                        "The key mechanism and details described in the primary retrieved section",
                        "An unrelated hardware interrupt routine",
                        "A deprecated configuration removed prior to release",
                        "None of the concepts in the uploaded material"
                    ],
                    "answer_index": 0,
                    "explanation": "Passage [1] directly covers the primary concept referenced in your uploaded material.",
                    "source_scope": "in_resource",
                    "citation_index": 1,
                    "topic_tag": "Resource Core"
                },
                {
                    "question": "Based on the indexed notes, why is this concept important in practice?",
                    "options": [
                        "It guarantees zero latency without tradeoffs",
                        "It addresses the core problem outlined in the study material",
                        "It replaces all database storage layers",
                        "It only applies to legacy single-threaded systems"
                    ],
                    "answer_index": 1,
                    "explanation": "The uploaded passages highlight how this mechanism addresses the stated problem.",
                    "source_scope": "in_resource",
                    "citation_index": 1,
                    "topic_tag": "Applied Concept"
                },
            ]
            if include_related:
                questions.append(
                    {
                        "question": "(Related Concept) Which broader engineering principle complements the concepts in your notes?",
                        "options": [
                            "Defense in depth and measurable verification",
                            "Disabling input validation in production",
                            "Hardcoding credentials in client bundles",
                            "Skipping error handling on network calls"
                        ],
                        "answer_index": 0,
                        "explanation": "Even beyond the specific document, defense in depth and verification pair naturally with the material's concepts.",
                        "source_scope": "related_topic",
                        "citation_index": None,
                        "topic_tag": "Related Principle"
                    }
                )
            return json.dumps({"questions": questions})

        # 1. Exam Extractor Prompt (Checked early to avoid conflict with 'summary')
        elif "exam paper" in prompt_lower or "extractor.md" in prompt_lower or "frequency" in prompt_lower:
            return json.dumps({
                "summary": "This exam paper focuses heavily on advanced data structures and algorithm analysis, specifically dynamic programming and balanced search trees.",
                "difficulty": "hard",
                "topics": [
                    {
                        "title": "Dynamic Programming",
                        "frequency": "high",
                        "recommended_hours": 8.0,
                        "insight": "Appeared in 3 out of the last 4 final exam questions. Pay attention to memoization."
                    },
                    {
                        "title": "Red-Black Trees",
                        "frequency": "medium",
                        "recommended_hours": 4.0,
                        "insight": "Commonly tested as short-answer questions regarding tree rotations."
                    }
                ],
                "important_concepts": [
                    "Memoization vs Tabulation",
                    "Tree Rotations",
                    "Asymptotic Complexity"
                ],
                "commonly_repeated": [
                    "Prove the time complexity of the LCS algorithm",
                    "Perform left/right rotations on a sample BST"
                ],
                "missing_topics": [
                    "Graph Algorithms",
                    "Greedy Algorithms"
                ],
                "study_strategy": "1. Spend 4 hours mastering standard dynamic programming problems. 2. Practice manual tree rotations for 2 hours.",
                "confidence": 0.98
            })

        # 2. Advisor Prompt (Checked early to avoid overlap with 'schedule')
        elif "advisor.md" in prompt_lower or "schedule review" in prompt_lower or "advisor" in prompt_lower:
            return json.dumps({
                "overall_status": "Moderately Balanced",
                "insights": [
                    "You have scheduled daily sessions regularly, which helps build a study habit.",
                    "Your study distribution is clustered around mid-week topics."
                ],
                "warnings": [
                    "Warning: You have scheduled 0 minutes for subjects with upcoming exams next week.",
                    "Warning: Sunday has 9 hours planned, which is prone to burnout."
                ],
                "suggestions": [
                    "Suggestion: Shift 90 minutes of study time from Sunday to Monday and Friday.",
                    "Suggestion: Add a 45-minute practice session specifically for the topic containing exams next Wednesday."
                ]
            })

        # 3. Study Flow Planner Prompt
        elif "schedule" in prompt_lower or "daily study minutes" in prompt_lower:
            from datetime import datetime, date, timedelta
            start_date_str = None
            if "start date:" in prompt_lower:
                try:
                    start_date_str = prompt.split("Start date:")[1].split("\n")[0].strip()
                except Exception:
                    pass
            try:
                base_dt = datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else date.today()
            except Exception:
                base_dt = date.today()

            d0 = str(base_dt)
            d1 = str(base_dt + timedelta(days=1))
            d2 = str(base_dt + timedelta(days=2))

            return json.dumps({
                "schedule": [
                    {"topic_id": 1, "scheduled_date": d0, "planned_minutes": 45},
                    {"topic_id": 1, "scheduled_date": d1, "planned_minutes": 45},
                    {"topic_id": 2, "scheduled_date": d0, "planned_minutes": 60},
                    {"topic_id": 2, "scheduled_date": d2, "planned_minutes": 60}
                ]
            })

        # 4. Tutor Explanation Prompt
        elif "explain" in prompt_lower or "pedagogical" in prompt_lower:
            topic_title = "Selected Topic"
            if "topic title:" in prompt_lower:
                parts = prompt.split("Topic Title:")
                if len(parts) > 1:
                    topic_title = parts[1].split("\n")[0].strip()

            return json.dumps({
                "title": topic_title,
                "overview": f"This is an in-depth pedagogical overview of {topic_title}. It covers the core mechanics, historical context, and foundational theories.",
                "key_points": [
                    "Core Axiom: Understanding the base formulas and assumptions.",
                    "Mechanic Details: How the components interact with each other.",
                    "Practical application: Real world uses and execution strategies."
                ],
                "examples": [
                    f"Example 1: Demonstrating {topic_title} with a basic input parameter set.",
                    f"Example 2: A complex, edge-case implementation of {topic_title} showing performance trade-offs."
                ],
                "common_mistakes": [
                    "Confusing the primary variables, which leads to arithmetic errors.",
                    "Neglecting the pre-requisite conditions before applying this model."
                ]
            })

        # 5. Summarizer Prompt
        elif "summarize" in prompt_lower or "summary" in prompt_lower:
            return json.dumps({
                "title": "Extracted Notes Summary",
                "summary": "These notes outline the primary concepts, structural layout, and analytical patterns observed. They serve as a roadmap for understanding core system attributes.",
                "key_concepts": [
                    "First Principle: Everything is modular and self-contained.",
                    "Second Principle: State transitions must flow in a single direction."
                ],
                "formulas": [
                    "Rule of Simplicity: Complex Code = Higher Technical Debt",
                    "Efficiency Index: T(n) = O(log n) for search operations"
                ]
            })

        # 7. Quiz Prompt
        elif "quiz" in prompt_lower or "options" in prompt_lower:
            topic_title = "Selected Topic"
            if "topic:" in prompt_lower:
                parts = prompt.split("Topic:")
                if len(parts) > 1:
                    topic_title = parts[1].split("\n")[0].strip()

            return json.dumps({
                "questions": [
                    {
                        "question": f"Which of the following best describes the core mechanism of {topic_title}?",
                        "options": [
                            "An iterative fallback procedure",
                            "A modular state container optimized for quick lookups",
                            "An external service-based connection layer",
                            "A static database representation"
                        ],
                        "answer_index": 1,
                        "explanation": f"Option B is correct because {topic_title} acts as a modular state container to allow immediate operations."
                    },
                    {
                        "question": f"What is a common pitfall when configuring {topic_title}?",
                        "options": [
                            "Overallocating network sockets",
                            "Hardcoding the dynamic imports",
                            "Neglecting prerequisites and state conditions",
                            "Using lowercase names for identifiers"
                        ],
                        "answer_index": 2,
                        "explanation": "Neglecting prerequisites leads to runtime crashes because the state is not properly aligned."
                    }
                ]
            })


        # Default fallback
        return "I am the AI Study Flow tutor. Please let me know how I can help you understand your topics!"

    async def chat(self, messages: List[Dict[str, str]]) -> str:
        last_raw = messages[-1]["content"] if messages else ""
        last_msg = last_raw.lower()
        system_msg = next((m["content"] for m in messages if m.get("role") == "system"), "")
        if "context passages:" in last_msg or "retrieved study material" in system_msg.lower():
            # Parse Question + "[1] Title...\n<passage body>" blocks cleanly
            question_text = ""
            if "Question:" in last_raw and "Context Passages:" in last_raw:
                question_text = last_raw.split("Question:", 1)[1].split("Context Passages:", 1)[0].strip()
            query_terms = [
                w for w in re.findall(r"[a-z0-9]+", question_text.lower())
                if len(w) > 2 and w not in {"the", "and", "for", "what", "are", "how", "can", "you", "tell", "about", "notes"}
            ]

            marker = "Context Passages:"
            snippets = []
            if marker in last_raw:
                after = last_raw.split(marker, 1)[1].strip()
                blocks = re.split(r"\n(?=\[\d+\]\s)", after)
                for block in blocks[:3]:
                    lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
                    if not lines:
                        continue
                    header_match = re.match(r"^\[(\d+)\]\s*(.*)$", lines[0])
                    if header_match:
                        idx_num = header_match.group(1)
                        title_label = header_match.group(2).strip()
                        body = " ".join(lines[1:]).strip()
                    else:
                        idx_num = str(len(snippets) + 1)
                        title_label = ""
                        body = " ".join(lines).strip()
                    readable = _pick_readable_excerpt(body, query_terms, max_chars=260)
                    if readable:
                        prefix = f"**{title_label}**: " if title_label else ""
                        snippets.append(f"- {prefix}{readable} [{idx_num}]")
            if snippets:
                return (
                    "**Key points from your uploaded materials:**\n\n"
                    + "\n".join(snippets)
                )
            return "Based on your uploaded study materials, relevant passages were retrieved, but no readable text was found. [1]"
        if "hello" in last_msg or "hi" in last_msg:
            return "Hello! I am your AI study tutor. I can explain complex topics, review your schedule, or generate quizzes. What would you like to study today?"
        elif "explain" in last_msg:
            return "I would be happy to explain that! Please click the 'Explain Topic' button on any topic card to see a structured explanation, or tell me the topic title here."
        else:
            return f"That's a great question! Regarding your query, the core concept centers around optimizing study intervals. Let me know if you would like me to detail a specific formula or provide study guidelines!"
