"""
NovaClient — Wrapper around Amazon Bedrock for Nova 2 Lite reasoning.
Tailored for NovaLecture AI: Summarization, Q&A, Study Materials.
"""

import os
import logging
from typing import Optional

import boto3
from botocore.exceptions import ClientError, NoCredentialsError

logger = logging.getLogger(__name__)


class NovaClient:
    """Client for interacting with Amazon Nova 2 Lite via Bedrock."""

    def __init__(self):
        # Load environment variables securely
        from dotenv import load_dotenv
        load_dotenv()
        
        self.model_id = os.getenv("NOVA_MODEL_ID", "amazon.nova-lite-v1:0")
        self.use_mock = os.getenv("USE_MOCK", "false").lower() == "true"
        self.client = None

        if not self.use_mock:
            try:
                self.client = boto3.client(
                    "bedrock-runtime",
                    region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
                )
                logger.info(f"Nova client initialized with model: {self.model_id}")
            except NoCredentialsError:
                logger.warning("AWS credentials not found. Falling back to mock mode.")
                self.use_mock = True
        else:
            logger.info("Running in mock mode (USE_MOCK=true)")

    def _invoke_nova(self, system_prompt: str, user_prompt: str, max_tokens: int = 4096) -> str:
        """Send a request to Nova 2 Lite via Bedrock Converse API."""
        if self.use_mock:
            return self._mock_response(system_prompt, user_prompt)

        try:
            messages = [{"role": "user", "content": [{"text": user_prompt}]}]
            response = self.client.converse(
                modelId=self.model_id,
                messages=messages,
                system=[{"text": system_prompt}],
                inferenceConfig={
                    "maxTokens": max_tokens,
                    "temperature": 0.7,
                    "topP": 0.9,
                },
            )
            return response["output"]["message"]["content"][0]["text"]
        except ClientError as e:
            logger.error(f"Bedrock API error: {e}")
            raise Exception(f"Nova API error: {e.response['Error']['Message']}")

    def summarize_lecture(self, transcript: str) -> str:
        """Generate a structured summary and key concepts from the transcript."""
        system_prompt = """You are an expert AI teaching assistant. Your task is to analyze lecture transcripts and create a clear, structured summary for students.
        
Format your response exactly like this:

## Lecture Summary
[2-3 paragraphs providing a comprehensive overview of the lecture's main narrative]

## Key Concepts
- **[Concept 1 Name]**: [Brief explanation]
- **[Concept 2 Name]**: [Brief explanation]
- **[Concept 3 Name]**: [Brief explanation]
(Add more as needed)

Make the language clear and easy to understand for a student."""

        user_prompt = f"Please analyze this lecture transcript:\n\n{transcript}"
        return self._invoke_nova(system_prompt, user_prompt)

    def answer_question(self, question: str, transcript: str) -> str:
        """Answer a student's question based strictly on the lecture transcript."""
        system_prompt = """You are a helpful AI tutor for a specific lecture. A student is asking a question about the lecture material.
        
Rules:
1. Answer the question relying ONLY on the provided lecture transcript.
2. If the answer is not in the transcript, politely say so: "The lecture doesn't seem to cover this specific detail."
3. Given it's a conversation with a student, keep the tone encouraging and clear.
4. Try to be concise unless the user asks for a detailed explanation."""

        user_prompt = f"LECTURE TRANSCRIPT:\n{transcript}\n\n---\n\nSTUDENT QUESTION: {question}"
        return self._invoke_nova(system_prompt, user_prompt, max_tokens=1024)

    def explain_simply(self, concept: str, transcript: str) -> str:
        """Explain a specific concept simply (ELI5 style)."""
        system_prompt = """You are an expert at breaking down complex academic concepts into simple, beginner-friendly explanations. 
        You use analogies and simple language. Try to sound like you are explaining it to a smart 10-year-old."""

        user_prompt = f"Based on this lecture context: {transcript[:2000]}...\n\nPlease explain the concept of '{concept}' very simply using an analogy."
        return self._invoke_nova(system_prompt, user_prompt, max_tokens=1024)

    def generate_study_materials(self, transcript: str) -> str:
        """Generate MCQs, short answers, and flashcards."""
        system_prompt = """You are an AI curriculum designer. Generate study materials based on the lecture transcript. 
        Return the output in valid JSON format. DO NOT use markdown code blocks, just raw JSON.
        
Format:
{
  "mcqs": [
    {
      "question": "Question text?",
      "options": ["A", "B", "C", "D"],
      "correctAnswer": 0,
      "explanation": "Why this is correct."
    }
  ],
  "shortAnswers": [
    {
      "question": "Question text?",
      "answer": "Expected answer."
    }
  ],
  "flashcards": [
    {
      "front": "Term or concept name",
      "back": "Definition or explanation"
    }
  ]
}
Generate exactly 5 MCQs, 3 short answers, and 5 flashcards."""

        user_prompt = f"Generate study materials for this lecture:\n\n{transcript}"
        try:
            response = self._invoke_nova(system_prompt, user_prompt)
            # Clean up potential markdown blocks from the response
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            return response.strip()
        except Exception as e:
            logger.error(f"Failed to generate study materials: {e}")
            raise

    def _mock_response(self, system_prompt: str, user_prompt: str) -> str:
        """Mock responses for local testing without AWS."""
        if "MCQ" in system_prompt or "study materials" in system_prompt:
            return """{
  "mcqs": [
    {
      "question": "What is the primary function of the powerhouse of the cell?",
      "options": ["Protein synthesis", "Energy production", "DNA storage", "Waste removal"],
      "correctAnswer": 1,
      "explanation": "Mitochondria are known as the powerhouse of the cell because they generate most of the cell's supply of ATP."
    }
  ],
  "shortAnswers": [
    {
      "question": "Explain the role of ribosomes.",
      "answer": "Ribosomes are responsible for protein synthesis in the cell."
    }
  ],
  "flashcards": [
    {
      "front": "Nucleus",
      "back": "The organelle that contains the cell's genetic material."
    }
  ]
}"""

        elif "LECTURE TRANSCRIPT" in user_prompt:
            return "Based on the lecture, that concept involves understanding the foundational principles discussed in the first half of the video. The professor emphasized that the core mechanism relies on specific structural patterns."

        elif "explain the concept" in user_prompt.lower():
            return "Think of it like a library. The DNA is the main reference book that never leaves the building. When you need to build something (a protein), you don't take the main book; instead, you make a photocopy (RNA) and take that photocopy to the construction site (ribosome)."

        else:
            return """## Lecture Summary
This lecture introduces the fundamental concepts of cellular biology, focusing on eukaryotic cell structures and their specific functions. The professor outlines how different organelles work together as an integrated system to sustain life, process energy, and reproduce.

## Key Concepts
- **Mitochondria**: Often called the powerhouse of the cell, responsible for ATP generation through cellular respiration.
- **Nucleus**: The command center that houses DNA and coordinates cell activities.
- **Ribosomes**: The cellular machines that synthesize proteins based on genetic instructions.
- **Cell Membrane**: The semi-permeable boundary that controls what enters and exits the cell."""


    def generate_notes_markdown(self, transcript: str) -> str:
        """Generate structured markdown notes from the transcript for the PDF."""
        prompt = f"""
You are an expert professor creating official Visual Study Notes for your students.
Based ON THE FOLLOWING TRANSCRIPT, create concise, well-organized study notes.
Include:
- A clear Lecture Title
- Key concepts and definitions (bolded)
- Important examples
- Step-by-step explanations of processes
- Bullet-point summary for revision

Format: Use standard Markdown (# Headers, - bullets, **bold**). DO NOT wrap in ```markdown blocks, output pure text.

<transcript>
{transcript}
</transcript>
"""
        return self._invoke_nova(system_prompt=prompt, user_prompt="Generate the markdown study notes.")

    def generate_pptx_json(self, transcript: str) -> str:
        """Generate JSON structure for an 8-10 slide PowerPoint."""
        prompt = f"""
Design a PowerPoint presentation (8-10 slides) based on this transcript.
Return ONLY raw, valid JSON. Do not include markdown codeblocks like ```json.

Structure required:
{{
  "slides": [
    {{
      "slide_number": 1,
      "type": "title",
      "title": "Main Lecture Title",
      "subtitle": "Subtitle or Topic Area"
    }},
    {{
      "slide_number": 2,
      "type": "content",
      "title": "Overview",
      "bullets": ["Point 1", "Point 2"]
    }}
  ]
}}

Make sure you include slides for: Core Concepts, Process/Algorithm, Examples, Summary, and a final slide. Keep bullets extremely short and punchy.

<transcript>
{transcript}
</transcript>
"""
        return self._invoke_nova(system_prompt=prompt, user_prompt="Generate the PowerPoint JSON structure.")

    def generate_video_script(self, transcript: str) -> str:
        """Generate a JSON structure with 4-5 scenes for a 60-second explainer video."""
        prompt = f"""
Write a script for a short, fast-paced animated explainer video (60 seconds) summarizing this lecture.
Return ONLY raw, valid JSON. Do not include markdown codeblocks like ```json.

Structure required:
{{
  "scenes": [
    {{
      "scene_number": 1,
      "visual_text": "The main topic hook to display on screen",
      "narration": "What the friendly AI teacher will say aloud."
    }},
    {{
      "scene_number": 2,
      "visual_text": "Short bullet points or diagrams idea",
      "narration": "Explanation of the core problem or concept."
    }}
  ]
}}

Keep the `visual_text` extremely short (like a slide title). Make the `narration` conversational, engaging, and clear. Limit to 4 to 5 scenes max.

<transcript>
{transcript}
</transcript>
"""
        return self._invoke_nova(system_prompt=prompt, user_prompt="Generate the explainer video JSON script.")

# Singleton instance
nova_client = NovaClient()
