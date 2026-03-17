"""
NestScope Public API - FastAPI Server
Provides NestChat (Text-to-SQL) and NestVision (Bird Detection) endpoints
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response, HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import sqlite3
import time
from datetime import datetime
from openai import OpenAI
import os
from pathlib import Path
from dotenv import load_dotenv
import json
import asyncio
import base64
import yaml
import logging
import re
from glob import glob

# Initialize logger
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Load environment variables
load_dotenv()

# Load configuration
CONFIG_PATH = Path(__file__).parent / "config.yaml"

def load_config():
    """Load configuration from YAML file with .env overrides"""
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)

    # Allow .env to override model name
    if os.getenv("MODEL_NAME"):
        config['model']['name'] = os.getenv("MODEL_NAME")
        logger.info(f"⚠️  MODEL_NAME override from .env: {config['model']['name']}")

    return config

config = load_config()
logger.info(f"✓ Loaded configuration from {CONFIG_PATH}")
logger.info(f"✓ Using model: {config['model']['name']}")

# Initialize OpenRouter client
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

# Initialize FastAPI app
app = FastAPI(
    title="NestScope Public API",
    description="AI-powered Gulf Coast avian monitoring - NestChat & NestVision",
    version="1.0.0"
)

# Password protection - MUST be set in environment
SITE_PASSWORD = os.getenv('PASSWORD')
if not SITE_PASSWORD or SITE_PASSWORD.strip() == '':
    raise ValueError("PASSWORD environment variable must be set for security")

# Secret key for sessions
SECRET_KEY = os.getenv('SECRET_KEY', os.urandom(24).hex())

# Add session middleware (must be added BEFORE CORS)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Authentication dependency
def require_authentication(request: Request):
    """Dependency to require password authentication for protected routes"""
    if not request.session.get('authenticated'):
        return None
    return True

# Mount static files and templates for webapp
app.mount("/static", StaticFiles(directory="webapp/static"), name="static")
app.mount("/models", StaticFiles(directory="models"), name="models")
templates = Jinja2Templates(directory="webapp/templates")

# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class QuestionRequest(BaseModel):
    question: str
    model: Optional[str] = None
    conversation_history: Optional[List[Dict[str, str]]] = None

class QueryResponse(BaseModel):
    sql_query: str
    results: Optional[List[Dict[str, Any]]]
    results_count: int
    answer: str
    error: Optional[str] = None
    show_chart: bool = False
    chart_type: Optional[str] = None
    show_map: bool = False

class SchemaResponse(BaseModel):
    tables: Dict[str, Any]

class StatsResponse(BaseModel):
    total_observations: int
    year_range: str
    total_colonies: int
    total_species: int
    states: List[str]
    observations_by_year: Dict[str, int]

class CVInferenceResponse(BaseModel):
    bird_count: int
    detections: List[Dict[str, Any]]
    species_summary: Dict[str, int] = {}
    annotated_image_base64: str
    message: str
    inference_time: float

class ExampleImagesResponse(BaseModel):
    examples: List[str]

# ============================================================================
# DATABASE CONNECTION
# ============================================================================

DB_PATH = os.getenv("DB_PATH", "data/bird_data_complete.db")
MODEL_NAME = config['model']['name']
PROMPT_PATH = Path(__file__).parent / "prompts" / "prompt.txt"
SQL_PROMPT_PATH = Path(__file__).parent / "prompts" / "sql_prompt.txt"
SQL_REASONING_PROMPT_PATH = Path(__file__).parent / "prompts" / "sql_prompt_reasoning.txt"
SQL_GENERATION_PROMPT_PATH = Path(__file__).parent / "prompts" / "sql_prompt_generation.txt"

def get_db_connection(read_only=True):
    """Get a read-only database connection"""
    if read_only:
        uri = f"file:{DB_PATH}?mode=ro"
        return sqlite3.connect(uri, uri=True, check_same_thread=False)
    else:
        return sqlite3.connect(DB_PATH, check_same_thread=False)

# ============================================================================
# SQL CHATBOT CLASS
# ============================================================================

class SQLChatbot:
    def __init__(self, db_path=DB_PATH, model=None, prompt_path=None):
        """Initialize the SQL chatbot"""
        self.db_path = db_path
        self.model = model or MODEL_NAME
        self.schema = None
        self.prompt_path = prompt_path or str(PROMPT_PATH)
        self.sql_prompt_path = SQL_PROMPT_PATH
        self.system_prompt = self._load_system_prompt()
        self.sql_prompt = self._load_sql_prompt()
        self.metadata = self._load_metadata()

    def _load_system_prompt(self):
        """Load the answer generation prompt"""
        try:
            with open(self.prompt_path, 'r', encoding='utf-8') as f:
                prompt = f.read()
            logger.info(f"✓ Answer prompt loaded from {self.prompt_path}")
            return prompt
        except FileNotFoundError:
            raise FileNotFoundError(f"System prompt file not found: {self.prompt_path}")

    def _load_sql_prompt(self):
        """Load the SQL generation prompt"""
        try:
            with open(self.sql_prompt_path, 'r', encoding='utf-8') as f:
                prompt = f.read()
            logger.info(f"✓ SQL prompt loaded from {self.sql_prompt_path}")
            return prompt
        except FileNotFoundError:
            raise FileNotFoundError(f"SQL prompt file not found: {self.sql_prompt_path}")

    def _load_metadata(self):
        """Load database metadata"""
        metadata_path = Path(self.db_path).parent / "database_metadata_enhanced.json"
        try:
            if os.path.exists(metadata_path):
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                json_size = len(json.dumps(metadata))
                token_estimate = json_size // 4
                logger.info(f"✓ Metadata loaded from {metadata_path.name} (~{token_estimate:,} tokens)")
                return metadata
        except Exception as e:
            logger.warning(f"⚠️ Failed to load metadata: {e}")
        return None

    def get_connection(self, read_only=True):
        """Get a database connection"""
        if read_only:
            uri = f"file:{self.db_path}?mode=ro"
            return sqlite3.connect(uri, uri=True, check_same_thread=False)
        else:
            return sqlite3.connect(self.db_path, check_same_thread=False)

    def get_database_schema(self):
        """Get the database schema"""
        if self.schema:
            return self.schema

        conn = self.get_connection()
        cursor = conn.cursor()

        schema_info = {'tables': {}}

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        for table in tables:
            cursor.execute(f"PRAGMA table_info({table})")
            columns = cursor.fetchall()

            cursor.execute(f"SELECT * FROM {table} LIMIT 3")
            samples = cursor.fetchall()

            schema_info['tables'][table] = {
                'columns': [
                    {
                        'name': col[1],
                        'type': col[2],
                        'notnull': col[3],
                        'pk': col[5]
                    }
                    for col in columns
                ],
                'sample_data': samples
            }

        conn.close()
        self.schema = schema_info
        return schema_info

    def _format_metadata_context(self):
        """Format metadata as context"""
        if not self.metadata:
            return "No metadata available."

        context = "# DATABASE SCHEMA\n\n"

        # Critical rules
        rules = self.metadata.get('critical_rules', [])
        if rules:
            context += "## CRITICAL RULES\n"
            for rule in rules:
                context += f"- {rule}\n"
            context += "\n"

        # Tables
        tables = self.metadata.get('tables', {})
        for table_name, table_info in tables.items():
            context += f"## {table_name}\n"
            if 'purpose' in table_info:
                context += f"Purpose: {table_info['purpose']}\n"
            if 'row_count' in table_info:
                context += f"Rows: {table_info['row_count']:,}\n"
            if 'key_columns' in table_info:
                context += f"Columns: {', '.join(table_info['key_columns'])}\n"
            if 'joins' in table_info:
                context += f"Joins: {', '.join(table_info['joins'])}\n"
            if 'query_hints' in table_info:
                context += f"Hints: {'; '.join(table_info['query_hints'])}\n"
            context += "\n"

        return context

    def generate_sql_query(self, question: str, conversation_history: list = None):
        """Generate SQL query from natural language question"""
        messages = [
            {"role": "system", "content": self.sql_prompt}
        ]

        # Add metadata context
        if self.metadata:
            messages.append({"role": "system", "content": self._format_metadata_context()})

        # Add conversation history
        if conversation_history:
            for msg in conversation_history[-6:]:
                messages.append(msg)

        messages.append({
            "role": "user",
            "content": f"Question: {question}\n\nGenerate SQL query as JSON:"
        })

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=config['model']['sql_temperature'],
                max_tokens=config['model']['sql_max_tokens']
            )

            response_text = response.choices[0].message.content.strip()

            # Parse JSON
            if response_text.startswith("```json"):
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif response_text.startswith("```"):
                response_text = response_text.split("```")[1].split("```")[0].strip()

            result = json.loads(response_text)
            sql_query = result.get("sql", "")

            if not sql_query:
                return "ERROR: No SQL in JSON response"

            # Validate read-only
            sql_upper = sql_query.strip().upper()
            if not (sql_upper.startswith('SELECT') or sql_upper.startswith('WITH')):
                return "ERROR: Invalid SQL - must start with SELECT or WITH"

            return sql_query

        except json.JSONDecodeError:
            logger.warning("JSON parsing failed, trying raw SQL extraction")
            if response_text.upper().startswith('SELECT') or response_text.upper().startswith('WITH'):
                return response_text
            return "ERROR: Could not parse SQL from response"
        except Exception as e:
            return f"ERROR: {e}"

    def execute_sql_query(self, sql_query: str):
        """Execute SQL query and return results as list of dicts"""
        conn = self.get_connection(read_only=True)
        conn.row_factory = sqlite3.Row  # Enable row factory for dictionary-like access

        try:
            cursor = conn.cursor()
            cursor.execute(sql_query)
            rows = cursor.fetchall()
            conn.close()

            # Convert to list of dictionaries
            results = [dict(row) for row in rows]
            return results, None
        except Exception as e:
            conn.close()
            return None, str(e)

    def _format_results_as_table(self, results: List[Dict[str, Any]], max_rows: int = 50) -> str:
        """Format list of dicts as a simple text table (replaces pandas to_string)"""
        if not results:
            return "No results found."

        # Header
        headers = list(results[0].keys())
        header_str = " | ".join(headers)
        separator = "-" * len(header_str)

        rows = []
        for row in results[:max_rows]:
            rows.append(" | ".join(str(row.get(h, "")) for h in headers))

        table = f"{header_str}\n{separator}\n" + "\n".join(rows)

        if len(results) > max_rows:
            table += f"\n\n... (Showing {max_rows} of {len(results)} rows)"

        return table

    async def generate_answer_stream(self, question: str, sql_query: str, results, conversation_history: list = None):
        """Generate natural language answer with streaming"""
        messages = [
            {"role": "system", "content": self.system_prompt}
        ]

        # Add conversation history
        if conversation_history:
            for msg in conversation_history[-6:]:
                messages.append(msg)

        # Build user message with results
        results_text = "No results found."
        if results:
            results_text = f"Query returned {len(results)} rows:\n\n"
            results_text += self._format_results_as_table(results, max_rows=50)

        user_message = f"""Question: {question}

