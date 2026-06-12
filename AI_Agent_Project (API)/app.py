from flask import Flask, render_template, request, jsonify, send_file
import pandas as pd
import pdfplumber
import os
import io
import json
import uuid
from datetime import datetime
from docx import Document

# Import 2 thư viện API đám mây
import google.generativeai as genai
from openai import OpenAI

app = Flask(__name__)
DB_FILE = 'chat_database.json'

# ==========================================
# CẤU HÌNH API KEYS (DÁN KHÓA CỦA BẠN VÀO ĐÂY)
# ==========================================
GEMINI_API_KEY = "Nhập khóa API Gemini"
OPENAI_API_KEY = "Nhập khóa API OpenAI"

# Khởi tạo kết nối với Server của Google và OpenAI
genai.configure(api_key=GEMINI_API_KEY)
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# ==========================================
# HÀM TRUNG TÂM: ĐIỀU HƯỚNG GỌI API
# ==========================================
def call_ai_api(model_name, system_prompt, user_messages):
    """Tự động phân loại để gọi đúng hãng AI dựa trên tên Model"""
    try:
        if "gemini" in model_name:
            model = genai.GenerativeModel(model_name)
            # Gemini nhận 1 chuỗi văn bản dài kết hợp cả prompt và lịch sử
            full_prompt = system_prompt + "\n\n--- Lịch sử và Yêu cầu hiện tại ---\n"
            for msg in user_messages:
                full_prompt += f"{msg['role'].upper()}: {msg['content']}\n"
                
            response = model.generate_content(full_prompt)
            return response.text

        elif "gpt" in model_name:
            # ChatGPT nhận dữ liệu dạng mảng (list) rành mạch
            api_messages = [{"role": "system", "content": system_prompt}]
            api_messages.extend(user_messages)
            
            response = openai_client.chat.completions.create(
                model=model_name,
                messages=api_messages
            )
            return response.choices[0].message.content
            
        else:
            return "Lỗi: Không nhận diện được cấu hình Model."
            
    except Exception as e:
        return f"Lỗi từ API Server: {str(e)}"

# ==========================================
# QUẢN LÝ LỊCH SỬ & ĐỌC DỮ LIỆU
# ==========================================
def load_db():
    if not os.path.exists(DB_FILE): return {}
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f: return json.load(f)
    except: return {}

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def doc_file_excel(file_path):
    """Đọc mọi ngóc ngách của Excel, tự động đóng file chống lỗi WinError 32"""
    noi_dung_file = ""
    with pd.ExcelFile(file_path) as xls:
        for sheet in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet).fillna("")
            noi_dung_file += f"\n--- SHEET: {sheet} ---\n"
            noi_dung_file += df.to_string(index=False) + "\n"
    
    # Cloud API siêu mạnh nên ta nới lỏng giới hạn lên 100.000 ký tự
    if len(noi_dung_file) > 100000:
        noi_dung_file = noi_dung_file[:100000] + "\n...[Dữ liệu đã được cắt bớt]..."
    return noi_dung_file

def doc_file_pdf(file_path):
    text_content = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text: text_content += text + "\n"
    return text_content

# ==========================================
# CÁC API CỦA FLASK (ROUTING)
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/history', methods=['GET'])
def get_history():
    db = load_db()
    history_list = [{"id": k, "title": v.get("title", "Cuộc trò chuyện mới"), "time": v.get("updated_at", "")} for k, v in db.items()]
    history_list.sort(key=lambda x: x["time"], reverse=True)
    return jsonify(history_list)

@app.route('/api/chat/load', methods=['POST'])
def load_chat():
    chat_id = request.json.get('chat_id')
    db = load_db()
    if chat_id in db: return jsonify({"success": True, "chat_data": db[chat_id]})
    return jsonify({"success": False, "error": "Không tìm thấy chat"}), 404

@app.route('/api/chat/delete', methods=['POST'])
def delete_chat():
    chat_id = request.json.get('chat_id')
    db = load_db()
    if chat_id in db:
        del db[chat_id]
        save_db(db)
        return jsonify({"success": True})
    return jsonify({"success": False})

