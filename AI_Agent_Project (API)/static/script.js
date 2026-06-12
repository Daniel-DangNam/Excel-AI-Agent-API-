const chatBox = document.getElementById('chat-box');
const loading = document.getElementById('loading');
let currentChatId = ""; 
let selectedFilesArray = [];

window.onload = () => {
    loadHistoryList();
    startNewChat(); 
};

function toggleSidebar() { document.getElementById('sidebar').classList.toggle('hidden'); }

function startNewChat() {
    currentChatId = ""; 
    chatBox.innerHTML = `
        <div class="message ai-msg">
            <div class="text-content">Chào bạn! Hãy thêm File Excel vào để bắt đầu phân tích.</div>
        </div>
    `;
    document.getElementById('header-title').innerText = "Excel AI Agent";
    document.querySelectorAll('.history-item').forEach(el => el.classList.remove('active'));
    
    selectedFilesArray = [];
    document.getElementById('file-input').value = '';
    renderSelectedFiles();
}

function handleFileSelect(event) {
    const files = Array.from(event.target.files);
    selectedFilesArray = selectedFilesArray.concat(files);
    renderSelectedFiles();
    event.target.value = ''; 
}

function removeSelectedFile(index) {
    selectedFilesArray.splice(index, 1);
    renderSelectedFiles();
}

function renderSelectedFiles() {
    const listContainer = document.getElementById('selected-files-list');
    listContainer.innerHTML = '';
    
    // CẬP NHẬT: Không ẩn hiện bộ nút ở đây nữa, bộ nút nằm cố định trong CSS

    selectedFilesArray.forEach((file, index) => {
        const div = document.createElement('div');
        div.className = 'selected-file-item';
        let icon = file.name.endsWith('.pdf') ? '📄' : '📊';
        
        div.innerHTML = `
            <div class="file-info">
                <span>${icon}</span>
                <span class="file-name" title="${file.name}">${file.name}</span>
            </div>
            <button class="remove-file-btn" onclick="removeSelectedFile(${index})" title="Gỡ file này">✖</button>
        `;
        listContainer.appendChild(div);
    });
}

// === CẬP NHẬT: Kiểm tra xem người dùng đã thêm nguồn chưa trước khi gửi request ===
async function uploadFiles(analysisType) {
    if (selectedFilesArray.length === 0) {
        alert("Vui lòng bấm vào nút '➕ Thêm nguồn' để chọn file Excel hoặc PDF trước khi thực hiện phân tích!");
        return;
    }

    let tenHanhDong = "";
    if(analysisType === 'tong_quan') tenHanhDong = "Phân tích tổng quan";
    if(analysisType === 'thong_ke') tenHanhDong = "Thống kê dữ liệu";
    if(analysisType === 'day_du') tenHanhDong = "Báo cáo đầy đủ";

    const selectedModel = document.getElementById('model-select').value;
    appendMessage('user', `Yêu cầu: **${tenHanhDong}** cho ${selectedFilesArray.length} tệp.`);
    loading.style.display = 'block';

    const formData = new FormData();
    selectedFilesArray.forEach(file => { formData.append('files', file); });
    formData.append('model', selectedModel);
    formData.append('chat_id', currentChatId);
    formData.append('analysis_type', analysisType);

    try {
        const response = await fetch('/upload', { method: 'POST', body: formData });
        const data = await response.json();
        
        loading.style.display = 'none';
        if (data.report) {
            appendMessage('ai', data.report);
            currentChatId = data.chat_id; 
            document.getElementById('header-title').innerText = data.title;
            loadHistoryList(); 
        } else {
            appendMessage('ai', "Lỗi từ hệ thống: " + data.error);
        }
    } catch (err) {
        loading.style.display = 'none';
        appendMessage('ai', "Lỗi kết nối.");
    }
}

async function sendMessage() {
    const inputField = document.getElementById('user-input');
    const text = inputField.value.trim();
    if (!text) return;

    const selectedModel = document.getElementById('model-select').value;
    appendMessage('user', text);
    inputField.value = '';
    loading.style.display = 'block';

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, model: selectedModel, chat_id: currentChatId })
        });
        const data = await response.json();
        
        loading.style.display = 'none';
        if (data.reply) {
            appendMessage('ai', data.reply);
            currentChatId = data.chat_id; 
            document.getElementById('header-title').innerText = data.title;
            loadHistoryList(); 
        } else {
            appendMessage('ai', "Lỗi từ hệ thống: " + data.error);
        }
    } catch (err) {
        loading.style.display = 'none';
        appendMessage('ai', "Lỗi kết nối.");
    }
}

