import importlib
from core.logger import get_logger

logger = get_logger("antigravity.skills")

def execute_skill(intent: str, entities: dict, sio_client=None) -> dict:
    """
    Dynamically loads and dispatches the intent to skills/skill_<intent>.py.
    """
    module_name = f"skills.skill_{intent}"
    logger.info(f"Attempting to dispatch intent '{intent}' to module '{module_name}'")
    
    try:
        module = importlib.import_module(module_name)
        if hasattr(module, "handle"):
            # Execute handler and return output
            return module.handle(entities, sio_client)
        else:
            logger.error(f"Skill module '{module_name}' exists but has no 'handle' function.")
            return {
                "status": "error",
                "message": f"Skill module '{intent}' is missing a handle() implementation."
            }
    except ImportError as e:
        # Check if it was a missing module or an import error inside the module itself
        if f"skill_{intent}" in str(e):
            logger.warning(f"No skill implementation found for intent '{intent}' ({module_name}).")
            return {
                "status": "error",
                "message": f"I don't know how to perform that action yet. Skill plugin '{intent}' was not found."
            }
        else:
            logger.exception(f"ImportError inside skill module '{module_name}': {e}")
            return {
                "status": "error",
                "message": f"The skill module '{intent}' failed to load due to an internal error."
            }
    except Exception as e:
        logger.exception(f"Unexpected error executing skill '{intent}': {e}")
        return {
            "status": "error",
            "message": f"An error occurred while executing the skill: {str(e)}"
        }