@app.route('/upload', methods=['POST'])
def upload_file():
    files = request.files.getlist('files')
    if not files or len(files) == 0:
        return jsonify({"error": "Chưa chọn file"}), 400

    selected_model = request.form.get('model', 'gemini-1.5-flash')
    chat_id = request.form.get('chat_id', '')
    analysis_type = request.form.get('analysis_type', 'tong_quan')

    if not chat_id: chat_id = str(uuid.uuid4())

    combined_context = ""
    file_names = []

    for file in files:
        if file.filename == '': continue
        file_names.append(file.filename)
        file_path = os.path.join("temp_" + file.filename)
        file.save(file_path)
        
        try:
            data_text = doc_file_pdf(file_path) if file.filename.endswith('.pdf') else doc_file_excel(file_path)
            combined_context += f"\n--- DỮ LIỆU TỪ FILE: {file.filename} ---\n{data_text}\n"
            if os.path.exists(file_path): os.remove(file_path)
        except Exception as e:
            if os.path.exists(file_path): os.remove(file_path)
            return jsonify({"error": f"Lỗi đọc file: {str(e)}"}), 500

    try:
        if analysis_type == 'tong_quan':
            yeu_cau = "Viết một báo cáo phân tích tổng quan, chỉ ra xu hướng chung ngắn gọn."
            ten_hanh_dong = "Phân tích tổng quan"
        elif analysis_type == 'thong_ke':
            yeu_cau = "Tập trung tìm kiếm và liệt kê các số liệu thống kê cụ thể: Max, Min, và Trung bình."
            ten_hanh_dong = "Thống kê (Max, Min, Medium)"
        else: 
            yeu_cau = "Viết một BÁO CÁO ĐẦY ĐỦ bao gồm: 1. Tổng quan. 2. Thống kê chi tiết. 3. Kết luận sắc bén."
            ten_hanh_dong = "Báo cáo đầy đủ"

        system_prompt = (
            f"Bạn là chuyên gia phân tích dữ liệu AI. Dựa vào số liệu từ các file, hãy {yeu_cau} bằng tiếng Việt.\n"
            "YÊU CẦU TỐI THƯỢNG:\n"
            "1. Dựa HOÀN TOÀN vào dữ liệu được cung cấp, KHÔNG TỰ BỊA ĐẶT THÔNG TIN.\n"
            "2. Nếu không tìm thấy thông tin, phải thú nhận là 'Dữ liệu không có'.\n"
            "3. Không sao chép lại bảng số liệu thô kỹ thuật làm rối mắt.\n\n"
            "DỮ LIỆU CẦN PHÂN TÍCH:\n" + combined_context
        )
        
        bao_cao = call_ai_api(
            model_name=selected_model, 
            system_prompt=system_prompt, 
            user_messages=[{"role": "user", "content": f"Bắt đầu: {ten_hanh_dong}"}]
        )
        
        danh_sach_ten = ", ".join(file_names)
        db = load_db()
        
        if chat_id not in db:
            db[chat_id] = {
                "title": f"[{ten_hanh_dong.split()[0]}] {file_names[0]}" + ("..." if len(file_names) > 1 else ""),
                "file_data": combined_context,
                "updated_at": datetime.now().isoformat(),
                "messages": []
            }
            
        db[chat_id]["messages"].append({"role": "user", "content": f"Yêu cầu **{ten_hanh_dong}** cho tệp: {danh_sach_ten}."})
        db[chat_id]["messages"].append({"role": "assistant", "content": bao_cao})
        db[chat_id]["updated_at"] = datetime.now().isoformat()
        save_db(db)
        
        return jsonify({"message": "Thành công", "report": bao_cao, "chat_id": chat_id, "title": db[chat_id]["title"]})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    user_msg = request.json.get('message')
    selected_model = request.json.get('model', 'gemini-1.5-flash')
    chat_id = request.json.get('chat_id', '')

    if not chat_id: chat_id = str(uuid.uuid4())
    db = load_db()
    
    if chat_id not in db:
        db[chat_id] = {"title": user_msg[:30] + "...", "file_data": "", "updated_at": datetime.now().isoformat(), "messages": []}

    chat_session = db[chat_id]
    chat_session["messages"].append({"role": "user", "content": user_msg})
    chat_session["updated_at"] = datetime.now().isoformat()

    system_prompt = (
        "Bạn là AI phân tích dữ liệu. Nhiệm vụ của bạn là trả lời câu hỏi DỰA VÀO DUY NHẤT dữ liệu bên dưới.\n"
        "TUYỆT ĐỐI KHÔNG SUY DIỄN, BỊA ĐẶT. Nếu không có thông tin, hãy trả lời rõ ràng.\n\n"
        f"Dữ liệu gốc:\n{chat_session['file_data']}"
    )
    
    ai_reply = call_ai_api(
        model_name=selected_model,
        system_prompt=system_prompt,
        user_messages=chat_session["messages"][-10:] # Context window rộng nhưng vẫn giới hạn 10 tin để tối ưu
    )
        
    chat_session["messages"].append({"role": "assistant", "content": ai_reply})
    save_db(db)
    
    return jsonify({"reply": ai_reply, "chat_id": chat_id, "title": chat_session["title"]})

@app.route('/download_docx', methods=['POST'])
def download_docx():
    data = request.json
    van_ban = data.get('text', '')
    doc = Document()
    doc.add_heading('BÁO CÁO PHÂN TÍCH', level=1)
    for line in van_ban.split('\n'):
        if line.strip(): doc.add_paragraph(line)
    file_stream = io.BytesIO()
    doc.save(file_stream)
    file_stream.seek(0)
    return send_file(file_stream, mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document', as_attachment=True, download_name='BaoCao_AI.docx')

if __name__ == '__main__':
    app.run(debug=True, port=5000)