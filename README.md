# 🤖 AI Interviewer

AI Interviewer is a web-based interview preparation platform that helps candidates practice technical, HR, voice, and video-based interviews. The system generates role-specific interview questions, accepts candidate answers, evaluates responses, and provides structured feedback with scores, strengths, weaknesses, missing concepts, and improvement suggestions.

The project uses a local Whisper model for audio/video transcription, enabling speech-to-text without relying on paid external APIs.

---

## 🚀 Features

* Role-based interview preparation
* Technical, DSA, System Design, and HR interview modes
* Text, voice, and video answer support
* Local Whisper-based speech-to-text transcription
* Resume upload and skill extraction
* Intelligent answer evaluation and scoring
* Feedback with strengths, weaknesses, missing concepts, and improvements
* Follow-up question generation
* Adaptive difficulty based on performance
* Interview session history using SQLite
* Responsive UI using Tailwind CSS

---

## 🛠️ Technologies Used

* Python
* Flask
* HTML, CSS, JavaScript
* Tailwind CSS
* SQLite
* Whisper (local model)
* pypdf
* Werkzeug
* python-dotenv

---

## 📂 Project Structure

```
AI-Interviewer/
│
├── app.py
├── interview_platform.db
├── requirements.txt
├── README.md
│
├── templates/
│   └── index.html
│
├── uploads/
│   └── uploaded video/audio files
│
├── resumes/
│   └── uploaded resume files
│
└── static/
    ├── style.css
    └── app.js
```

---

## ⚙️ How to Run

1. Clone the repository:

   ```
   git clone https://github.com/codewithsanjeev07/AI-Interviewer.git
   ```

2. Install dependencies:

   ```
   pip install -r requirements.txt
   ```

3. Run the application:

   ```
   python app.py
   ```

4. Open in browser:

   ```
   http://localhost:5000
   ```

---

## 📌 Future Improvements

* Advanced AI evaluation models
* Real-time interview analytics dashboard
* User authentication system
* Deployment on cloud

---

## 👨‍💻 Author

Sanjeev
GitHub: https://github.com/codewithsanjeev07
