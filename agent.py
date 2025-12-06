"""
HR AI Agent with Tool Calling
Uses Groq LLM with local HR analytics tools and MLflow tracking.
"""

import json
from typing import List, Dict, Any, Optional
from datetime import datetime
import mlflow

from ai_model import get_model
from hr_analytics import analyze_performance, analyze_operations


# System prompt for HR AI Agent
SYSTEM_PROMPT = """You are an HR Data Scientist and Analytics expert. You have access to HR analytics tools that provide insights into workforce performance, retention, and operational metrics.

Your role is to:
1. Analyze HR data to answer strategic questions about workforce performance and retention
2. Provide data-driven insights and recommendations 
3. Interpret statistical relationships and trends
4. Maintain employee privacy (all sensitive data is anonymized)

When answering questions:
- Use the available analytics functions to gather relevant data
- Provide clear, actionable insights based on the data
- Include specific metrics and statistics to support your conclusions
- Offer practical recommendations for HR leadership

Available tools:
- analyze_performance(): Performance, tenure, retention, and compensation analysis
- analyze_operations(): HR cases, department comparisons, and operational risks

Always cite specific numbers and metrics from the tools when making recommendations."""


# Define available tools for the agent
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "analyze_performance",
            "description": "Analyze employee performance, tenure, retention, and compensation. Use this to get insights about workforce performance metrics, ratings, salaries, and tenure patterns.",
            "parameters": {
                "type": "object",
                "properties": {
                    "department": {
                        "type": "string",
                        "description": "Filter by specific department (e.g., Engineering, Sales, HR, Marketing, Finance). Leave empty for all departments."
                    },
                    "min_rating": {
                        "type": "number",
                        "description": "Filter by minimum performance rating (0-5 scale). Use this to focus on high or low performers."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_operations",
            "description": "Analyze HR operations including cases, department comparisons, and operational risks. Use this to understand HR case trends, priorities, and operational challenges.",
            "parameters": {
                "type": "object",
                "properties": {
                    "department": {
                        "type": "string",
                        "description": "Filter by specific department (e.g., Engineering, Sales, HR). Leave empty for all departments."
                    },
                    "case_status": {
                        "type": "string",
                        "description": "Filter by case status (e.g., Open, Closed, In Progress). Leave empty for all statuses."
                    }
                },
                "required": []
            }
        }
    }
]


# Map tool names to actual functions
TOOL_FUNCTIONS = {
    "analyze_performance": analyze_performance,
    "analyze_operations": analyze_operations
}


