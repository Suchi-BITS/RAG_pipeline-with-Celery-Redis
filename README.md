# RAG Pipeline with FastAPI, Celery, and Redis

A production-ready Retrieval-Augmented Generation (RAG) pipeline built with FastAPI, Celery, and Redis. This distributed architecture enables asynchronous document processing, efficient task management, and real-time monitoring for scalable AI applications.

## Features

- **Distributed Task Processing**: Asynchronous task execution using Celery workers
- **Scalable Architecture**: Horizontal scaling with multiple worker processes
- **Real-time Monitoring**: Flower dashboard for task and worker management
- **Efficient Caching**: Redis-based message broker and result backend
- **Document Processing**: PDF ingestion with text extraction and chunking
- **Vector Storage**: ChromaDB integration for semantic search
- **Interactive UI**: Gradio interface for easy interaction
- **Containerized Deployment**: Docker and Docker Compose for consistent environments

## Architecture Overview

The system consists of four main components:

1. **FastAPI**: Handles HTTP requests and delegates long-running tasks to Celery
2. **Celery Workers**: Process background tasks asynchronously
3. **Redis**: Serves as both message broker and result backend
4. **Flower**: Web-based monitoring tool for Celery clusters

### Data Flow

```
User Request → FastAPI → Redis (Task Queue) → Celery Worker → Process Task → Store Result in Redis
                  ↓                                                              ↓
            Return Task ID                                              FastAPI retrieves result
```

**Key Benefits:**
- FastAPI responds immediately with a task ID without blocking
- Long-running operations are handled asynchronously by Celery workers
- Results are cached in Redis for quick retrieval
- Multiple workers can process tasks in parallel

## Prerequisites

- Docker and Docker Compose
- Python 3.9+
- OpenAI API key (for embeddings and chat)
- Basic understanding of Python, LangChain, and Docker

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/arijitdeb1/RAG_Pipeline_FastAPI_Celery_Redis.git
cd RAG_Pipeline_FastAPI_Celery_Redis
```

### 2. Configure Environment Variables

Create or update the `.env` file with your configuration:

```env
REDIS_URL=redis://redis:6379/0
OPENAI_API_KEY=your_openai_api_key_here
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Key dependencies include:
- `fastapi`: Web framework for building APIs
- `celery[redis]`: Distributed task queue
- `uvicorn`: ASGI server for FastAPI
- `langchain`: Framework for LLM applications
- `chromadb`: Vector database for embeddings
- `gradio`: UI for interactive demos
- `PyMuPDF`: PDF text extraction
- `flower`: Celery monitoring tool

## Quick Start

### Using Docker Compose (Recommended)

Start all services with a single command:

```bash
docker-compose up --build
```

This will start:
- FastAPI application at `http://localhost:8000`
- Flower monitoring dashboard at `http://localhost:5555`
- Redis server (internal)
- Celery workers for default and RAG queues

### Manual Setup

If you prefer to run services individually:

```bash
# Terminal 1: Start Redis
redis-server

# Terminal 2: Start FastAPI
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Start Celery worker (default queue)
celery -A app.worker worker --loglevel=info -Q default

# Terminal 4: Start Celery worker (RAG queue)
celery -A app.rag.rag_worker worker --loglevel=info -Q rag

# Terminal 5: Start Flower
celery -A app.worker flower
```

## Usage

### Basic Task Execution

Test the setup with simple arithmetic operations:

**Add two numbers:**
```bash
curl -X POST "http://localhost:8000/add/5/10"
```

Response:
```json
{
  "task_id": "abc-123-def",
  "status": "Task submitted"
}
```

**Divide two numbers:**
```bash
curl -X POST "http://localhost:8000/divide/20/4"
```

**Check task status:**
```bash
curl -X GET "http://localhost:8000/task-status/{task_id}"
```

Response (when complete):
```json
{
  "task_id": "abc-123-def",
  "status": "SUCCESS",
  "result": 15
}
```

### RAG Pipeline Workflow

The RAG pipeline consists of three sequential tasks:

