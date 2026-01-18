import streamlit as st
import time
import os
import shutil
import sys
import json
from typing import Optional, Dict, Any

# Add app directory to Python path
sys.path.append('./app')

# Import RAG utilities directly
from rag.rag_utilities import run_rag_tasks_step_by_step, check_task_status, query_vectorstore_direct

# Configuration
UPLOAD_DIR = "./uploaded_files"

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Page configuration
st.set_page_config(
    page_title="RAG Pipeline Manager",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 20px;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        margin-bottom: 30px;
    }
    
    .step-header {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        padding: 15px;
        border-radius: 10px;
        margin: 20px 0 10px 0;
        font-weight: bold;
        color: #2c3e50;
    }
    
    .progress-card {
        background: white;
        border-radius: 10px;
        padding: 20px;
        margin: 10px 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        border: 1px solid #e1e5e9;
    }
    
    .status-badge {
        display: inline-block;
        padding: 8px 20px;
        border-radius: 20px;
        font-size: 14px;
        font-weight: bold;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin: 5px;
    }
    
    .status-completed {
        background: linear-gradient(135deg, #27ae60, #2ecc71);
        color: white;
    }
    
    .status-running {
        background: linear-gradient(135deg, #f39c12, #e67e22);
        color: white;
    }
    
    .status-pending {
        background: linear-gradient(135deg, #95a5a6, #7f8c8d);
        color: white;
    }
    
    .status-error {
        background: linear-gradient(135deg, #e74c3c, #c0392b);
        color: white;
    }
    
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    }
    
    .overall-progress {
        text-align: center;
        margin: 15px 0;
        padding: 15px;
        border-radius: 10px;
        font-weight: bold;
        font-size: 18px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'task_ids' not in st.session_state:
    st.session_state.task_ids = {}
if 'pipeline_status' not in st.session_state:
    st.session_state.pipeline_status = 'idle'
if 'uploaded_file_path' not in st.session_state:
    st.session_state.uploaded_file_path = None
if 'persist_directory' not in st.session_state:
    st.session_state.persist_directory = None
if 'openai_key' not in st.session_state:
    st.session_state.openai_key = ''
if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = False
if 'pipeline_started' not in st.session_state:
    st.session_state.pipeline_started = False

class RAGPipelineManager:
    @staticmethod
    def upload_file(file, openai_key: str):
        """Upload and save file locally"""
        if not openai_key.strip():
            return False, "Please provide OpenAI API key"
            
        if file is None:
            return False, "Please upload a file"
            
        # Set OpenAI API key as environment variable
        os.environ["OPENAI_API_KEY"] = openai_key
        st.session_state.openai_key = openai_key
        
        try:
            # Save uploaded file
            filename = file.name
            uploaded_file_path = os.path.join(UPLOAD_DIR, filename)
            
            with open(uploaded_file_path, "wb") as f:
                f.write(file.getbuffer())
            
            st.session_state.uploaded_file_path = uploaded_file_path
            
            return True, f"File '{filename}' uploaded successfully!"
        except Exception as e:
            return False, f"Upload failed: {str(e)}"
    
    @staticmethod
    def start_pipeline():
        """Start the RAG pipeline using direct function call"""
        if not st.session_state.uploaded_file_path:
            return False, "Please upload a file first", {}
            
        try:
            # Copy file to app directory for container access
            app_upload_dir = "./app/uploaded_files"
            os.makedirs(app_upload_dir, exist_ok=True)
            container_file_path = os.path.join(app_upload_dir, os.path.basename(st.session_state.uploaded_file_path))
            shutil.copy2(st.session_state.uploaded_file_path, container_file_path)
            
            # Prepare parameters for direct function call
            pdf_path = f"/app/uploaded_files/{os.path.basename(st.session_state.uploaded_file_path)}"
            persist_directory = f"/app/vectorstore_{int(time.time())}"
            
            # Call the function directly instead of HTTP request
            result = run_rag_tasks_step_by_step(
                pdf_path=pdf_path,
                chunk_size=1000,
                chunk_overlap=200,
                persist_directory=persist_directory
            )
            
            if result.get("status") != "error":
                st.session_state.task_ids = result.get("task_ids", {})
                st.session_state.pipeline_status = "running"
                st.session_state.persist_directory = persist_directory
                st.session_state.pipeline_started = True
                st.session_state.auto_refresh = True
                
                return True, "Pipeline started successfully!", result.get("task_ids", {})
            else:
                return False, f"Pipeline failed: {result.get('message')}", {}
                
        except Exception as e:
            return False, f"Pipeline error: {str(e)}", {}
    
    @staticmethod
    def check_task_status_with_progress(task_id: str):
        """Check individual task status and return progress percentage"""
        if not task_id:
            return "Pending", 0
            
        try:
            result = check_task_status(task_id)
            status = result.get("status", "Error")
            
            if status == "Completed":
                return "Completed", 100
            elif status in ["Pending", "Running"]:
                return "Running", 50
            elif status == "Error":
                error_msg = result.get("error", "Unknown error")
                return f"Error: {error_msg}", 0
            else:
                return status, 50
        except Exception as e:
            return f"Error: {str(e)}", 0
    
    @staticmethod
    def update_progress():
        """Update progress of all tasks"""
        if not st.session_state.task_ids:
            return {
                'pdf': {'status': 'Pending', 'progress': 0},
                'transform': {'status': 'Pending', 'progress': 0},
                'vectorstore': {'status': 'Pending', 'progress': 0},
                'completed': False,
                'overall_progress': 0
            }
        
        pdf_status, pdf_progress = RAGPipelineManager.check_task_status_with_progress(
            st.session_state.task_ids.get("pdf_task_id", "")
        )
        transform_status, transform_progress = RAGPipelineManager.check_task_status_with_progress(
            st.session_state.task_ids.get("transform_task_id", "")
        )
        vectorstore_status, vectorstore_progress = RAGPipelineManager.check_task_status_with_progress(
            st.session_state.task_ids.get("vectorstore_task_id", "")
        )
        
        # Check if all tasks completed
        all_completed = all(
            status == "Completed" 
            for status in [pdf_status, transform_status, vectorstore_status]
        )
        
        if all_completed:
            st.session_state.pipeline_status = "completed"
            st.session_state.auto_refresh = False
        
        overall_progress = round((pdf_progress + transform_progress + vectorstore_progress) / 3)
        
        return {
            'pdf': {'status': pdf_status, 'progress': pdf_progress},
            'transform': {'status': transform_status, 'progress': transform_progress},
            'vectorstore': {'status': vectorstore_status, 'progress': vectorstore_progress},
            'completed': all_completed,
            'overall_progress': overall_progress
        }
    
    @staticmethod
    def query_rag(question: str, persist_dir: str):
        """Query the RAG system using direct function call"""
        if not question.strip():
            return "Please enter a question."
            
        try:
            # Use provided persist_dir or fall back to the one from pipeline
            directory = persist_dir.strip() if persist_dir.strip() else st.session_state.persist_directory
            if not directory:
                directory = "/app/vectorstore_default"
            
            # Call the function directly instead of HTTP request
            result = query_vectorstore_direct(
                question=question,
                persist_directory=directory,
                top_k=3
            )
            
            if result.get("status") == "success":
                answer = result.get("answer", "No answer found")
                sources = result.get("sources", [])
                
                formatted_response = f"**Answer:** {answer}\n\n"
                if sources:
                    formatted_response += f"**Sources:** {', '.join(sources)}"
                
                return formatted_response
            else:
                return f"Query failed: {result.get('message', 'Unknown error')}"
                
        except Exception as e:
            return f"Query error: {str(e)}"

def get_status_badge_html(status, label):
    """Generate HTML for status badge"""
    if status == "Completed":
        badge_class = "status-completed"
        icon = "✓"
    elif status == "Running":
        badge_class = "status-running"
        icon = "⟳"
    elif "Error" in status:
        badge_class = "status-error"
        icon = "✗"
    else:
        badge_class = "status-pending"
        icon = "⧗"
    
    return f'<span class="status-badge {badge_class}">{icon} {label}: {status}</span>'

def main():
    # Header
    st.markdown(
        '<div class="main-header"><h1>RAG Pipeline Manager</h1>'
        '<p>Upload documents, process them through RAG pipeline, and query with AI</p></div>',
        unsafe_allow_html=True
    )
    
    # Create three columns for the main layout
    col1, col2 = st.columns([1, 1])
    
    # Column 1: Upload & Configure
    with col1:
        st.markdown('<div class="step-header">Step 1: Upload & Configure</div>', unsafe_allow_html=True)
        
        openai_key = st.text_input(
            "OpenAI API Key",
            type="password",
            placeholder="sk-...",
            help="Required for embeddings and LLM",
            value=st.session_state.openai_key
        )
        
        uploaded_file = st.file_uploader(
            "Upload PDF Document",
            type=["pdf"],
            help="Select a PDF file to process"
        )
        
        if st.button("Upload File", type="primary", use_container_width=True):
            if uploaded_file and openai_key:
                success, message = RAGPipelineManager.upload_file(uploaded_file, openai_key)
                if success:
                    st.success(message)
                else:
                    st.error(message)
            else:
                st.warning("Please provide both API key and file")
    
    # Column 2: Pipeline Progress
    with col2:
        st.markdown('<div class="step-header">Step 2: Pipeline Progress</div>', unsafe_allow_html=True)
        
        if st.button("Start RAG Pipeline", type="secondary", use_container_width=True, 
                    disabled=not st.session_state.uploaded_file_path):
            success, message, task_ids = RAGPipelineManager.start_pipeline()
            if success:
                st.success(message)
            else:
                st.error(message)
    
    # Progress Dashboard
    if st.session_state.pipeline_started:
        st.markdown('<div class="step-header">RAG Pipeline Progress Dashboard</div>', unsafe_allow_html=True)
        
        # Get current progress
        progress_data = RAGPipelineManager.update_progress()
        
        # Auto-refresh indicator
        if st.session_state.auto_refresh:
            st.markdown(
                '<div style="text-align: center; padding: 8px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); '
                'color: white; border-radius: 10px; margin-bottom: 15px; font-weight: bold;">Auto-refreshing...</div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                '<div style="text-align: center; padding: 8px; background: linear-gradient(135deg, #27ae60 0%, #2ecc71 100%); '
                'color: white; border-radius: 10px; margin-bottom: 15px; font-weight: bold;">Pipeline completed - Auto-refresh stopped</div>',
                unsafe_allow_html=True
            )
        
        # Create three columns for progress bars
        prog_col1, prog_col2, prog_col3 = st.columns(3)
        
        with prog_col1:
            st.markdown('<div class="progress-card">', unsafe_allow_html=True)
            st.markdown('<p style="text-align: center; font-weight: bold; color: #e74c3c; margin-bottom: 10px;">PDF Processing</p>', 
                       unsafe_allow_html=True)
            st.progress(progress_data['pdf']['progress'] / 100)
            st.markdown(get_status_badge_html(progress_data['pdf']['status'], "PDF"), unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
        
        with prog_col2:
            st.markdown('<div class="progress-card">', unsafe_allow_html=True)
            st.markdown('<p style="text-align: center; font-weight: bold; color: #f39c12; margin-bottom: 10px;">Text Processing</p>', 
                       unsafe_allow_html=True)
            st.progress(progress_data['transform']['progress'] / 100)
            st.markdown(get_status_badge_html(progress_data['transform']['status'], "Transform"), unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
        
        with prog_col3:
            st.markdown('<div class="progress-card">', unsafe_allow_html=True)
            st.markdown('<p style="text-align: center; font-weight: bold; color: #27ae60; margin-bottom: 10px;">Vector Store</p>', 
                       unsafe_allow_html=True)
            st.progress(progress_data['vectorstore']['progress'] / 100)
            st.markdown(get_status_badge_html(progress_data['vectorstore']['status'], "VectorStore"), unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)
        
        # Overall progress
        overall_progress = progress_data['overall_progress']
        if progress_data['completed']:
            bg_color = "linear-gradient(135deg, #d5f4e6 0%, #a8e6cf 100%)"
            text_color = "#27ae60"
        elif overall_progress > 0:
            bg_color = "linear-gradient(135deg, #fef5d3 0%, #f9e79f 100%)"
            text_color = "#f39c12"
        else:
            bg_color = "linear-gradient(135deg, #ecf0f1 0%, #bdc3c7 100%)"
            text_color = "#7f8c8d"
        
        st.markdown(
            f'<div class="overall-progress" style="background: {bg_color}; color: {text_color};">'
            f'Overall Progress: {overall_progress}% Complete</div>',
            unsafe_allow_html=True
        )
        
        # Task Details (collapsible)
        with st.expander("Task Details"):
            st.json(st.session_state.task_ids)
        
        # Refresh button
        if st.button("Refresh Progress", use_container_width=True):
            st.rerun()
        
        # Auto-refresh every 3 seconds if pipeline is running
        if st.session_state.auto_refresh:
            time.sleep(3)
            st.rerun()
    
    # Separator
    st.markdown("<hr>", unsafe_allow_html=True)
    
    # Query Section
    st.markdown('<div class="step-header">Step 3: Query Your Document</div>', unsafe_allow_html=True)
    
    query_enabled = st.session_state.pipeline_status == "completed"
    
    question = st.text_area(
        "Ask a question about your document",
        placeholder="What is the main topic of this document?",
        height=100,
        disabled=not query_enabled
    )
    
    persist_dir = st.text_input(
        "Vector Store Directory (optional)",
        placeholder="Leave empty to use default",
        disabled=not query_enabled
    )
    
    if st.button("Query", type="primary", use_container_width=True, disabled=not query_enabled):
        if question:
            with st.spinner("Querying..."):
                answer = RAGPipelineManager.query_rag(question, persist_dir)
                st.markdown(answer)
        else:
            st.warning("Please enter a question")
    
    if not query_enabled:
        st.info("Complete the pipeline first to enable querying.")

if __name__ == "__main__":
    main()
