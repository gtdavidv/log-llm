from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import json
import os
import uuid
from datetime import datetime
from typing import List
import openai
from pathlib import Path
from dotenv import load_dotenv
from utils import count_tokens, calculate_cost
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="Log Filter API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY environment variable is required")

openai.api_key = OPENAI_API_KEY

ANALYSIS_DIR = Path("analysis_outputs")
ANALYSIS_DIR.mkdir(exist_ok=True)

# System prompt for log analysis
SYSTEM_PROMPT = """You are a log analysis assistant. Given log entries and a filter criteria, return ONLY the log lines that are relevant to the criteria. Return each relevant line exactly as it appears, one per line. If no lines match, return an empty response."""


def chunk_logs(logs: List[str], max_tokens: int = 100000, model: str = "gpt-5-nano") -> List[List[str]]:
    chunks = []
    current_chunk = []
    current_tokens = 0
    
    system_tokens = count_tokens(SYSTEM_PROMPT, model)
    
    for log_line in logs:
        line_tokens = count_tokens(log_line, model)
        
        if current_tokens + line_tokens + system_tokens > max_tokens:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = []
            current_tokens = 0
        
        current_chunk.append(log_line)
        current_tokens += line_tokens
    
    if current_chunk:
        chunks.append(current_chunk)
    
    return chunks

async def process_logs_with_llm(logs: List[str], filter_criteria: str, model: str = "gpt-5-nano") -> tuple[List[str], float]:
    chunks = chunk_logs(logs, model=model)
    logger.info(f"Broke request into {len(chunks)} chunks")
    filtered_logs = []
    total_cost = 0.0
    
    for chunk in chunks:
        chunk_text = "\n".join(chunk)
        user_prompt = f"Filter criteria: {filter_criteria}\n\nLog entries:\n{chunk_text}"
        
        try:
            response = openai.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=1
            )
        
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"OpenAI API error: {str(e)}")
        
        chunk_cost = calculate_cost(
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            model
        )
        total_cost += chunk_cost
        
        result = response.choices[0].message.content.strip()
        if result:
            # Validate that each returned line exists in the original chunk
            response_lines = [line.strip() for line in result.split('\n') if line.strip()]
            validated_lines = []
            filtered_out_lines = []
            
            for response_line in response_lines:
                # Check if this response line matches any original log line
                if any(response_line in original_line or original_line in response_line 
                       for original_line in chunk):
                    validated_lines.append(response_line)
                else:
                    filtered_out_lines.append(response_line)
            
            # Log summary of filtering
            if filtered_out_lines:
                logger.warning(f"Filtered out {len(filtered_out_lines)} invalid lines from LLM response")
                for i, invalid_line in enumerate(filtered_out_lines, 1):
                    logger.warning(f"  Invalid line {i}: {invalid_line[:100]}{'...' if len(invalid_line) > 100 else ''}")
            
            if validated_lines:
                logger.info(f"Accepted {len(validated_lines)} valid lines from LLM response")
            
            filtered_logs.extend(validated_lines)
    
    return filtered_logs, total_cost

@app.post("/analyze")
async def analyze_logs(
    file: UploadFile = File(...),
    filter_criteria: str = Form(...),
    model: str = Form("gpt-5-nano")
):
    logger.info("Received request")
    
    if not (file.filename.endswith('.json') or file.filename.endswith('.ndjson') or file.filename.endswith('.jsonl')):
        raise HTTPException(status_code=400, detail="Only JSON, NDJSON, and JSONL files are supported")
    
    try:
        content = await file.read()
        content_text = content.decode('utf-8')
        
        # Check if it's NDJSON/JSONL format
        if file.filename.endswith('.ndjson') or file.filename.endswith('.jsonl'):
            logs = []
            for line_num, line in enumerate(content_text.strip().split('\n'), 1):
                if line.strip():  # Skip empty lines
                    try:
                        parsed_line = json.loads(line)
                        logs.append(json.dumps(parsed_line, separators=(',', ':')))
                    except json.JSONDecodeError as e:
                        raise HTTPException(status_code=400, detail=f"Invalid JSON on line {line_num}: {str(e)}")
        else:
            # Standard JSON format
            logs_data = json.loads(content_text)
            
            if isinstance(logs_data, list):
                logs = [str(log) for log in logs_data]
            elif isinstance(logs_data, dict):
                logs = [json.dumps(logs_data, separators=(',', ':'))]
            else:
                logs = [str(logs_data)]
                
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be valid UTF-8 encoded text")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON file: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
        
    filtered_logs, cost = await process_logs_with_llm(logs, filter_criteria, model)
    
    analysis_id = str(uuid.uuid4())
    timestamp = datetime.now().isoformat()
    
    output_data = {
        "analysis_id": analysis_id,
        "timestamp": timestamp,
        "original_file": file.filename,
        "filter_criteria": filter_criteria,
        "model": model,
        "original_log_count": len(logs),
        "filtered_log_count": len(filtered_logs),
        "cost_usd": round(cost, 4),
        "filtered_logs": filtered_logs
    }
    
    output_file = ANALYSIS_DIR / f"{analysis_id}.json"
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    return JSONResponse({
        "analysis_id": analysis_id,
        "filtered_logs": filtered_logs,
        "original_count": len(logs),
        "filtered_count": len(filtered_logs),
        "model": model,
        "cost_usd": round(cost, 4),
        "output_file": str(output_file)
    })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)