SQL Query:
{sql_query}

Results:
{results_text}

Generate a natural language answer with appropriate visualizations."""

        messages.append({"role": "user", "content": user_message})

        try:
            stream = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=config['model']['temperature'],
                max_tokens=config['model']['max_tokens'],
                stream=True
            )

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            yield f"Error generating answer: {e}"

# ============================================================================
# AGENTIC SQL CHATBOT CLASS
# ============================================================================

class AgenticSQLChatbot(SQLChatbot):
    """Agentic Text-to-SQL Pipeline with self-correction"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_attempts = config.get('agentic', {}).get('max_attempts', 3)
        self.enable_reasoning = config.get('agentic', {}).get('enable_reasoning', True)

        # Load agentic prompts
        self.reasoning_prompt = self._load_phase_prompt("sql_prompt_reasoning.txt")
        self.generation_prompt = self._load_phase_prompt("sql_prompt_generation.txt")

    def _load_phase_prompt(self, filename):
        """Load a phase-specific prompt file"""
        try:
            path = Path(__file__).parent / "prompts" / filename
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"⚠️ {filename} not found, using fallback")
            return ""

    def _generate_error_guidance(self, error_message: str, sql_query: str, attempt: int) -> str:
        """Generate helpful error guidance for SQL correction"""
        guidance = f"Your previous SQL query failed with an error:\n\n"
        guidance += f"SQL:\n{sql_query}\n\n"
        guidance += f"Error: {error_message}\n\n"
        guidance += f"This is attempt {attempt} of {self.max_attempts}.\n\n"

        # Pattern-matched debugging hints
        error_lower = error_message.lower()

        if "syntax error" in error_lower or "near" in error_lower:
            guidance += "HINT: Check for:\n"
            guidance += "- Missing or extra parentheses\n"
            guidance += "- Missing commas in SELECT or GROUP BY clauses\n"
            guidance += "- Proper CTE structure (WITH keyword, named CTE, AS)\n"
        elif "no such table" in error_lower or "no such column" in error_lower:
            guidance += "HINT: Check for:\n"
            guidance += "- Correct table/column names (case-sensitive)\n"
            guidance += "- Use exact names from schema\n"
        elif "ambiguous column" in error_lower:
            guidance += "HINT: Use table aliases to disambiguate columns\n"
            guidance += "Example: SELECT t1.ColonyName, t2.SpeciesCode\n"
        elif "group by" in error_lower:
            guidance += "HINT: Ensure all non-aggregated columns are in GROUP BY\n"

        guidance += "\nGenerate a corrected SQL query as JSON."
        return guidance

    async def agentic_ask_stream(self, question: str, conversation_history: list = None):
        """Agentic pipeline with streaming and self-correction"""

        reasoning_plan = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                # Phase: SQL Generation
                if attempt == 1:
                    yield {
                        'type': 'thinking_step',
                        'step': 'generate_sql',
                        'attempt': attempt,
                        'content': "Generating query...",
                        'icon': '⚡'
                    }
                else:
                    yield {
                        'type': 'thinking_step',
                        'step': 'retry',
                        'attempt': attempt,
                        'content': f"Retrying with corrections (attempt {attempt}/{self.max_attempts})...",
                        'icon': '🔄'
                    }

                # Generate SQL
                sql_query = self.generate_sql_query(question, conversation_history)

                # Handle generation errors
                if sql_query.startswith("ERROR"):
                    if attempt < self.max_attempts:
                        if conversation_history is None:
                            conversation_history = []
                        conversation_history.append({
                            'role': 'system',
                            'content': f"Previous attempt failed: {sql_query}\n\nGenerate corrected SQL."
                        })
                        continue
                    else:
                        yield {'type': 'error', 'content': sql_query}
                        return

                yield {
                    'type': 'sql_generated',
                    'content': sql_query,
                    'attempt': attempt
                }

                # Execute query
                yield {
                    'type': 'thinking_step',
                    'step': 'execute',
                    'content': "Executing query...",
                    'icon': '🔍'
                }

                results, error = self.execute_sql_query(sql_query)

                # Handle execution errors
                if error:
                    if attempt < self.max_attempts:
                        yield {
                            'type': 'execution_error',
                            'attempt': attempt,
                            'error': error,
                            'sql': sql_query
                        }

                        # Add error guidance to conversation
                        if conversation_history is None:
                            conversation_history = []

                        error_guidance = self._generate_error_guidance(error, sql_query, attempt + 1)
                        conversation_history.append({'role': 'assistant', 'content': sql_query})
                        conversation_history.append({'role': 'user', 'content': error_guidance})
                        continue
                    else:
                        yield {
                            'type': 'error',
                            'content': f"Query execution failed after {self.max_attempts} attempts: {error}"
                        }
                        return

                # Success! Return results
                yield {
                    'type': 'results',
                    'data': results,
                    'count': len(results) if results is not None else 0
                }

                # Generate answer
                yield {'type': 'answer_start'}

                answer_chunks = []
                async for chunk in self.generate_answer_stream(question, sql_query, results, conversation_history):
                    answer_chunks.append(chunk)
                    yield {
                        'type': 'answer_chunk',
                        'content': chunk
                    }

                full_answer = ''.join(answer_chunks)
                yield {
                    'type': 'answer_end',
                    'clean_answer': full_answer
                }

                yield {'type': 'done'}
                return

            except Exception as e:
                if attempt < self.max_attempts:
                    logger.error(f"Attempt {attempt} failed: {e}")
                    continue
                else:
                    yield {'type': 'error', 'content': f"Pipeline failed: {e}"}
                    return

