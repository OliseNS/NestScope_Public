"""
API Client for NestScope Webapp
Communicates with FastAPI backend
"""

import requests
import json
import os
from typing import Generator, Dict, Any, Optional, List


# Backend URL - defaults to localhost for development
# On Railway, both services share the same container, so use localhost
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def ask_question_agentic_streaming(question: str, conversation_history: Optional[List[Dict[str, str]]] = None) -> Generator[Dict[str, Any], None, None]:
    """
    Stream chat responses from backend using SSE with agentic reasoning.
    Yields events as they arrive from the backend.

    Uses the agentic endpoint which provides:
    - Multi-step reasoning with validation
    - Self-correction (up to 3 attempts)
    - Detailed thinking process
    - HTML artifact generation

    Args:
        question: User's question
        conversation_history: List of previous messages [{"role": "user"/"assistant", "content": "..."}]
    """
    url = f"{BACKEND_URL}/ask/agentic/stream"  # CHANGED: Use agentic endpoint
    payload = {
        "question": question,
        "conversation_history": conversation_history or []
    }

    with requests.post(url, json=payload, stream=True, timeout=300) as response:
        response.raise_for_status()

        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                if line.startswith('data: '):
                    data = line[6:]  # Remove 'data: ' prefix
                    try:
                        event = json.loads(data)
                        yield event
                    except json.JSONDecodeError:
                        continue


# CV inference removed - models now run client-side with ONNX.js in the browser
# No server-side inference needed


def get_backend_config() -> Dict[str, Any]:
    """
    Get backend configuration including model name.

    Returns:
        Dict with config data like {"model": {"name": "..."}}
    """
    url = f"{BACKEND_URL}/config"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def get_stats_from_backend() -> Dict[str, Any]:
    """
    Get database statistics from backend.

    Returns:
        Dict with stats like min_year, max_year, total_colonies, etc.
    """
    url = f"{BACKEND_URL}/stats"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def get_example_images() -> List[str]:
    """
    Get list of example image filenames from backend.

    Returns:
        List of filenames like ["example1.jpg", "example2.jpg"]
    """
    url = f"{BACKEND_URL}/cv/examples"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()
    return data.get('examples', [])


def fetch_example_image(filename: str) -> Optional[bytes]:
    """
    Fetch a specific example image from backend.

    Args:
        filename: Name of the example image file

    Returns:
        Image bytes or None if not found
    """
    url = f"{BACKEND_URL}/cv/example/{filename}"

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.content
    except requests.RequestException:
        return None
