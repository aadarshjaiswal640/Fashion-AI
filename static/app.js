const socket = io();

let currentSession = null;
let currentOutfitItems = [];
let sharedSessionId = null;

socket.on('connect', () => {
    updateConnectionStatus(true);
    console.log('Connected to server');
});

socket.on('disconnect', () => {
    updateConnectionStatus(false);
    console.log('Disconnected from server');
});

socket.on('connection_response', (data) => {
    console.log('Connection response:', data);
});

socket.on('processing_status', (data) => {
    updateProcessingStatus(data);
});

socket.on('user_joined', (data) => {
    showNotification(`${data.username} joined the session`);
    updateSessionUsers();
});

socket.on('user_left', (data) => {
    showNotification(`${data.username} left the session`);
    updateSessionUsers();
});

socket.on('outfit_changed', (data) => {
    showNotification('Outfit updated by collaborator');
    if (data.outfits) {
        displaySharedOutfits(data.outfits);
    }
});

function updateConnectionStatus(connected) {
    const statusDot = document.querySelector('.status-dot');
    const statusText = document.querySelector('.status-text');
    
    if (connected) {
        statusDot.classList.add('connected');
        statusText.textContent = 'Connected';
    } else {
        statusDot.classList.remove('connected');
        statusText.textContent = 'Disconnected';
    }
}

function showSection(sectionName) {
    document.querySelectorAll('.section').forEach(section => {
        section.classList.remove('active');
    });
    
    const targetSection = document.getElementById(`${sectionName}-section`);
    if (targetSection) {
        targetSection.classList.add('active');
        
        if (sectionName === 'wardrobe') {
            loadWardrobe();
        } else if (sectionName === 'analytics') {
            loadAnalytics();
        }
    }
}

const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const previewImage = document.getElementById('preview-image');

dropzone.addEventListener('click', () => {
    fileInput.click();
});

dropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzone.classList.add('dragover');
});

dropzone.addEventListener('dragleave', () => {
    dropzone.classList.remove('dragover');
});

dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFileSelect(files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFileSelect(e.target.files[0]);
    }
});

function handleFileSelect(file) {
    if (!file.type.startsWith('image/')) {
        showNotification('Please select an image file', 'error');
        return;
    }
    
    const reader = new FileReader();
    reader.onload = (e) => {
        previewImage.src = e.target.result;
        previewImage.style.display = 'block';
        document.querySelector('.dropzone-content').style.display = 'none';
    };
    reader.readAsDataURL(file);
    
    uploadImage(file);
}

async function uploadImage(file) {
    const formData = new FormData();
    formData.append('image', file);
    formData.append('occasion', document.getElementById('occasion-filter').value);
    formData.append('budget', document.getElementById('budget-filter').value);
    formData.append('style', document.getElementById('style-filter').value);
    const weatherValue = document.getElementById('weather-filter').value;
    if (weatherValue) {
        formData.append('weather', weatherValue);
    }
    
    const processingStatus = document.getElementById('processing-status');
    processingStatus.style.display = 'block';
    processingStatus.querySelector('.status-message').textContent = 'Uploading image...';
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            currentOutfitItems = data.recommendations || [];
            displayResults(data);
        } else {
            showNotification(data.error || 'Upload failed', 'error');
            resetUpload();
        }
    } catch (error) {
        console.error('Upload error:', error);
        showNotification('Upload failed. Please try again.', 'error');
        resetUpload();
    } finally {
        processingStatus.style.display = 'none';
    }
}

function updateProcessingStatus(data) {
    const processingStatus = document.getElementById('processing-status');
    const statusMessage = processingStatus.querySelector('.status-message');
    
    if (data.status === 'analyzing') {
        statusMessage.textContent = '🤖 ' + data.message;
    } else if (data.status === 'extracting_colors') {
        statusMessage.textContent = '🎨 ' + data.message;
    } else if (data.status === 'generating_outfits') {
        statusMessage.textContent = '✨ ' + data.message;
    } else if (data.status === 'complete') {
        statusMessage.textContent = '✅ ' + data.message;
    }
}