# ============================================================================
# INITIALIZE CHATBOT & CV DETECTOR
# ============================================================================

# Initialize chatbot instances
try:
    chatbot = SQLChatbot(db_path=DB_PATH, model=MODEL_NAME)
    agentic_chatbot = AgenticSQLChatbot(db_path=DB_PATH, model=MODEL_NAME)
    logger.info("✓ Chatbot instances initialized")
except Exception as e:
    logger.error(f"❌ Failed to initialize chatbot: {e}")
    raise

# Bird detector removed - now runs client-side with ONNX.js
# Models are served via /models/* endpoints for browser-based inference
logger.info("✓ CV models will run client-side (ONNX.js)")

def get_example_images():
    """Get list of example images from various possible locations"""
    # Try both possible locations
    possible_dirs = [
        Path(__file__).parent / "webapp" / "static" / "examples",
        Path(__file__).parent / "cv_tools" / "images",
        Path("/app/webapp/static/examples"), # Railway/Production
    ]
    
    for images_dir in possible_dirs:
        if images_dir.exists():
            image_files = []
            for ext in ['*.jpg', '*.jpeg', '*.png', '*.webp']:
                image_files.extend([f.name for f in images_dir.glob(ext)])
            
            if image_files:
                logger.info(f"✅ Found {len(image_files)} examples in {images_dir}")
                return sorted(list(set(image_files))) # Unique filenames

    logger.warning("⚠️ No examples directory found in any known location")
    return []

