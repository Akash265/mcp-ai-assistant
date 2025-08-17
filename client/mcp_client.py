"""
MCP Client Implementation

This client connects to MCP servers, manages tool discovery and execution,
and integrates with Language Models for dynamic responses.
"""

import asyncio
import json
import os
import subprocess
from typing import Dict, List, Any, Optional
from contextlib import AsyncExitStack
from dataclasses import dataclass

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from anthropic import Anthropic
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

@dataclass
class ToolCall:
    """Represents a tool call from the LLM."""
    name: str
    arguments: Dict[str, Any]
    call_id: str

@dataclass
class MCPMessage:
    """Represents a message in the conversation."""
    role: str  # 'user', 'assistant', 'tool_call', 'tool_result'
    content: str
    tool_call: Optional[ToolCall] = None
    tool_result: Optional[Dict[str, Any]] = None

class MCPClient:
    """
    MCP Client that connects to MCP servers and integrates with LLMs.
    """
    
    def __init__(self, anthropic_api_key: str = None):
        self.anthropic_api_key = anthropic_api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required")
        
        self.anthropic = Anthropic(api_key=self.anthropic_api_key)
        self.exit_stack = AsyncExitStack()
        self.session: Optional[ClientSession] = None
        self.stdio = None
        self.write = None
        self.available_tools: Dict[str, Any] = {}
        self.conversation_history: List[MCPMessage] = []
    
    async def connect_to_server(self, server_script_path: str) -> bool:
        """
        Connect to an MCP server using STDIO transport.
        
        Args:
            server_script_path: Path to the MCP server script
            
        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Validate server script type
            if server_script_path.endswith('.py'):
                command = "python"
            elif server_script_path.endswith('.js'):
                command = "node"
            else:
                raise ValueError("Server script must be .py or .js file")
            
            # Setup server parameters
            server_params = StdioServerParameters(
                command=command,
                args=[server_script_path],
                env=os.environ.copy()
            )
            
            # Connect to server
            self.stdio, self.write = await self.exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            
            # Initialize session
            self.session = await self.exit_stack.enter_async_context(
                ClientSession(self.stdio, self.write)
            )
            
            # Initialize the session
            await self.session.initialize()
            
            # Discover available tools
            await self._discover_tools()
            
            print(f"Successfully connected to MCP server: {server_script_path}")
            print(f"Available tools: {list(self.available_tools.keys())}")
            
            return True
            
        except Exception as e:
            print(f"Failed to connect to server: {e}")
            return False
    
    async def _discover_tools(self):
        """Discover and cache available tools from the MCP server."""
        try:
            response = await self.session.list_tools()
            self.available_tools = {}
            
            for tool in response.tools:
                self.available_tools[tool.name] = {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema
                }
                
            print(f"Discovered {len(self.available_tools)} tools")
            
        except Exception as e:
            print(f"Failed to discover tools: {e}")
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Call a tool on the MCP server.
        
        Args:
            tool_name: Name of the tool to call
            arguments: Arguments for the tool
            
        Returns:
            Tool execution result
        """
        try:
            if tool_name not in self.available_tools:
                return {"error": f"Tool '{tool_name}' not available"}
            
            print(f"Calling tool: {tool_name} with arguments: {arguments}")
            
            result = await self.session.call_tool(tool_name, arguments)
            
            if result.isError:
                return {"error": f"Tool execution error: {result.content}"}
            
            # Extract text content from result
            content = ""
            for item in result.content:
                if hasattr(item, 'text'):
                    content += item.text
                else:
                    content += str(item)
            
            return {
                "success": True,
                "content": content,
                "tool_name": tool_name,
                "arguments": arguments
            }
            
        except Exception as e:
            return {"error": f"Tool call failed: {str(e)}"}
    
    def _format_tools_for_llm(self) -> List[Dict[str, Any]]:
        """Format available tools for LLM consumption."""
        tools = []
        
        for tool_name, tool_info in self.available_tools.items():
            tool_def = {
                "name": tool_name,
                "description": tool_info["description"],
                "input_schema": tool_info["input_schema"]
            }
            tools.append(tool_def)
        
        return tools
        
    def _parse_tool_calls(self, message_content: Any) -> List[ToolCall]:
        """Parse tool calls from LLM response."""
        tool_calls = []
        
        if hasattr(message_content, 'content'):
            for content_block in message_content.content:
                if hasattr(content_block, 'type') and content_block.type == "tool_use":
                    tool_calls.append(ToolCall(
                        name=content_block.name,
                        arguments=content_block.input,
                        call_id=content_block.id  # This is crucial - preserve the exact ID
                    ))
        
        return tool_calls

        
    async def process_query(self, query: str) -> List[MCPMessage]:
        """Process a user query with LLM and tool integration."""
        try:
            # Add user message to conversation
            user_message = MCPMessage(role="user", content=query)
            self.conversation_history.append(user_message)
            
            # Prepare messages for LLM
            messages = []
            for msg in self.conversation_history:
                if msg.role in ["user", "assistant"]:
                    messages.append({
                        "role": msg.role,
                        "content": msg.content
                    })
            
            # Format tools for LLM
            tools = self._format_tools_for_llm()
            
            # Make LLM request
            response = self.anthropic.messages.create(
                model="claude-3-haiku-20240307",  # Use working model
                max_tokens=4000,
                messages=messages,
                tools=tools
            )
            
            # Parse tool calls from response
            tool_calls = self._parse_tool_calls(response)
            
            if tool_calls:
                # Prepare tool results for Claude
                tool_results = []
                
                # Process each tool call
                for tool_call in tool_calls:
                    # Add tool call message to history
                    tool_call_msg = MCPMessage(
                        role="tool_call",
                        content=f"Calling {tool_call.name}",
                        tool_call=tool_call
                    )
                    self.conversation_history.append(tool_call_msg)
                    
                    # Execute tool
                    tool_result = await self.call_tool(
                        tool_call.name,
                        tool_call.arguments
                    )
                    
                    # Add tool result message to history
                    tool_result_msg = MCPMessage(
                        role="tool_result",
                        content=str(tool_result.get("content", tool_result)),
                        tool_result=tool_result
                    )
                    self.conversation_history.append(tool_result_msg)
                    
                    # Format for Claude API - THIS IS THE KEY FIX
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_call.call_id,  # Use the actual call_id
                        "content": tool_result.get("content", str(tool_result))
                    })
                
                # Create messages with tool results for final Claude response
                final_messages = messages + [
                    {
                        "role": "assistant", 
                        "content": response.content
                    },
                    {
                        "role": "user",
                        "content": tool_results
                    }
                ]
                
                # Get final response from Claude with tool results
                final_response = self.anthropic.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=4000,
                    messages=final_messages
                )
                
                assistant_content = ""
                for content_block in final_response.content:
                    if hasattr(content_block, 'text'):
                        assistant_content += content_block.text
                
                assistant_message = MCPMessage(
                    role="assistant",
                    content=assistant_content
                )
            
            else:
                # No tool calls, just use LLM response
                assistant_content = ""
                for content_block in response.content:
                    if hasattr(content_block, 'text'):
                        assistant_content += content_block.text
                
                assistant_message = MCPMessage(
                    role="assistant",
                    content=assistant_content
                )
            
            self.conversation_history.append(assistant_message)
            return self.conversation_history
            
        except Exception as e:
            error_message = MCPMessage(
                role="assistant",
                content=f"Error processing query: {str(e)}"
            )
            self.conversation_history.append(error_message)
            return self.conversation_history

    
    async def get_conversation_history(self) -> List[MCPMessage]:
        """Get the current conversation history."""
        return self.conversation_history
    
    async def clear_conversation(self):
        """Clear the conversation history."""
        self.conversation_history = []
    
    async def disconnect(self):
        """Disconnect from the MCP server."""
        try:
            await self.exit_stack.aclose()
            print("Disconnected from MCP server")
        except Exception as e:
            print(f"Error during disconnect: {e}")

# Example usage
async def main():
    """Example usage of the MCP client."""
    client = MCPClient()
    
    try:
        # Connect to server
        server_path = "server/main.py"  # Adjust path as needed
        if await client.connect_to_server(server_path):
            
            # Process a query
            messages = await client.process_query(
                "Search for documentation about Python async/await and get weather for London"
            )
            
            # Print conversation
            for msg in messages:
                print(f"\n{msg.role.upper()}: {msg.content}")
                if msg.tool_call:
                    print(f"  Tool: {msg.tool_call.name}")
                    print(f"  Args: {msg.tool_call.arguments}")
        
    finally:
        await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())