"""
NestScope Web Application - Flask Server
Clean HTML/Tailwind frontend with artifact support
"""

from flask import Flask, render_template, request, Response, jsonify, send_from_directory, session, redirect, url_for
import json
import sys
import os
from io import BytesIO
from functools import wraps
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import webapp's API client
from api_client import (
    ask_question_agentic_streaming,
    get_backend_config,
    get_stats_from_backend,
    get_example_images,
    fetch_example_image
)

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max upload
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'nestscope-dev-key-change-in-production')

# Password protection - MUST be set in .env
SITE_PASSWORD = os.getenv('PASSWORD')

if not SITE_PASSWORD or SITE_PASSWORD.strip() == '':
    raise ValueError("PASSWORD environment variable must be set in .env file for security")

def require_password(f):
    """Decorator to require password authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('authenticated'):
            return render_template('password.html'), 401
        return f(*args, **kwargs)
    return decorated_function

# ============================================================================
# AUTHENTICATION
# ============================================================================

@app.route('/api/auth', methods=['POST'])
def authenticate():
    """Verify password and set session"""
    data = request.get_json()
    password = data.get('password', '')

    if password == SITE_PASSWORD:
        session['authenticated'] = True
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "error": "Incorrect password"}), 401


@app.route('/api/logout', methods=['POST'])
def logout():
    """Clear authentication session"""
    session.pop('authenticated', None)
    return jsonify({"success": True})


# ============================================================================
# ROUTES - Pages
# ============================================================================

@app.route('/')
@require_password
def index():
    """Landing page with feature cards and stats"""
    try:
        stats = get_stats_from_backend()
        config = get_backend_config()
    except Exception as e:
        print(f"Error fetching initial data: {e}")
        stats = {
            "min_year": 2010,
            "max_year": 2021,
            "total_colonies": 0,
            "total_species": 0,
            "total_observations": 0
        }
        config = {
            "model": {"name": "Unknown"}
        }

    return render_template('index.html', stats=stats, config=config)


@app.route('/chat')
@require_password
def chat():
    """NestChat interface with artifact support"""
    try:
        config = get_backend_config()
        model_name = config.get("model", {}).get("name", "Unknown")
    except:
        model_name = "Unknown"

    return render_template('chat.html', model_name=model_name)


@app.route('/vision')
@require_password
def vision():
    """NestVision interface for bird detection"""
    try:
        examples = get_example_images()
    except:
        examples = []

    return render_template('vision.html', examples=examples)




# ============================================================================
# HEALTH & STATUS
# ============================================================================

@app.route('/api/health')
def health_check():
    """Check health of webapp"""
    # Health check doesn't need auth - it's for monitoring/deployment
    return jsonify({"status": "ok", "service": "webapp"})




# ============================================================================
# API ROUTES - NestChat
# ============================================================================

@app.route('/api/chat/stream', methods=['POST'])
def chat_stream():
    """
    SSE streaming endpoint for NestChat.
    Streams AI responses with support for artifacts and conversation context.
    """
    # Check authentication for API access
    if not session.get('authenticated'):
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    question = data.get('question', '')
    conversation_history = data.get('conversation_history', [])

    if not question:
        return jsonify({"error": "No question provided"}), 400

    def generate():
        # Send keep-alive padding for some browsers
        yield ":" + " " * 2048 + "\n\n"

        try:
            # Stream events from backend with conversation history
            for event in ask_question_agentic_streaming(question, conversation_history=conversation_history):
                yield f"data: {json.dumps(event)}\n\n"

            # Always send done event to close the connection
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

    response = Response(generate(), mimetype='text/event-stream')
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['X-Accel-Buffering'] = 'no'  # Disable nginx buffering
    response.headers['Connection'] = 'keep-alive'
    return response


# ============================================================================
# API ROUTES - NestVision
# ============================================================================

# CV inference endpoint removed - models now run client-side with ONNX.js
# No server-side processing needed


@app.route('/api/vision/examples')
def vision_examples():
    """Get list of example images"""
    if not session.get('authenticated'):
        return jsonify({"error": "Unauthorized"}), 401

    try:
        examples = get_example_images()
        return jsonify({"examples": examples})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/vision/example/<path:filename>')
def vision_example_image(filename):
    """Fetch a specific example image"""
    if not session.get('authenticated'):
        return jsonify({"error": "Unauthorized"}), 401

    try:
        image_bytes = fetch_example_image(filename)
        if image_bytes:
            return Response(image_bytes, mimetype='image/jpeg')
        else:
            return jsonify({"error": "Image not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================================
# STATIC FILE SERVING
# ============================================================================

@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory('static', filename)


@app.route('/cv_tools/images/examples/<path:filename>')
def serve_example_image(filename):
    """Serve example images for NestVision"""
    if not session.get('authenticated'):
        return jsonify({"error": "Unauthorized"}), 401

    import os
    examples_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'cv_tools', 'images', 'examples')
    return send_from_directory(examples_dir, filename)


@app.route('/models/<path:filename>')
def serve_model(filename):
    """Serve ONNX models for client-side inference"""
    if not session.get('authenticated'):
        return jsonify({"error": "Unauthorized"}), 401

    import os
    models_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'models')
    return send_from_directory(models_dir, filename)


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    # Get port from environment (Railway sets this) or default to 8501
    port = int(os.getenv('WEBAPP_PORT', 8501))

    print("\n" + "="*50)
    print("  NestScope Web Application")
    print("="*50)
    print(f"\n  Backend:  http://localhost:8000")
    print(f"  Frontend: http://localhost:{port}")
    print(f"\n  Ctrl+C to stop\n")

    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