function displayResults(data) {
    const resultsContainer = document.getElementById('results-container');
    const analysisContent = document.getElementById('analysis-content');
    const colorPalette = document.getElementById('color-palette');
    const recommendationsGrid = document.getElementById('recommendations-grid');
    
    resultsContainer.style.display = 'block';
    
    analysisContent.innerHTML = '';
    const analysis = data.analysis;
    
    const weatherIcon = {
        'Hot': '☀️',
        'Warm': '🌤️',
        'Cool': '🍂',
        'Cold': '❄️'
    };
    
    const analysisFields = [
        { label: '👤 Gender', value: analysis.gender || 'Unisex' },
        { label: '📦 Category', value: analysis.category },
        { label: '🎨 Color', value: analysis.color },
        { label: '✨ Style', value: analysis.style },
        { label: '🧵 Material', value: analysis.material || 'N/A' },
        { label: '👕 Fit Type', value: analysis.fit_type || 'Regular' },
        { label: '🔍 Pattern', value: analysis.pattern || 'Solid' },
        { label: '📏 Length', value: analysis.length || 'Regular' },
        { label: '🌡️ Weather', value: (analysis.weather_suitable_for || 'All').split(',').map(w => `${weatherIcon[w.trim()] || ''} ${w.trim()}`).join(', ') },
        { label: '🎭 Occasion', value: analysis.occasion },
        { label: '🌸 Season', value: analysis.season },
        { label: '💼 Formality', value: analysis.formality }
    ];
    
    if (analysis.neckline) {
        analysisFields.push({ label: '👔 Neckline', value: analysis.neckline });
    }
    if (analysis.sleeve_type) {
        analysisFields.push({ label: '👐 Sleeve Type', value: analysis.sleeve_type });
    }
    if (analysis.brand) {
        analysisFields.push({ label: '🏷️ Brand', value: analysis.brand });
    }
    
    analysisFields.forEach(field => {
        const item = document.createElement('div');
        item.className = 'analysis-item';
        item.innerHTML = `
            <strong>${field.label}</strong>
            <span>${field.value}</span>
        `;
        analysisContent.appendChild(item);
    });
    
    if (analysis.description) {
        const descItem = document.createElement('div');
        descItem.className = 'analysis-item';
        descItem.style.gridColumn = '1 / -1';
        descItem.innerHTML = `
            <strong>📝 Description</strong>
            <span style="font-size: 0.9rem;">${analysis.description}</span>
        `;
        analysisContent.appendChild(descItem);
    }
    
    if (analysis.garment_details) {
        const detailsItem = document.createElement('div');
        detailsItem.className = 'analysis-item';
        detailsItem.style.gridColumn = '1 / -1';
        detailsItem.innerHTML = `
            <strong>🔧 Garment Details</strong>
            <span style="font-size: 0.9rem;">${analysis.garment_details}</span>
        `;
        analysisContent.appendChild(detailsItem);
    }
    
    if (data.weather_filter) {
        const weatherBadge = document.createElement('div');
        weatherBadge.style.cssText = 'grid-column: 1 / -1; padding: 1rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 8px; text-align: center; color: white; font-weight: bold;';
        weatherBadge.innerHTML = `${weatherIcon[data.weather_filter] || '🌡️'} Filtered for ${data.weather_filter} Weather`;
        analysisContent.appendChild(weatherBadge);
    }
    
    colorPalette.innerHTML = '<h4 style="width: 100%; margin-bottom: 0.5rem;">🎨 Color Palette:</h4>';
    (data.color_palette || []).forEach(color => {
        const swatch = document.createElement('div');
        swatch.className = 'color-swatch';
        swatch.style.backgroundColor = color;
        swatch.title = color;
        colorPalette.appendChild(swatch);
    });
    
    recommendationsGrid.innerHTML = '';
    (data.recommendations || []).forEach(item => {
        const card = createOutfitCard(item);
        recommendationsGrid.appendChild(card);
    });
}

