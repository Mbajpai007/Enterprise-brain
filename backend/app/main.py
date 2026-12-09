from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import api_router
from app.db.neo4j import close_neo4j_driver
from app.db.session import engine, Base

# Register all SQLAlchemy models in metadata registry
from app.models import user, skill, department, project, audit_log, document, calendar  # noqa: F401

app = FastAPI(
    title="Enterprise Brain API",
    description="AI-powered Enterprise Assistant Backend, Knowledge Graph & Vector RAG Pipeline",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8001", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.on_event("startup")
def startup_event():
    import os
    # Ensure database tables exist (including documents & calendar)
    try:
        Base.metadata.create_all(bind=engine)
        if os.getenv("AUTO_SEED_DOCS", "false").lower() == "true":
            from app.db.session import SessionLocal
            from app.models.document import Document
            db = SessionLocal()
            try:
                doc_count = db.query(Document).count()
                if doc_count == 0:
                    print("[Startup] Documents table is empty. Auto-seeding enterprise documents & embeddings...")
                    from scripts.seed_documents import create_sample_documents
                    create_sample_documents(db=db)
                    print("[Startup] Auto-seeded sample enterprise documents and vectors.")
            except Exception as seed_err:
                print(f"[Startup] Auto-seed notice: {seed_err}")
            finally:
                db.close()
    except Exception as e:
        print(f"[Startup] DB create_all warning: {e}")


@app.on_event("shutdown")
def shutdown_event():
    close_neo4j_driver()


@app.get("/")
def root():
    return {
        "message": "Enterprise Brain API is running",
        "docs_url": "/docs",
        "version": "1.1.0",
        "capabilities": [
            "Relational PostgreSQL Models",
            "Neo4j Knowledge & Skill Graph",
            "ChromaDB / Persistent Vector Database",
            "Document Semantic Chunking & Embeddings",
            "Retrieval-Augmented Generation (RAG)",
        ],
    }


@app.get("/health")
@app.get("/api/v1/health")
def health():
    return {"status": "healthy"}
