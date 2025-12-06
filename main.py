"""
FastAPI Backend for HR AI Agent Dashboard
Provides REST API endpoints for the frontend to interact with the HR agent and analytics.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import os

from agent import get_agent
from hr_analytics import get_analytics_instance


# Initialize FastAPI app
app = FastAPI(
    title="HR AI Agent API",
    description="REST API for HR Analytics and AI Agent",
    version="1.0.0"
)

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files (templates folder)
if os.path.exists("templates"):
    app.mount("/static", StaticFiles(directory="templates"), name="static")


# Request/Response Models
class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    timestamp: str


class PerformanceRequest(BaseModel):
    department: Optional[str] = None
    min_rating: Optional[float] = None


class OperationsRequest(BaseModel):
    department: Optional[str] = None
    case_status: Optional[str] = None


# Initialize services
hr_agent = get_agent()
hr_analytics = get_analytics_instance()


# Root endpoint
@app.get("/")
async def root():
    """Serve the main dashboard page"""
    if os.path.exists("templates/index.html"):
        return FileResponse("templates/index.html")
    return {"message": "HR AI Agent API is running", "docs": "/docs"}


# Health check endpoint
@app.get("/api/health")
async def health_check():
    """Check API health status"""
    return {
        "status": "healthy",
        "service": "HR AI Agent API",
        "version": "1.0.0"
    }


# Chat with AI Agent
@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_agent(request: ChatRequest):
    """
    Chat with the HR AI Agent
    
    Args:
        request: ChatRequest with user message
        
    Returns:
        Agent response with conversation tracking
    """
    try:
        from datetime import datetime
        
        # Get response from agent
        response = hr_agent.chat(request.message)
        
        return ChatResponse(
            response=response,
            conversation_id=request.conversation_id or "default",
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing chat: {str(e)}")


# Reset conversation
@app.post("/api/chat/reset")
async def reset_conversation():
    """Reset the agent's conversation history"""
    try:
        hr_agent.reset_conversation()
        return {"message": "Conversation reset successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resetting conversation: {str(e)}")


# Performance Analytics
@app.post("/api/analytics/performance")
async def get_performance_analytics(request: PerformanceRequest = None):
    """
    Get performance analytics data
    
    Args:
        request: Optional filters for department and rating
        
    Returns:
        Performance analytics results
    """
    try:
        if request is None:
            request = PerformanceRequest()
        
        result = hr_analytics.analyze_performance(
            department=request.department,
            min_rating=request.min_rating
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing performance: {str(e)}")


# Operations Analytics
@app.post("/api/analytics/operations")
async def get_operations_analytics(request: OperationsRequest = None):
    """
    Get operations analytics data
    
    Args:
        request: Optional filters for department and case status
        
    Returns:
        Operations analytics results
    """
    try:
        if request is None:
            request = OperationsRequest()
        
        result = hr_analytics.analyze_operations(
            department=request.department,
            case_status=request.case_status
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing operations: {str(e)}")


# Employee Details
@app.get("/api/employees")
async def get_employees(employee_id: Optional[str] = None):
    """
    Get employee details
    
    Args:
        employee_id: Optional specific employee ID
        
    Returns:
        Employee information (with sensitive data anonymized)
    """
    try:
        result = hr_analytics.get_employee_details(employee_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching employees: {str(e)}")


# Compensation Trends
@app.get("/api/compensation/trends")
async def get_compensation_trends():
    """
    Get compensation trends and statistics
    
    Returns:
        Compensation analytics across organization
    """
    try:
        result = hr_analytics.get_compensation_trends()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing compensation: {str(e)}")


# Department List
@app.get("/api/departments")
async def get_departments():
    """
    Get list of all departments
    
    Returns:
        List of unique department names
    """
    try:
        departments = hr_analytics.employees['department'].unique().tolist()
        return {"departments": departments}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching departments: {str(e)}")


# Dashboard Summary
@app.get("/api/dashboard/summary")
async def get_dashboard_summary():
    """
    Get summary statistics for dashboard
    
    Returns:
        Key metrics for dashboard overview
    """
    try:
        # Get various analytics
        performance = hr_analytics.analyze_performance()
        operations = hr_analytics.analyze_operations()
        compensation = hr_analytics.get_compensation_trends()
        
        summary = {
            "total_employees": len(hr_analytics.employees),
            "departments": len(hr_analytics.employees['department'].unique()),
            "average_performance": performance['summary']['average_performance_rating'],
            "average_salary": compensation['overall_statistics']['avg_base_salary'],
            "total_hr_cases": operations['summary']['total_cases'],
            "open_cases": operations['summary']['open_cases'],
            "high_priority_cases": operations['summary']['high_priority_cases'],
            "average_tenure": performance['summary']['average_tenure_years']
        }
        
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating dashboard summary: {str(e)}")


# Error handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"}
    )


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🚀 Starting HR AI Agent API Server")
    print("=" * 60)
    print("📊 Dashboard: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    print("🔧 Health Check: http://localhost:8000/api/health")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
