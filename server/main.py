"""
MCP Server Implementation with Multiple Tools

This server provides document search, weather information, and calculation tools
using the FastMCP framework.
"""

import asyncio
import json
import os
from typing import Dict, Any, List
import httpx
from bs4 import BeautifulSoup
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize MCP server
mcp = FastMCP(
    name="Unified Documentation Server",
    dependencies=["httpx", "beautifulsoup4", "python-dotenv"]
)

# Configuration
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

async def search_web(query: str, num_results: int = 5) -> List[Dict[str, Any]]:
    """Search the web using Serper API."""
    if not SERPER_API_KEY:
        return [{"error": "SERPER_API_KEY not configured"}]
    
    url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT
    }
    
    payload = {
        "q": query,
        "num": num_results,
        "hl": "en",
        "gl": "us"
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            if "organic" in data:
                for result in data["organic"][:num_results]:
                    results.append({
                        "title": result.get("title", ""),
                        "url": result.get("link", ""),
                        "snippet": result.get("snippet", "")
                    })
            
            return results
    except Exception as e:
        return [{"error": f"Search failed: {str(e)}"}]

async def fetch_page_content(url: str) -> str:
    """Fetch and extract text content from a webpage."""
    try:
        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Get text content
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
            
            # Truncate if too long
            if len(text) > 5000:
                text = text[:5000] + "..."
            
            return text
    except Exception as e:
        return f"Error fetching content: {str(e)}"

@mcp.tool()
async def search_documentation(query: str, fetch_content: bool = False) -> str:
    """
    Search for documentation and optionally fetch content from results.
    
    Args:
        query: The search query string
        fetch_content: Whether to fetch full content from the first result
    
    Returns:
        JSON string with search results and optionally content
    """
    try:
        # Enhance query for better documentation results
        doc_query = f"{query} documentation tutorial guide"
        results = await search_web(doc_query, num_results=5)
        
        if not results or results[0].get("error"):
            return json.dumps({"error": "No search results found", "query": query})
        
        response_data = {
            "query": query,
            "results": results
        }
        
        # Optionally fetch content from first result
        if fetch_content and results and "url" in results[0]:
            content = await fetch_page_content(results[0]["url"])
            response_data["content"] = content
            response_data["content_source"] = results[0]["url"]
        
        return json.dumps(response_data, indent=2)
    
    except Exception as e:
        return json.dumps({"error": f"Search failed: {str(e)}", "query": query})

@mcp.tool()
async def get_weather(city: str, country_code: str = "US") -> str:
    """
    Get current weather information for a city.
    
    Args:
        city: Name of the city
        country_code: ISO 3166 country code (default: US)
    
    Returns:
        JSON string with weather information
    """
    if not OPENWEATHER_API_KEY:
        return json.dumps({"error": "OPENWEATHER_API_KEY not configured"})
    
    try:
        url = "http://api.openweathermap.org/data/2.5/weather"
        params = {
            "q": f"{city},{country_code}",
            "appid": OPENWEATHER_API_KEY,
            "units": "metric"
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            weather_info = {
                "city": data["name"],
                "country": data["sys"]["country"],
                "temperature": data["main"]["temp"],
                "feels_like": data["main"]["feels_like"],
                "humidity": data["main"]["humidity"],
                "pressure": data["main"]["pressure"],
                "description": data["weather"][0]["description"],
                "wind_speed": data["wind"]["speed"],
                "visibility": data.get("visibility", 0) / 1000  # Convert to km
            }
            
            return json.dumps(weather_info, indent=2)
    
    except Exception as e:
        return json.dumps({"error": f"Weather fetch failed: {str(e)}"})

@mcp.tool()
def calculate(expression: str) -> str:
    """
    Perform basic mathematical calculations safely.
    
    Args:
        expression: Mathematical expression to evaluate (e.g., "2 + 3 * 4")
    
    Returns:
        JSON string with calculation result
    """
    try:
        # Safety check - only allow basic math operations
        allowed_chars = set("0123456789+-*/().% ")
        if not all(c in allowed_chars for c in expression):
            return json.dumps({"error": "Invalid characters in expression"})
        
        # Evaluate the expression safely
        result = eval(expression, {"__builtins__": {}})
        
        return json.dumps({
            "expression": expression,
            "result": result,
            "type": type(result).__name__
        })
    
    except Exception as e:
        return json.dumps({
            "error": f"Calculation failed: {str(e)}",
            "expression": expression
        })

@mcp.tool()
async def analyze_url(url: str) -> str:
    """
    Analyze and extract information from a given URL.
    
    Args:
        url: The URL to analyze
    
    Returns:
        JSON string with URL analysis
    """
    try:
        content = await fetch_page_content(url)
        
        # Basic analysis
        word_count = len(content.split())
        char_count = len(content)
        
        analysis = {
            "url": url,
            "content_preview": content[:500] + "..." if len(content) > 500 else content,
            "word_count": word_count,
            "character_count": char_count,
            "estimated_read_time": max(1, word_count // 200)  # Assuming 200 WPM
        }
        
        return json.dumps(analysis, indent=2)
    
    except Exception as e:
        return json.dumps({"error": f"URL analysis failed: {str(e)}", "url": url})

# Resources
@mcp.resource("config://server-info")
def get_server_info() -> str:
    """Get information about this MCP server."""
    info = {
        "name": "Unified Documentation Server",
        "version": "1.0.0",
        "tools": [
            "search_documentation",
            "get_weather", 
            "calculate",
            "analyze_url"
        ],
        "description": "A comprehensive MCP server for documentation search, weather, and calculations",
        "author": "MCP Tutorial"
    }
    return json.dumps(info, indent=2)

@mcp.resource("help://usage")
def get_usage_help() -> str:
    """Get help information for using this server."""
    help_text = """
# MCP Server Usage Guide

## Available Tools:

### search_documentation(query, fetch_content=False)
- Search for documentation using web search
- Optionally fetch full content from first result
- Example: search_documentation("Python async/await")

### get_weather(city, country_code="US")
- Get current weather for a city
- Example: get_weather("London", "GB")

### calculate(expression)
- Perform safe mathematical calculations
- Example: calculate("2 + 3 * 4")

### analyze_url(url)
- Analyze content from a URL
- Example: analyze_url("https://docs.python.org")

## Configuration:
- Set SERPER_API_KEY for web search
- Set OPENWEATHER_API_KEY for weather data
"""
    return help_text

# Prompts
@mcp.prompt()
def research_assistant(topic: str, depth: str = "comprehensive") -> str:
    """
    Generate a research prompt for the given topic.
    
    Args:
        topic: The research topic
        depth: Level of detail (basic, detailed, comprehensive)
    """
    depth_instructions = {
        "basic": "Provide a brief overview with key points",
        "detailed": "Include examples, use cases, and practical information", 
        "comprehensive": "Cover all aspects, include examples, comparisons, and advanced topics"
    }
    
    instruction = depth_instructions.get(depth, depth_instructions["comprehensive"])
    
    return f"""
Please research the topic: {topic}

{instruction}

Start by searching for documentation and relevant information, then provide a well-structured response covering:
1. Overview and key concepts
2. Practical examples
3. Best practices
4. Common use cases
5. Additional resources

Use the available tools to gather current information before responding.
"""

@mcp.prompt()
def weather_briefing(location: str) -> str:
    """Generate a weather briefing prompt."""
    return f"""
Please provide a comprehensive weather briefing for {location}:

1. Get current weather conditions
2. Describe the weather in conversational language
3. Provide recommendations for activities or clothing
4. Note any significant weather patterns

Use the get_weather tool to fetch current data.
"""

if __name__ == "__main__":
    # Run the server
    print("Starting MCP Server...")
    print("Available tools: search_documentation, get_weather, calculate, analyze_url")
    print("Available resources: config://server-info, help://usage")
    print("Available prompts: research_assistant, weather_briefing")
    mcp.run()