function createOutfitCard(item) {
    const card = document.createElement('div');
    card.className = 'outfit-card';
    card.innerHTML = `
        <img src="${item.image_url}" alt="${item.name}" class="outfit-image" onerror="this.src='data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22250%22 height=%22200%22%3E%3Crect fill=%22%23333%22 width=%22250%22 height=%22200%22/%3E%3Ctext x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22%23666%22 font-size=%2214%22%3EImage unavailable%3C/text%3E%3C/svg%3E'">
        <div class="outfit-details">
            <div class="outfit-name">${item.name}</div>
            <div class="outfit-info">
                <span>${item.category}</span>
                <span class="outfit-price">$${item.price}</span>
            </div>
            <div class="outfit-tags">
                <span class="tag">${item.style}</span>
                <span class="tag">${item.color}</span>
                ${item.season ? `<span class="tag">${item.season}</span>` : ''}
            </div>
        </div>
    `;
    
    card.addEventListener('click', () => {
        showItemDetails(item);
    });
    
    return card;
}

function showItemDetails(item) {
    const weatherIcon = {
        'Hot': '☀️',
        'Warm': '🌤️',
        'Cool': '🍂',
        'Cold': '❄️'
    };
    const weatherBadge = item.weather_suitable_for ? 
        (item.weather_suitable_for || '').split(',').map(w => `${weatherIcon[w.trim()] || ''} ${w.trim()}`).join(' ') : 'All Weather';
    
    const modal = `
        <div style="position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.8); z-index: 10000; display: flex; align-items: center; justify-content: center; padding: 2rem;" onclick="this.remove()">
            <div style="background: var(--bg-secondary); border: 1px solid var(--glass-border); border-radius: 16px; padding: 2rem; max-width: 600px; max-height: 80vh; overflow-y: auto;" onclick="event.stopPropagation()">
                <h2 style="margin-bottom: 1rem;">${item.name}</h2>
                <img src="${item.image_url}" style="width: 100%; border-radius: 12px; margin-bottom: 1rem;" onerror="this.style.display='none'">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; font-size: 0.95rem;">
                    <p><strong>👤 Gender:</strong> ${item.gender || 'Unisex'}</p>
                    <p><strong>📦 Category:</strong> ${item.category}</p>
                    <p><strong>🎨 Color:</strong> ${item.color}</p>
                    <p><strong>✨ Style:</strong> ${item.style}</p>
                    <p><strong>🧵 Material:</strong> ${item.material || 'N/A'}</p>
                    <p><strong>👕 Fit Type:</strong> ${item.fit_type || 'Regular'}</p>
                    <p><strong>🔍 Pattern:</strong> ${item.pattern || 'Solid'}</p>
                    <p><strong>📏 Length:</strong> ${item.length || 'Regular'}</p>
                    ${item.neckline ? `<p><strong>👔 Neckline:</strong> ${item.neckline}</p>` : ''}
                    ${item.sleeve_type ? `<p><strong>👐 Sleeve:</strong> ${item.sleeve_type}</p>` : ''}
                    <p><strong>🌸 Season:</strong> ${item.season}</p>
                    <p><strong>🎭 Occasion:</strong> ${item.occasion || 'Any'}</p>
                    <p><strong>🏷️ Brand:</strong> ${item.brand || 'N/A'}</p>
                    <p><strong>⭐ Rating:</strong> ${item.rating || 'N/A'}</p>
                    <p style="grid-column: 1 / -1;"><strong>🌡️ Weather:</strong> ${weatherBadge}</p>
                    ${item.garment_details ? `<p style="grid-column: 1 / -1;"><strong>🔧 Details:</strong> ${item.garment_details}</p>` : ''}
                    <p style="grid-column: 1 / -1; font-size: 1.5rem; font-weight: bold; color: var(--accent-secondary); margin-top: 1rem; text-align: center;">$${item.price}</p>
                </div>
                <button onclick="this.parentElement.parentElement.remove()" style="margin-top: 1rem; width: 100%; padding: 1rem; background: var(--accent-primary); color: white; border: none; border-radius: 8px; cursor: pointer; font-weight: bold;">Close</button>
            </div>
        </div>
    `;
    document.body.insertAdjacentHTML('beforeend', modal);
}

