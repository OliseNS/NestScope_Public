/**
 * NestChat - Claude-Inspired Chat Interface
 * Handles SSE streaming, reasoning display, artifacts (tables, charts, maps)
 */

class NestChat {
    constructor() {
        this.messages = [];
        this.currentEventSource = null;
        this.conversationHistory = [];
        this.artifactIframes = [];

        this.chatMessages = document.getElementById('chat-messages');
        this.chatInput = document.getElementById('chat-input');
        this.sendBtn = document.getElementById('send-btn');
        this.clearBtn = document.getElementById('clear-chat-btn');
        this.downloadBtn = document.getElementById('download-chat-btn');

        // Throttle control for smooth scrolling
        this.lastScrollTime = 0;
        this.scrollThrottle = 150; // ms between scroll calls
        this.pendingScroll = false;

        this.setupEventListeners();
        this.autoResizeTextarea();
        this.setupScrollButton();

        // Listen for theme changes to update artifacts
        window.addEventListener('themechange', () => {
            this.updateArtifactThemes();
        });

        // ESC key to exit fullscreen (YouTube-style)
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                // Exit any fullscreen maps
                const fullscreenMap = document.querySelector('.map-container.fullscreen');
                if (fullscreenMap) {
                    const btn = fullscreenMap.querySelector('.map-fullscreen-btn');
                    if (btn) btn.click();
                }

                // Exit any fullscreen artifacts
                const fullscreenArtifact = document.querySelector('.artifact-container.fullscreen');
                if (fullscreenArtifact) {
                    const btn = fullscreenArtifact.querySelector('.artifact-fullscreen-btn');
                    if (btn) btn.click();
                }
            }
        });
    }

    setupEventListeners() {
        // Send message
        this.sendBtn.addEventListener('click', () => this.sendMessage());

        // Enter to send, Shift+Enter for new line
        this.chatInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // Auto-resize textarea
        this.chatInput.addEventListener('input', () => this.autoResizeTextarea());

        // Clear chat
        this.clearBtn.addEventListener('click', () => this.clearChat());

        // Download chat
        this.downloadBtn.addEventListener('click', () => this.showDownloadModal());

        // Example prompts
        document.querySelectorAll('.example-prompt').forEach(btn => {
            btn.addEventListener('click', () => {
                const prompt = btn.getAttribute('data-prompt');
                this.chatInput.value = prompt;
                this.sendMessage();
            });
        });
    }

    autoResizeTextarea() {
        this.chatInput.style.height = 'auto';
        this.chatInput.style.height = Math.min(this.chatInput.scrollHeight, 200) + 'px';
    }

    async sendMessage() {
        const question = this.chatInput.value.trim();

        // Prevent sending if empty or already streaming
        if (!question) {
            console.log('Empty message, not sending');
            return;
        }

        if (this.currentEventSource !== null) {
            console.log('Already streaming, waiting...');
            return;
        }

        // Check for fast-run results first
        const isExample = await this.checkFastrun(question);
        if (isExample) {
            return;
        }

        // Mark as streaming
        this.currentEventSource = true;

        // Hide welcome if first message
        const welcomeSection = document.querySelector('.welcome-section');
        if (welcomeSection) {
            welcomeSection.remove();
        }

        // Add user message
        this.addUserMessage(question);

        // Clear input
        this.chatInput.value = '';
        this.autoResizeTextarea();

        // Disable input while processing
        this.setInputState(false);

        // Add assistant message placeholder
        const messageDiv = this.addAssistantMessage();

        // Start streaming
        try {
            await this.streamResponse(question, messageDiv);
        } catch (error) {
            console.error('Send message error:', error);
            this.setInputState(true);
            this.currentEventSource = null;
        }
    }

    addUserMessage(text) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message user';
        messageDiv.innerHTML = `
            <div class="message-content">${this.escapeHtml(text)}</div>
        `;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();

        // Add to conversation history
        this.conversationHistory.push({
            role: 'user',
            content: text
        });

        return messageDiv;
    }

    async checkFastrun(question) {
        try {
            const response = await fetch('/static/data/fastrun_chat.json');
            if (!response.ok) return false;

            const fastrunData = await response.json();
            const normalizedQuestion = question.toLowerCase().trim();

            const match = fastrunData.find(p => p.question.toLowerCase().trim() === normalizedQuestion);

            if (match) {
                console.log('✓ Found pre-run result for:', question);

                // Hide welcome if first message
                const welcomeSection = document.querySelector('.welcome-section');
                if (welcomeSection) {
                    welcomeSection.remove();
                }

                this.addUserMessage(question);
                this.chatInput.value = '';
                this.autoResizeTextarea();

                const messageDiv = this.addAssistantMessage(true);
                const contentDiv = messageDiv.querySelector('.message-content');
                const thinkingIndicator = messageDiv.querySelector('.thinking-indicator');

                const { cleanAnswer, artifacts } = this.parseArtifacts(match.answer);
                
                // 1. Simulate thinking for 1.5s before starting the stream
                setTimeout(() => {
                    thinkingIndicator.remove();
                    contentDiv.style.display = 'block';

                    // 2. Natural word-by-word streaming
                    let currentText = '';
                    const words = cleanAnswer.split(/(\s+)/); // Preserve spaces
                    let wordIndex = 0;

                    const streamInterval = setInterval(() => {
                        if (wordIndex < words.length) {
                            currentText += words[wordIndex];
                            
                            // Only render if we just finished a word or tag
                            if (words[wordIndex].trim().length > 0 || wordIndex === words.length - 1) {
                                contentDiv.innerHTML = this.formatMarkdown(currentText);
                            }

                            wordIndex++;

                            // 3. Smooth scrolling during stream (throttled automatically)
                            this.scrollToBottom();
                        } else {
                            clearInterval(streamInterval);
                            
                            // Final render to ensure markdown is perfect
                            contentDiv.innerHTML = this.formatMarkdown(cleanAnswer);

                            // Add reasoning (Hidden initially)
                            if (match.thinkingSteps || match.sqlQuery) {
                                this.addReasoningSection(messageDiv, match.thinkingSteps || [], match.sqlQuery);
                            }

                            // 4. Render artifacts only AFTER text stream finishes for stability
                            if (artifacts && artifacts.length > 0) {
                                artifacts.forEach(artifact => {
                                    this.renderArtifact(messageDiv, artifact);
                                });
                            }

                            // Render other components
                            if (match.results && match.results.length > 0) {
                                this.renderDataTable(messageDiv, match.results);
                                this.renderMap(messageDiv, match.results);
                            }

                            this.conversationHistory.push({
                                role: 'assistant',
                                content: cleanAnswer
                            });

                            this.scrollToBottom();
                        }
                    }, 40); // 40ms for steady, readable streaming
                }, 1500); // 1.5s initial "thinking" delay

                return true;
            }
        } catch (error) {
            console.warn('Pre-run check failed:', error);
        }
        return false;
    }

    addAssistantMessage(isFastrun = false) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant';
        messageDiv.setAttribute('data-start-time', Date.now());
        messageDiv.innerHTML = `
            <div class="message-timer" style="font-size: 0.75rem; color: var(--text-secondary); margin-bottom: 0.5rem; opacity: 0.7;">
                <span class="timer-text">${isFastrun ? '<span class="fastrun-badge" style="background: rgba(123, 171, 174, 0.2); color: #7BABAE; padding: 2px 6px; border-radius: 4px; font-weight: 600; font-size: 0.65rem; text-transform: uppercase;">fastrun</span>' : '0s'}</span>
            </div>
            <div class="thinking-indicator">
                <span>Thinking</span>
                <div class="thinking-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                </div>
            </div>
            <div class="message-content" style="display: none;"></div>
        `;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();

        // Only start timer if NOT pre-run
        if (!isFastrun) {
            this.startMessageTimer(messageDiv);
        }

        return messageDiv;
    }

    startMessageTimer(messageDiv) {
        const startTime = parseInt(messageDiv.getAttribute('data-start-time'));
        const timerElement = messageDiv.querySelector('.timer-text');

        const updateTimer = () => {
            const elapsed = Math.floor((Date.now() - startTime) / 1000);
            const minutes = Math.floor(elapsed / 60);
            const seconds = elapsed % 60;

            if (minutes > 0) {
                timerElement.textContent = `${minutes}m ${seconds}s`;
            } else {
                timerElement.textContent = `${seconds}s`;
            }
        };

        const intervalId = setInterval(updateTimer, 1000);
        messageDiv.setAttribute('data-timer-id', intervalId);

        // Store timer control method on messageDiv
        messageDiv.stopTimer = () => {
            clearInterval(intervalId);
        };
    }

    async streamResponse(question, messageDiv) {
        const thinkingIndicator = messageDiv.querySelector('.thinking-indicator');
        const contentDiv = messageDiv.querySelector('.message-content');

        let fullAnswer = '';
        let sqlQuery = '';
        let results = null;
        let thinkingSteps = [];

        try {
            // Use fetch with POST to send conversation history
            const response = await fetch('/ask/agentic/stream', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    question: question,
                    conversation_history: this.conversationHistory
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            const processStream = async () => {
                try {
                    while (true) {
                        const { done, value } = await reader.read();

                        if (done) {
                            // Stream ended - ensure input is re-enabled
                            this.setInputState(true);
                            this.currentEventSource = null;
                            break;
                        }

                        buffer += decoder.decode(value, { stream: true });
                        const lines = buffer.split('\n');
                        buffer = lines.pop(); // Keep incomplete line in buffer

                        for (const line of lines) {
                            if (line.startsWith('data: ')) {
                                const data = line.slice(6);
                                try {
                                    const event = JSON.parse(data);
                                    this.handleStreamEvent(event, messageDiv, thinkingIndicator, contentDiv, {
                                        fullAnswer,
                                        sqlQuery,
                                        results,
                                        thinkingSteps
                                    });

                                    // Update references
                                    if (event.type === 'answer_chunk') {
                                        fullAnswer += event.content;
                                    } else if (event.type === 'sql_query' || event.type === 'sql_generated') {
                                        sqlQuery = event.content;
                                    } else if (event.type === 'results') {
                                        results = event.data;  // Backend sends results in 'data' field, not 'content'
                                        console.log('📊 Results event received:', results ? results.length : 0, 'rows');
                                        console.log('📊 First row sample:', results && results[0] ? results[0] : 'No data');

                                        // Immediately render table and map when results arrive
                                        // This ensures they show even if answer_end doesn't trigger properly
                                        if (results && Array.isArray(results) && results.length > 0) {
                                            console.log('✅ Rendering table and map immediately...');

                                            // Only render if not already rendered (check by looking for existing containers)
                                            const existingTable = messageDiv.querySelector('.data-table-container');
                                            const existingMap = messageDiv.querySelector('.map-container');

                                            if (!existingTable) {
                                                console.log('📋 Rendering data table...');
                                                this.renderDataTable(messageDiv, results);
                                            } else {
                                                console.log('⚠️ Table already exists, skipping');
                                            }

                                            if (!existingMap) {
                                                console.log('🗺️ Rendering map...');
                                                this.renderMap(messageDiv, results);
                                            } else {
                                                console.log('⚠️ Map already exists, skipping');
                                            }
                                        } else {
                                            console.warn('❌ Results not valid for rendering:', {
                                                hasResults: !!results,
                                                isArray: Array.isArray(results),
                                                length: results ? results.length : 0
                                            });
                                        }
                                    } else if (event.type === 'thinking_step' || event.type === 'question_analysis' || event.type === 'validation_result') {
                                        // Collect all thinking/reasoning steps
                                        if (event.content) {
                                            thinkingSteps.push(event.content);
                                        } else if (event.reasoning) {
                                            thinkingSteps.push(event.reasoning);
                                        }
                                    } else if (event.type === 'answer_end') {
                                        if (event.clean_answer) {
                                            fullAnswer = event.clean_answer;
                                        }

                                        // Parse and extract artifacts from answer
                                        const { cleanAnswer, artifacts } = this.parseArtifacts(fullAnswer);
                                        contentDiv.innerHTML = this.formatMarkdown(cleanAnswer);

                                        // Add to conversation history (without artifact blocks)
                                        this.conversationHistory.push({
                                            role: 'assistant',
                                            content: cleanAnswer
                                        });

                                        // Add reasoning section
                                        if (thinkingSteps.length > 0 || sqlQuery) {
                                            this.addReasoningSection(messageDiv, thinkingSteps, sqlQuery);
                                        }

                                        // Render HTML artifacts (charts only - NOT maps)
                                        if (artifacts && artifacts.length > 0) {
                                            artifacts.forEach(artifact => {
                                                this.renderArtifact(messageDiv, artifact);
                                            });
                                        }

                                        // Render data table and map ONLY if not already rendered
                                        // (they may have been rendered when results event arrived)
                                        if (results && results.length > 0) {
                                            const existingTable = messageDiv.querySelector('.data-table-container');
                                            const existingMap = messageDiv.querySelector('.map-container');

                                            if (!existingTable) {
                                                this.renderDataTable(messageDiv, results);
                                            }
                                            if (!existingMap) {
                                                this.renderMap(messageDiv, results);
                                            }
                                        }

                                        this.scrollToBottom();
                                    } else if (event.type === 'done') {
                                        // Stop timer when completely done
                                        if (messageDiv.stopTimer) {
                                            messageDiv.stopTimer();
                                        }
                                        // Re-enable input
                                        this.setInputState(true);
                                        this.currentEventSource = null;
                                    }
                                } catch (e) {
                                    console.error('Error parsing SSE data:', e, data);
                                }
                            }
                        }
                    }
                } catch (error) {
                    console.error('Stream reading error:', error);
                    this.handleStreamError(messageDiv, thinkingIndicator, contentDiv, error);
                }
            };

            await processStream();

        } catch (error) {
            console.error('Stream error:', error);
            this.handleStreamError(messageDiv, thinkingIndicator, contentDiv, error);
        }
    }

    handleStreamEvent(event, messageDiv, thinkingIndicator, contentDiv, state) {
        switch (event.type) {
            case 'thinking_step':
            case 'question_analysis':
            case 'validation_result':
                // These are handled in the reasoning section
                this.scrollToBottom();
                break;

            case 'sql_generated':
            case 'sql_query':
                // Handled in main loop
                break;

            case 'results':
                // Handled in main loop
                break;

            case 'answer_start':
                thinkingIndicator.remove();
                contentDiv.style.display = 'block';
                break;

            case 'answer_chunk':
                // Update full answer reference
                state.fullAnswer += event.content;
                
                // Throttle markdown rendering for performance
                const now = Date.now();
                if (!this.lastRenderTime || now - this.lastRenderTime > 150) {
                    const displayText = this.hideArtifactsDuringStreaming(state.fullAnswer);
                    contentDiv.innerHTML = this.formatMarkdown(displayText);
                    this.lastRenderTime = now;
                    this.scrollToBottom();
                }
                break;

            case 'answer_end':
                // Handled in main loop
                break;

            case 'query_error':
                contentDiv.innerHTML = `<div style="color: #F04438;">Query error: ${this.escapeHtml(event.content)}</div>`;
                contentDiv.style.display = 'block';
                thinkingIndicator.remove();
                break;

            case 'error':
                this.handleStreamError(messageDiv, thinkingIndicator, contentDiv, new Error(event.content));
                break;

            case 'done':
                // Handled in main loop
                break;
        }
    }

    handleStreamError(messageDiv, thinkingIndicator, contentDiv, error) {
        console.error('Stream error:', error);
        messageDiv.classList.add('message-error');
        contentDiv.innerHTML = `Error: ${this.escapeHtml(error.message)}<br><small>Please make sure the backend is running.</small>`;
        thinkingIndicator.remove();
        contentDiv.style.display = 'block';
        this.setInputState(true);
        this.currentEventSource = null;
    }

    addReasoningSection(messageDiv, thinkingSteps, sqlQuery) {
        const reasoningDiv = document.createElement('div');
        reasoningDiv.className = 'reasoning-section';

        let stepsHTML = '';
        if (thinkingSteps.length > 0) {
            stepsHTML = thinkingSteps.map(step =>
                `<div class="reasoning-step">${this.escapeHtml(step)}</div>`
            ).join('');
        }

        if (sqlQuery) {
            stepsHTML += `
                <div class="reasoning-step">
                    <strong>SQL Query:</strong><br>
                    <code>${this.escapeHtml(sqlQuery)}</code>
                </div>
            `;
        }

        reasoningDiv.innerHTML = `
            <div class="reasoning-header">
                <div class="reasoning-title">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"/>
                    </svg>
                    <span>Show reasoning</span>
                </div>
                <div class="reasoning-toggle">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/>
                    </svg>
                </div>
            </div>
            <div class="reasoning-content">
                <div class="reasoning-steps">
                    ${stepsHTML}
                </div>
            </div>
        `;

        // Toggle functionality
        const header = reasoningDiv.querySelector('.reasoning-header');
        header.addEventListener('click', () => {
            reasoningDiv.classList.toggle('expanded');
        });

        messageDiv.appendChild(reasoningDiv);
        this.scrollToBottom();
    }

    hideArtifactsDuringStreaming(text) {
        /**
         * Replace artifact blocks with loading animations during streaming.
         * Show a clean placeholder so users know something is being built.
         * Also shows a preview of the code as it streams.
         */
        const artifactRegex = /```(?:artifact|html)\n([\s\S]*?)(?:```|$)/gi;

        let artifactCount = 0;
        const textWithPlaceholders = text.replace(artifactRegex, (match, code) => {
            artifactCount++;
            
            // Show the LATEST part of the code as it streams (tail)
            let codePreview = code.trim();
            const maxLength = 800; // Increased to show more context
            if (codePreview.length > maxLength) {
                // Show the end of the code so it "scrolls" automatically
                codePreview = '... ' + codePreview.substring(codePreview.length - maxLength);
            }
            
            return `\n\n<div class="artifact-loading" data-artifact-index="${artifactCount}">
                <div class="artifact-loading-content">
                    <pre class="code-streaming-preview"><code>${this.escapeHtml(codePreview)}</code></pre>
                </div>
                <div class="artifact-loading-text">
                    <span class="loading-spinner-small"></span>
                    Generating visualization... This may take a few seconds.
                </div>
            </div>\n\n`;
        });

        return textWithPlaceholders;
    }

    parseArtifacts(text) {
        /**
         * Parse artifact blocks from AI response.
         * Supports both ```artifact and ```html blocks for maximum compatibility.
         * This ensures visualizations always render, regardless of which format the AI uses.
         * Returns: { cleanAnswer: string, artifacts: array }
         */
        const artifacts = [];

        // Match both ```artifact and ```html blocks (case-insensitive)
        // This handles cases where the AI might output either format
        const artifactRegex = /```(?:artifact|html)\n([\s\S]*?)```/gi;

        let match;
        let cleanAnswer = text;

        // Extract all artifacts
        while ((match = artifactRegex.exec(text)) !== null) {
            const htmlContent = match[1].trim();

            // Only add if it contains actual HTML (has < and > tags)
            if (htmlContent.includes('<') && htmlContent.includes('>')) {
                artifacts.push({
                    html: htmlContent,
                    id: 'artifact-' + Date.now() + '-' + artifacts.length
                });
            }
        }

        // Remove artifact blocks from answer (both ```artifact and ```html)
        cleanAnswer = text.replace(artifactRegex, '').trim();

        return { cleanAnswer, artifacts };
    }

    renderArtifact(messageDiv, artifact) {
        /**
         * Render an HTML artifact in an isolated iframe with theme-aware styling.
         */
        const artifactContainer = document.createElement('div');
        artifactContainer.className = 'artifact-container loading';
        artifactContainer.id = artifact.id;

        // Create skeleton loader
        const skeleton = document.createElement('div');
        skeleton.className = 'artifact-skeleton';
        skeleton.innerHTML = `
            <div class="skeleton-header"></div>
            <div class="skeleton-body">
                <div class="skeleton-bar"></div>
                <div class="skeleton-bar"></div>
                <div class="skeleton-bar"></div>
                <div class="skeleton-bar"></div>
            </div>
        `;
        artifactContainer.appendChild(skeleton);

        // Create header with reload and fullscreen buttons
        const header = document.createElement('div');
        header.className = 'artifact-header';
        header.style.display = 'none'; // Hidden until loaded
        header.innerHTML = `
            <div class="artifact-title">Visualization</div>
            <div style="display: flex; gap: 0.5rem;">
                <button class="artifact-reload-btn" title="Reload visualization">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
                    </svg>
                </button>
                <button class="artifact-fullscreen-btn" title="Fullscreen">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4"/>
                    </svg>
                </button>
            </div>
        `;

        // Create iframe for isolated rendering
        const iframe = document.createElement('iframe');
        iframe.className = 'artifact-iframe';
        iframe.sandbox = 'allow-scripts allow-same-origin';
        iframe.style.display = 'none'; // Hidden until loaded

        // Inject theme-aware styles into artifact HTML
        const themedHTML = this.injectThemeStyles(artifact.html);

        // Use Blob URL for large artifacts to avoid srcdoc size limits (typically ~2MB)
        // This prevents truncation issues with complex visualizations
        if (themedHTML.length > 50000) { // Lowered threshold to 50KB for safety
            try {
                const blob = new Blob([themedHTML], { type: 'text/html' });
                const blobURL = URL.createObjectURL(blob);
                iframe.src = blobURL;

                // Clean up blob URL after iframe is fully rendered (increased delay for stability)
                iframe.addEventListener('load', () => {
                    setTimeout(() => {
                        URL.revokeObjectURL(blobURL);
                    }, 10000); // Wait 10 seconds to ensure scripts/resources are done
                }, { once: true });
            } catch (e) {
                console.warn('Blob URL creation failed, falling back to srcdoc:', e);
                iframe.srcdoc = themedHTML;
            }
        } else {
            iframe.srcdoc = themedHTML;
        }

        artifactContainer.appendChild(header);
        artifactContainer.appendChild(iframe);
        messageDiv.appendChild(artifactContainer);

        // Force iframe content to render by writing to document
        // This ensures the content displays immediately
        setTimeout(() => {
            if (!iframe.src && iframe.srcdoc) {
                try {
                    const doc = iframe.contentDocument || iframe.contentWindow.document;
                    doc.open();
                    doc.write(iframe.srcdoc);
                    doc.close();
                } catch (e) {
                    console.warn('Could not force iframe render:', e);
                }
            }
        }, 50);

        // Auto-adjust iframe height after load
        iframe.addEventListener('load', () => {
            // Wait for scripts (like Chart.js) to fully execute and render
            setTimeout(() => {
                // Remove loading state
                artifactContainer.classList.remove('loading');
                skeleton.remove();
                header.style.display = 'flex';
                iframe.style.display = 'block';

                // Function to adjust height with improved retry logic
                let lastHeight = 0;
                const adjustHeight = (retryCount = 0) => {
                    try {
                        const iframeDoc = iframe.contentDocument || iframe.contentWindow.document;
                        const height = iframeDoc.body.scrollHeight;

                        // Check if content is actually rendered (not just loaded)
                        const hasCanvas = iframeDoc.querySelector('canvas');
                        const hasSVG = iframeDoc.querySelector('svg');
                        const hasContent = height > 100 || hasCanvas || hasSVG;

                        // Prevent runaway height growth - if height keeps increasing, stop retrying
                        if (lastHeight > 0 && height > lastHeight * 1.5 && retryCount > 0) {
                            console.warn('Chart height growing too fast, stopping adjustment at', lastHeight);
                            iframe.style.height = Math.min(lastHeight, 600) + 'px';
                            iframe.style.maxHeight = '600px';
                            iframe.style.overflow = 'auto';
                            return;
                        }

                        lastHeight = height;

                        // If content isn't ready and we haven't retried too many times, try again
                        if (!hasContent && retryCount < 5) {
                            setTimeout(() => adjustHeight(retryCount + 1), 300);
                            return;
                        }

                        // Set height with padding, capped at 600px
                        const finalHeight = Math.min(height + 20, 600);
                        iframe.style.height = finalHeight + 'px';
                        iframe.style.maxHeight = '600px';
                        iframe.style.overflow = 'auto';

                        console.log(`Iframe height set to ${finalHeight}px (content: ${height}px)`);
                    } catch (e) {
                        // Cross-origin restrictions - use default height
                        iframe.style.height = '500px';
                        iframe.style.maxHeight = '600px';
                    }
                };

                adjustHeight();

                // Scroll to show the fully loaded artifact (force to ensure it executes)
                this.scrollToBottom(true);
            }, 500); // Wait 500ms for scripts to execute
        });

        // Add error handler for iframe loading failures
        iframe.addEventListener('error', () => {
            console.error('Iframe failed to load');
            artifactContainer.classList.remove('loading');
            skeleton.innerHTML = '<div style="padding: 2rem; text-align: center; color: var(--text-secondary);">Failed to load visualization. Please refresh the page.</div>';
        });

        // Add reload functionality
        const reloadBtn = header.querySelector('.artifact-reload-btn');
        reloadBtn.addEventListener('click', () => {
            // Show loading state
            artifactContainer.classList.add('loading');
            iframe.style.display = 'none';

            // Recreate skeleton
            const newSkeleton = document.createElement('div');
            newSkeleton.className = 'artifact-skeleton';
            newSkeleton.innerHTML = `
                <div class="skeleton-header"></div>
                <div class="skeleton-body">
                    <div class="skeleton-bar"></div>
                    <div class="skeleton-bar"></div>
                    <div class="skeleton-bar"></div>
                    <div class="skeleton-bar"></div>
                </div>
            `;
            artifactContainer.insertBefore(newSkeleton, iframe);

            // Reload iframe
            if (iframe.src) {
                iframe.src = iframe.src; // Reload blob URL
            } else {
                iframe.srcdoc = iframe.srcdoc; // Reload srcdoc
            }
        });

        // Add fullscreen functionality
        const fullscreenBtn = header.querySelector('.artifact-fullscreen-btn');
        fullscreenBtn.addEventListener('click', () => {
            this.toggleArtifactFullscreen(artifactContainer, iframe);
        });

        // Store iframe reference for theme updates
        if (!this.artifactIframes) this.artifactIframes = [];
        this.artifactIframes.push(iframe);
    }

    toggleArtifactFullscreen(container, iframe) {
        if (container.classList.contains('fullscreen')) {
            // Exit fullscreen - restore to original parent
            container.classList.remove('fullscreen');
            iframe.style.height = Math.min(iframe.contentDocument.body.scrollHeight + 20, 600) + 'px';

            // Restore to original parent
            if (container._originalParent) {
                if (container._originalNextSibling) {
                    container._originalParent.insertBefore(container, container._originalNextSibling);
                } else {
                    container._originalParent.appendChild(container);
                }
                delete container._originalParent;
                delete container._originalNextSibling;
            }

            // Re-enable body scroll
            document.body.style.overflow = '';

            // Update button icon
            const btn = container.querySelector('.artifact-fullscreen-btn');
            btn.innerHTML = `
                <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4"/>
                </svg>
            `;
        } else {
            // Enter fullscreen - move to body (YouTube-style)
            // Store original parent and position
            container._originalParent = container.parentElement;
            container._originalNextSibling = container.nextSibling;

            // Move to body to escape container constraints
            document.body.appendChild(container);

            // Apply fullscreen class
            container.classList.add('fullscreen');
            iframe.style.height = '100vh';

            // Disable body scroll
            document.body.style.overflow = 'hidden';

            // Update button icon to close
            const btn = container.querySelector('.artifact-fullscreen-btn');
            btn.innerHTML = `
                <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
                </svg>
            `;
        }
    }

    injectThemeStyles(html) {
        /**
         * Inject theme CSS variables into artifact HTML so colors match UI theme.
         */
        const theme = document.documentElement.getAttribute('data-theme') || 'light';

        // Get current theme colors
        const styles = getComputedStyle(document.documentElement);
        const bgPrimary = styles.getPropertyValue('--bg-primary').trim();
        const bgSecondary = styles.getPropertyValue('--bg-secondary').trim();
        const textPrimary = styles.getPropertyValue('--text-primary').trim();
        const textSecondary = styles.getPropertyValue('--text-secondary').trim();
        const brandPrimary = styles.getPropertyValue('--brand-primary').trim();
        const accentCoastal = styles.getPropertyValue('--accent-coastal').trim();
        const accentOcean = styles.getPropertyValue('--accent-ocean').trim();
        const surfaceBase = styles.getPropertyValue('--surface-base').trim();
        const surfaceBorder = styles.getPropertyValue('--surface-border').trim();

        // Theme-aware style injection
        const themeStyles = `
            <style>
                :root {
                    --theme-bg-primary: ${bgPrimary};
                    --theme-bg-secondary: ${bgSecondary};
                    --theme-text-primary: ${textPrimary};
                    --theme-text-secondary: ${textSecondary};
                    --theme-brand: ${brandPrimary};
                    --theme-coastal: ${accentCoastal};
                    --theme-ocean: ${accentOcean};
                    --theme-surface: ${surfaceBase};
                    --theme-border: ${surfaceBorder};
                }
                body {
                    background: var(--theme-bg-primary, #fdfbf7) !important;
                    color: var(--theme-text-primary, #2a2520) !important;
                }
                h1, h2, h3, h4, h5, h6 {
                    color: var(--theme-text-primary, #2a2520) !important;
                }
                .card, .dashboard-card {
                    background: var(--theme-surface, #ffffff) !important;
                    border-color: var(--theme-border, rgba(101, 87, 68, 0.15)) !important;
                    color: var(--theme-text-primary, #2a2520) !important;
                }
                .metric-value {
                    color: var(--theme-text-primary, #2a2520) !important;
                }
                .metric-label {
                    color: var(--theme-text-secondary, #5c5247) !important;
                }
            </style>
        `;

        // Insert theme styles after <head> tag
        if (html.includes('<head>')) {
            return html.replace('<head>', '<head>' + themeStyles);
        } else if (html.includes('<html>')) {
            return html.replace('<html>', '<html><head>' + themeStyles + '</head>');
        } else {
            // No html/head tags - wrap entire content
            return `<!DOCTYPE html><html><head>${themeStyles}</head><body>${html}</body></html>`;
        }
    }

    updateArtifactThemes() {
        /**
         * Update all artifact iframes when theme changes.
         */
        if (!this.artifactIframes) return;

        this.artifactIframes.forEach(iframe => {
            try {
                const iframeDoc = iframe.contentDocument || iframe.contentWindow.document;
                const theme = document.documentElement.getAttribute('data-theme') || 'light';

                // Get current theme colors
                const styles = getComputedStyle(document.documentElement);

                // Update CSS variables in iframe
                const root = iframeDoc.documentElement;
                root.style.setProperty('--theme-bg-primary', styles.getPropertyValue('--bg-primary'));
                root.style.setProperty('--theme-bg-secondary', styles.getPropertyValue('--bg-secondary'));
                root.style.setProperty('--theme-text-primary', styles.getPropertyValue('--text-primary'));
                root.style.setProperty('--theme-text-secondary', styles.getPropertyValue('--text-secondary'));
                root.style.setProperty('--theme-brand', styles.getPropertyValue('--brand-primary'));
                root.style.setProperty('--theme-coastal', styles.getPropertyValue('--accent-coastal'));
                root.style.setProperty('--theme-ocean', styles.getPropertyValue('--accent-ocean'));
                root.style.setProperty('--theme-surface', styles.getPropertyValue('--surface-base'));
                root.style.setProperty('--theme-border', styles.getPropertyValue('--surface-border'));
            } catch (e) {
                console.warn('Could not update artifact theme:', e);
            }
        });
    }

    renderDataTable(messageDiv, data) {
        if (!data || data.length === 0) return;

        const tableContainer = document.createElement('div');
        tableContainer.className = 'data-table-container';

        const tableId = 'table-' + Date.now();
        const columns = Object.keys(data[0]);

        tableContainer.innerHTML = `
            <div class="data-table-header">
                <div class="data-table-title">Data Results (${data.length} rows)</div>
                <div class="table-actions">
                    <button class="table-btn" onclick="nestChat.downloadCSV('${tableId}')">
                        <svg width="14" height="14" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="display: inline; vertical-align: middle; margin-right: 4px;">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
                        </svg>
                        CSV
                    </button>
                </div>
            </div>
            <div class="data-table-scroll">
                <table class="data-table" id="${tableId}">
                    <thead>
                        <tr>
                            ${columns.map(col => `<th>${this.escapeHtml(col)}</th>`).join('')}
                        </tr>
                    </thead>
                    <tbody>
                        ${data.map(row => `
                            <tr>
                                ${columns.map(col => `<td>${this.escapeHtml(String(row[col] ?? ''))}</td>`).join('')}
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;

        messageDiv.appendChild(tableContainer);
        this.scrollToBottom();
    }

    renderMap(messageDiv, data) {
        if (!data || data.length === 0) return;

        // Helper function to get latitude from row (supports multiple column name variations)
        const getLat = (row) => {
            return row.Latitude || row.latitude || row.Lat || row.lat || row.LAT;
        };

        // Helper function to get longitude from row (supports multiple column name variations)
        const getLon = (row) => {
            return row.Longitude || row.longitude || row.Lon || row.lon || row.LON ||
                   row.Lng || row.lng || row.LNG;
        };

        // Check for latitude/longitude columns
        const hasCoords = data.some(row => getLat(row) && getLon(row));

        if (!hasCoords) {
            console.log('No coordinate data found in results - map not rendered');
            return;
        }

        // Create a unique signature for this dataset to prevent duplicates
        // Use simple hash format instead of JSON to avoid CSS selector issues
        const dataSignature = data.slice(0, 3).map(row => `${getLat(row)},${getLon(row)}`).join('|');

        // Check for existing map that's fully initialized (has data-initialized attribute)
        const existingMap = messageDiv.querySelector(`.map-container[data-signature="${dataSignature}"][data-initialized="true"]`);

        if (existingMap) {
            console.log('⚠️ Map with this data already exists and is initialized, skipping duplicate render');
            return;
        }

        // Check if map is currently being initialized
        const pendingMap = messageDiv.querySelector(`.map-container[data-signature="${dataSignature}"][data-initializing="true"]`);
        if (pendingMap) {
            console.log('⚠️ Map is currently being initialized, skipping duplicate render');
            return;
        }

        console.log('✅ Rendering map with', data.length, 'data points');

        // Create map container
        const mapContainer = document.createElement('div');
        mapContainer.className = 'map-container';
        const mapId = 'map-' + Date.now();
        mapContainer.id = mapId;
        mapContainer.setAttribute('data-signature', dataSignature);
        mapContainer.setAttribute('data-initializing', 'true');

        // Add fullscreen button
        const fullscreenBtn = document.createElement('button');
        fullscreenBtn.className = 'map-fullscreen-btn';
        fullscreenBtn.innerHTML = `
            <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4"/>
            </svg>
        `;
        fullscreenBtn.title = 'Toggle fullscreen';
        mapContainer.appendChild(fullscreenBtn);

        messageDiv.appendChild(mapContainer);
        this.scrollToBottom();

        // Render map
        setTimeout(() => {
            const validCoords = data.filter(row => {
                const lat = parseFloat(getLat(row));
                const lon = parseFloat(getLon(row));
                return !isNaN(lat) && !isNaN(lon);
            });

            if (validCoords.length === 0) {
                console.warn('No valid coordinates found in data');
                // Remove the empty map container
                mapContainer.remove();
                return;
            }

            // Calculate center
            const avgLat = validCoords.reduce((sum, row) =>
                sum + parseFloat(getLat(row)), 0) / validCoords.length;
            const avgLon = validCoords.reduce((sum, row) =>
                sum + parseFloat(getLon(row)), 0) / validCoords.length;

            // Initialize map
            const map = L.map(mapId).setView([avgLat, avgLon], 7);

            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '© OpenStreetMap contributors'
            }).addTo(map);

            // Add markers with rich popups
            validCoords.forEach(row => {
                const lat = parseFloat(getLat(row));
                const lon = parseFloat(getLon(row));

                // Build popup HTML with ALL data from the row
                let popupHTML = '<div style="min-width: 200px; max-width: 300px;">';

                // Get all columns except Lat/Lon (filter out all variations)
                const latLonFields = ['Latitude', 'latitude', 'Lat', 'lat', 'LAT',
                                      'Longitude', 'longitude', 'Lon', 'lon', 'LON',
                                      'Lng', 'lng', 'LNG'];

                // Filter out statistical/trend columns that don't describe the location
                const excludedFields = [
                    ...latLonFields,
                    'first_count', 'last_count', 'first_year', 'last_year',
                    'net_change', 'pct_change', 'total_birds', 'total_nests',
                    'species_count', 'avg_birds', 'max_birds', 'min_birds',
                    'query_type', 'label', 'growth_rate', 'count'
                ];

                // Only include descriptive columns (name, state, species)
                const descriptiveColumns = Object.keys(row).filter(col => {
                    const colLower = col.toLowerCase();
                    return !excludedFields.includes(col) &&
                           (colLower.includes('name') || colLower.includes('state') ||
                            colLower.includes('species') || colLower.includes('region') ||
                            colLower.includes('habitat') || colLower.includes('type'));
                });

                const columns = descriptiveColumns.length > 0 ? descriptiveColumns :
                               Object.keys(row).filter(col => !latLonFields.includes(col)).slice(0, 3);

                // Add each field to popup
                columns.forEach(col => {
                    const value = row[col];
                    if (value !== null && value !== undefined && value !== '') {
                        // Format column name (remove underscores, capitalize)
                        const displayName = col
                            .replace(/_/g, ' ')
                            .replace(/\b\w/g, l => l.toUpperCase());

                        // Format value
                        let displayValue = value;
                        if (typeof value === 'number') {
                            displayValue = value.toLocaleString();
                        }

                        // Add to popup with nice formatting
                        if (col === 'ColonyName' || col.toLowerCase().includes('name')) {
                            popupHTML += `<div style="font-size: 1.1em; font-weight: 600; margin-bottom: 8px; color: #7BABAE;">${displayValue}</div>`;
                        } else {
                            popupHTML += `
                                <div style="margin: 6px 0; padding: 4px 0; border-bottom: 1px solid #eee;">
                                    <div style="font-size: 0.75em; color: #666; text-transform: uppercase; letter-spacing: 0.5px;">${displayName}</div>
                                    <div style="font-size: 0.95em; font-weight: 500; color: #333; margin-top: 2px;">${displayValue}</div>
                                </div>
                            `;
                        }
                    }
                });

                // Add coordinates at the bottom
                popupHTML += `
                    <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #ddd; font-size: 0.75em; color: #888; display: flex; align-items: center; gap: 4px;">
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="12" r="3"/></svg>
                        ${lat.toFixed(4)}, ${lon.toFixed(4)}
                    </div>
                `;

                popupHTML += '</div>';

                L.circleMarker([lat, lon], {
                    radius: 8,
                    fillColor: '#7BABAE',
                    color: '#fff',
                    weight: 2,
                    opacity: 1,
                    fillOpacity: 0.8
                }).bindPopup(popupHTML, {
                    maxWidth: 350,
                    className: 'custom-popup'
                }).addTo(map);
            });

            // Fullscreen toggle (YouTube-style)
            let isFullscreen = false;
            fullscreenBtn.addEventListener('click', () => {
                isFullscreen = !isFullscreen;

                if (isFullscreen) {
                    // Enter fullscreen - move to body to escape container constraints
                    // Store original parent and position
                    mapContainer._originalParent = mapContainer.parentElement;
                    mapContainer._originalNextSibling = mapContainer.nextSibling;

                    // Move to body
                    document.body.appendChild(mapContainer);

                    // Apply fullscreen class
                    mapContainer.classList.add('fullscreen');

                    // Disable body scroll
                    document.body.style.overflow = 'hidden';

                    // Update button icon
                    fullscreenBtn.innerHTML = `
                        <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
                        </svg>
                    `;
                    fullscreenBtn.title = 'Exit fullscreen';
                } else {
                    // Exit fullscreen - restore to original parent
                    mapContainer.classList.remove('fullscreen');

                    // Restore to original parent
                    if (mapContainer._originalParent) {
                        if (mapContainer._originalNextSibling) {
                            mapContainer._originalParent.insertBefore(mapContainer, mapContainer._originalNextSibling);
                        } else {
                            mapContainer._originalParent.appendChild(mapContainer);
                        }
                        delete mapContainer._originalParent;
                        delete mapContainer._originalNextSibling;
                    }

                    // Re-enable body scroll
                    document.body.style.overflow = '';

                    // Update button icon
                    fullscreenBtn.innerHTML = `
                        <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4"/>
                        </svg>
                    `;
                    fullscreenBtn.title = 'Toggle fullscreen';
                }

                // Invalidate map size to fix rendering issues
                setTimeout(() => map.invalidateSize(), 100);
            });

            // Mark map as fully initialized
            mapContainer.setAttribute('data-initialized', 'true');
            mapContainer.removeAttribute('data-initializing');
            console.log('✅ Map fully initialized with', validCoords.length, 'markers');
        }, 100);
    }

    downloadCSV(tableId) {
        const table = document.getElementById(tableId);
        if (!table) return;

        let csv = '';
        const rows = table.querySelectorAll('tr');

        rows.forEach(row => {
            const cols = row.querySelectorAll('td, th');
            const rowData = Array.from(cols).map(col => {
                let data = col.textContent;
                // Escape quotes and wrap in quotes if contains comma
                data = data.replace(/"/g, '""');
                if (data.includes(',') || data.includes('\n')) {
                    data = `"${data}"`;
                }
                return data;
            });
            csv += rowData.join(',') + '\n';
        });

        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `nestchat-data-${Date.now()}.csv`;
        a.click();
        URL.revokeObjectURL(url);

        showToast('CSV downloaded successfully', 'success');
    }

    clearChat() {
        if (!confirm('Clear all messages?')) return;

        // Remove all messages
        const messages = this.chatMessages.querySelectorAll('.message, .welcome-section');
        messages.forEach(msg => msg.remove());

        // Re-add welcome section
        const welcomeSection = document.createElement('div');
        welcomeSection.className = 'welcome-section';
        welcomeSection.innerHTML = `
            <h2 class="welcome-title">Ask me anything about Gulf Coast bird data</h2>
            <p class="welcome-subtitle">11 years • 592 colonies • 73 species • 2010-2021</p>
            <div class="example-prompts">
                <button class="example-prompt" data-prompt="Show the total bird count for Brown Pelican from 2015 to 2021">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z"/>
                    </svg>
                    Brown Pelican population trends 2015-2021
                </button>
                <button class="example-prompt" data-prompt="What were the top 5 species by bird count in 2021?">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 00 2-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/>
                    </svg>
                    Top 5 species by count in 2021
                </button>
                <button class="example-prompt" data-prompt="List all bird colonies in Louisiana with their coordinates">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/>
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/>
                    </svg>
                    Louisiana colonies with coordinates
                </button>
                <button class="example-prompt" data-prompt="Which colonies had decreasing bird counts over time?">
                    <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6"/>
                    </svg>
                    Colonies with declining populations
                </button>
            </div>
        `;
        this.chatMessages.appendChild(welcomeSection);

        // Re-setup example prompt listeners
        welcomeSection.querySelectorAll('.example-prompt').forEach(btn => {
            btn.addEventListener('click', () => {
                const prompt = btn.getAttribute('data-prompt');
                this.chatInput.value = prompt;
                this.sendMessage();
            });
        });

        // Clear conversation history
        this.conversationHistory = [];

        showToast('Chat cleared', 'success');
    }

    showDownloadModal() {
        const messages = Array.from(this.chatMessages.querySelectorAll('.message'));
        if (messages.length === 0) {
            showToast('No messages to download', 'info');
            return;
        }

        // Count Q&A pairs
        const qaPairs = [];
        for (let i = 0; i < messages.length; i++) {
            if (messages[i].classList.contains('user')) {
                const question = messages[i].querySelector('.message-content').textContent.trim();
                let answer = '';
                if (i + 1 < messages.length && messages[i + 1].classList.contains('assistant')) {
                    answer = messages[i + 1].querySelector('.message-content').textContent.trim().substring(0, 100);
                    qaPairs.push({ index: i, question, answer });
                    i++; // Skip the assistant message
                }
            }
        }

        // Create modal
        const modal = document.createElement('div');
        modal.className = 'download-modal';
        modal.style.cssText = 'position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 10000;';

        let qaPairsList = '';
        qaPairs.forEach((pair, idx) => {
            qaPairsList += `
                <label style="display: flex; align-items: flex-start; padding: 0.75rem; margin: 0.5rem 0; background: var(--surface-base); border: 1px solid var(--surface-border); border-radius: 8px; cursor: pointer;">
                    <input type="checkbox" class="qa-checkbox" data-index="${pair.index}" checked style="margin-right: 0.75rem; margin-top: 0.25rem;">
                    <div style="flex: 1;">
                        <div style="font-weight: 600; color: var(--text-primary); margin-bottom: 0.25rem;">Q${idx + 1}: ${this.escapeHtml(pair.question.substring(0, 80))}${pair.question.length > 80 ? '...' : ''}</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(pair.answer)}${pair.answer.length >= 100 ? '...' : ''}</div>
                    </div>
                </label>
            `;
        });

        modal.innerHTML = `
            <div style="background: var(--bg-primary); border-radius: 12px; padding: 2rem; max-width: 600px; width: 90%; max-height: 80vh; overflow-y: auto; box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
                <h2 style="margin: 0 0 1rem 0; color: var(--text-primary); font-size: 1.25rem;">Download Conversation</h2>
                <p style="margin-bottom: 1.5rem; color: var(--text-secondary); font-size: 0.9rem;">Select which conversations to include in the download:</p>

                <div style="margin-bottom: 1.5rem;">
                    <button id="select-all-btn" style="padding: 0.5rem 1rem; border: 1px solid var(--surface-border); background: var(--surface-base); color: var(--text-primary); border-radius: 6px; cursor: pointer; margin-right: 0.5rem; font-size: 0.9rem;">Select All</button>
                    <button id="deselect-all-btn" style="padding: 0.5rem 1rem; border: 1px solid var(--surface-border); background: var(--surface-base); color: var(--text-primary); border-radius: 6px; cursor: pointer; font-size: 0.9rem;">Deselect All</button>
                </div>

                <div style="max-height: 300px; overflow-y: auto; margin-bottom: 1.5rem;">
                    ${qaPairsList}
                </div>

                <div style="display: flex; gap: 0.75rem; justify-content: flex-end;">
                    <button id="cancel-download-btn" style="padding: 0.75rem 1.5rem; border: 1px solid var(--surface-border); background: var(--surface-base); color: var(--text-secondary); border-radius: 8px; cursor: pointer; font-weight: 500;">Cancel</button>
                    <button id="confirm-download-btn" style="padding: 0.75rem 1.5rem; border: none; background: var(--brand-primary); color: white; border-radius: 8px; cursor: pointer; font-weight: 600;">Download Selected</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        // Event listeners
        modal.querySelector('#select-all-btn').addEventListener('click', () => {
            modal.querySelectorAll('.qa-checkbox').forEach(cb => cb.checked = true);
        });

        modal.querySelector('#deselect-all-btn').addEventListener('click', () => {
            modal.querySelectorAll('.qa-checkbox').forEach(cb => cb.checked = false);
        });

        modal.querySelector('#cancel-download-btn').addEventListener('click', () => {
            modal.remove();
        });

        modal.querySelector('#confirm-download-btn').addEventListener('click', () => {
            const selectedIndices = Array.from(modal.querySelectorAll('.qa-checkbox:checked')).map(cb => parseInt(cb.getAttribute('data-index')));
            modal.remove();
            if (selectedIndices.length === 0) {
                showToast('No conversations selected', 'info');
                return;
            }
            this.downloadChat(selectedIndices);
        });

        // Close on background click
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.remove();
            }
        });
    }

    downloadChat(selectedIndices = null) {
        const messages = Array.from(this.chatMessages.querySelectorAll('.message'));
        if (messages.length === 0) {
            showToast('No messages to download', 'info');
            return;
        }

        const today = new Date();
        const dateString = today.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
        const timeString = today.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });

        // Build HTML that looks like the actual chat interface
        let html = `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NestChat Conversation - ${dateString}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1"></script>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }

        :root {
            --bg-primary: #1a1a1a;
            --bg-secondary: #252525;
            --text-primary: #e8e8e8;
            --text-secondary: #b3b3b3;
            --text-tertiary: #808080;
            --brand-primary: #7BABAE;
            --accent-coastal: #537C8A;
            --surface-base: #2a2a2a;
            --surface-border: rgba(255, 255, 255, 0.1);
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen', 'Ubuntu', 'Cantarell', sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
            padding: 0;
            margin: 0;
        }

        .header {
            background: linear-gradient(135deg, #537C8A 0%, #7BABAE 100%);
            color: white;
            padding: 2rem;
            box-shadow: 0 4px 16px rgba(0,0,0,0.3);
        }

        .header h1 {
            font-size: 1.5rem;
            font-weight: 600;
            margin-bottom: 0.25rem;
        }

        .header .subtitle {
            font-size: 0.875rem;
            opacity: 0.9;
        }

        .container {
            max-width: 900px;
            margin: 0 auto;
            padding: 2rem 1.5rem;
        }

        .message {
            margin-bottom: 2rem;
            animation: fadeIn 0.3s ease;
        }

        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }

        .message.user .message-content {
            background: var(--surface-base);
            border: 1.5px solid rgba(123, 171, 174, 0.4);
            border-radius: 12px;
            padding: 1rem 1.25rem;
            display: inline-block;
            max-width: 85%;
            font-size: 0.95rem;
            color: var(--text-primary);
            word-wrap: break-word;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        }

        .message.assistant {
            margin-left: 0;
        }

        .message.assistant .message-content {
            color: var(--text-primary);
            font-size: 0.95rem;
            line-height: 1.7;
        }

        .message.assistant .message-content p {
            margin-bottom: 1rem;
        }

        .message.assistant .message-content ul,
        .message.assistant .message-content ol {
            margin: 1rem 0 1rem 1.5rem;
        }

        .message.assistant .message-content li {
            margin-bottom: 0.5rem;
        }

        .message.assistant .message-content code {
            background: rgba(255,255,255,0.08);
            padding: 0.2rem 0.4rem;
            border-radius: 4px;
            font-family: 'Monaco', 'Menlo', 'Courier New', monospace;
            font-size: 0.875rem;
            color: var(--text-primary);
        }

        .message.assistant .message-content pre {
            background: var(--surface-base);
            border: 1px solid var(--surface-border);
            border-radius: 8px;
            padding: 1rem;
            overflow-x: auto;
            margin: 1rem 0;
        }

        .message.assistant .message-content pre code {
            background: none;
            padding: 0;
        }

        .message.assistant .message-content strong {
            font-weight: 600;
            color: var(--text-primary);
        }

        .message.assistant .message-content h1,
        .message.assistant .message-content h2,
        .message.assistant .message-content h3,
        .message.assistant .message-content h4 {
            color: var(--text-primary);
            margin: 1.5rem 0 1rem 0;
            font-weight: 600;
        }

        .message.assistant .message-content h1 { font-size: 1.5rem; }
        .message.assistant .message-content h2 { font-size: 1.25rem; }
        .message.assistant .message-content h3 { font-size: 1.1rem; }
        .message.assistant .message-content h4 { font-size: 1rem; }

        .message.assistant .message-content blockquote {
            border-left: 3px solid var(--brand-primary);
            padding-left: 1rem;
            margin: 1rem 0;
            color: var(--text-secondary);
            font-style: italic;
        }

        .message.assistant .message-content a {
            color: var(--brand-primary);
            text-decoration: none;
        }

        .message.assistant .message-content a:hover {
            text-decoration: underline;
        }

        .data-table {
            width: 100%;
            border-collapse: collapse;
            margin: 1.5rem 0;
            font-size: 0.875rem;
            background: var(--surface-base);
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        }

        .data-table th {
            background: var(--bg-secondary);
            padding: 0.75rem 1rem;
            text-align: left;
            font-weight: 600;
            color: var(--text-primary);
            border-bottom: 2px solid var(--surface-border);
        }

        .data-table td {
            padding: 0.75rem 1rem;
            border-bottom: 1px solid var(--surface-border);
            color: var(--text-secondary);
        }

        .data-table tbody tr:hover {
            background: rgba(123, 171, 174, 0.15);
        }

        .data-table tbody tr:last-child td {
            border-bottom: none;
        }

        .artifact-container {
            margin: 1.5rem 0;
            border: 1px solid var(--surface-border);
            border-radius: 12px;
            overflow: hidden;
            background: var(--surface-base);
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            min-height: 300px;
            will-change: height;
        }

        .map-container {
            margin: 1.5rem 0;
            border: 1px solid var(--surface-border);
            border-radius: 12px;
            overflow: hidden;
            background: var(--surface-base);
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            height: 500px;
            position: relative;
        }

        .data-table-container {
            margin: 1.5rem 0;
            border: 1px solid var(--surface-border);
            border-radius: 12px;
            overflow: hidden;
            background: var(--surface-base);
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        }

        .data-table-header {
            background: var(--bg-secondary);
            padding: 1rem 1.25rem;
            border-bottom: 1px solid var(--surface-border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .data-table-title {
            font-weight: 600;
            color: var(--text-primary);
            font-size: 0.95rem;
        }

        .data-table-scroll {
            max-height: 500px;
            overflow: auto;
        }

        /* Markdown table styling */
        .message-content table {
            width: 100%;
            border-collapse: collapse;
            margin: 1.5rem 0;
            font-size: 0.9rem;
            background: var(--bg-secondary);
            border-radius: 8px;
            overflow: hidden;
        }

        .message-content table thead {
            background: rgba(123, 171, 174, 0.15);
        }

        .message-content table th {
            padding: 0.75rem 1rem;
            text-align: left;
            font-weight: 600;
            color: var(--text-primary);
            border-bottom: 2px solid var(--surface-border);
        }

        .message-content table td {
            padding: 0.75rem 1rem;
            color: var(--text-secondary);
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }

        .message-content table tbody tr:hover {
            background: rgba(123, 171, 174, 0.05);
        }

        .message-content table tbody tr:last-child td {
            border-bottom: none;
        }

        /* Code block styling */
        .message-content pre {
            background: var(--bg-secondary);
            padding: 1rem;
            border-radius: 8px;
            overflow-x: auto;
            margin: 1rem 0;
        }

        .message-content code {
            font-family: 'SF Mono', Monaco, 'Cascadia Code', 'Roboto Mono', 'Source Code Pro', Menlo, Consolas, 'Courier New', monospace;
            font-size: 0.875rem;
        }

        .message-content p code {
            background: var(--bg-secondary);
            padding: 0.2rem 0.4rem;
            border-radius: 4px;
            font-size: 0.85rem;
        }

        /* List styling */
        .message-content ul, .message-content ol {
            margin: 1rem 0;
            padding-left: 1.5rem;
        }

        .message-content li {
            margin: 0.5rem 0;
            color: var(--text-secondary);
        }

        /* Headers */
        .message-content h1, .message-content h2, .message-content h3,
        .message-content h4, .message-content h5, .message-content h6 {
            margin: 1.5rem 0 1rem 0;
            color: var(--text-primary);
            font-weight: 600;
        }

        .message-content h1 { font-size: 1.5rem; }
        .message-content h2 { font-size: 1.25rem; }
        .message-content h3 { font-size: 1.1rem; }

        /* Blockquotes */
        .message-content blockquote {
            border-left: 3px solid var(--brand-primary);
            padding-left: 1rem;
            margin: 1rem 0;
            color: var(--text-secondary);
            font-style: italic;
        }

        /* Horizontal rules */
        .message-content hr {
            border: none;
            border-top: 1px solid var(--surface-border);
            margin: 2rem 0;
        }

        .footer {
            text-align: center;
            padding: 3rem 2rem 2rem;
            color: var(--text-tertiary);
            font-size: 0.875rem;
            border-top: 1px solid var(--surface-border);
            margin-top: 3rem;
        }

        .footer .logo {
            font-size: 1.25rem;
            font-weight: 600;
            color: var(--brand-primary);
            margin-bottom: 0.5rem;
        }

        @media print {
            .header { background: var(--brand-primary); }
            .message { page-break-inside: avoid; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>NestChat Conversation</h1>
        <div class="subtitle">Exported on ${dateString} at ${timeString}</div>
    </div>

    <div class="container">`;

        // Filter and generate messages
        let messageCount = 0;
        for (let i = 0; i < messages.length; i++) {
            const msg = messages[i];

            // Skip if not in selected indices
            if (selectedIndices && !selectedIndices.includes(i)) {
                continue;
            }

            const isUser = msg.classList.contains('user');

            if (isUser) {
                const contentDiv = msg.querySelector('.message-content');
                const question = contentDiv ? contentDiv.textContent.trim() : '';

                html += `
        <div class="message user">
            <div class="message-content">${this.escapeHtml(question)}</div>
        </div>`;

                // Get the next message (assistant response)
                // ALWAYS include the assistant response if the user message is selected
                if (i + 1 < messages.length && messages[i + 1].classList.contains('assistant')) {
                    i++; // Move to assistant message
                    const assistantMsg = messages[i];
                    const answerDiv = assistantMsg.querySelector('.message-content');
                    const answer = answerDiv ? answerDiv.innerHTML : '';

                    html += `
        <div class="message assistant">
            <div class="message-content">
                ${answer}
            </div>`;

                    // Include data tables
                    const tableContainers = assistantMsg.querySelectorAll('.data-table-container');
                    tableContainers.forEach((container) => {
                        html += container.outerHTML;
                    });

                    // Include artifacts
                    const artifacts = assistantMsg.querySelectorAll('.artifact-iframe');
                    artifacts.forEach((iframe) => {
                        // Get artifact HTML from srcdoc or src
                        let artifactHTML = iframe.srcdoc;
                        if (!artifactHTML && iframe.src && iframe.src.startsWith('blob:')) {
                            // If using blob URL, try to get from content document
                            try {
                                const doc = iframe.contentDocument || iframe.contentWindow.document;
                                artifactHTML = doc.documentElement.outerHTML;
                            } catch (e) {
                                artifactHTML = '<p>Artifact could not be exported</p>';
                            }
                        }

                        html += `
            <div class="artifact-container">
                ${artifactHTML}
            </div>`;
                    });

                    // Include maps
                    const maps = assistantMsg.querySelectorAll('.map-container');
                    maps.forEach((mapContainer) => {
                        const mapId = mapContainer.id;
                        html += `
            <div class="map-container" id="${mapId}-export">
                <div style="padding: 2rem; text-align: center; color: var(--text-secondary);">
                    <svg width="48" height="48" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="opacity: 0.5; margin: 0 auto 1rem;">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/>
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/>
                    </svg>
                    <div>Interactive map included in conversation</div>
                    <div style="font-size: 0.85rem; margin-top: 0.5rem; opacity: 0.7;">Maps cannot be fully exported to static HTML</div>
                </div>
            </div>`;
                    });

                    html += `
        </div>`;

                    messageCount++;
                }
            }
        }

        html += `
    </div>

    <div class="footer">
        <div class="logo">NestScope</div>
        <div>AI-Powered Gulf Coast Avian Monitoring</div>
        <div style="margin-top: 1rem;">
            ${messageCount} conversation${messageCount !== 1 ? 's' : ''} • Generated by NestChat
        </div>
    </div>
</body>
</html>`;

        const blob = new Blob([html], { type: 'text/html' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `nestchat-conversation-${new Date().toISOString().split('T')[0]}.html`;
        a.click();
        URL.revokeObjectURL(url);

        const count = selectedIndices ? selectedIndices.length / 2 : messageCount;
        showToast(`Downloaded ${count} conversation${count !== 1 ? 's' : ''}! Open in browser to view or share.`, 'success');
    }

    setInputState(enabled) {
        this.chatInput.disabled = !enabled;
        this.sendBtn.disabled = !enabled;

        if (enabled) {
            // Focus on input when enabled
            this.chatInput.focus();
            console.log('Input enabled');
        } else {
            console.log('Input disabled');
        }
    }

    setupScrollButton() {
        /**
         * Create a "scroll to bottom" button that appears when user scrolls up
         */
        const scrollButton = document.createElement('button');
        scrollButton.id = 'scroll-to-bottom-btn';
        scrollButton.innerHTML = `
            <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 14l-7 7m0 0l-7-7m7 7V3"/>
            </svg>
        `;
        scrollButton.style.cssText = `
            position: fixed;
            bottom: 140px;
            right: 2rem;
            width: 48px;
            height: 48px;
            border-radius: 50%;
            background: var(--brand-primary);
            color: white;
            border: none;
            box-shadow: 0 4px 12px rgba(83, 124, 138, 0.3);
            cursor: pointer;
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 1000;
            transition: all 0.2s ease;
        `;

        scrollButton.addEventListener('click', () => {
            this.chatMessages.scrollTo({
                top: this.chatMessages.scrollHeight,
                behavior: 'smooth'
            });
        });

        scrollButton.addEventListener('mouseenter', () => {
            scrollButton.style.transform = 'scale(1.1)';
            scrollButton.style.boxShadow = '0 6px 16px rgba(83, 124, 138, 0.4)';
        });

        scrollButton.addEventListener('mouseleave', () => {
            scrollButton.style.transform = 'scale(1)';
            scrollButton.style.boxShadow = '0 4px 12px rgba(83, 124, 138, 0.3)';
        });

        document.body.appendChild(scrollButton);

        // Show/hide button based on scroll position
        this.chatMessages.addEventListener('scroll', () => {
            const scrollContainer = this.chatMessages;
            const scrollTop = scrollContainer.scrollTop;
            const scrollHeight = scrollContainer.scrollHeight;
            const clientHeight = scrollContainer.clientHeight;
            const distanceFromBottom = scrollHeight - scrollTop - clientHeight;

            if (distanceFromBottom > 150) {
                scrollButton.style.display = 'flex';
            } else {
                scrollButton.style.display = 'none';
            }
        });
    }

    scrollToBottom(force = false) {
        /**
         * Smart scroll with throttling: only auto-scroll if user is already at or near the bottom.
         * Uses requestAnimationFrame for smooth scrolling and throttles calls to prevent jank.
         */
        const now = Date.now();

        // Throttle: skip if called too recently (unless forced)
        if (!force && now - this.lastScrollTime < this.scrollThrottle) {
            // Schedule a pending scroll to ensure we don't miss the final position
            if (!this.pendingScroll) {
                this.pendingScroll = true;
                setTimeout(() => {
                    this.pendingScroll = false;
                    this.scrollToBottom(true);
                }, this.scrollThrottle);
            }
            return;
        }

        this.lastScrollTime = now;

        requestAnimationFrame(() => {
            const scrollContainer = this.chatMessages;
            const scrollTop = scrollContainer.scrollTop;
            const scrollHeight = scrollContainer.scrollHeight;
            const clientHeight = scrollContainer.clientHeight;

            // Calculate distance from bottom
            const distanceFromBottom = scrollHeight - scrollTop - clientHeight;

            // Only auto-scroll if user is within 150px of bottom (considered "at bottom")
            if (distanceFromBottom < 150) {
                scrollContainer.scrollTop = scrollHeight;
            }
            // Otherwise, user has scrolled up - don't interrupt them
        });
    }

    getChartColor(index, alpha = 1) {
        const colors = [
            `rgba(123, 171, 174, ${alpha})`,  // Coastal
            `rgba(217, 119, 87, ${alpha})`,   // Claude orange
            `rgba(83, 124, 138, ${alpha})`,   // Ocean
        ];
        return colors[index % colors.length];
    }

    formatMarkdown(text) {
        // Configure marked.js with syntax highlighting
        marked.setOptions({
            breaks: true,
            gfm: true,
            headerIds: false,
            mangle: false,
            highlight: function(code, lang) {
                if (lang && hljs.getLanguage(lang)) {
                    try {
                        return hljs.highlight(code, { language: lang }).value;
                    } catch (err) {}
                }
                try {
                    return hljs.highlightAuto(code).value;
                } catch (err) {}
                return code;
            }
        });

        // Use marked.js to parse markdown
        const html = marked.parse(text);

        // After rendering, highlight any code blocks that weren't caught
        setTimeout(() => {
            document.querySelectorAll('pre code:not(.hljs)').forEach((block) => {
                hljs.highlightElement(block);
            });
        }, 10);

        return html;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize chat
const nestChat = new NestChat();
