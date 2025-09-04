# Log Analysis Tool

A web application that uses AI to filter and analyze log files based on user criteria. Built with React frontend and FastAPI backend.

## Features

- Upload JSON, NDJSON, and JSONL log files through a web interface
- Filter logs using natural language criteria
- AI-powered analysis using GPT-5 (nano and full models)
- Token usage optimization and cost tracking
- Results stored in analysis output directory
- Clean, responsive UI showing filtered results
- Docker support for easy deployment

## Quick Start with Docker

### Prerequisites

- Docker and Docker Compose
- OpenAI API key

### Docker Setup

1. Clone the repository and navigate to the project directory

2. Set up environment variables:
   ```bash
   cp backend/.env.example .env
   ```
   Edit `.env` in the root directory and add your OpenAI API key:
   ```
   OPENAI_API_KEY=your_actual_api_key_here
   ```

3. Run the application:
   ```bash
   docker-compose up --build
   ```

4. Access the application:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
