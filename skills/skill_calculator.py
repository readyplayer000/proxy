import re
from core.logger import get_logger

logger = get_logger("antigravity.skill_calculator")

def handle(entities: dict, sio_client=None) -> dict:
    expression_raw = entities.get("expression", "")
    logger.info(f"Calculator skill activated: raw='{expression_raw}'")
    
    # Preprocess expression words
    expr = expression_raw.lower().strip()
    # Remove leading triggers
    expr = re.sub(r"^(?:calculate|what is|compute|evaluate)\s+", "", expr)
    expr = re.sub(r"\?$", "", expr).strip()
    
    # Handle percentage increases/decreases
    # e.g., "increase 100 by 10%" or "100 increase by 10 percent"
    increase_match = re.search(r"(?:increase|add)\s+(\d+(?:\.\d+)?)\s+by\s+(\d+(?:\.\d+)?)\s*(?:%|percent)", expr)
    decrease_match = re.search(r"(?:decrease|reduce)\s+(\d+(?:\.\d+)?)\s+by\s+(\d+(?:\.\d+)?)\s*(?:%|percent)", expr)
    
    result_val = None
    if increase_match:
        val = float(increase_match.group(1))
        pct = float(increase_match.group(2))
        result_val = val * (1 + pct / 100.0)
    elif decrease_match:
        val = float(decrease_match.group(1))
        pct = float(decrease_match.group(2))
        result_val = val * (1 - pct / 100.0)
    else:
        # Standard replacements
        expr_math = expr.replace("plus", "+")
        expr_math = expr_math.replace("minus", "-")
        expr_math = expr_math.replace("multiplied by", "*").replace("times", "*")
        expr_math = expr_math.replace("divided by", "/").replace("over", "/")
        expr_math = expr_math.replace("percent", "/100").replace("%", "/100")
        
        # Clean anything that is not a valid mathematical character for safety
        expr_clean = re.sub(r"[^0-9\+\-\*\/\.\(\)\s]", "", expr_math)
        expr_clean = expr_clean.strip()
        
        if expr_clean:
            try:
                # Safe evaluation
                result_val = eval(expr_clean, {"__builtins__": None}, {})
            except Exception as e:
                logger.error(f"Failed to evaluate clean expression '{expr_clean}': {e}")
                
    if result_val is not None:
        # Format floating points nicely
        if isinstance(result_val, float) and result_val.is_integer():
            result_val = int(result_val)
        elif isinstance(result_val, float):
            result_val = round(result_val, 4)
            
        msg = f"The calculation result is {result_val}."
        if sio_client:
            sio_client.emit("core_status", {
                "event": "calculator_calculated",
                "skill": "calculator",
                "message": msg,
                "data": {"result": result_val, "expression": expression_raw}
            })
        return {
            "status": "completed",
            "message": msg
        }
        
    msg = "I'm sorry, I couldn't evaluate that math expression. Please use numbers and standard operations."
    return {
        "status": "error",
        "message": msg
    }