function resetUpload() {
    previewImage.style.display = 'none';
    previewImage.src = '';
    document.querySelector('.dropzone-content').style.display = 'block';
    document.getElementById('results-container').style.display = 'none';
    document.getElementById('processing-status').style.display = 'none';
    fileInput.value = '';
    currentOutfitItems = [];
}

async function loadWardrobe() {
    const wardrobeGrid = document.getElementById('wardrobe-grid');
    wardrobeGrid.innerHTML = '<p style="text-align: center; color: var(--text-secondary);">Loading wardrobe...</p>';
    
    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                limit: 50
            })
        });
        
        const data = await response.json();
        
        if (data.success && data.items && data.items.length > 0) {
            wardrobeGrid.innerHTML = '';
            data.items.forEach(item => {
                const card = createWardrobeItemCard(item);
                wardrobeGrid.appendChild(card);
            });
        } else {
            wardrobeGrid.innerHTML = '<p style="text-align: center; color: var(--text-secondary);">No items in wardrobe yet. Upload some clothing items to get started!</p>';
        }
    } catch (error) {
        console.error('Error loading wardrobe:', error);
        wardrobeGrid.innerHTML = '<p style="text-align: center; color: var(--accent-tertiary);">Error loading wardrobe</p>';
    }
}

function createWardrobeItemCard(item) {
    const card = document.createElement('div');
    card.className = 'outfit-card glass-panel';
    card.innerHTML = `
        <img src="${item.image_url}" alt="${item.name}" style="width: 100%; height: 200px; object-fit: cover; border-radius: 8px;">
        <h3 style="margin-top: 1rem;">${item.name}</h3>
        <p><strong>Category:</strong> ${item.category}</p>
        <p><strong>Color:</strong> ${item.color}</p>
        <p><strong>Price:</strong> $${item.price}</p>
        <p><strong>Rating:</strong> ⭐ ${item.rating}</p>
        <button onclick='showItemDetails(${JSON.stringify(item).replace(/'/g, "&#39;")})' style="width: 100%; padding: 0.75rem; background: var(--accent-primary); color: white; border: none; border-radius: 8px; cursor: pointer; margin-top: 1rem;">View Details</button>
    `;
    return card;
}

async function loadAnalytics() {
    const analyticsContent = document.getElementById('analytics-content');
    analyticsContent.innerHTML = '<p style="text-align: center; color: var(--text-secondary);">Loading analytics...</p>';
    
    try {
        const response = await fetch('/api/analytics');
        const data = await response.json();
        
        if (data.success) {
            analyticsContent.innerHTML = '';
            
            const userStats = data.user_stats;
            const dbStats = data.database_stats;
            
            const statCards = [
                { label: 'Uploads', value: userStats.upload_count || 0 },
                { label: 'Outfits Created', value: userStats.total_outfits_created || 0 },
                { label: 'Favorite Style', value: userStats.favorite_style || 'N/A' },
                { label: 'Favorite Color', value: userStats.favorite_color || 'N/A' }
            ];
            
            statCards.forEach(stat => {
                const card = document.createElement('div');
                card.className = 'stat-card';
                card.innerHTML = `
                    <div class="stat-value">${stat.value}</div>
                    <div class="stat-label">${stat.label}</div>
                `;
                analyticsContent.appendChild(card);
            });
            
            if (dbStats && dbStats.length > 0) {
                const dbCard = document.createElement('div');
                dbCard.className = 'glass-panel';
                dbCard.style.gridColumn = '1 / -1';
                dbCard.innerHTML = '<h3 style="margin-bottom: 1rem;">Database Statistics</h3>';
                
                const statsHtml = dbStats.map(stat => `
                    <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid var(--glass-border);">
                        <span>${stat.category}</span>
                        <span style="color: var(--accent-primary); font-weight: 600;">${stat.count} items</span>
                    </div>
                `).join('');
                
                dbCard.innerHTML += statsHtml;
                analyticsContent.appendChild(dbCard);
            }
        }
    } catch (error) {
        console.error('Error loading analytics:', error);
        analyticsContent.innerHTML = '<p style="text-align: center; color: var(--accent-tertiary);">Error loading analytics</p>';
    }
}

