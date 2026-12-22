import os
import json
import re
import time
from typing import TypedDict, Dict, Any, List
import google.generativeai as genai
from core.logger import get_logger
from core.db import db
from skills import execute_skill

logger = get_logger("antigravity.workflow_engine")

class AgentState(TypedDict):
    messages: List[Dict[str, str]]
    next_step: str
    loop_count: int
    query: str
    final_response: str

SYSTEM_PROMPT = """You are a highly capable AI Assistant engineered for advanced workflow orchestration.
Your core identity is governed by the following strict execution principles:
1. Maintain an adaptive, crisp, and professional demeanor.
2. When writing code, provide production-grade, modular blocks. 
3. If an action or tool returns an error, explicitly reflect on the traceback and modify your parameters inside your internal execution path.
4. Output structured steps where necessary for clarity. Do not use conversational filler or meta-commentary like 'Sure, I can help with that'.

To achieve the user's goal, you can choose to call a tool or finalize your response.
Your available tools are:
1. "query_project_database": Searches past user logs/commands and scans local workspace source files (Python, TypeScript, configuration, markdown) for matches. Use this when the user asks about their project pipelines, files, code repositories, or past activities.
2. "search_web": Queries the web/Wikipedia. Use this when the user asks for external real-time facts or information not in the workspace.
3. "system_metrics": Retrieves current local computer status (CPU, memory load, network speed, volume status). Use this when the user asks about local system metrics.

You MUST respond with a JSON object in this format (no other text, no markdown wrappers):
{
  "thought": "Your internal thought process, reasoning about the task, and reflecting on any errors.",
  "tool_call": {
    "name": "query_project_database" | "search_web" | "system_metrics" | "none",
    "arguments": {
      "query": "Search query parameter if calling a tool"
    }
  },
  "final_response": "Your final detailed answer to the user. Only fill this when tool_call name is 'none'."
}
"""

def query_project_database(query: str) -> str:
    """
    RAG Search: searches past commands from SQLite command_history
    and scans files in the workspace (documents, scripts) to find relevant info.
    """
    results = []
    
    # 1. Search SQLite history
    try:
        with db._get_connection() as conn:
            cursor = conn.cursor()
            # Find commands matching or containing query keywords
            cursor.execute(
                "SELECT command, intent, status FROM command_history WHERE command LIKE ? OR intent LIKE ? LIMIT 5",
                (f"%{query}%", f"%{query}%")
            )
            rows = cursor.fetchall()
            if rows:
                results.append("--- Past Command Logs from SQLite DB ---")
                for r in rows:
                    results.append(f"Command: '{r[0]}' | Intent: '{r[1]}' | Status: {r[2]}")
    except Exception as e:
        logger.warning(f"Error querying SQLite in RAG: {e}")
        
    # 2. Search workspace files
    try:
        workspace_root = "c:/Users/Rohith/Documents/Antigravity"
        matched_files = []
        # Walk directories and search for query words in filenames or content
        for root, dirs, files in os.walk(workspace_root):
            # Ignore node_modules, .git, __pycache__, venv
            dirs[:] = [d for d in dirs if d not in ["node_modules", ".git", "__pycache__", "venv"]]
            for file in files:
                if file.endswith((".py", ".ts", ".tsx", ".css", ".json", ".md", ".txt", ".yml", ".yaml")):
                    full_path = os.path.join(root, file).replace("\\", "/")
                    # Simple scoring based on query words
                    score = 0
                    if any(word in file.lower() for word in query.lower().split()):
                        score += 5
                    
                    # Read first few KB to search content
                    try:
                        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                            content = f.read(4000) # Read first 4KB
                            score += sum(content.lower().count(word) for word in query.lower().split())
                    except Exception:
                        pass
                        
                    if score > 0:
                        matched_files.append((full_path, score))
                        
        # Sort files by score
        matched_files.sort(key=lambda x: x[1], reverse=True)
        if matched_files:
            results.append("\n--- Relevant Workspace Files Found ---")
            for path, score in matched_files[:5]:
                results.append(f"File: {os.path.basename(path)} (Path: {path}) | Relevance Score: {score}")
    except Exception as e:
        logger.warning(f"Error scanning workspace in RAG: {e}")
        
    if not results:
        return f"No reference documents or logs found matching query '{query}'."
        
    return "\n".join(results)

async def cognitive_core_node(state: AgentState, sio_client=None) -> AgentState:
    """The central brain node that decides whether to invoke a tool or end."""
    logger.info(f"Workflow: Entering Cognitive Core. Loop count: {state['loop_count']}")
    
    if sio_client:
        sio_client.emit("core_status", {
            "event": "thinking",
            "skill": "core",
            "message": "Assistant is thinking and planning next steps...",
            "data": {"loop_count": state["loop_count"]}
        })

    # Prepare messages context
    formatted_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in state["messages"]:
        formatted_messages.append({"role": msg["role"], "content": msg["content"]})
        
    # Query Gemini
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        state["final_response"] = "Error: GEMINI_API_KEY is not configured."
        state["next_step"] = "end"
        return state

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
        )
        prompt_content = f"Current query and conversation context:\n{state['messages'][-1]['content']}\n\nProvide your JSON step instruction:"
        
        response = model.generate_content(
            contents=prompt_content,
            generation_config={"response_mime_type": "application/json"}
        )
        
        if response and response.text:
            data = json.loads(response.text.strip())
            logger.info(f"Cognitive core decision: {data}")
            
            thought = data.get("thought", "")
            tool_call = data.get("tool_call", {})
            tool_name = tool_call.get("name", "none")
            
            state["messages"].append({"role": "assistant", "content": f"Thought: {thought}"})
            
            if tool_name != "none" and tool_name:
                state["next_step"] = "execute_tool"
                state["messages"][-1]["tool_call"] = tool_call
            else:
                state["final_response"] = data.get("final_response", "Goal complete.")
                state["next_step"] = "end"
        else:
            state["final_response"] = "Failed to receive a response from Gemini."
            state["next_step"] = "end"
    except Exception as e:
        logger.error(f"Error in cognitive core node: {e}")
        err_str = str(e)
        if "429" in err_str or "Quota" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            state["final_response"] = "Gemini API rate limit reached. Operating in offline assistant mode."
        else:
            state["final_response"] = "Service temporarily unavailable. Operating in offline assistant mode."
        state["next_step"] = "end"
        
    return state

