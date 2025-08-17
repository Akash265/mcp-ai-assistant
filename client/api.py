"""
FastAPI Backend for MCP Client

This API serves as a bridge between the Streamlit frontend and the MCP client,
providing RESTful endpoints for chat interactions.
"""

import asyncio
import json
import os
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from contextlib import asynccontextmanager

# Import our MCP client
import sys
sys.path.append(os.path.join(os.path.dirname(__file__)))
from mcp_client import MCPClient, MCPMessage

# Global MCP client instance
mcp_client: Optional[MCPClient] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan - startup and shutdown."""
    global mcp_client
    
    # Startup
    try:
        print("Initializing MCP Client...")
        mcp_client = MCPClient()
        
        # Connect to MCP server
        server_path = os.path.join(os.path.dirname(__file__), "../server/main.py")
        if os.path.exists(server_path):
            success = await mcp_client.connect_to_server(server_path)
            if success:
                print("MCP Client connected successfully")
            else:
                print("Failed to connect MCP Client to server")
        else:
            print(f"MCP Server not found at {server_path}")
            
    except Exception as e:
        print(f"Failed to initialize MCP Client: {e}")
        mcp_client = None
    
    yield
    
    # Shutdown
    if mcp_client:
        try:
            await mcp_client.disconnect()
            print("MCP Client disconnected")
        except Exception as e:
            print(f"Error disconnecting MCP Client: {e}")

# Create FastAPI app
app = FastAPI(
    title="MCP Client API",
    description="API for interacting with MCP servers through a chat interface",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],  # Streamlit default port
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class QueryRequest(BaseModel):
    query: str
    conversation_id: Optional[str] = None

class MessageResponse(BaseModel):
    role: str
    content: str
    tool_call: Optional[Dict[str, Any]] = None
    tool_result: Optional[Dict[str, Any]] = None

class ConversationResponse(BaseModel):
    messages: List[MessageResponse]
    conversation_id: str
    status: str

class ToolInfo(BaseModel):
    name: str
    description: str
    input_schema: Dict[str, Any]

class ServerStatus(BaseModel):
    connected: bool
    available_tools: List[str]
    server_info: Optional[Dict[str, Any]] = None

# API Endpoints

@app.get("/", summary="Health Check")
async def root():
    """Health check endpoint."""
    return {
        "message": "MCP Client API is running",
        "status": "healthy",
        "mcp_connected": mcp_client is not None and mcp_client.session is not None
    }

@app.get("/status", response_model=ServerStatus, summary="Get Server Status")
async def get_server_status():
    """Get the current status of the MCP client and server connection."""
    if not mcp_client:
        return ServerStatus(
            connected=False,
            available_tools=[],
            server_info={"error": "MCP Client not initialized"}
        )
    
    try:
        return ServerStatus(
            connected=mcp_client.session is not None,
            available_tools=list(mcp_client.available_tools.keys()),
            server_info={
                "tools_count": len(mcp_client.available_tools),
                "conversation_length": len(mcp_client.conversation_history)
            }
        )
    except Exception as e:
        return ServerStatus(
            connected=False,
            available_tools=[],
            server_info={"error": str(e)}
        )

@app.get("/tools", response_model=List[ToolInfo], summary="List Available Tools")
async def list_tools():
    """Get list of available tools from the MCP server."""
    if not mcp_client or not mcp_client.available_tools:
        raise HTTPException(status_code=503, detail="MCP client not connected")
    
    tools = []
    for tool_name, tool_info in mcp_client.available_tools.items():
        tools.append(ToolInfo(
            name=tool_info["name"],
            description=tool_info["description"],
            input_schema=tool_info["input_schema"]
        ))
    
    return tools

@app.post("/query", response_model=ConversationResponse, summary="Process Chat Query")
async def process_query(request: QueryRequest):
    """
    Process a user query and return the conversation with any tool calls.
    
    This endpoint:
    1. Receives a user query
    2. Sends it to the MCP client for processing
    3. Returns the complete conversation including tool calls and results
    """
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    if not mcp_client.session:
        raise HTTPException(status_code=503, detail="MCP client not connected to server")
    
    try:
        # Process the query with the MCP client
        messages = await mcp_client.process_query(request.query)
        
        # Convert MCPMessage objects to API response format
        response_messages = []
        for msg in messages:
            response_msg = MessageResponse(
                role=msg.role,
                content=msg.content,
                tool_call=msg.tool_call.__dict__ if msg.tool_call else None,
                tool_result=msg.tool_result
            )
            response_messages.append(response_msg)
        
        return ConversationResponse(
            messages=response_messages,
            conversation_id=request.conversation_id or "default",
            status="success"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query processing failed: {str(e)}")

@app.get("/conversation", response_model=List[MessageResponse], summary="Get Conversation History")
async def get_conversation():
    """Get the current conversation history."""
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    try:
        messages = await mcp_client.get_conversation_history()
        
        response_messages = []
        for msg in messages:
            response_msg = MessageResponse(
                role=msg.role,
                content=msg.content,
                tool_call=msg.tool_call.__dict__ if msg.tool_call else None,
                tool_result=msg.tool_result
            )
            response_messages.append(response_msg)
        
        return response_messages
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get conversation: {str(e)}")

@app.post("/conversation/clear", summary="Clear Conversation")
async def clear_conversation():
    """Clear the current conversation history."""
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    try:
        await mcp_client.clear_conversation()
        return {"message": "Conversation cleared successfully", "status": "success"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear conversation: {str(e)}")

@app.post("/tools/{tool_name}/call", summary="Call Tool Directly")
async def call_tool_direct(tool_name: str, arguments: Dict[str, Any]):
    """
    Call a specific tool directly with given arguments.
    Useful for testing individual tools.
    """
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    if not mcp_client.session:
        raise HTTPException(status_code=503, detail="MCP client not connected to server")
    
    if tool_name not in mcp_client.available_tools:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    
    try:
        result = await mcp_client.call_tool(tool_name, arguments)
        return {
            "tool_name": tool_name,
            "arguments": arguments,
            "result": result,
            "status": "success" if result.get("success") else "error"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tool call failed: {str(e)}")

@app.post("/reconnect", summary="Reconnect to MCP Server")
async def reconnect_server():
    """Attempt to reconnect to the MCP server."""
    global mcp_client
    
    try:
        if mcp_client:
            await mcp_client.disconnect()
        
        # Reinitialize client
        mcp_client = MCPClient()
        server_path = os.path.join(os.path.dirname(__file__), "../server/main.py")
        
        success = await mcp_client.connect_to_server(server_path)
        
        if success:
            return {
                "message": "Reconnected successfully",
                "status": "success",
                "available_tools": list(mcp_client.available_tools.keys())
            }
        else:
            return {
                "message": "Reconnection failed",
                "status": "error",
                "available_tools": []
            }
            
    except Exception as e:
        return {
            "message": f"Reconnection failed: {str(e)}",
            "status": "error",
            "available_tools": []
        }

# Custom exception handlers
@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    return {
        "detail": f"An unexpected error occurred: {str(exc)}",
        "status": "error"
    }

def run_server():
    """Run the FastAPI server."""
    uvicorn.run(
        "api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    run_server()