async function joinSharedSession() {
    const sessionName = document.getElementById('session-name').value.trim();
    const userName = document.getElementById('user-name').value.trim();
    
    if (!sessionName || !userName) {
        showNotification('Please enter session name and your name', 'error');
        return;
    }
    
    try {
        const response = await fetch('/api/share-session', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                session_name: sessionName,
                user_name: userName
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            sharedSessionId = data.session_id;
            
            socket.emit('join_shared_session', {
                session_id: data.session_id,
                username: userName
            });
            
            document.getElementById('active-session-id').textContent = data.session_id;
            document.getElementById('shared-status').style.display = 'block';
            
            showNotification(`Joined session: ${data.session_id}`, 'success');
        }
    } catch (error) {
        console.error('Error joining session:', error);
        showNotification('Failed to join session', 'error');
    }
}

function leaveSharedSession() {
    if (sharedSessionId) {
        socket.emit('leave_shared_session', {
            session_id: sharedSessionId,
            username: document.getElementById('user-name').value || 'Anonymous'
        });
        
        sharedSessionId = null;
        document.getElementById('shared-status').style.display = 'none';
        showNotification('Left shared session', 'success');
    }
}

function displaySharedOutfits(outfits) {
    const sharedOutfits = document.getElementById('shared-outfits');
    sharedOutfits.innerHTML = '';
    
    outfits.forEach(item => {
        const card = createOutfitCard(item);
        sharedOutfits.appendChild(card);
    });
}

function updateSessionUsers() {
}

async function exportOutfit(format) {
    if (currentOutfitItems.length === 0) {
        showNotification('No outfit items to export', 'error');
        return;
    }
    
    const outfitIds = currentOutfitItems.slice(0, 5).map(item => item.id);
    
    try {
        if (format === 'pdf') {
            const response = await fetch('/api/export', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    outfit_ids: outfitIds,
                    format: 'pdf'
                })
            });
            
            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'outfit.pdf';
                a.click();
                window.URL.revokeObjectURL(url);
                showNotification('PDF exported successfully!', 'success');
            }
        } else {
            const response = await fetch('/api/export', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    outfit_ids: outfitIds,
                    format: 'image'
                })
            });
            
            const data = await response.json();
            
            if (data.success) {
                const shareText = data.share_text;
                
                if (navigator.share) {
                    navigator.share({
                        title: 'My Fashion Outfit',
                        text: shareText
                    });
                } else {
                    navigator.clipboard.writeText(shareText);
                    showNotification('Share text copied to clipboard!', 'success');
                }
            }
        }
    } catch (error) {
        console.error('Export error:', error);
        showNotification('Export failed', 'error');
    }
}

function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 100px;
        right: 20px;
        background: ${type === 'error' ? 'var(--accent-tertiary)' : type === 'success' ? 'var(--accent-secondary)' : 'var(--accent-primary)'};
        color: white;
        padding: 1rem 2rem;
        border-radius: 12px;
        box-shadow: var(--shadow);
        z-index: 10000;
        animation: slideIn 0.3s ease;
    `;
    notification.textContent = message;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        navigator.serviceWorker.register('/static/sw.js')
            .then(reg => console.log('Service Worker registered'))
            .catch(err => console.log('Service Worker registration failed:', err));
    });
}