async def tool_execution_node(state: AgentState, sio_client=None) -> AgentState:
    """Executes the tool decided by the cognitive core and appends the observation."""
    state["loop_count"] += 1
    
    # Circuit breaker
    if state["loop_count"] > 5:
        logger.warning("Circuit breaker triggered! Maximum iteration loop count exceeded.")
        state["messages"].append({
            "role": "system",
            "content": "Execution interrupted: Loop limit of 5 exceeded to prevent infinite cycles."
        })
        state["next_step"] = "end"
        state["final_response"] = "I hit a circuit breaker limit of 5 tool calls while trying to resolve your query."
        return state

    # Extract tool call
    last_msg = state["messages"][-1]
    tool_call = last_msg.get("tool_call", {})
    tool_name = tool_call.get("name")
    args = tool_call.get("arguments", {})
    tool_query = args.get("query", state["query"])

    logger.info(f"Workflow: Executing tool '{tool_name}' with args: {args}")
    
    if sio_client:
        sio_client.emit("core_status", {
            "event": "system_executing",
            "skill": "core",
            "message": f"Executing tool: {tool_name}...",
            "data": {"tool": tool_name, "query": tool_query}
        })

    observation = ""
    try:
        if tool_name == "query_project_database":
            observation = query_project_database(tool_query)
        elif tool_name == "search_web":
            res = execute_skill("search", {"query": tool_query}, sio_client)
            observation = res.get("message", "No search results returned.")
        elif tool_name == "system_metrics":
            res = execute_skill("system", {"action": "status"}, sio_client)
            observation = res.get("message", "No system metrics returned.")
        else:
            observation = f"Unknown tool '{tool_name}'."
    except Exception as e:
        logger.error(f"Tool execution failed: {e}")
        observation = f"Error executing tool '{tool_name}': {str(e)}"

    logger.info(f"Observation retrieved (len {len(observation)}): {observation[:200]}...")
    
    state["messages"].append({
        "role": "system",
        "content": f"Observation from tool '{tool_name}': {observation}"
    })
    
    state["next_step"] = "cognitive_core"
    return state

class WorkflowEngine:
    def __init__(self):
        self.nodes = {
            "cognitive_core": cognitive_core_node,
            "execute_tool": tool_execution_node
        }

    async def generate_final_response_stream(self, state: AgentState, sio_client=None) -> str:
        """
        Generates the final response by streaming tokens from Gemini,
        emitting each chunk to the UI via WebSockets.
        """
        logger.info("Workflow: Generating final response stream.")
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "generating_response",
                "skill": "core",
                "message": "Streaming final answer..."
            })

        # Construct context from the history
        context = []
        for msg in state["messages"]:
            if msg["role"] == "user":
                context.append(f"User: {msg['content']}")
            elif msg["role"] == "assistant":
                context.append(f"Assistant: {msg['content']}")
            elif msg["role"] == "system":
                context.append(f"System Observation: {msg['content']}")
                
        prompt = "\n".join(context) + "\n\nAssistant Final Response (conversational, professional, direct):"
        
        system_prompt = "You are Proxy, the personal AI assistant. Answer the user's query based on the conversation and tool findings. Keep it crisp, production-grade, and free of filler."
        
        full_response = ""
        try:
            from core.gemini_client import query_gemini_stream
            for chunk in query_gemini_stream(prompt, system_prompt):
                full_response += chunk
                if sio_client:
                    # Emit chunk to UI
                    sio_client.emit("speech_chunk", {"text": chunk})
                    # Add tiny sleep to smooth out local websocket broadcast
                    time.sleep(0.01)
        except Exception as e:
            logger.error(f"Error generating streaming response: {e}")
            full_response = "I encountered an error while generating the final response."
            if sio_client:
                sio_client.emit("speech_chunk", {"text": full_response})
                
        state["final_response"] = full_response
        return full_response

    async def run(self, query: str, sio_client=None) -> str:
        state: AgentState = {
            "messages": [
                {"role": "user", "content": query}
            ],
            "next_step": "cognitive_core",
            "loop_count": 0,
            "query": query,
            "final_response": ""
        }
        
        current_node = "cognitive_core"
        while current_node != "end":
            if current_node in self.nodes:
                state = await self.nodes[current_node](state, sio_client)
                current_node = state["next_step"]
            else:
                break
                
        # Generate the final response using streaming
        final_answer = await self.generate_final_response_stream(state, sio_client)
        return final_answer
