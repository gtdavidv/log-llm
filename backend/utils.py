import tiktoken


def count_tokens(text: str, model: str = "gpt-5-nano") -> int:
    try:
        # Use GPT-4 tokenizer as fallback for GPT-5 models
        if model.startswith("gpt-5"):
            encoding = tiktoken.encoding_for_model("gpt-4")
        else:
            encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except Exception:
        return int(len(text.split()) * 1.3)


def calculate_cost(prompt_tokens: int, completion_tokens: int, model: str) -> float:
    if model == "gpt-5-nano":
        # Prompt: $0.05 per 1M → 0.00005 per 1k; Completion: $0.40 per 1M → 0.0004 per 1k
        prompt_cost = prompt_tokens * 0.05 / 1000000
        completion_cost = completion_tokens * 0.4 / 1000000
    elif model == "gpt-5":
        # Prompt: $1.25 per 1M → 0.00125 per 1k; Completion: $10.00 per 1M → 0.01 per 1k
        prompt_cost = prompt_tokens * 1.25 / 1000000
        completion_cost = completion_tokens * 10 / 1000000
    elif model == "gpt-4":
        # Prompt: $30.00 per 1M → 0.03 per 1k; Completion: $60.00 per 1M → 0.06 per 1k
        prompt_cost = prompt_tokens * 30 / 1000000
        completion_cost = completion_tokens * 60 / 1000000
        
    else:
        raise ValueError(f"Unsupported model: {model}")

    return prompt_cost + completion_cost