1. **PDF Reading**: Extract text from uploaded PDF
2. **Text Splitting**: Chunk text into manageable pieces
3. **Vectorstore Creation**: Generate embeddings and store in ChromaDB

**Trigger RAG pipeline:**
```bash
curl -X POST "http://localhost:8000/rag-individual-tasks/?filename=world_population_info.pdf"
```

**Monitor progress:**
- Check task status using the returned task ID
- View real-time worker activity in Flower at `http://localhost:5555`

### Using the Gradio Interface

For an interactive experience:

```bash
python gradio_app.py
```

Access the interface at `http://localhost:7860`

**Features:**
- Upload PDF documents
- Monitor task execution status
- Ask questions about the uploaded content
- View responses powered by RAG

## Project Structure

```
RAG_Pipeline_FastAPI_Celery_Redis/
├── app/
│   ├── main.py                 # FastAPI application and endpoints
│   ├── worker.py               # Celery configuration and basic tasks
│   └── rag/
│       ├── rag_worker.py       # RAG-specific Celery tasks
│       └── rag_utils.py        # Task execution utilities
├── .env                        # Environment variables
├── Dockerfile                  # Docker image configuration
├── docker-compose.yml          # Multi-container orchestration
├── gradio_app.py              # Interactive UI
├── requirements.txt           # Python dependencies
└── README.md                  # Documentation
```

## How It Works

### Celery Task Patterns

#### 1. Sequential Task Execution

Execute tasks one after another, passing output as input:

```python
# In rag_utils.py
def run_rag_tasks_step_by_step(filename, openai_api_key):
    # Task 1: Read PDF
    pdf_result = pdf_reader_task.apply_async(
        args=[filename],
        queue='rag'
    )
    extracted_text = pdf_result.get()
    
    # Task 2: Split text
    split_result = text_splitter_task.apply_async(
        args=[extracted_text],
        queue='rag'
    )
    chunks = split_result.get()
    
    # Task 3: Create vectorstore
    vectorstore_result = vectorstore_task.apply_async(
        args=[chunks, openai_api_key],
        queue='rag'
    )
    return vectorstore_result.get()
```

#### 2. Celery Chains

Automatically link tasks together:

```python
from celery import chain

def run_rag_tasks_in_chain(filename, openai_api_key):
    workflow = chain(
        pdf_reader_task.s(filename),
        text_splitter_task.s(),
        vectorstore_task.s(openai_api_key)
    )
    return workflow.apply_async(queue='rag')
```

#### 3. Parallel Execution with Groups

Run multiple independent tasks simultaneously:

```python
from celery import group

tasks = group(
    process_document.s(doc1),
    process_document.s(doc2),
    process_document.s(doc3)
)
result = tasks.apply_async()
```

#### 4. Chord Pattern

Execute tasks in parallel, then run a callback:

```python
from celery import chord

callback = aggregate_results.s()
header = group(task1.s(), task2.s(), task3.s())
result = chord(header)(callback)
```

### Task Queues

The application uses two separate queues for better resource management:

- **default**: Handles simple, quick operations (add, divide)
- **rag**: Processes resource-intensive RAG tasks

Configure workers to listen to specific queues in `docker-compose.yml`:

```yaml
celery-worker:
  command: celery -A app.worker worker --loglevel=info -Q default

rag_worker:
  command: celery -A app.rag.rag_worker worker --loglevel=info -Q rag
```

### RAG Task Details

**1. PDF Reader Task (`pdf_reader_task`)**
- Uses PyMuPDF (fitz) to extract text from PDF files
- Returns raw text content

**2. Text Splitter Task (`text_splitter_task`)**
- Utilizes LangChain's RecursiveCharacterTextSplitter
- Breaks text into chunks with configurable size and overlap
- Maintains context between chunks

**3. Vectorstore Task (`vectorstore_task`)**
- Creates OpenAI embeddings for text chunks
- Stores embeddings in ChromaDB vector database
- Enables semantic search for question answering

## API Endpoints

