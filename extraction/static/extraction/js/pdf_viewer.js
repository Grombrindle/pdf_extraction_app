
// PDF Viewer JavaScript - EXACT SAME LOGIC AS YOUR WORKING INLINE VERSION
let currentSelectionData = null;
let lastClickedAnnotationId = null;
let pdfId = null;
let saveAnnotationUrl = null;
let csrfToken = null;

function initializePDFViewer() {
    // Get data from window object
    const data = window.pdfViewerData;
    if (!data) {
        console.error('PDF Viewer data not found!');
        return;
    }

    pdfId = data.pdfId;
    saveAnnotationUrl = data.saveAnnotationUrl;
    csrfToken = data.csrfToken;

    // Start the viewer
    startViewer(data.pdfUrl, data.existingAnnotations);

    // Setup button event listeners
    document.getElementById('save-annotation-btn').addEventListener('click', saveAnnotation);
    document.getElementById('cancel-selection-btn').addEventListener('click', cancelSelection);
}

async function startViewer(pdfUrl, existingAnnotations) {
    try {
        // Set PDF.js worker
        pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.4.120/pdf.worker.min.js';

        const loadingTask = pdfjsLib.getDocument(pdfUrl);
        const pdf = await loadingTask.promise;

        for (let pageNum = 1; pageNum <= pdf.numPages; pageNum++) {
            await renderPage(pdf, pageNum, existingAnnotations);
        }
        renderSidebar(existingAnnotations);
    } catch (e) {
        console.error("PDF Load Error", e);
    }
}

async function renderPage(pdf, num, existingAnnotations) {
    const page = await pdf.getPage(num);
    const scale = 1.5;
    const viewport = page.getViewport({ scale: scale });

    // 1. CONTAINER
    const container = document.createElement('div');
    container.className = 'pdf-page-container';
    container.id = `page-container-${num}`;
    container.style.width = `${viewport.width}px`;
    container.style.height = `${viewport.height}px`;
    container.style.setProperty('--scale-factor', scale);

    // 2. CANVAS
    const canvas = document.createElement('canvas');
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    canvas.style.width = `${viewport.width}px`;
    canvas.style.height = `${viewport.height}px`;

    // 3. HIGHLIGHT LAYER
    const highlightLayer = document.createElement('div');
    highlightLayer.className = 'highlight-layer';

    // 4. TEXT LAYER
    const textLayer = document.createElement('div');
    textLayer.className = 'textLayer';
    textLayer.style.width = `${viewport.width}px`;
    textLayer.style.height = `${viewport.height}px`;

    // APPEND IN CORRECT ORDER
    container.appendChild(canvas);
    container.appendChild(highlightLayer);
    container.appendChild(textLayer);
    document.getElementById('pdf-inner-viewer').appendChild(container);

    // RENDER CANVAS
    await page.render({ canvasContext: canvas.getContext('2d'), viewport: viewport }).promise;

    // RENDER TEXT
    const textContent = await page.getTextContent();
    await pdfjsLib.renderTextLayer({
        textContent: textContent,
        container: textLayer,
        viewport: viewport
    }).promise;

    // DRAW SAVED HIGHLIGHTS
    drawPageHighlights(num, highlightLayer, existingAnnotations);
}

// --- SELECTION LOGIC ---
document.addEventListener('mouseup', () => {
    const sel = window.getSelection();
    if (sel.rangeCount > 0 && !sel.isCollapsed && sel.toString().trim()) {
        const range = sel.getRangeAt(0);
        const container = sel.anchorNode.parentElement.closest('.pdf-page-container');

        if (container) {
            const pageNum = parseInt(container.id.split('-').pop());
            const containerRect = container.getBoundingClientRect();
            const rects = range.getClientRects();

            const relativeCoords = Array.from(rects).map(r => ({
                top: r.top - containerRect.top,
                left: r.left - containerRect.left,
                width: r.width,
                height: r.height
            }));

            currentSelectionData = {
                text: sel.toString(),
                page: pageNum,
                coords: relativeCoords
            };

            // UI Update with animation
            const panel = document.getElementById('selection-panel');
            panel.style.display = 'block';
            document.getElementById('selected-text-preview').textContent = currentSelectionData.text;
            document.getElementById('comment-input').focus();
        }
    }
});

async function saveAnnotation() {
    if (!currentSelectionData) {
        alert('Please select some text first!');
        return;
    }

    const varName = document.getElementById('variable-select').value;
    const comment = document.getElementById('comment-input').value;

    if (!comment.trim()) {
        alert('Please add a comment or value!');
        return;
    }

    try {
        const response = await fetch(saveAnnotationUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                pdf_id: pdfId,
                text: currentSelectionData.text,
                page_number: currentSelectionData.page,
                variable_name: varName,
                comment: comment,
                coords: currentSelectionData.coords
            })
        });

        if (response.ok) {
            location.reload();
        } else {
            alert('Failed to save annotation. Please try again.');
        }
    } catch (error) {
        console.error('Error saving annotation:', error);
        alert('Error saving annotation. Please check console for details.');
    }
}

function cancelSelection() {
    window.getSelection().removeAllRanges();
    const panel = document.getElementById('selection-panel');
    panel.style.opacity = '0';
    panel.style.transform = 'translateY(-10px)';
    setTimeout(() => {
        panel.style.display = 'none';
        panel.style.opacity = '';
        panel.style.transform = '';
    }, 300);
    currentSelectionData = null;
}

