# 🏥 AI Clinic Chatbot (RAG + Booking System)

An intelligent AI-powered chatbot designed for clinic management, capable of answering user queries and handling appointment bookings using Retrieval-Augmented Generation (RAG) and Large Language Models (LLMs).

---

## 🚀 Features

- 🤖 AI Chatbot for clinic interaction  
- 🧠 RAG (Retrieval-Augmented Generation) for accurate answers  
- 📅 Smart booking system with queue management  
- 🔒 Privacy-focused (no patient data leakage)  
- 💬 WhatsApp-like chat interface  
- 📊 Structured data extraction using LLM  

---

## 🧠 How It Works

### 1. User Interaction
Users interact with the chatbot through a web interface.

### 2. Intent Detection
The system determines whether the user:
- Asking about clinic → uses RAG  
- Booking appointment → uses LLM  

### 3. RAG System
- Clinic data is stored in JSON  
- Converted into embeddings  
- Stored in FAISS  
- Retrieved based on user query  

### 4. Booking System
- Extracts:
  - Name  
  - Phone  
  - Age  
  - Specialty  
  - Doctor  
  - Day & Time  
- Validates data  
- Stores booking in database  
- Returns queue position  

---

## 🔐 Privacy

- ❌ No patient data is exposed  
- ❌ No phone numbers or names are shared  
- ✅ Only booking confirmation and queue number are shown  

---

## 🛠️ Tech Stack

- Python  
- Flask  
- FAISS  
- Sentence Transformers  
- Google Gemini (LLM)  
- HTML / CSS / JavaScript  

---

## 📁 Project Structure


clinic-chatbot/
│
├── app/
│ ├── routes.py
│ ├── services/
│ │ ├── rag_service.py
│ │ ├── llm_service.py
│ │ ├── booking_service.py
│ │ ├── email_service.py
│ ├── utils/
│ ├── models/
│
├── data/
│ ├── clinic_data.json
│ ├── faiss_index/
│
├── templates/
├── static/
├── config.py
├── run.py
├── requirements.txt


---

## ▶️ Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/your-username/clinic-chatbot.git
cd clinic-chatbot
2. Install dependencies
pip install -r requirements.txt
3. Setup environment variables

Create .env file:

GEMINI_API_KEY=your_api_key
DATABASE_URL=sqlite:///bookings.db
4. Run the application
python run.py
💬 Example Usage

User:
"عايز دكتور جلدية"

Bot:
يعرض دكاترة الجلدية والمواعيد

User:
"احجز باسم محمد يوم الاثنين الساعة 6"

Bot:
✅ تم الحجز
عدد المرضى قبلك: 2

📌 Future Improvements
📱 Mobile App integration
📊 Admin dashboard
💾 Advanced database (PostgreSQL / MongoDB)
🎤 Voice-based chatbot
🎯 Conclusion

This project demonstrates how AI can be integrated into real-world healthcare systems using RAG and LLMs to deliver intelligent, secure, and scalable solutions.