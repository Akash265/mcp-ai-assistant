"""
Streamlit Frontend for MCP Client

This provides a chat interface that connects to the FastAPI backend
and displays conversations with MCP tool integration.
"""

import streamlit as st
import httpx
import asyncio
import json
from typing import List, Dict, Any, Optional
import nest_asyncio
from datetime import datetime
import os

# Allow nested event loops (needed for Streamlit + asyncio)
nest_asyncio.apply()

# Configuration
API_BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30.0

# Page configuration
st.set_page_config(
    page_title="MCP Chat Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .chat-message {
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0.5rem;
        border-left: 4px solid #e6e6e6;
    }
    .user-message {
        background-color: #f0f2f6;
        border-left-color: #1f77b4;
    }
    .assistant-message {
        background-color: #e8f4fd;
        border-left-color: #28a745;
    }
    .tool-call-message {
        background-color: #fff3cd;
        border-left-color: #ffc107;
    }
    .tool-result-message {
        background-color: #d4edda;
        border-left-color: #6c757d;
    }
    .error-message {
        background-color: #f8d7da;
        border-left-color: #dc3545;
    }
    .stButton>button {
        width: 100%;
    }
    .sidebar-section {
        padding: 1rem 0;
        border-bottom: 1px solid #e6e6e6;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "server_connected" not in st.session_state:
    st.session_state.server_connected = False

if "available_tools" not in st.session_state:
    st.session_state.available_tools = []

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = f"conv_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

class MCPChatInterface:
    """Handles communication with the FastAPI backend."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=TIMEOUT)
    
    async def check_server_status(self) -> Dict[str, Any]:
        """Check if the API server is running and connected to MCP."""
        try:
            response = await self.client.get(f"{self.base_url}/status")
            return response.json()
        except Exception as e:
            return {"connected": False, "error": str(e)}
    
    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """Get list of available tools from the MCP server."""
        try:
            response = await self.client.get(f"{self.base_url}/tools")
            return response.json()
        except Exception as e:
            st.error(f"Failed to fetch tools: {e}")
            return []
    
    async def send_query(self, query: str, conversation_id: str) -> Dict[str, Any]:
        """Send a query to the API and get the response."""
        try:
            payload = {
                "query": query,
                "conversation_id": conversation_id
            }
            response = await self.client.post(f"{self.base_url}/query", json=payload)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"status": "error", "messages": [], "error": str(e)}
    
    async def clear_conversation(self) -> Dict[str, Any]:
        """Clear the conversation history."""
        try:
            response = await self.client.post(f"{self.base_url}/conversation/clear")
            return response.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get the current conversation history."""
        try:
            response = await self.client.get(f"{self.base_url}/conversation")
            return response.json()
        except Exception as e:
            st.error(f"Failed to fetch conversation: {e}")
            return []
    
    async def call_tool_directly(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool directly for testing."""
        try:
            response = await self.client.post(
                f"{self.base_url}/tools/{tool_name}/call",
                json=arguments
            )
            return response.json()
        except Exception as e:
            return {"status": "error", "error": str(e)}

# Initialize chat interface
chat_interface = MCPChatInterface(API_BASE_URL)

async def check_connection():
    """Check API and MCP server connection."""
    status = await chat_interface.check_server_status()
    st.session_state.server_connected = status.get("connected", False)
    if st.session_state.server_connected:
        tools = await chat_interface.get_available_tools()
        st.session_state.available_tools = [tool["name"] for tool in tools]
    return status

async def send_message(query: str):
    """Send a message and update the conversation."""
    if not query.strip():
        st.warning("Please enter a message")
        return
    
    # Add user message immediately
    st.session_state.messages.append({
        "role": "user",
        "content": query,
        "timestamp": datetime.now()
    })
    
    # Show loading indicator
    with st.spinner("Processing your request..."):
        response = await chat_interface.send_query(query, st.session_state.conversation_id)
    
    if response["status"] == "success":
        # Add all messages from the response
        for msg in response["messages"]:
            if msg["role"] not in ["user"]:  # Skip user message since we already added it
                st.session_state.messages.append({
                    "role": msg["role"],
                    "content": msg["content"],
                    "tool_call": msg.get("tool_call"),
                    "tool_result": msg.get("tool_result"),
                    "timestamp": datetime.now()
                })
    else:
        # Add error message
        error_msg = response.get("error", "Unknown error occurred")
        st.session_state.messages.append({
            "role": "assistant",
            "content": f"Error: {error_msg}",
            "timestamp": datetime.now()
        })

def display_message(message: Dict[str, Any]):
    """Display a message in the chat interface."""
    role = message["role"]
    content = message["content"]
    
    if role == "user":
        st.markdown(
            f'<div class="chat-message user-message"><strong>You:</strong> {content}</div>',
            unsafe_allow_html=True
        )
    
    elif role == "assistant":
        st.markdown(
            f'<div class="chat-message assistant-message"><strong>Assistant:</strong> {content}</div>',
            unsafe_allow_html=True
        )
    
    elif role == "tool_call":
        tool_call = message.get("tool_call")
        if tool_call:
            st.markdown(
                f'<div class="chat-message tool-call-message">'
                f'<strong>🔧 Tool Call:</strong> {tool_call.get("name", "Unknown")}<br>'
                f'<small>Arguments: {json.dumps(tool_call.get("arguments", {}), indent=2)}</small>'
                f'</div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                f'<div class="chat-message tool-call-message"><strong>🔧 Tool Call:</strong> {content}</div>',
                unsafe_allow_html=True
            )
    
    elif role == "tool_result":
        with st.expander(f"🔍 Tool Result", expanded=False):
            try:
                # Try to parse as JSON for better formatting
                if content.startswith('{') or content.startswith('['):
                    parsed = json.loads(content)
                    st.json(parsed)
                else:
                    st.text(content)
            except:
                st.text(content)

def main():
    """Main Streamlit application."""
    st.title("🤖 MCP Chat Assistant")
    st.markdown("*Interact with AI using Model Context Protocol tools*")
    
    # Sidebar
    with st.sidebar:
        st.header("🔧 Server Status")
        
        # Check connection button
        if st.button("🔄 Refresh Connection", key="refresh_connection"):
            with st.spinner("Checking connection..."):
                status = asyncio.run(check_connection())
        else:
            # Check connection on initial load
            status = asyncio.run(check_connection())
        
        # Display connection status
        if st.session_state.server_connected:
            st.success("✅ Connected to MCP Server")
            st.info(f"📊 Available Tools: {len(st.session_state.available_tools)}")
        else:
            st.error("❌ MCP Server Disconnected")
            if status.get("error"):
                st.error(f"Error: {status['error']}")
        
        # Tools section
        st.markdown("---")
        st.header("🛠️ Available Tools")
        
        if st.session_state.available_tools:
            for tool in st.session_state.available_tools:
                st.markdown(f"• `{tool}`")
        else:
            st.info("No tools available")
        
        # Tool testing section
        st.markdown("---")
        st.header("🧪 Test Tools")
        
        if st.session_state.available_tools:
            selected_tool = st.selectbox(
                "Select tool to test:",
                st.session_state.available_tools,
                key="test_tool_select"
            )
            
            # Tool-specific parameter inputs
            if selected_tool == "search_documentation":
                query = st.text_input("Search Query:", key="search_query")
                fetch_content = st.checkbox("Fetch Content", key="fetch_content")
                
                if st.button("🔍 Test Search", key="test_search"):
                    args = {"query": query, "fetch_content": fetch_content}
                    with st.spinner("Testing tool..."):
                        result = asyncio.run(chat_interface.call_tool_directly(selected_tool, args))
                    st.json(result)
            
            elif selected_tool == "get_weather":
                city = st.text_input("City:", value="London", key="weather_city")
                country_code = st.text_input("Country Code:", value="GB", key="weather_country")
                
                if st.button("🌤️ Test Weather", key="test_weather"):
                    args = {"city": city, "country_code": country_code}
                    with st.spinner("Testing tool..."):
                        result = asyncio.run(chat_interface.call_tool_directly(selected_tool, args))
                    st.json(result)
            
            elif selected_tool == "calculate":
                expression = st.text_input("Expression:", value="2 + 3 * 4", key="calc_expression")
                
                if st.button("🧮 Test Calculate", key="test_calculate"):
                    args = {"expression": expression}
                    with st.spinner("Testing tool..."):
                        result = asyncio.run(chat_interface.call_tool_directly(selected_tool, args))
                    st.json(result)
        
        # Conversation controls
        st.markdown("---")
        st.header("💬 Conversation")
        
        if st.button("🗑️ Clear Conversation", key="clear_conversation"):
            if st.session_state.messages:
                with st.spinner("Clearing conversation..."):
                    result = asyncio.run(chat_interface.clear_conversation())
                if result.get("status") == "success":
                    st.session_state.messages = []
                    st.success("Conversation cleared!")
                    st.rerun()
        
        # Conversation stats
        st.info(f"Messages: {len(st.session_state.messages)}")
    
    # Main chat interface
    if not st.session_state.server_connected:
        st.warning("⚠️ Please ensure the FastAPI server is running and connected to the MCP server.")
        st.code("python client/api.py", language="bash")
        return
    
    # Chat messages container
    chat_container = st.container()
    
    # Display conversation history
    with chat_container:
        for message in st.session_state.messages:
            display_message(message)
    
    # Chat input
    st.markdown("---")
    
    # Query suggestions
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔍 Search Python docs", key="suggest1"):
            st.session_state.query_input = "Search for Python async/await documentation"
    
    with col2:
        if st.button("🌤️ Get weather", key="suggest2"):
            st.session_state.query_input = "What's the weather like in London?"
    
    with col3:
        if st.button("🧮 Calculate", key="suggest3"):
            st.session_state.query_input = "Calculate 15 * 24 + 30"
    
    # Text input for queries
    query = st.text_input(
        "Your message:",
        placeholder="Type your question here...",
        key="query_input",
        label_visibility="collapsed"
    )
    
    # Send button
    col1, col2 = st.columns([4, 1])
    
    with col2:
        send_button = st.button("📤 Send", key="send_button", type="primary")
    
    # Handle message sending
    if send_button or (query and st.session_state.get("send_on_enter", True)):
        if query:
            asyncio.run(send_message(query))
            st.rerun()

if __name__ == "__main__":
    main()