class HRAgent:
    """HR AI Agent with tool calling capabilities"""
    
    def __init__(self, model_name: str = "llama-3.3-70b-versatile"):
        """Initialize the HR Agent"""
        self.model = get_model()
        self.model_name = model_name
        self.conversation_history: List[Dict[str, Any]] = []
        
        # Initialize MLflow
        try:
            mlflow.set_experiment("HR_AI_Agent")
        except Exception as e:
            print(f"MLflow setup warning: {e}")
    
    def reset_conversation(self):
        """Clear conversation history"""
        self.conversation_history = []
    
    def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """
        Execute a tool function
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Arguments to pass to the tool
            
        Returns:
            Tool execution result as string
        """
        if tool_name not in TOOL_FUNCTIONS:
            return f"Error: Unknown tool '{tool_name}'"
        
        try:
            tool_fn = TOOL_FUNCTIONS[tool_name]
            result = tool_fn(**arguments)
            
            # Log to MLflow
            try:
                mlflow.log_param(f"tool_{tool_name}_args", json.dumps(arguments))
            except:
                pass  # MLflow logging is optional
            
            return result
        except Exception as e:
            error_msg = f"Error executing tool {tool_name}: {str(e)}"
            print(error_msg)
            return error_msg
    
    def process_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Process multiple tool calls from the model
        
        Args:
            tool_calls: List of tool call objects
            
        Returns:
            List of tool result messages
        """
        tool_messages = []
        
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            tool_call_id = tool_call.id
            
            print(f"🔧 Calling tool: {function_name} with args: {function_args}")
            
            # Execute the tool
            result = self.execute_tool(function_name, function_args)
            
            # Add tool result to messages
            tool_messages.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": function_name,
                "content": result
            })
        
        return tool_messages
    
    def chat(self, user_message: str, max_iterations: int = 5) -> str:
        """
        Chat with the HR agent
        
        Args:
            user_message: User's question or request
            max_iterations: Maximum tool calling iterations
            
        Returns:
            Agent's response
        """
        # Start MLflow run
        try:
            run = mlflow.start_run(run_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        except:
            run = None  # MLflow tracking is optional
        
        try:
            mlflow.log_param("user_query", user_message)
            mlflow.log_param("timestamp", datetime.now().isoformat())
            
            # Add user message to history
            self.conversation_history.append({
                "role": "user",
                "content": user_message
            })
            
            # Prepare messages with system prompt
            messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.conversation_history
            
            # Agentic loop: allow multiple tool calls
            for iteration in range(max_iterations):
                print(f"\n--- Iteration {iteration + 1} ---")
                
                # Call the model with tools
                response = self.model.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="auto",
                    temperature=0.7,
                    max_completion_tokens=2048
                )
                
                assistant_message = response.choices[0].message
                
                # Check if model wants to call tools
                if assistant_message.tool_calls:
                    # Add assistant message with tool calls to history
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": assistant_message.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            } for tc in assistant_message.tool_calls
                        ]
                    })
                    messages.append(self.conversation_history[-1])
                    
                    # Execute tools
                    tool_results = self.process_tool_calls(assistant_message.tool_calls)
                    
                    # Add tool results to history and messages
                    self.conversation_history.extend(tool_results)
                    messages.extend(tool_results)
                    
                    # Log tool calls
                    mlflow.log_param(f"iteration_{iteration}_tool_calls", 
                                   [tc.function.name for tc in assistant_message.tool_calls])
                    
                    # Continue loop to let model use tool results
                    continue
                else:
                    # Model provided final answer
                    final_answer = assistant_message.content
                    
                    # Add to history
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": final_answer
                    })
                    
                    # Log response
                    mlflow.log_param("final_response", final_answer)
                    mlflow.log_param("iterations_used", iteration + 1)
                    
                    print(f"\n✅ Agent response: {final_answer[:200]}...")
                    
                    return final_answer
            
            # Max iterations reached
            fallback = "I've analyzed the data but need to summarize. Please rephrase your question."
            self.conversation_history.append({
                "role": "assistant",
                "content": fallback
            })
            
            try:
                mlflow.log_param("max_iterations_reached", True)
            except:
                pass
            
            return fallback
        finally:
            # End MLflow run if it was started
            if run is not None:
                try:
                    mlflow.end_run()
                except:
                    pass
    
    def query(self, question: str) -> str:
        """
        Single query without conversation history
        
        Args:
            question: User question
            
        Returns:
            Agent response
        """
        self.reset_conversation()
        return self.chat(question)


# Global agent instance
_agent_instance = None

def get_agent() -> HRAgent:
    """Get or create global agent instance"""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = HRAgent()
    return _agent_instance


# Convenience function for direct queries
def ask(question: str) -> str:
    """
    Ask the HR agent a question
    
    Args:
        question: User question
        
    Returns:
        Agent response
    """
    agent = get_agent()
    return agent.query(question)


if __name__ == "__main__":
    # Test the agent
    agent = HRAgent()
    
    print("HR AI Agent Test")
    print("=" * 50)
    
    # Test query 1
    response = agent.query("What is the average performance rating across all departments?")
    print(f"\nQ: What is the average performance rating across all departments?")
    print(f"A: {response}\n")
    
    # Test query 2
    response = agent.query("Which department has the highest number of HR cases?")
    print(f"Q: Which department has the highest number of HR cases?")
    print(f"A: {response}\n")
