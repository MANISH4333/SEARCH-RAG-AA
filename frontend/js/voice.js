/**
 * Voice AI Module
 * Handles speech-to-text input and text-to-speech output
 * using the Web Speech API (browser-native).
 */

// ──────────────────────────────────────────────
// Speech Recognition Setup
// ──────────────────────────────────────────────

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const speechSynthesis = window.speechSynthesis;

let recognition = null;
let isListening = false;

if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
}

// ──────────────────────────────────────────────
// Voice Page Elements
// ──────────────────────────────────────────────

const voiceMainBtn = document.getElementById('voiceMainBtn');
const voiceRings = document.getElementById('voiceRings');
const voiceStatus = document.getElementById('voiceStatus');
const voiceTranscript = document.getElementById('voiceTranscript');
const voiceTranscriptText = document.getElementById('voiceTranscriptText');
const voiceResponse = document.getElementById('voiceResponse');
const voiceResponseText = document.getElementById('voiceResponseText');
const speakResponseBtn = document.getElementById('speakResponseBtn');

// Search page voice button
const voiceSearchBtn = document.getElementById('voiceSearchBtn');

// Chat page voice button
const chatVoiceBtn = document.getElementById('chatVoiceBtn');

// ──────────────────────────────────────────────
// Voice Page — Main Microphone
// ──────────────────────────────────────────────

if (voiceMainBtn) {
    voiceMainBtn.addEventListener('click', () => {
        if (!recognition) {
            showToast('Speech recognition not supported in this browser', 'error');
            return;
        }

        if (isListening) {
            stopListening();
        } else {
            startListening('voice-page');
        }
    });
}

// ──────────────────────────────────────────────
// Search Page — Voice Button
// ──────────────────────────────────────────────

if (voiceSearchBtn) {
    voiceSearchBtn.addEventListener('click', () => {
        if (!recognition) {
            showToast('Speech recognition not supported', 'error');
            return;
        }

        if (isListening) {
            stopListening();
        } else {
            startListening('search');
        }
    });
}

// ──────────────────────────────────────────────
// Chat Page — Voice Button
// ──────────────────────────────────────────────

if (chatVoiceBtn) {
    chatVoiceBtn.addEventListener('click', () => {
        if (!recognition) {
            showToast('Speech recognition not supported', 'error');
            return;
        }

        if (isListening) {
            stopListening();
        } else {
            startListening('chat');
        }
    });
}

// ──────────────────────────────────────────────
// Start/Stop Listening
// ──────────────────────────────────────────────

let currentContext = 'voice-page';

function startListening(context) {
    if (!recognition) return;

    currentContext = context;
    isListening = true;

    // Update UI based on context
    if (context === 'voice-page') {
        voiceMainBtn.classList.add('listening');
        voiceRings.classList.add('active');
        voiceStatus.textContent = '🎤 Listening... Speak now';
        voiceTranscript.style.display = 'none';
        voiceResponse.style.display = 'none';
    } else if (context === 'search') {
        voiceSearchBtn.classList.add('listening');
    } else if (context === 'chat') {
        chatVoiceBtn.classList.add('listening');
    }

    try {
        recognition.start();
    } catch (e) {
        console.error('Recognition start error:', e);
        stopListening();
    }
}

function stopListening() {
    isListening = false;

    if (recognition) {
        try { recognition.stop(); } catch { /* ok */ }
    }

    // Reset all UI states
    voiceMainBtn?.classList.remove('listening');
    voiceRings?.classList.remove('active');
    voiceSearchBtn?.classList.remove('listening');
    chatVoiceBtn?.classList.remove('listening');

    if (voiceStatus) {
        voiceStatus.textContent = 'Click the microphone to start speaking';
    }
}

// ──────────────────────────────────────────────
// Recognition Events
// ──────────────────────────────────────────────

if (recognition) {
    recognition.onresult = (event) => {
        let interimTranscript = '';
        let finalTranscript = '';

        for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
                finalTranscript += transcript;
            } else {
                interimTranscript += transcript;
            }
        }

        const displayText = finalTranscript || interimTranscript;

        // Update UI based on context
        if (currentContext === 'voice-page') {
            voiceTranscript.style.display = 'block';
            voiceTranscriptText.textContent = displayText;
            voiceStatus.textContent = '🎤 Listening...';
        } else if (currentContext === 'search') {
            document.getElementById('searchInput').value = displayText;
        } else if (currentContext === 'chat') {
            document.getElementById('chatInput').value = displayText;
        }

        // On final result
        if (finalTranscript) {
            stopListening();
            handleVoiceResult(finalTranscript);
        }
    };

    recognition.onerror = (event) => {
        console.error('Speech recognition error:', event.error);
        stopListening();

        if (event.error === 'not-allowed') {
            showToast('Microphone access denied. Please allow microphone access.', 'error');
        } else if (event.error !== 'aborted') {
            showToast(`Voice error: ${event.error}`, 'error');
        }
    };

    recognition.onend = () => {
        if (isListening) {
            // Auto-restart if still listening (shouldn't happen with continuous=false)
            stopListening();
        }
    };
}

// ──────────────────────────────────────────────
// Handle Voice Result
// ──────────────────────────────────────────────

async function handleVoiceResult(transcript) {
    if (currentContext === 'voice-page') {
        // Process through chat API
        voiceStatus.textContent = '🤔 Processing your question...';
        voiceResponse.style.display = 'none';

        try {
            const data = await apiCall('/chat', 'POST', {
                query: transcript,
                session_id: 'voice_session',
                top_k: 5
            });

            voiceResponse.style.display = 'block';
            voiceResponseText.innerHTML = renderMarkdown(data.answer);
            voiceStatus.textContent = 'Response ready! Click 🔊 to hear it aloud';

        } catch (error) {
            voiceStatus.textContent = 'Error processing your question. Try again.';
            showToast('Voice processing failed', 'error');
        }
    } else if (currentContext === 'search') {
        performSearch(transcript);
    } else if (currentContext === 'chat') {
        sendChatMessage(transcript);
    }
}

// ──────────────────────────────────────────────
// Text-to-Speech Output
// ──────────────────────────────────────────────

let isSpeaking = false;

if (speakResponseBtn) {
    speakResponseBtn.addEventListener('click', () => {
        if (!speechSynthesis) {
            showToast('Text-to-speech not supported', 'error');
            return;
        }

        if (isSpeaking) {
            speechSynthesis.cancel();
            isSpeaking = false;
            speakResponseBtn.classList.remove('speaking');
            return;
        }

        // Get plain text from response
        const text = voiceResponseText.innerText || voiceResponseText.textContent;
        if (!text) return;

        const utterance = new SpeechSynthesisUtterance(text);
        utterance.rate = 0.9;
        utterance.pitch = 1;
        utterance.volume = 1;

        // Try to use a better voice
        const voices = speechSynthesis.getVoices();
        const preferredVoice = voices.find(v =>
            v.name.includes('Google') || v.name.includes('Samantha') || v.name.includes('Alex')
        );
        if (preferredVoice) utterance.voice = preferredVoice;

        utterance.onstart = () => {
            isSpeaking = true;
            speakResponseBtn.classList.add('speaking');
        };

        utterance.onend = () => {
            isSpeaking = false;
            speakResponseBtn.classList.remove('speaking');
        };

        utterance.onerror = () => {
            isSpeaking = false;
            speakResponseBtn.classList.remove('speaking');
        };

        speechSynthesis.speak(utterance);
    });
}

// Pre-load voices
if (speechSynthesis) {
    speechSynthesis.getVoices();
    speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
}