function drawPageHighlights(pageNum, layerDiv, existingAnnotations) {
    const tooltip = document.getElementById('hover-tooltip');

    existingAnnotations.forEach(ann => {
        if (ann.page_number === pageNum) {
            const boxes = typeof ann.coordinates === 'string' ? JSON.parse(ann.coordinates) : ann.coordinates;

            boxes.forEach((box, index) => {
                const el = document.createElement('div');
                el.className = 'highlight-box';
                el.classList.add(`ann-group-${ann.id}`);

                if (index === 0) el.id = `ann-scroll-target-${ann.id}`;

                el.style.left = `${box.left}px`;
                el.style.top = `${box.top}px`;
                el.style.width = `${box.width}px`;
                el.style.height = `${box.height}px`;
                el.style.backgroundColor = ann.annotation_color;

                // Enhanced Hover Effects
                el.addEventListener('mouseenter', (e) => {
                    // Update tooltip
                    tooltip.querySelector('.tooltip-header').style.backgroundColor = ann.annotation_color;
                    tooltip.querySelector('.tooltip-header').textContent = ann.variable_name || 'General Note';
                    tooltip.querySelector('.tooltip-content').textContent = ann.comment || 'No comment added.';
                    tooltip.querySelector('.page-info').textContent = `Page ${ann.page_number}`;
                    tooltip.querySelector('.date-info').textContent = new Date(ann.created_at).toLocaleDateString();

                    // Show tooltip with delay for smoothness
                    setTimeout(() => {
                        tooltip.style.display = 'block';
                        tooltip.style.left = (e.clientX + 20) + 'px';
                        tooltip.style.top = (e.clientY + 20) + 'px';
                    }, 50);
                });

                el.addEventListener('mousemove', (e) => {
                    tooltip.style.left = (e.clientX + 20) + 'px';
                    tooltip.style.top = (e.clientY + 20) + 'px';
                });

                el.addEventListener('mouseleave', () => {
                    tooltip.style.display = 'none';
                });

                layerDiv.appendChild(el);
            });
        }
    });
}

function renderSidebar(existingAnnotations) {
    const list = document.getElementById('annotation-list-display');
    list.innerHTML = '';

    existingAnnotations.forEach(ann => {
        const div = document.createElement('div');
        div.className = 'ann-card';
        div.style.borderLeftColor = ann.annotation_color;
        div.dataset.annotationId = ann.id;

        div.addEventListener('click', () => {
            // Remove active class from previous item
            document.querySelectorAll('.sidebar-item-active').forEach(el => {
                el.classList.remove('sidebar-item-active');
            });

            // Add active class to clicked item
            div.classList.add('sidebar-item-active');

            // Store last clicked ID for smooth scrolling
            lastClickedAnnotationId = ann.id;

            const target = document.getElementById(`ann-scroll-target-${ann.id}`);
            if (target) {
                // Smooth scroll to the page container first
                const pageContainer = target.closest('.pdf-page-container');
                pageContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });

                // Highlight all boxes in the annotation
                const allBoxes = document.querySelectorAll(`.ann-group-${ann.id}`);

                // Add pulse effect
                allBoxes.forEach(b => b.classList.add('pulse-active'));

                // Slight page container animation
                pageContainer.style.transform = 'scale(1.01)';
                setTimeout(() => {
                    pageContainer.style.transform = 'scale(1)';
                }, 300);

                // Remove pulse after animation
                setTimeout(() => {
                    allBoxes.forEach(b => b.classList.remove('pulse-active'));
                }, 2000);

                // Auto-remove sidebar highlight after 3 seconds
                setTimeout(() => {
                    if (lastClickedAnnotationId === ann.id) {
                        div.classList.remove('sidebar-item-active');
                    }
                }, 3000);
            }
        });

        // Create readable date
        const date = new Date(ann.created_at);
        const dateStr = date.toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });

        div.innerHTML = `
            <div class="d-flex justify-content-between align-items-start mb-2">
                <span class="badge bg-light text-dark border shadow-sm" style="background-color: ${ann.annotation_color}20 !important; color: ${ann.annotation_color} !important; border-color: ${ann.annotation_color}40 !important;">
                    ${ann.variable_name || 'Note'}
                </span>
                <div class="d-flex align-items-center gap-2">
                    <small class="text-muted">Pg ${ann.page_number}</small>
                    <small class="text-muted"><i class="far fa-clock"></i> ${dateStr}</small>
                </div>
            </div>
            <div class="small mb-2 text-dark fw-medium">"${ann.text_selected.substring(0, 100)}${ann.text_selected.length > 100 ? '...' : ''}"</div>
            ${ann.comment ? `
                <div class="small p-2 mt-2 rounded" style="background-color: ${ann.annotation_color}10; color: #495057;">
                    <i class="far fa-comment me-1"></i> ${ann.comment}
                </div>
            ` : ''}
        `;
        list.appendChild(div);
    });

    // Sort annotations by page number
    const cards = Array.from(list.children);
    cards.sort((a, b) => {
        const aPage = parseInt(a.querySelector('small').textContent.match(/Pg (\d+)/)[1]);
        const bPage = parseInt(b.querySelector('small').textContent.match(/Pg (\d+)/)[1]);
        return aPage - bPage;
    });

    list.innerHTML = '';
    cards.forEach(card => list.appendChild(card));
}

// Close tooltip when clicking elsewhere
document.addEventListener('click', (e) => {
    if (!e.target.closest('.highlight-box') && !e.target.closest('#hover-tooltip')) {
        document.getElementById('hover-tooltip').style.display = 'none';
    }
});
