# MCP Chat Assistant - AI Tool Orchestration Platform

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-00a393.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-FF6B6B.svg)](https://streamlit.io/)
[![Model Context Protocol](https://img.shields.io/badge/MCP-1.2+-purple.svg)](https://modelcontextprotocol.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A comprehensive implementation of the **Model Context Protocol (MCP)** enabling AI-powered conversations with real-time tool execution.  
This project demonstrates a complete MCP ecosystem with **server-side tool provision, client-side orchestration, and a modern web interface**.

---

## ✨ Features

### 🤖 AI Integration
- **Claude AI Integration** – Powered by Anthropic’s Claude for intelligent responses  
- **Dynamic Tool Calling** – AI automatically selects and executes tools  
- **Conversation Management** – Persistent chat history with context awareness  

### 🛠️ Tool Capabilities
- **Documentation Search** – via Google Serper API  
- **Weather Information** – via OpenWeather API  
- **Mathematical Calculations** – safe expression evaluation  
- **URL Analysis** – content extraction and analysis  

### 🏗️ Architecture
- **MCP Server** – FastMCP-based server with tool implementations  
- **FastAPI Backend** – RESTful API (MCP client) with async ops  
- **Streamlit Frontend** – modern chat interface with real-time updates  
- **Async Operations** – non-blocking pipeline  

---

## 🏛️ Architecture Overview



![Architecture](image.png)

---

## 🚀 Quick Start

### Prerequisites

- Python 3.8+  
- `pip` or `uv` package manager  
- API keys:  
  - [Anthropic Claude](https://console.anthropic.com/) ✅ (required)  
  - [Serper](https://serper.dev/) ⚠️ (optional)  
  - [OpenWeather](https://openweathermap.org/api) ⚠️ (optional)  

### Installation
```bash
# Clone repo
git clone https://github.com/yourusername/mcp-chat-assistant.git
cd mcp-chat-assistant

# Install dependencies
pip install -r requirements.txt
# or
uv add -r requirements.txt
Setup Environment
bash
Copy
Edit
cp .env.example .env
Edit .env:

env
Copy
Edit
ANTHROPIC_API_KEY=your_anthropic_api_key_here
SERPER_API_KEY=your_serper_api_key_here
OPENWEATHER_API_KEY=your_openweather_api_key_here
Run the App
Option 1 (recommended):

bash
Copy
Edit
python scripts/run_all.py