# ============================================================================
# API ENDPOINTS
# ============================================================================

# Authentication endpoints
@app.post("/api/auth")
async def authenticate(request: Request):
    """Verify password and set session"""
    try:
        data = await request.json()
        password = data.get('password', '')

        if password == SITE_PASSWORD:
            request.session['authenticated'] = True
            return JSONResponse({"success": True})
        else:
            return JSONResponse({"success": False, "error": "Incorrect password"}, status_code=401)
    except Exception as e:
        logger.error(f"Auth error: {e}")
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)


@app.post("/api/logout")
async def logout(request: Request):
    """Clear authentication session"""
    request.session.pop('authenticated', None)
    return JSONResponse({"success": True})


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Landing page with stats"""
    # Check authentication
    if not request.session.get('authenticated'):
        return templates.TemplateResponse("password.html", {"request": request}, status_code=401)

    try:
        conn = chatbot.get_connection()
        cursor = conn.cursor()

        # Get stats
        cursor.execute('SELECT SUM("# Adults") FROM "tblColonyTotals2010-2021_MayJuneCombined"')
        total_obs = cursor.fetchone()[0] or 0

        cursor.execute('SELECT MIN(Year), MAX(Year) FROM "tblColonyTotals2010-2021_MayJuneCombined"')
        min_year, max_year = cursor.fetchone()

        cursor.execute('SELECT COUNT(DISTINCT ColonyName) FROM "tblColonyTotals2010-2021_MayJuneCombined" WHERE ColonyName != ""')
        total_colonies = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(DISTINCT SpeciesCode) FROM "tblColonyTotals2010-2021_MayJuneCombined" WHERE SpeciesCode != ""')
        total_species = cursor.fetchone()[0]

        conn.close()

        stats = {
            "total_observations": int(total_obs),
            "min_year": min_year,
            "max_year": max_year,
            "total_colonies": total_colonies,
            "total_species": total_species
        }
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        stats = {
            "total_observations": 0,
            "min_year": 2010,
            "max_year": 2021,
            "total_colonies": 0,
            "total_species": 0
        }

    return templates.TemplateResponse("index.html", {
        "request": request,
        "stats": stats,
        "config": {"model": {"name": config['model']['name']}}
    })

@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    """NestChat interface"""
    # Check authentication
    if not request.session.get('authenticated'):
        return templates.TemplateResponse("password.html", {"request": request}, status_code=401)

    return templates.TemplateResponse("chat.html", {
        "request": request,
        "model_name": config['model']['name']
    })

@app.get("/vision", response_class=HTMLResponse)
async def vision_page(request: Request):
    """NestVision interface"""
    # Check authentication
    if not request.session.get('authenticated'):
        return templates.TemplateResponse("password.html", {"request": request}, status_code=401)

    return templates.TemplateResponse("vision.html", {
        "request": request
    })

@app.get("/api", response_class=HTMLResponse)
async def api_docs_redirect():
    """Redirect to API documentation"""
    return HTMLResponse(content="""
    <html>
        <head>
            <meta http-equiv="refresh" content="0; url=/docs" />
        </head>
        <body>
            <p>Redirecting to <a href="/docs">API Documentation</a>...</p>
        </body>
    </html>
    """)

@app.get("/health")
async def health():
    """Health check endpoint"""
    try:
        conn = chatbot.get_connection()
        conn.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database connection failed: {str(e)}")

@app.get("/config")
async def get_config():
    """Get server configuration"""
    # Hardcoded species mapping for SwiftID (matches models/classifier_swift.onnx)
    species_names = {
        "0": "American Oystercatcher", "1": "American White Pelican", 
        "2": "Black-crowned Night Heron", "3": "Black Skimmer", 
        "4": "Brown Pelican", "5": "Cattle Egret", "6": "Caspian Tern", 
        "7": "Double-crested Cormorant", "8": "Forster's Tern", 
        "9": "Great Blue Heron", "10": "Gull-billed Tern", 
        "11": "Great Egret", "12": "Great/Snowy Egret", 
        "13": "Laughing Gull", "14": "Least Tern", 
        "15": "Neotropic Cormorant", "16": "Reddish Egret", 
        "17": "Roseate Spoonbill", "18": "Royal Tern", 
        "19": "Sandwich Tern", "20": "Snowy Egret", 
        "21": "Sooty Tern", "22": "Tricolored Heron", 
        "23": "White-faced Ibis", "24": "White Ibis"
    }

    return {
        "model": {
            "name": config['model']['name'],
            "temperature": config['model']['temperature'],
            "max_tokens": config['model']['max_tokens']
        },
        "cv": {
            "model": config['cv'].get('model', 'models/swift_UQ_int8.onnx'),
            "classifier": config['cv'].get('classifier', 'models/classifier_swift.onnx'),
            "default_confidence": config['cv'].get('default_confidence', 0.30),
            "image_size": config['cv'].get('image_size', 1024),
            "species_names": species_names
        }
    }

@app.get("/api/species")
async def get_all_species():
    """Get list of all species from the database"""
    try:
        conn = chatbot.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT SpeciesCode, SpeciesName
            FROM tblSpeciesCodes
            ORDER BY SpeciesName
        """)
        species = [{"code": row[0], "name": row[1]} for row in cursor.fetchall() if row[0] and row[1]]
        conn.close()
        return species
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load species: {str(e)}")

