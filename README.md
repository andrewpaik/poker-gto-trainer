# Poker GTO Trainer

A real-time poker training app with AI-powered Game Theory Optimal (GTO) strategy analysis. Practice optimal play and get instant feedback on your decisions.

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)

## Features

- **Real-time GTO Strategy Calculations** — Get instant, mathematically optimal play recommendations based on game theory
- **Interactive Hand Replay & Analysis** — Review your hands with detailed breakdowns of optimal vs. actual decisions
- **WebSocket-Powered Live Sessions** — Low-latency real-time communication for seamless training experience
- **AI-Powered Feedback** — Receive personalized insights on your play style and areas for improvement

## Tech Stack

| Technology | Purpose |
|-----------|---------|
| React | Frontend UI and interactive components |
| FastAPI | High-performance Python backend API |
| WebSockets | Real-time bidirectional communication |
| Python | Core GTO engine and strategy calculations |

## Getting Started

```bash
# Clone the repository
git clone https://github.com/andrewpaik/poker-gto-trainer.git
cd poker-gto-trainer

# Backend setup
pip install -r requirements.txt
uvicorn main:app --reload

# Frontend setup
cd client
npm install
npm start
```

## How It Works

1. **Select a scenario** — Choose from preflop, flop, turn, or river situations
2. **Make your decision** — Act as you would in a real game
3. **Get GTO feedback** — See how your play compares to the mathematically optimal strategy
4. **Review & improve** — Analyze hand histories to identify leaks in your game

## Built With AI

This project was built using AI-assisted development with **Claude** and **Cursor**, demonstrating the power of modern AI tools for rapid application development.

---

*Built by [Andrew Paik](https://andrewpaik.github.io)*
