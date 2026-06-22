document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('predictionForm');
    if (!form) return;

    const resultSection = document.getElementById('resultSection');
    const btnLoader = document.getElementById('btnLoader');
    const predictBtn = document.getElementById('predictBtn');

    const resBadge = document.getElementById('resBadge');
    const scoreValue = document.getElementById('scoreValue');
    const scoreCircle = document.getElementById('scoreCircle');
    const predictionStatus = document.getElementById('predictionStatus');
    const predictionMessage = document.getElementById('predictionMessage');
    const resTier = document.getElementById('resTier');
    const recommendationList = document.getElementById('recommendationList');

    // Error display function
    function showError(message) {
        console.error("Showing error:", message);
        
        // Hide result section
        if (resultSection) {
            resultSection.classList.add('hidden');
        }

        // Create error notification
        let errorElement = document.getElementById('errorNotification');
        if (!errorElement) {
            errorElement = document.createElement('div');
            errorElement.id = 'errorNotification';
            errorElement.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                background: #ef4444;
                color: white;
                padding: 16px 24px;
                border-radius: 8px;
                box-shadow: 0 4px 12px rgba(239, 68, 68, 0.3);
                z-index: 1000;
                font-weight: 500;
                max-width: 400px;
                animation: slideIn 0.3s ease-out;
            `;
            document.body.appendChild(errorElement);
        }

        errorElement.textContent = message;
        errorElement.style.display = 'block';

        // Auto-hide after 5 seconds
        setTimeout(() => {
            if (errorElement) {
                errorElement.style.display = 'none';
            }
        }, 5000);
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const formData = new FormData(form);
        
        // Validate all required fields
        const attendance = Number(formData.get('attendance'));
        const studyHours = Number(formData.get('studyHours'));
        const assignments = Number(formData.get('assignments'));
        const previousScore = Number(formData.get('prevScores'));
        const name = formData.get('studentName')?.trim();
        const email = formData.get('studentEmail')?.trim() || '';
        const ageRaw = formData.get('studentAge');
        const age = ageRaw !== null && ageRaw !== '' ? Number(ageRaw) : null;

        // Client-side validation
        if (!name) {
            showError("Student name is required");
            return;
        }
        if (isNaN(attendance) || attendance < 0 || attendance > 100) {
            showError("Attendance must be between 0-100");
            return;
        }
        if (isNaN(studyHours) || studyHours < 0 || studyHours > 24) {
            showError("Study hours must be between 0-24");
            return;
        }
        if (isNaN(assignments) || assignments < 0 || assignments > 100) {
            showError("Assignments must be between 0-100");
            return;
        }
        if (isNaN(previousScore) || previousScore < 0 || previousScore > 100) {
            showError("Previous score must be between 0-100");
            return;
        }
        if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            showError("Please enter a valid student email");
            return;
        }
        if (age !== null && (isNaN(age) || age < 5 || age > 100)) {
            showError("Age must be between 5-100");
            return;
        }

        // Build payload with only required fields
        const payload = {
            name: name,
            attendance: attendance,
            study_hours: studyHours,
            assignments: assignments,
            previous_score: previousScore
        };
        if (email) payload.email = email;
        if (age !== null) payload.age = age;

        if (predictBtn) {
            predictBtn.disabled = true;
            const label = predictBtn.querySelector('span');
            if (btnLoader) btnLoader.style.display = 'block';
            if (label) label.textContent = 'Analyzing Data...';
        }

        try {
            console.log("Sending prediction request to:", `${Auth.API_BASE_URL}/predict`);
            console.log("Payload:", payload);

            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 10000); // 10 second timeout

            const response = await fetch(`${Auth.API_BASE_URL}/predict`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload),
                signal: controller.signal
            });

            clearTimeout(timeoutId);

            console.log("Response status:", response.status);

            const body = await response.json().catch((err) => {
                console.error("Failed to parse response:", err);
                return { error: 'Invalid response from server' };
            });

            console.log("Response body:", body);

            if (!response.ok) {
                const errorMsg = body?.error || `Server error: ${response.status}`;
                throw new Error(errorMsg);
            }

            if (!body?.data) {
                throw new Error('No prediction data received');
            }

            renderResult(payload, body.data);
        } catch (error) {
            console.error("Prediction error:", error);
            if (error.name === 'AbortError') {
                showError('Request timed out. Is the backend running? Check: http://localhost:5000/api/health');
            } else {
                showError(error.message || 'Failed to get prediction. Please try again.');
            }
        } finally {
            if (predictBtn) {
                predictBtn.disabled = false;
                const label = predictBtn.querySelector('span');
                if (btnLoader) btnLoader.style.display = 'none';
                if (label) label.textContent = 'Analyze & Predict';
            }
        }
    });

    function renderResult(input, result) {
        const prediction = (result.prediction || 'Unknown').toString();
        const confidence = Number(result.confidence_score ?? 0);
        const confidencePercent = Math.max(0, Math.min(100, Math.round(confidence * 100)));
        const isPass = prediction.toLowerCase() === 'pass';
        const color = isPass ? '#10b981' : '#ef4444';
        const message = isPass
            ? `The model predicts a Pass with ${confidencePercent}% confidence.`
            : `The model predicts a Fail with ${confidencePercent}% confidence.`;

        resultSection.classList.remove('hidden');
        const resultCard = resultSection.querySelector('.result-card');

        setTimeout(() => {
            resultSection.classList.add('revealed');
            if (resultCard) resultCard.classList.add('revealed');
            resultSection.scrollIntoView({ behavior: 'smooth' });
        }, 50);

        if (resBadge) {
            resBadge.textContent = result.model ? `Model: ${result.model}` : 'API Verified';
            resBadge.style.backgroundColor = isPass ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)';
            resBadge.style.color = color;
        }

        if (resTier) {
            resTier.textContent = prediction;
            resTier.style.color = color;
        }

        if (predictionMessage) {
            predictionMessage.textContent = message;
        }

        if (predictionStatus) {
            predictionStatus.textContent = `${prediction} outcome confirmed`;
        }

        if (scoreCircle) {
            const offset = 283 - (283 * confidencePercent) / 100;
            scoreCircle.style.strokeDashoffset = offset;
            scoreCircle.style.stroke = color;
        }

        if (scoreValue) {
            animateValue(scoreValue, 0, confidencePercent, 1200);
        }

        setMetric('barAtnd', 'valAtnd', input.attendance, '%', color);
        setMetric('barStudy', 'valStudy', Math.min((input.study_hours / 12) * 100, 100), '%', color, true);
        setMetric('barAsgn', 'valAsgn', input.assignments, '%', color);

        if (recommendationList) {
            recommendationList.innerHTML = '';
            getRecommendations(isPass).forEach((text) => {
                const li = document.createElement('li');
                li.textContent = text;
                recommendationList.appendChild(li);
            });
        }

        Auth.savePrediction({
            timestamp: Date.now(),
            score: confidencePercent,
            confidence_score: confidence,
            tier: prediction,
            result: prediction,
            predicted_result: prediction,
            studentName: input.name,
            email: input.email || undefined,
            inputs: {
                attendance: input.attendance,
                studyHours: input.study_hours,
                assignments: input.assignments,
                previousScore: input.previous_score
            }
        });
    }

    function setMetric(barId, valueId, value, suffix, color, normalizeStudy = false) {
        const bar = document.getElementById(barId);
        const label = document.getElementById(valueId);
        const normalized = normalizeStudy ? Math.min((value / 12) * 100, 100) : value;

        if (bar) {
            bar.style.width = `${normalized}%`;
            bar.style.backgroundColor = color;
        }

        if (label) {
            label.textContent = `${Math.round(normalized)}${suffix}`;
        }
    }

    function getRecommendations(isPass) {
        return isPass
            ? [
                'Maintain attendance and keep the current study rhythm.',
                'Continue regular assignment completion to protect this result.',
                'Use the current routine as your baseline for the next assessment.'
            ]
            : [
                'Increase attendance first, because it has the biggest impact.',
                'Set a fixed daily study block and protect it on the calendar.',
                'Review previous scores and ask for help on the weakest topics.'
            ];
    }

    function animateValue(obj, start, end, duration) {
        let startTimestamp = null;
        const step = (timestamp) => {
            if (!startTimestamp) startTimestamp = timestamp;
            const progress = Math.min((timestamp - startTimestamp) / duration, 1);
            obj.innerHTML = Math.floor(progress * (end - start) + start);
            if (progress < 1) {
                window.requestAnimationFrame(step);
            }
        };
        window.requestAnimationFrame(step);
    }
});