@app.get("/schema", response_model=SchemaResponse)
async def get_schema():
    """Get database schema"""
    try:
        schema = chatbot.get_database_schema()
        return schema
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stats", response_model=StatsResponse)
async def get_stats():
    """Get database statistics"""
    try:
        conn = chatbot.get_connection()
        cursor = conn.cursor()

        # Total observations (bird counts from totals table)
        cursor.execute('SELECT SUM("# Adults") FROM "tblColonyTotals2010-2021_MayJuneCombined"')
        total_obs = cursor.fetchone()[0] or 0

        # Year range
        cursor.execute('SELECT MIN(Year), MAX(Year) FROM "tblColonyTotals2010-2021_MayJuneCombined"')
        min_year, max_year = cursor.fetchone()

        # Total colonies
        cursor.execute('SELECT COUNT(DISTINCT ColonyName) FROM "tblColonyTotals2010-2021_MayJuneCombined" WHERE ColonyName != ""')
        total_colonies = cursor.fetchone()[0]

        # Total species
        cursor.execute('SELECT COUNT(DISTINCT SpeciesCode) FROM "tblColonyTotals2010-2021_MayJuneCombined" WHERE SpeciesCode != ""')
        total_species = cursor.fetchone()[0]

        # States
        cursor.execute('SELECT DISTINCT State FROM "tblColonyTotals2010-2021_MayJuneCombined" WHERE State != "" ORDER BY State')
        states = [row[0] for row in cursor.fetchall()]

        # Observations by year
        cursor.execute('SELECT Year, SUM("# Adults") FROM "tblColonyTotals2010-2021_MayJuneCombined" GROUP BY Year ORDER BY Year')
        obs_by_year = {str(row[0]): int(row[1] or 0) for row in cursor.fetchall()}

        conn.close()

        return {
            "total_observations": total_obs,
            "year_range": f"{min_year}-{max_year}",
            "total_colonies": total_colonies,
            "total_species": total_species,
            "states": states,
            "observations_by_year": obs_by_year
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ask/agentic/stream")
async def ask_question_agentic_stream(question_request: QuestionRequest, request: Request):
    """
    Ask a question with agentic self-correction and streaming.
    Returns Server-Sent Events (SSE) with real-time progress.
    """
    # Check authentication
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    async def event_generator():
        try:
            if question_request.model:
                agentic_chatbot.model = question_request.model

            async for event in agentic_chatbot.agentic_ask_stream(
                question_request.question,
                conversation_history=question_request.conversation_history
            ):
                yield f"data: {json.dumps(event)}\n\n"
                await asyncio.sleep(0)

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@app.get("/models/swift.onnx")
async def get_detection_model(request: Request):
    """Serve detection model for client-side inference"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="Detection model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_UQ.onnx")
async def get_detection_model_uq(request: Request):
    """Serve alternative detection model (converted from swift_UQ.pt - experimental)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_UQ.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="Alternative detection model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_UQ_fp16.onnx")
