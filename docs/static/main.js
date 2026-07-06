document.addEventListener("DOMContentLoaded", () => {

    // =====================================================================
    //  i18n – Translation strings
    // =====================================================================
    const TRANSLATIONS = {
        en: {
            appTitle: "Health Agent Euskadi",
            appSubtitle: "Gravity-Sorting & Local Resource Locator",
            disclaimer: "For educational purposes only. In a real emergency, always call 112.",
            labelOperational: "Operational Mode",
            labelTesting: "Testing Mode",
            labelLat: "Latitude (DD)",
            labelLon: "Longitude (DD)",
            coordsDetecting: "Detecting device location...",
            coordsAcquiring: "Acquiring location...",
            coordsLive: (lat, lon) => `Live Location: ${lat}, ${lon}`,
            coordsDenied: "Location access denied. Please switch to Testing Mode.",
            coordsUnsupported: "Geolocation is not supported by this browser.",
            welcomeText: "Hello. Please describe your health issue or request. If you are in immediate distress, you can press the microphone icon below to record your voice statement directly.",
            recordingLabel: "Recording audio statement...",
            textPlaceholder: "Type your situation or request here...",
            thinkingAgent: "Contacting agent network...",
            thinkingTranscribe: "Transcribing audio statement...",
            errTranscribe: (e) => `Could not transcribe voice: ${e}`,
            errNoVoice: "We could not hear any voice content. Please try recording again.",
            errConnection: "Connection error trying to transcribe voice input.",
            errSend: "Could not send query to the server.",
            langToggleTitle: "Cambiar a Español",
        },
        es: {
            appTitle: "Health Agent Euskadi",
            appSubtitle: "Clasificación por Gravedad y Localizador de Recursos",
            disclaimer: "Solo con fines educativos. En una emergencia real, llama siempre al 112.",
            labelOperational: "Modo Operacional",
            labelTesting: "Modo de Prueba",
            labelLat: "Latitud (DD)",
            labelLon: "Longitud (DD)",
            coordsDetecting: "Detectando ubicación del dispositivo...",
            coordsAcquiring: "Obteniendo ubicación...",
            coordsLive: (lat, lon) => `Ubicación en vivo: ${lat}, ${lon}`,
            coordsDenied: "Acceso a la ubicación denegado. Usa el modo de prueba.",
            coordsUnsupported: "La geolocalización no es compatible con este navegador.",
            welcomeText: "Hola. Describe tu problema de salud o consulta. Si estás en situación de urgencia, pulsa el micrófono para grabar directamente tu mensaje de voz.",
            recordingLabel: "Grabando mensaje de voz...",
            textPlaceholder: "Escribe tu situación o consulta aquí...",
            thinkingAgent: "Contactando con la red de agentes...",
            thinkingTranscribe: "Transcribiendo el mensaje de voz...",
            errTranscribe: (e) => `No se pudo transcribir la voz: ${e}`,
            errNoVoice: "No detectamos contenido de voz. Por favor intenta grabar de nuevo.",
            errConnection: "Error de conexión al intentar transcribir la entrada de voz.",
            errSend: "No se pudo enviar la consulta al servidor.",
            langToggleTitle: "Switch to English",
        }
    };

    // SVG flag markup
    const FLAGS = {
        // Spanish flag (to show when app is in EN → click switches to ES)
        es: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 20">
            <rect width="28" height="20" fill="#c60b1e"/>
            <rect y="5" width="28" height="10" fill="#ffc400"/>
        </svg>`,
        // British flag (to show when app is in ES → click switches to EN)
        en: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 20">
            <rect width="28" height="20" fill="#012169"/>
            <path d="M0,0 L28,20 M28,0 L0,20" stroke="#fff" stroke-width="4"/>
            <path d="M0,0 L28,20 M28,0 L0,20" stroke="#c8102e" stroke-width="2.4"/>
            <path d="M14,0 V20 M0,10 H28" stroke="#fff" stroke-width="6"/>
            <path d="M14,0 V20 M0,10 H28" stroke="#c8102e" stroke-width="3.6"/>
        </svg>`,
    };

    // =====================================================================
    //  Language state & toggle
    // =====================================================================
    let currentLang = localStorage.getItem("hae-lang") || "en";

    const langToggleBtn = document.getElementById("lang-toggle-btn");

    function setLanguage(lang) {
        currentLang = lang;
        localStorage.setItem("hae-lang", lang);
        const t = TRANSLATIONS[lang];

        // HTML lang attribute
        document.getElementById("html-root").setAttribute("lang", lang);

        // Static text elements
        document.getElementById("app-title").textContent = t.appTitle;
        document.getElementById("app-subtitle").textContent = t.appSubtitle;
        document.getElementById("disclaimer-text").textContent = t.disclaimer;
        document.getElementById("label-operational").textContent = t.labelOperational;
        document.getElementById("label-testing").textContent = t.labelTesting;
        document.getElementById("label-lat").textContent = t.labelLat;
        document.getElementById("label-lon").textContent = t.labelLon;
        document.getElementById("recording-label").textContent = t.recordingLabel;
        document.getElementById("text-input").setAttribute("placeholder", t.textPlaceholder);
        document.getElementById("welcome-text").textContent = t.welcomeText;
        document.title = t.appTitle;

        // Coordinates status – only update if no live fix yet
        const coordsStatus = document.getElementById("coords-status");
        if (!locationState.detected) {
            coordsStatus.textContent = t.coordsDetecting;
        }

        // Flag: show the flag of the OTHER language (clicking it will switch to that lang)
        const nextLang = lang === "en" ? "es" : "en";
        langToggleBtn.innerHTML = FLAGS[nextLang];
        langToggleBtn.title = t.langToggleTitle;
        langToggleBtn.setAttribute("aria-label", t.langToggleTitle);
    }

    langToggleBtn.addEventListener("click", () => {
        const nextLang = currentLang === "en" ? "es" : "en";
        setLanguage(nextLang);
        // Re-init Lucide icons in case any were re-rendered
        lucide.createIcons();
    });

    // =====================================================================
    //  Mode toggles and state
    // =====================================================================
    const testingModeToggle = document.getElementById("testing-mode-toggle");
    const testingCoordsDiv = document.getElementById("testing-coords");
    const operationalCoordsDiv = document.getElementById("operational-coords");
    const coordsStatusText = document.getElementById("coords-status");
    
    const latInput = document.getElementById("input-lat");
    const lonInput = document.getElementById("input-lon");

    // Chat and inputs
    const textInput = document.getElementById("text-input");
    const sendBtn = document.getElementById("send-btn");
    const chatMessages = document.getElementById("chat-messages");
    
    // Recording controls
    const recordStartBtn = document.getElementById("record-start-btn");
    const recordStopBtn = document.getElementById("record-stop-btn");
    const recordingIndicator = document.getElementById("recording-indicator");
    const recordingTimer = document.getElementById("recording-timer");

    let locationState = {
        latitude: 43.2630,
        longitude: -2.9350,
        detected: false
    };

    // Apply saved language on load (after locationState is defined)
    setLanguage(currentLang);


    // --- Geolocation Logic ---
    function detectLocation() {
        const t = TRANSLATIONS[currentLang];
        if (testingModeToggle.checked) return; // Skip if in testing mode

        if ("geolocation" in navigator) {
            coordsStatusText.textContent = t.coordsAcquiring;
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    locationState.latitude = position.coords.latitude;
                    locationState.longitude = position.coords.longitude;
                    locationState.detected = true;
                    
                    operationalCoordsDiv.classList.remove("error");
                    coordsStatusText.textContent = t.coordsLive(
                        locationState.latitude.toFixed(4),
                        locationState.longitude.toFixed(4)
                    );
                },
                (error) => {
                    console.error("Geolocation error:", error);
                    operationalCoordsDiv.classList.add("error");
                    locationState.detected = false;
                    coordsStatusText.textContent = t.coordsDenied;
                },
                { enableHighAccuracy: true, timeout: 10000 }
            );
        } else {
            operationalCoordsDiv.classList.add("error");
            coordsStatusText.textContent = t.coordsUnsupported;
        }
    }

    // Initialize location detection
    detectLocation();

    // Mode Toggle Event Handler
    testingModeToggle.addEventListener("change", () => {
        if (testingModeToggle.checked) {
            // Switch to Testing Mode (Show input textboxes)
            testingCoordsDiv.classList.remove("hidden");
            operationalCoordsDiv.classList.add("hidden");
        } else {
            // Switch to Operational Mode (Acquire current coordinates)
            testingCoordsDiv.classList.add("hidden");
            operationalCoordsDiv.classList.remove("hidden");
            detectLocation();
        }
    });

    // --- Audio Recording Logic ---
    let mediaRecorder = null;
    let audioChunks = [];
    let recordStartTime = 0;
    let timerInterval = null;

    function startTimer() {
        recordStartTime = Date.now();
        timerInterval = setInterval(() => {
            const elapsed = Date.now() - recordStartTime;
            const secs = Math.floor(elapsed / 1000) % 60;
            const mins = Math.floor(elapsed / 60000);
            recordingTimer.textContent = `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
        }, 200);
    }

    function stopTimer() {
        clearInterval(timerInterval);
        recordingTimer.textContent = "00:00";
    }

    let audioStream = null;

    async function startRecording() {
        try {
            audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            audioChunks = [];
            
            let options = { mimeType: "audio/webm" };
            if (!MediaRecorder.isTypeSupported(options.mimeType)) {
                options = { mimeType: "audio/ogg" };
                if (!MediaRecorder.isTypeSupported(options.mimeType)) {
                    options = { mimeType: "" };
                }
            }

            mediaRecorder = new MediaRecorder(audioStream, options);
            
            mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    audioChunks.push(event.data);
                }
            };

            mediaRecorder.onstop = async () => {
                const mimeType = mediaRecorder.mimeType || "audio/webm";
                const audioBlob = new Blob(audioChunks, { type: mimeType });
                
                if (audioStream) {
                    audioStream.getTracks().forEach(track => track.stop());
                }

                showTypingIndicator(TRANSLATIONS[currentLang].thinkingTranscribe);
                
                const formData = new FormData();
                formData.append("audio", audioBlob, "recording.webm");

                try {
                    const response = await fetch("https://public-health-backend-701749245748.us-east1.run.app/transcribe", {
                        method: "POST",
                        body: formData
                    });
                    const result = await response.json();
                    removeTypingIndicator();

                    if (result.text) {
                        textInput.value = result.text;
                        adjustTextareaHeight();
                        await handleSend();
                    } else if (result.error) {
                        appendMessage("assistant", TRANSLATIONS[currentLang].errTranscribe(result.error), true);
                    } else {
                        appendMessage("assistant", TRANSLATIONS[currentLang].errNoVoice, true);
                    }
                } catch (error) {
                    removeTypingIndicator();
                    console.error("Upload error:", error);
                    appendMessage("assistant", TRANSLATIONS[currentLang].errConnection, true);
                }
            };

            mediaRecorder.start();
            recordingIndicator.classList.remove("hidden");
            startTimer();
        } catch (err) {
            console.error("Microphone access failed:", err);
            alert("Microphone permission denied or not supported. Please verify settings.");
        }
    }

    function stopRecording() {
        if (mediaRecorder && mediaRecorder.state === "recording") {
            mediaRecorder.stop();
        }
        recordingIndicator.classList.add("hidden");
        stopTimer();
    }

    recordStartBtn.addEventListener("click", startRecording);
    recordStopBtn.addEventListener("click", stopRecording);

    // --- Message Sending and App Chat Functions ---
    
    function getCoordinates() {
        if (testingModeToggle.checked) {
            return {
                lat: parseFloat(latInput.value) || 43.2630,
                lon: parseFloat(lonInput.value) || -2.9350
            };
        } else {
            return {
                lat: locationState.latitude,
                lon: locationState.longitude
            };
        }
    }

    function appendMessage(sender, text, isMarkdown = false) {
        const msgDiv = document.createElement("div");
        msgDiv.className = `chat-message ${sender}`;

        const avatarDiv = document.createElement("div");
        avatarDiv.className = "avatar";
        avatarDiv.innerHTML = sender === "user" ? '<i data-lucide="user"></i>' : '<i data-lucide="shield-alert"></i>';

        const contentDiv = document.createElement("div");
        contentDiv.className = "message-content";
        
        if (isMarkdown && sender === "assistant") {
            // Render basic markdown tags for headers, tables, links, lists
            contentDiv.innerHTML = parseSimpleMarkdown(text);
        } else {
            const p = document.createElement("p");
            p.textContent = text;
            contentDiv.appendChild(p);
        }

        msgDiv.appendChild(avatarDiv);
        msgDiv.appendChild(contentDiv);
        chatMessages.appendChild(msgDiv);
        
        // Auto scroll to bottom
        chatMessages.scrollTop = chatMessages.scrollHeight;
        lucide.createIcons();
    }

    function showTypingIndicator(customText = "Agent is thinking...") {
        removeTypingIndicator();
        
        const typingDiv = document.createElement("div");
        typingDiv.className = "chat-message assistant typing-indicator-wrapper";
        typingDiv.id = "typing-indicator";

        const avatarDiv = document.createElement("div");
        avatarDiv.className = "avatar";
        avatarDiv.innerHTML = '<i data-lucide="shield-alert"></i>';

        const contentDiv = document.createElement("div");
        contentDiv.className = "message-content";
        
        const textSpan = document.createElement("span");
        textSpan.textContent = customText + " ";
        textSpan.style.fontSize = "0.85rem";
        textSpan.style.color = "var(--text-secondary)";
        
        const dotsDiv = document.createElement("div");
        dotsDiv.className = "typing-dots";
        dotsDiv.innerHTML = "<span></span><span></span><span></span>";

        contentDiv.appendChild(textSpan);
        contentDiv.appendChild(dotsDiv);
        typingDiv.appendChild(avatarDiv);
        typingDiv.appendChild(contentDiv);
        chatMessages.appendChild(typingDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        lucide.createIcons();
    }

    function removeTypingIndicator() {
        const ind = document.getElementById("typing-indicator");
        if (ind) ind.remove();
    }

    function adjustTextareaHeight() {
        textInput.style.height = "auto";
        textInput.style.height = (textInput.scrollHeight) + "px";
    }

    textInput.addEventListener("input", adjustTextareaHeight);

    async function handleSend() {
        const text = textInput.value.trim();
        if (!text) return;

        // Clear input area
        textInput.value = "";
        textInput.style.height = "auto";

        // Display user message in chat
        appendMessage("user", text);

        // Fetch current coordinates based on mode settings
        const { lat, lon } = getCoordinates();

        showTypingIndicator(TRANSLATIONS[currentLang].thinkingAgent);

        try {
            const response = await fetch("https://public-health-backend-701749245748.us-east1.run.app/query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: text,
                    latitude: lat,
                    longitude: lon
                })
            });
            const result = await response.json();
            removeTypingIndicator();

            if (result.response) {
                appendMessage("assistant", result.response, true);
            } else if (result.error) {
                appendMessage("assistant", `Error: ${result.error}`, false);
            }
        } catch (error) {
            removeTypingIndicator();
            console.error("Send error:", error);
            appendMessage("assistant", TRANSLATIONS[currentLang].errSend, false);
        }
    }

    sendBtn.addEventListener("click", handleSend);
    textInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            handleSend();
        }
    });

    // Helper parser to render Markdown elements (tables, headers, bold, links)
    function parseSimpleMarkdown(markdown) {
        // Strip any leaked JSON classification blobs (e.g. {"criteria":...})
        let text = markdown.replace(/\{[\s\S]*?"criteria"[\s\S]*?\}/g, "").trim();

        // Normalize: ensure headings always start on their own line
        // (handles cases where agent returns response as one long string)
        text = text
            .replace(/(#{1,4}\s)/g, '\n$1')        // newline before any # heading
            .replace(/([.!?])\s*(#{1,4}\s)/g, '$1\n$2')  // also after sentence endings
            .replace(/([^* \n])([-*•]\s)/g, '$1\n$2') // newline before bullet points
            .replace(/([^\n])(\d+\.\s)/g, '$1\n$2') // newline before numbered items
            .replace(/\n{3,}/g, '\n\n')              // collapse excess blank lines
            .trim();

        const lines = text.split("\n");
        const output = [];
        let i = 0;

        while (i < lines.length) {
            const line = lines[i];
            const trimmed = line.trim();

            // Skip blank lines (used as separators)
            if (!trimmed) {
                i++;
                continue;
            }

            // Headings
            if (/^####\s/.test(trimmed)) {
                output.push(`<h4>${renderInline(trimmed.slice(5))}</h4>`);
                i++; continue;
            }
            if (/^###\s/.test(trimmed)) {
                output.push(`<h3>${renderInline(trimmed.slice(4))}</h3>`);
                i++; continue;
            }
            if (/^##\s/.test(trimmed)) {
                output.push(`<h2>${renderInline(trimmed.slice(3))}</h2>`);
                i++; continue;
            }
            if (/^#\s/.test(trimmed)) {
                output.push(`<h2>${renderInline(trimmed.slice(2))}</h2>`);
                i++; continue;
            }

            // Horizontal rule
            if (/^---+$/.test(trimmed)) {
                output.push(`<hr>`);
                i++; continue;
            }

            // Numbered list — collect all consecutive items
            if (/^\d+\.\s/.test(trimmed)) {
                const items = [];
                while (i < lines.length && /^\d+\.\s/.test(lines[i].trim())) {
                    items.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s/, ""))}</li>`);
                    i++;
                }
                output.push(`<ol>${items.join("")}</ol>`);
                continue;
            }

            // Unordered list — collect all consecutive items
            if (/^[-*•]\s/.test(trimmed)) {
                const items = [];
                while (i < lines.length && /^[-*•]\s/.test(lines[i].trim())) {
                    items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*•]\s/, ""))}</li>`);
                    i++;
                }
                output.push(`<ul>${items.join("")}</ul>`);
                continue;
            }

            // Regular paragraph
            output.push(`<p>${renderInline(trimmed)}</p>`);
            i++;
        }

        return output.join("\n");
    }

    // Render inline markdown: bold, links, italic
    function renderInline(text) {
        return text
            // Bold
            .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
            // Italic
            .replace(/\*(.*?)\*/g, "<em>$1</em>")
            // Links — allow optional space between ] and (
            .replace(/\[([^\]]+)\]\s*\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    }
});
