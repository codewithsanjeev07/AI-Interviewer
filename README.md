# AI Interviewer

AI Interviewer is a web-based interview preparation platform that helps candidates practice technical, HR, voice, and video-based interviews. The system generates role-specific interview questions, accepts candidate answers, evaluates responses, and provides structured feedback with scores, strengths, weaknesses, missing concepts, and improvement suggestions.

The project uses a local Whisper model for audio/video transcription, so transcription can be performed without depending on paid external APIs.

## Features

- Role-based interview preparation
- Technical, DSA, System Design, and HR interview modes
- Text, voice, and video answer support
- Local Whisper-based speech-to-text transcription
- Resume upload and skill extraction
- Intelligent answer evaluation and scoring
- Feedback with strengths, weaknesses, missing concepts, and improvements
- Follow-up question generation
- Adaptive difficulty based on performance
- Interview session history using SQLite
- Responsive user interface using Tailwind CSS

## Technologies Used

- Python
- Flask
- HTML
- CSS
- Tailwind CSS
- JavaScript
- SQLite
- Local Whisper model
- pypdf
- Werkzeug
- python-dotenv

## Project Structure

```text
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