async def get_detection_model_uq_fp16(request: Request):
    """Serve FP16 detection model for faster inference (~2x speedup)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_UQ_fp16.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="FP16 detection model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/classifier_swift.onnx")
async def get_classifier_model(request: Request):
    """Serve classifier model for client-side inference"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "classifier_swift.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="Classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/classifier_swift_int8.onnx")
async def get_classifier_model_int8(request: Request):
    """Serve INT8 quantized classifier model for client-side inference (experimental)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "classifier_swift_int8.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="INT8 classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_cls_UQ.onnx")
async def get_classifier_model_uq(request: Request):
    """Serve UQ classifier model (64 species) for client-side inference"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_cls_UQ.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="UQ classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_cls_UQ_fp16.onnx")
async def get_classifier_model_uq_fp16(request: Request):
    """Serve FP16 classifier model for faster inference (~2x speedup)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_cls_UQ_fp16.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="FP16 classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_UQ_int8.onnx")
async def get_detection_model_uq_int8(request: Request):
    """Serve INT8 quantized detection model for faster inference (~4x speedup, 70% smaller)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_UQ_int8.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="INT8 detection model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/swift_cls_UQ_int8.onnx")
async def get_classifier_model_uq_int8(request: Request):
    """Serve INT8 quantized classifier model for faster inference (~4x speedup, 70% smaller)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "swift_cls_UQ_int8.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="INT8 classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

@app.get("/models/cls_swift_int8.onnx")
async def get_classifier_cls_swift_int8(request: Request):
    """Serve cls_swift INT8 classifier model (25 Gulf Coast species, 1.6MB, 4x faster)"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    model_path = Path(__file__).parent / "models" / "cls_swift_int8.onnx"
    if not model_path.exists():
        raise HTTPException(status_code=404, detail="cls_swift INT8 classifier model not found")
    return FileResponse(model_path, media_type="application/octet-stream")