### Basic Operations

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/add/{x}/{y}` | Add two numbers asynchronously |
| POST | `/divide/{x}/{y}` | Divide two numbers asynchronously |
| GET | `/task-status/{task_id}` | Check task status and retrieve result |

### RAG Operations

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/rag-individual-tasks/?filename={filename}` | Execute RAG pipeline sequentially |

## Monitoring with Flower

Flower provides comprehensive monitoring capabilities:

- **Dashboard**: `http://localhost:5555`
- **Active Tasks**: View currently running tasks
- **Worker Status**: Monitor worker health and performance
- **Task History**: Review completed and failed tasks
- **Task Details**: Inspect arguments, results, and execution time

## Configuration

### Celery Settings

Configure Celery in `rag_worker.py`:

```python
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    result_expires=3600,  # Results expire after 1 hour
)
```

### Redis Configuration

Set Redis URL in `.env`:

```env
REDIS_URL=redis://redis:6379/0
```

For production, consider:
- Setting up Redis persistence
- Configuring memory limits
- Implementing Redis Sentinel for high availability

## Development

### Running Tests

```bash
pytest tests/
```

### Code Structure Best Practices

- Keep task functions pure and idempotent
- Handle errors gracefully with try-except blocks
- Log important events for debugging
- Use task retry mechanisms for transient failures
- Set appropriate task timeouts

### Adding New Tasks

1. Define task in appropriate worker file:
```python
@celery_app.task(name="my_new_task")
def my_new_task(arg1, arg2):
    # Task implementation
    return result
```

2. Create endpoint in `main.py`:
```python
@app.post("/my-endpoint")
async def trigger_task(data: dict):
    task = my_new_task.apply_async(args=[data])
    return {"task_id": task.id}
```

3. Add to appropriate queue in docker-compose.yml

## Troubleshooting

### Common Issues

**Workers not processing tasks:**
- Verify Redis is running: `redis-cli ping`
- Check worker logs: `docker-compose logs celery-worker`
- Ensure queue names match between task submission and worker configuration

**Task status shows PENDING indefinitely:**
- Check if appropriate worker is running for the queue
- Verify task name is correctly registered
- Review Flower dashboard for worker status

**Memory issues with large PDFs:**
- Increase Docker memory limits
- Implement chunked file processing
- Use streaming for large file uploads

**Connection errors:**
- Verify Redis URL in environment variables
- Check network connectivity between containers
- Ensure ports are not blocked by firewall

## Performance Optimization

### Scaling Workers

Increase worker concurrency:

```bash
celery -A app.worker worker --concurrency=4 -Q default
```

Or use multiple worker processes:

```yaml
celery-worker:
  deploy:
    replicas: 3
```

### Caching Strategy

- Store frequently accessed results in Redis with longer TTL
- Implement result caching for expensive computations
- Use Redis as a distributed cache for embeddings

### Resource Management

- Set task time limits to prevent hanging tasks
- Implement task prioritization for critical operations
- Use rate limiting for resource-intensive tasks

## Production Considerations

### Security

- Use environment variables for sensitive data
- Implement API authentication (JWT, OAuth2)
- Enable HTTPS for API endpoints
- Sanitize user inputs to prevent injection attacks
- Rotate API keys regularly

### Monitoring and Logging

- Set up centralized logging (ELK stack, CloudWatch)
- Implement health check endpoints
- Use APM tools for performance monitoring
- Set up alerts for failed tasks

### Deployment

- Use managed Redis service (AWS ElastiCache, Redis Cloud)
- Implement CI/CD pipeline
- Set up load balancing for FastAPI
- Use container orchestration (Kubernetes, ECS)
- Implement blue-green deployments

## Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- FastAPI for the excellent web framework
- Celery for robust distributed task processing
- LangChain for RAG components
- ChromaDB for vector storage
- OpenAI for embeddings and language models

## Contact

For questions, issues, or suggestions, please open an issue on GitHub.

---

**Note**: This project requires an OpenAI API key for embeddings and chat functionality. Ensure you have appropriate API credits and handle the key securely.