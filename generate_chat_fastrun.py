import os
import json
import asyncio
from dotenv import load_dotenv
import sys

# Add current directory to path so we can import NestChat components
sys.path.append(os.getcwd())

# Mock required env vars before importing main
os.environ['PASSWORD'] = 'mock_password'

from main import AgenticSQLChatbot, DB_PATH, MODEL_NAME

async def generate_fastrun_data():
    load_dotenv()
    
    # Use same params as main.py
    chatbot = AgenticSQLChatbot(db_path=DB_PATH, model=MODEL_NAME)
    
    prompts = [
        "Create a comprehensive dashboard showing: 1) Total bird and nest counts 2010-2021, 2) Top 5 species breakdown in 2021, and 3) Year-over-year growth rates",
        "Compare Brown Pelican, Laughing Gull, and Royal Tern population trends from 2010 to 2021. Show a multi-line chart with all three species.",
        "Show top 10 colonies by total bird count with their locations on a map",
        "Analyze colonies with declining populations. Show the decline trends in a chart and include metrics like percentage decrease and current status.",
        "Show the total bird count for Brown Pelican from 2015 to 2021",
        "What were the top 5 species by bird count in 2021?",
        "List all bird colonies in Louisiana with their coordinates",
        "Which colonies had decreasing bird counts over time?"
    ]
    
    results = []
    
    for prompt in prompts:
        print(f"Generating result for: {prompt}")
        try:
            full_response = ""
            sql_query = ""
            query_results = []
            thinking_steps = []
            
            async for chunk in chatbot.agentic_ask_stream(prompt):
                chunk_type = chunk.get('type')
                
                if chunk_type == 'thought':
                    thinking_steps.append(chunk.get('content'))
                elif chunk_type == 'sql':
                    sql_query = chunk.get('content')
                elif chunk_type == 'results':
                    query_results = chunk.get('data')
                elif chunk_type == 'answer_chunk':
                    full_response += chunk.get('content')
                elif chunk_type == 'answer_end':
                    full_response = chunk.get('clean_answer')
            
            results.append({
                "question": prompt,
                "answer": full_response.strip(),
                "sqlQuery": sql_query,
                "results": query_results,
                "thinkingSteps": thinking_steps
            })
            print(f"✓ Success")
        except Exception as e:
            print(f"✗ Failed: {e}")
            import traceback
            traceback.print_exc()
            
    with open("webapp/static/data/fastrun_chat.json", "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nSaved {len(results)} results to webapp/static/data/fastrun_chat.json")

if __name__ == "__main__":
    asyncio.run(generate_fastrun_data())