def find_image_path(filename: str):
    """Find the path of an image file in any of the possible locations"""
    possible_dirs = [
        Path(__file__).parent / "webapp" / "static" / "examples",
        Path(__file__).parent / "webapp" / "static" / "examples" / "annotated",
        Path(__file__).parent / "cv_tools" / "images",
        Path("/app/webapp/static/examples"),
    ]
    
    for images_dir in possible_dirs:
        image_path = images_dir / filename
        if image_path.exists():
            return image_path
    return None

@app.get("/cv/examples", response_model=ExampleImagesResponse)
async def get_cv_examples(request: Request):
    """Get list of example images for computer vision"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        examples = get_example_images()
        return {"examples": examples}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/cv/example/{filename}")
async def get_example_image(filename: str, request: Request):
    """Get an example image by filename from any location"""
    if not request.session.get('authenticated'):
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        image_path = find_image_path(filename)
        if not image_path:
            raise HTTPException(status_code=404, detail=f"Image {filename} not found")

        with open(image_path, "rb") as f:
            image_bytes = f.read()

        content_type = "image/jpeg"
        if filename.lower().endswith('.png'):
            content_type = "image/png"
        elif filename.lower().endswith('.webp'):
            content_type = "image/webp"

        return Response(content=image_bytes, media_type=content_type)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    logger.info(f"🚀 Starting NestScope Public on port {port}")
    logger.info(f"📊 Webapp: http://localhost:{port}")
    logger.info(f"🔌 API Docs: http://localhost:{port}/docs")
    uvicorn.run(app, host="0.0.0.0", port=port)