function handleEnter(event) { if (event.key === "Enter") sendMessage(); }

async function loadHistoryList() {
    try {
        const response = await fetch('/api/history');
        const historyList = await response.json();
        const historyContainer = document.getElementById('history-list');
        historyContainer.innerHTML = '';

        historyList.forEach(chat => {
            const div = document.createElement('div');
            div.className = `history-item ${chat.id === currentChatId ? 'active' : ''}`;
            div.innerHTML = `
                <span onclick="loadChatContent('${chat.id}', '${chat.title}')">${chat.title}</span>
                <button class="delete-btn" onclick="deleteChat('${chat.id}', event)">❌</button>
            `;
            historyContainer.appendChild(div);
        });
    } catch (err) { console.error("Lỗi tải lịch sử"); }
}

async function loadChatContent(chatId, title) {
    currentChatId = chatId;
    document.getElementById('header-title').innerText = title;
    loadHistoryList(); 

    try {
        loading.style.display = 'block';
        chatBox.innerHTML = ''; 

        const response = await fetch('/api/chat/load', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ chat_id: chatId })
        });
        const data = await response.json();
        loading.style.display = 'none';

        if (data.success) {
            data.chat_data.messages.forEach(msg => {
                appendMessage(msg.role === 'user' ? 'user' : 'ai', msg.content);
            });
        }
    } catch (err) {
        loading.style.display = 'none';
        alert("Lỗi tải cuộc trò chuyện");
    }
}

async function deleteChat(chatId, event) {
    event.stopPropagation(); 
    if(!confirm("Bạn có chắc muốn xóa cuộc trò chuyện này?")) return;
    
    await fetch('/api/chat/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: chatId })
    });
    
    if(currentChatId === chatId) startNewChat();
    loadHistoryList();
}

function appendMessage(sender, text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender === 'user' ? 'user-msg' : 'ai-msg'}`;
    
    if (sender === 'ai') {
        msgDiv.innerHTML = `
            <div class="text-content">${text.replace(/\n/g, '<br>')}</div>
            <div class="action-buttons">
                <span class="btn-action" onclick="copyText(this)">📋 Sao chép</span>
                <span class="btn-action" onclick="downloadDocx(this)">📝 Tải Word</span>
                <span class="btn-action" onclick="downloadPdf(this)">📄 Tải PDF</span>
            </div>
        `;
    } else {
        msgDiv.innerHTML = `<div class="text-content">${text.replace(/\n/g, '<br>')}</div>`;
    }
    chatBox.appendChild(msgDiv);
    chatBox.scrollTop = chatBox.scrollHeight; 
}

function copyText(btn) {
    const text = btn.closest('.message').querySelector('.text-content').innerText;
    navigator.clipboard.writeText(text).then(() => {
        btn.innerText = "✅ Đã sao chép!";
        setTimeout(() => { btn.innerText = "📋 Sao chép"; }, 2000);
    });
}

async function downloadDocx(btn) {
    const text = btn.closest('.message').querySelector('.text-content').innerText;
    try {
        const response = await fetch('/download_docx', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: text })
        });
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a'); a.href = url; a.download = 'BaoCao_AI.docx';
            document.body.appendChild(a); a.click(); a.remove();
        }
    } catch (err) { alert("Lỗi khi tải Word."); }
}

function downloadPdf(btn) {
    const text = btn.closest('.message').querySelector('.text-content').innerText;
    const element = document.createElement('div');
    element.style = "padding: 40px; color: #000; background: #fff; font-family: Arial; line-height: 1.6;";
    element.innerHTML = `<h2 style="text-align:center; color:#1a73e8; margin-bottom:20px;">BÁO CÁO PHÂN TÍCH</h2>` + text.replace(/\n/g, '<br>');
    html2pdf().set({ margin: 15, filename: 'BaoCao_AI.pdf', image: { type: 'jpeg', quality: 0.98 }, html2canvas: { scale: 2 }, jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' } }).from(element).save();
}