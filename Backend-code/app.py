import base64
import hashlib
import datetime
import shutil
import uuid
import sqlite3
import unicodedata
import os
import re
from pathlib import Path
from sqlite3 import IntegrityError
import pandas as pd
from flask import Flask, json, render_template, request, jsonify, session, g, abort, send_file
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from dotenv import load_dotenv
from datetime import datetime, timedelta
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, text, inspect
from werkzeug.security import generate_password_hash, check_password_hash
from auth import issue_access_token, require_roles
from password_reset import generate_reset_code, hash_reset_code, verify_reset_code, is_valid_new_password
from resource_access import authority_assignment_filter, citizen_complaint_filter, authority_report_filter
from evidence_storage import detect_image_type, store_evidence_image
from notification_outbox import NOTIFICATION_SUBJECT, resolution_notification_body, retry_delay, retry_state, resolution_event_id, valid_recipient

load_dotenv(Path(__file__).resolve().parent / ".env")
app = Flask(__name__, static_folder=None)
app.config["RATELIMIT_STORAGE_URI"] = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
app.config["RATELIMIT_HEADERS_ENABLED"] = True
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=app.config["RATELIMIT_STORAGE_URI"],
    headers_enabled=True,
)

@app.errorhandler(429)
def handle_rate_limit_exceeded(error):
    return jsonify({"error": "Rate limit exceeded. Please try again later."}), 429
private_evidence_dir = os.getenv("PRIVATE_EVIDENCE_DIR")
if not private_evidence_dir:
    private_evidence_dir = str(Path(app.instance_path) / "private_evidence")
PRIVATE_EVIDENCE_DIR = Path(private_evidence_dir).resolve()
PRIVATE_EVIDENCE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
MAX_EVIDENCE_BYTES = int(os.getenv("MAX_EVIDENCE_BYTES", str(3 * 1024 * 1024)))
LEGACY_IMAGE_DIRS = (
    Path(__file__).resolve().parent / "static" / "images",
    Path(__file__).resolve().parent.parent / "static" / "images",
)
secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("FLASK_SECRET_KEY must be configured before starting the backend")
app.secret_key = secret_key
app.config["ACCESS_TOKEN_TTL_SECONDS"] = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "3600"))
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"
app.config["SESSION_COOKIE_SAMESITE"] = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
allowed_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
CORS(app, origins=allowed_origins, supports_credentials=True)
bcrypt = Bcrypt(app)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv(
    "DATABASE_URL", "sqlite:///app.db"
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


class ProcessedEmail(db.Model):
    id = db.Column(db.String(255), primary_key=True) 
    sender = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(512), nullable=True)
    date = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=True)
    matches = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    authority_name = db.Column(db.String(255), nullable=False, default="None")
    authority_id = db.Column(db.Integer, nullable=True, index=True)
    user_complaint_id = db.Column(db.Integer, nullable=True, index=True)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)  # Store hashed password
    token_version = db.Column(db.Integer, nullable=False, default=0)
    email_verified = db.Column(db.Boolean, nullable=False, default=True)

    def set_password(self, password):
        """Hash password before storing it"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check if the password matches the stored hash"""
        return check_password_hash(self.password_hash, password)

class PasswordResetChallenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=True, index=True)
    token_hash = db.Column(db.String(64), nullable=True)
    request_ip_hash = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    used_at = db.Column(db.DateTime, nullable=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)


class EmailVerificationChallenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False)
    request_ip_hash = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)


class Authority(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)  # Rename to password_hash
    state = db.Column(db.String(50), nullable=False)
    token_version = db.Column(db.Integer, nullable=False, default=0)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class UserComplaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    from_user = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    date = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')

class ResolvedComplaint(db.Model):
    id = db.Column(db.String(255), primary_key=True) 
    sender = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(512), nullable=True)
    date = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=True)
    matches = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(50))
    authority_name = db.Column(db.String(255))

class NotificationOutbox(db.Model):
    id = db.Column(db.String(300), primary_key=True)
    recipient_email = db.Column(db.String(254), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    next_attempt_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    locked_at = db.Column(db.DateTime, nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    last_error = db.Column(db.String(100), nullable=True)


class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    time = db.Column(db.String(100), nullable=False)
    image_url = db.Column(db.String(255),nullable=True)
    authority_id = db.Column(db.Integer, nullable=True, index=True)

    def __repr__(self):
        return f'<Complaint {self.title}>'
    
with app.app_context():
    db.create_all()
    # Additive SQLite migration for existing installations.
    existing_columns = {
        table: {column["name"] for column in inspect(db.engine).get_columns(table)}
        for table in ("processed_email", "report", "user", "authority")
    }
    migrations = {
        "processed_email": {
            "authority_id": "INTEGER",
            "user_complaint_id": "INTEGER",
        },
        "report": {"authority_id": "INTEGER"},
        "user": {"token_version": "INTEGER NOT NULL DEFAULT 0", "email_verified": "BOOLEAN NOT NULL DEFAULT 1"},
        "authority": {"token_version": "INTEGER NOT NULL DEFAULT 0"},
    }
    for table, columns in migrations.items():
        for column, sql_type in columns.items():
            if column not in existing_columns[table]:
                db.session.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
                )
    for table in ("processed_email", "report"):
        db.session.execute(text(
            f"CREATE INDEX IF NOT EXISTS ix_{table}_authority_id ON {table} (authority_id)"
        ))
    db.session.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_processed_email_user_complaint_id "
        "ON processed_email (user_complaint_id)"
    ))
    db.session.commit()

    # Move legacy public evidence into private storage and replace public paths
    # with opaque storage keys. Missing or invalid legacy files are hidden.
    for report in Report.query.filter(Report.image_url.isnot(None)).all():
        if not report.image_url.startswith("/static/images/"):
            continue
        legacy_name = Path(report.image_url).name
        legacy_path = next(
            (directory / legacy_name for directory in LEGACY_IMAGE_DIRS
             if (directory / legacy_name).is_file()
             and not (directory / legacy_name).is_symlink()),
            None,
        )
        if legacy_path is None:
            report.image_url = None
            continue
        try:
            if legacy_path.stat().st_size > MAX_EVIDENCE_BYTES:
                report.image_url = None
                continue
            extension, _ = detect_image_type(legacy_path.read_bytes())
        except (OSError, ValueError):
            report.image_url = None
            continue
        private_name = f"{uuid.uuid4().hex}.{extension}"
        private_path = PRIVATE_EVIDENCE_DIR / private_name
        shutil.move(str(legacy_path), str(private_path))
        try:
            os.chmod(private_path, 0o600)
        except OSError:
            pass
        report.image_url = private_name

    # Remove only files matching the timestamp-based PNG naming convention
    # used by the previous evidence uploader. Preserve unrelated static assets.
    for legacy_directory in {directory.absolute() for directory in LEGACY_IMAGE_DIRS}:
        if legacy_directory.is_symlink() or not legacy_directory.is_dir():
            continue
        for legacy_file in legacy_directory.iterdir():
            if re.fullmatch(r"\d+(?:\.\d+)?\.png", legacy_file.name):
                if legacy_file.is_symlink() or legacy_file.is_file():
                    legacy_file.unlink(missing_ok=True)
    db.session.commit()


def _current_authority():
    try:
        authority_id = int(g.current_principal["sub"])
    except (KeyError, TypeError, ValueError):
        return None
    authority = db.session.get(Authority, authority_id)
    if authority is None:
        return None
    if g.current_principal.get("token_version", 0) != authority.token_version:
        return None
    return authority


def _authority_assignment_filter(model, authority):
    # Legacy name-only assignments are safe to expose only when the name is unique.
    allow_legacy = Authority.query.filter_by(name=authority.name).count() == 1
    return authority_assignment_filter(
        model, authority.id, authority.name, allow_legacy_name=allow_legacy
    )

API_KEY = os.getenv("GROQ_API_KEY")
gmail = None
client = None
assistant = None
legal_chatbot = None
_bns_reference_df = None


def get_gmail():
    """Create the Gmail client only when a mail operation is requested."""
    global gmail
    if gmail is None:
        from simplegmail import Gmail
        gmail = Gmail()
    return gmail


def get_groq_client():
    """Create the Groq client only when an AI operation is requested."""
    global client
    if client is None:
        if not API_KEY:
            raise RuntimeError("GROQ_API_KEY is not configured")
        from groq import Groq
        client = Groq(api_key=API_KEY)
    return client


def get_legal_assistant():
    """Load the legal-section retrieval model on the first email-processing job."""
    global assistant
    if assistant is None:
        if not API_KEY:
            raise RuntimeError("GROQ_API_KEY is not configured")
        assistant = LegalAssistant(
            str(Path(__file__).resolve().parent / "BNS_off.xlsx"),
            api_key=API_KEY,
        )
    return assistant


def get_bns_reference_dataframe():
    """Load the small BNS reference sheet only when a section lookup is requested."""
    global _bns_reference_df
    if _bns_reference_df is None:
        path = Path(__file__).resolve().parent / "BNS_off.xlsx"
        frame = pd.read_excel(path, sheet_name="Sheet1")
        frame = frame[frame["chapter"] != 1].copy()
        frame["section"] = frame["section"].astype(str).str.strip().str.lower()
        frame["section"] = frame["section"].apply(
            lambda value: unicodedata.normalize("NFKC", value)
        )
        _bns_reference_df = frame
    return _bns_reference_df


# Process Emails Storage
processed_emails = []
# -----------------------------
# ✅ Functions
# -----------------------------
def classify_email(user_message):
    """Classifies whether an email is a legal complaint or not."""
    classification = get_groq_client().chat.completions.create(
        model="llama3-70b-8192",
        messages=[
            {
                "role": "user",
                "content": (
                    "Classify the following email as either 'legal complaint' or 'Other'.\n"
                    "Only output the classification without any explanation.\n"
                    f"Email: {user_message}"
                )
            }
        ],
        temperature=0.2,  # Higher accuracy for classification
        max_tokens=10,
        top_p=1,
        stream=False,
    )
    return classification.choices[0].message.content.strip()


def summarize_legal(user_message):
    """Generates a concise legal summary and precise legal keywords for matching with Bharatiya Nyaya Sanhita sections."""
    completion = get_groq_client().chat.completions.create(
        model="llama3-70b-8192",  
        messages=[
            {
                "role": "user",
                "content": (
                    "Analyze the following complaint and provide: \n"
                    "1. Summary: A concise summary that reflects the core of the user's query.\n"
                    "2. Inferred legal terms: Provide only the most relevant legal keywords (5 atleast) that accurately match Bharatiya Nyaya Sanhita section wordings and can guide the complainee's next steps.\n"
                    "Output only the summary and inferred legal terms without additional explanations.\n\n"
                    "Output is formatted as 'Inferred legal terms' then 'Summary'"
                    f"{user_message}"
                )
            }
        ],
        temperature=0.3,  # Ensures fact-based accuracy
        max_tokens=300,
        top_p=1,
        stream=False,  
    )
    return completion.choices[0].message.content

def split_legal_output(response_text):
    # Handle case when response doesn't contain expected format
    if "Summary:" not in response_text:
        # Try to extract terms if they exist
        if "Inferred legal terms:" in response_text:
            legal_terms_section = response_text.replace("Relevant legal terms:", "").strip()
            legal_terms = [term.strip() for term in legal_terms_section.split("\n") if term.strip()]
            return legal_terms, ""
        else:
            # If no structured format, return the whole text as summary
            return [], response_text.strip()
    parts = response_text.split("Summary:")
    legal_terms_section = parts[0].replace("Inferred legal terms:", "").strip()
    legal_terms = [term.strip() for term in legal_terms_section.split("\n") if term.strip()]
    summary = parts[1].strip() if len(parts) > 1 else ""
    return legal_terms, summary


class LegalAssistant:
    def __init__(self, excel_file_path, api_key):
        self.excel_file_path = excel_file_path
        self.api_key = api_key
        from groq import Groq
        from langchain_huggingface import HuggingFaceEmbeddings
        self.client = Groq(api_key=self.api_key)
        self.embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        self.load_data()

    def load_data(self):
        """Load legal data and create vector store using FAISS."""
        from langchain_community.vectorstores import FAISS
        from langchain_core.documents import Document
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        df = pd.read_excel(self.excel_file_path, engine='openpyxl')
        documents = []

        for idx, row in df.iterrows():
            content = " ".join([f"{col}: {str(val) if not pd.isna(val) else ''}" for col, val in row.items()])
            documents.append(Document(page_content=content, metadata={"source": f"legal_entry_{idx}"}))

        print(f"Loaded {len(documents)} legal entries.")

        # Split documents for vectorization
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = text_splitter.split_documents(documents)

        # Store vectors using FAISS
        self.vector_store = FAISS.from_documents(chunks, self.embeddings)
        print("Vector store created.")

    def retrieve_context(self, query, k=10):
        """Retrieve relevant legal context from the vector store."""
        docs = self.vector_store.similarity_search(query, k=k)
        return "\n\n".join([doc.page_content for doc in docs])

    def generate_response(self, query):
        """Generate legal response using LLaMA with Groq."""
        context = self.retrieve_context(query)

        system_prompt = """You are a legal assistant providing answers using only the given context.
        Provide exactly 4 most relevant legal sections.
        Format:
        - [Section 1]
        - [Section 2]
        - [Section 3]
        - [Section 4]
        """

        full_prompt = f"""
        Legal Context:
        {context}

        User's legal question: {query}
        """

        response = self.client.chat.completions.create(
            model="llama3-70b-8192",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": full_prompt}
            ],
            temperature=0.2,
            max_tokens=1024,
        )

        # Parse LLaMA's response
        llama_response = response.choices[0].message.content
        #print("LLaMA Output:", llama_response)

        # Return exactly 4 sections
        sections = [line for line in llama_response.split("\n") if line.strip().startswith("-")]
        return sections[:4]


# Step 3: Process Emails
def process_unread_emails(min_content_length=50):
    try:
        # Get unread messages
        messages = get_gmail().get_unread_inbox()

        if not messages:
            print("No emails found in the inbox.")
            return 0

        # Track stats
        skipped_classification = 0
        skipped_length = 0
        new_email_count = 0

        # Preload existing email IDs to avoid duplicate processing
        existing_ids = {email.id for email in ProcessedEmail.query.all()}
        resolved_ids = {complaint.id for complaint in db.session.query(ResolvedComplaint).all()} 

        for message in messages:
            email_id = message.id

            # Skip already processed emails
            if email_id in existing_ids or email_id in resolved_ids:
                continue

            # Extract email content
            email_subject = message.subject if message.subject else ""
            email_body = message.plain if message.plain else ""
            email_text = email_subject + " " + email_body

            if not email_text.strip():
                email_text = "No content"

            # Check minimum content length
            if len(email_text.strip()) < min_content_length and email_text != "No content":
                skipped_length += 1
                continue

            classification = classify_email(email_text)
            if classification.lower() != "legal complaint":
                skipped_classification += 1
                continue

            # Process the email content
            try:
                legal_summary = summarize_legal(email_text) if email_text != "No content" else None
                legal_terms, summary = split_legal_output(legal_summary) if legal_summary else ([], "No content")

                # Get matched IPC sections
                matched_ipc_sections = None
                if summary and summary != "No content":
                    matched_ipc_sections = get_legal_assistant().generate_response(legal_summary)

                matches = []
                if matched_ipc_sections is not None and len(matched_ipc_sections) > 0:
                    matches = [{"section": section} for section in matched_ipc_sections]
                else:
                    print("No sections matched")

                # Store directly in the database
                new_email = ProcessedEmail(
                    id=email_id,
                    sender=message.sender,
                    subject=email_subject,
                    date=message.date,
                    summary=summary if summary else "No content",
                    matches=matches,
                    status="Pending"
                )
                db.session.add(new_email)
                db.session.commit()
                new_email_count += 1

            except Exception as e:
                print(f"Error processing email content: {e}")
                continue

        print(f"Added {new_email_count} new emails to the database")
        print(f"Skipped {skipped_classification} emails due to content restrictions")
        print(f"Skipped {skipped_length} emails due to minimum content length")
        return new_email_count

    except Exception as e:
        print(f"Error in process_unread_emails: {e}")
        return 0


DATABASE_PATH = 'instance/app.db'
engine = create_engine(f'sqlite:///{DATABASE_PATH}')
Session = sessionmaker(bind=engine)

def process_messages_from_db(min_content_length=50):
    sqlalchemy_session = None
    try:
        sqlalchemy_session = Session()

        # Properly wrap the SQL statement using text()
        query = text("SELECT id, from_user, subject, description, date FROM user_complaint;")
        messages = sqlalchemy_session.execute(query).fetchall()

        if not messages:
            print("No messages found in the database.")
            return 0

        # Track processing stats
        skipped_classification = 0
        skipped_length = 0
        new_email_count = 0

        # Fetch existing email IDs
        existing_ids = {email.id for email in sqlalchemy_session.query(ProcessedEmail).all()}
        resolved_ids = {complaint.id for complaint in sqlalchemy_session.query(ResolvedComplaint).all()}

        for email_id, sender, subject, body, email_date in messages:
            email_id = str(email_id)
            # Skip already processed messages
            if email_id in existing_ids or email_id in resolved_ids:
                continue

            email_subject = subject if subject else ""
            email_body = body if body else ""
            email_text = email_subject + " " + email_body
            email_date = email_date if email_date else ""

            # Skip empty content
            if not email_text.strip():
                email_text = "No content"

            # Check content length
            if len(email_text.strip()) < min_content_length and email_text != "No content":
                skipped_length += 1
                continue

            # Classify email content
            classification = classify_email(email_text)
            if classification.lower() != "legal complaint":
                skipped_classification += 1
                continue

            try:
                # Summarize and match legal sections
                legal_summary = summarize_legal(email_text) if email_text != "No content" else None
                legal_terms, summary = split_legal_output(legal_summary) if legal_summary else ([], "No content")

                # Get matched sections from LLaMA
                matched_ipc_sections = []
                if summary != "No content":
                    matched_ipc_sections = get_legal_assistant().generate_response(legal_summary)

                # Transform to the expected format
                matches = [{"section": section} for section in matched_ipc_sections] if matched_ipc_sections else []

                # Create and store new entry
                new_email = ProcessedEmail(
                    id=str(email_id),
                    user_complaint_id=int(email_id),
                    sender=sender,
                    subject=email_subject,
                    date=email_date,
                    summary=summary if summary else "No content",
                    matches=matches,
                    status="Pending"
                )
                
                sqlalchemy_session.add(new_email)
                sqlalchemy_session.commit()
                new_email_count += 1

            except Exception as e:
                print(f"Error processing message content: {e}")
                sqlalchemy_session.rollback()  # Rollback if error occurs
                continue

        print(f"Added {new_email_count} new messages to the database")
        print(f"Skipped {skipped_length} messages due to minimum content length")
        print(f"Skipped {skipped_classification} messages due to content restrictions")
        return new_email_count

    except Exception as e:
        print(f"Error in process_messages_from_db: {e}")
        return 0

    finally:
        if sqlalchemy_session:
            sqlalchemy_session.close()


# Step 4: Get Section Summary
def get_summary_for_section(section):
    match = re.search(r"Section (\d+\(?\d*\)?)", section)
    
    if not match:
        print("Section number not found")
        return "Invalid section format"

    section_number = match.group(1)  # Extract section number
    print(f"Extracted Section Number: {section_number}")

    # Ensure section_number is found before filtering the DataFrame
    df = get_bns_reference_dataframe()
    row = df[df['section'] == section_number]

    if not row.empty:
        description = row.iloc[0]['description']
        from proceed import Summarizer
        summarizer = Summarizer()
        return summarizer.summarize(description)
    else:
        return f"No description found for section {section_number}"


# -----------------------------
# ✅ Routes
# ----------------------------

@app.route('/emails', methods=['GET'])
@require_roles('admin')
def get_emails():
    """Fetch processed emails from the database, sorted by date (newest first)."""
    # Fetch the remaining processed emails (those not resolved)
    emails = ProcessedEmail.query.order_by(ProcessedEmail.date.desc()).all()
    
    # Format the emails for response
    email_list = [{
        "id": email.id,
        "sender": email.sender,
        "subject": email.subject,
        "date": email.date,
        "summary": email.summary,
        "matches": email.matches,
        "status": email.status,
    } for email in emails]

    return jsonify({"emails": email_list, "count": len(email_list)})


@app.route('/update_status/<email_id>', methods=['POST'])
@require_roles('admin')
def update_email_status(email_id):
    """Update the status of an email"""
    email = db.session.get(ProcessedEmail, email_id)
    if not email:
        return jsonify({"error": "Email not found"}), 404

    data = request.json
    new_status = data.get("status")
    authority_name = data.get("authority")  # Use "authority" instead of "authority_name" to match frontend

    valid_statuses = ["Pending", "Forwarded"]
    if new_status not in valid_statuses:
        return jsonify({"error": f"Invalid status. Allowed values: {', '.join(valid_statuses)}"}), 400

    email.status = new_status

    if new_status == "Forwarded":
        if not authority_name:
            return jsonify({"error": "Authority name is required when forwarding"}), 400
        authorities = Authority.query.filter_by(name=authority_name).all()
        if len(authorities) != 1:
            return jsonify({
                "error": "Authority name is missing or ambiguous; use a unique authority name."
            }), (409 if authorities else 404)
        email.authority_id = authorities[0].id
        email.authority_name = authorities[0].name
    else:
        email.authority_id = None
        email.authority_name = "None"

    if email.user_complaint_id is not None:
        complaint = db.session.get(UserComplaint, email.user_complaint_id)
        if complaint:
            complaint.status = new_status
    db.session.commit()

    return jsonify({"message": f"Email {email_id} status updated to {new_status} with authority {authority_name}"}), 200



@app.route('/reload', methods=['GET'])
@require_roles('admin')
def reload_emails():
    """Reload emails from both Gmail and SQLite database, then store in the database."""
    email_count_gmail = process_unread_emails()
    email_count_db = process_messages_from_db()  # New function for SQLite

    total_count = email_count_gmail + email_count_db
    return jsonify({
        "success": True,
        "message": f"Processed {total_count} new emails/messages",
        "gmail_count": email_count_gmail,
        "db_count": email_count_db
})

@app.route('/get_summary', methods=['GET'])
def get_summary():
    """Returns summary for a given BNS section."""
    section = request.args.get('section')
    return jsonify({"summary": get_summary_for_section(section)})

@app.route('/debug', methods=['GET'])
@require_roles('admin')
def debug_info():
    """Returns debugging info about emails and database."""
    return jsonify({
        "email_count": len(processed_emails),
        "processed_email_subjects": [email["subject"] for email in processed_emails[:5]] if processed_emails else []
    })


# ----------------------
# ✅ ADMIN SIDE ROUTES
#-----------------------

@app.route('/api/admin/login', methods=['POST'])
def login_admin():
    """Handles admin login."""
    data = request.json

    admin_email = os.getenv("ADMIN_EMAIL")
    admin_password_hash = os.getenv("ADMIN_PASSWORD_HASH")
    if not admin_email or not admin_password_hash:
        return jsonify({"message": "Admin authentication is not configured"}), 503

    email = data.get("email", "") if isinstance(data, dict) else ""
    password = data.get("password", "") if isinstance(data, dict) else ""
    if isinstance(email, str) and isinstance(password, str) and email == admin_email and check_password_hash(admin_password_hash, password):
        token = issue_access_token(subject=admin_email, role="admin", email=admin_email)
        return jsonify({
            "message": "Login successful!",
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": app.config["ACCESS_TOKEN_TTL_SECONDS"],
            "role": "admin",
        }), 200

    return jsonify({"message": "Invalid credentials"}), 401

# Add a new authority
@app.route('/add_authority', methods=['POST'])
@require_roles('admin')
def add_authority():
    data = request.json

    # Validate required fields
    required_fields = ["name", "email", "password", "state"]
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing required fields"}), 400

    # Hash the password before storing
    hashed_password = generate_password_hash(data["password"])  # Ensure it's a string

    new_authority = Authority(
        name=data["name"],
        email=data["email"],
        password_hash=hashed_password,  # ✅ Corrected field name
        state=data["state"]
    )

    try:
        db.session.add(new_authority)
        db.session.commit()
        return jsonify({"message": "Authority added successfully"}), 201
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Authority ID or Email already exists"}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"An error occurred: {str(e)}"}), 500
    
@app.route('/get_authorities', methods=['GET'])
@require_roles('admin')
def get_authorities():
    authorities = Authority.query.all()
    return jsonify([
        {
            "id": a.id,
            "name": a.name,
            "email": a.email,
            "state": a.state
        }
        for a in authorities
    ])


# ------------------
# ✅ USER SIDE ROUTES
# ------------------
@app.route('/register_user', methods=['POST'])
@limiter.limit("5 per hour")
def register_user():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid registration payload"}), 400

    full_name = data.get('full_name')
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')

    if not all(isinstance(value, str) and value.strip() for value in (full_name, username, email, password)):
        return jsonify({'error': 'Please provide all required fields'}), 400
    full_name, username, email = full_name.strip(), username.strip(), email.strip().lower()
    if len(full_name) > 100 or len(username) < 6 or len(username) > 50:
        return jsonify({"error": "Invalid name or username length"}), 400
    if len(email) > 100 or not re.fullmatch(r"[^@\\s]+@[^@\\s]+\\.[^@\\s]+", email):
        return jsonify({"error": "Please provide a valid email address"}), 400
    if not is_valid_new_password(password):
        return jsonify({"error": "Password must be between 10 and 128 characters."}), 400

    user_exists = User.query.filter((User.username == username) | (User.email == email)).first()
    if user_exists:
        return jsonify({'error': 'Username or email already exists'}), 400

    new_user = User(
        full_name=full_name,
        username=username,
        email=email,
        email_verified=False,
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.flush()

    now = datetime.utcnow()
    ip_hash = hashlib.sha256((request.remote_addr or "unknown").encode("utf-8")).hexdigest()
    code = generate_reset_code()
    challenge = EmailVerificationChallenge(
        user_id=new_user.id,
        token_hash=hash_reset_code(code, app.secret_key),
        request_ip_hash=ip_hash,
        created_at=now,
        expires_at=now + timedelta(minutes=10),
    )
    db.session.add(challenge)
    db.session.commit()

    try:
        get_gmail().send_message(
            to=new_user.email,
            sender=os.getenv("PASSWORD_RESET_SENDER", "alaas072424@gmail.com"),
            subject="Verify your ALAAS email address",
            msg_plain=(
                f"Your ALAAS email verification code is {code}. "
                "It expires in 10 minutes and can be used only once. "
                "If you did not create this account, you can ignore this email."
            ),
        )
    except Exception:
        app.logger.exception("Registration verification email delivery failed")
        return jsonify({
            "message": "Account created but verification email could not be sent. Request a new code.",
            "verification_required": True,
        }), 503

    return jsonify({
        "message": "Registration successful. Verify your email address to activate your account.",
        "verification_required": True,
    }), 201


@app.route('/email-verification/request', methods=['POST'])
@limiter.limit("5 per hour")
def request_email_verification():
    data = request.get_json(silent=True)
    username = data.get("username") if isinstance(data, dict) else None
    generic_response = {
        "message": "If the account needs verification, a code has been sent to its registered email."
    }
    if not isinstance(username, str) or len(username) > 50:
        return jsonify(generic_response), 200

    user = User.query.filter_by(username=username.strip()).first()
    if user is None or user.email_verified:
        return jsonify(generic_response), 200

    now = datetime.utcnow()
    recent = EmailVerificationChallenge.query.filter_by(user_id=user.id).filter(
        EmailVerificationChallenge.created_at >= now - timedelta(hours=1)
    ).count()
    if recent >= 3:
        return jsonify(generic_response), 200

    EmailVerificationChallenge.query.filter_by(
        user_id=user.id, used_at=None
    ).update({"used_at": now}, synchronize_session=False)
    code = generate_reset_code()
    ip_hash = hashlib.sha256((request.remote_addr or "unknown").encode("utf-8")).hexdigest()
    challenge = EmailVerificationChallenge(
        user_id=user.id,
        token_hash=hash_reset_code(code, app.secret_key),
        request_ip_hash=ip_hash,
        created_at=now,
        expires_at=now + timedelta(minutes=10),
    )
    db.session.add(challenge)
    db.session.commit()
    try:
        get_gmail().send_message(
            to=user.email,
            sender=os.getenv("PASSWORD_RESET_SENDER", "alaas072424@gmail.com"),
            subject="Verify your ALAAS email address",
            msg_plain=f"Your ALAAS email verification code is {code}. It expires in 10 minutes and can be used only once.",
        )
    except Exception:
        app.logger.exception("Email verification resend failed")
    return jsonify(generic_response), 200


@app.route('/email-verification/confirm', methods=['POST'])
@limiter.limit("10 per hour")
def confirm_email_verification():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    username = data.get("username")
    code = data.get("code")
    if not isinstance(username, str) or not isinstance(code, str) or not re.fullmatch(r"\\d{6}", code.strip()):
        return jsonify({"error": "Invalid or expired verification code."}), 400

    user = User.query.filter_by(username=username.strip()).first()
    if user is None:
        return jsonify({"error": "Invalid or expired verification code."}), 400
    if user.email_verified:
        return jsonify({"message": "Email address is already verified."}), 200

    now = datetime.utcnow()
    challenge = EmailVerificationChallenge.query.filter_by(
        user_id=user.id, used_at=None
    ).filter(
        EmailVerificationChallenge.expires_at > now
    ).order_by(EmailVerificationChallenge.created_at.desc()).first()
    if challenge is None or challenge.attempts >= 5:
        return jsonify({"error": "Invalid or expired verification code."}), 400
    if not verify_reset_code(code.strip(), challenge.token_hash, app.secret_key):
        challenge.attempts += 1
        db.session.commit()
        return jsonify({"error": "Invalid or expired verification code."}), 400

    user.email_verified = True
    EmailVerificationChallenge.query.filter_by(
        user_id=user.id, used_at=None
    ).update({"used_at": now}, synchronize_session=False)
    db.session.commit()
    return jsonify({"message": "Email address verified successfully. You can now log in."}), 200



    data = request.get_json()
    full_name = data.get('full_name')
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')

    if not full_name or not username or not email or not password:
        return jsonify({'error': 'Please provide all required fields'}), 400

    user_exists = User.query.filter((User.username == username) | (User.email == email)).first()
    if user_exists:
        return jsonify({'error': 'Username or email already exists'}), 400

    # Hash the password before saving
    new_user = User(full_name=full_name, username=username, email=email,)
    new_user.set_password(password)  # Hashing password before storing

    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'User registered successfully'}), 201


@app.route('/login_user', methods=['POST'])
def login_user():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'Please provide both username and password'}), 400

    # Retrieve user by username
    user = User.query.filter_by(username=username).first()
    
    # Check if user exists and password matches
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid username or password'}), 401
    if not user.email_verified:
        return jsonify({'error': 'Please verify your registered email address before logging in.'}), 403

    token = issue_access_token(
        subject=user.id,
        role="citizen",
        username=user.username,
        token_version=user.token_version,
    )
    return jsonify({
        'message': 'Login successful',
        'username': user.username,
        'access_token': token,
        'token_type': 'Bearer',
        'expires_in': app.config["ACCESS_TOKEN_TTL_SECONDS"],
        'role': 'citizen',
    }), 200


@app.route('/password-reset/request', methods=['POST'])
def request_password_reset():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    username = data.get("username")
    if not isinstance(username, str) or len(username) > 50:
        username = None
    now = datetime.utcnow()
    ip_hash = hashlib.sha256((request.remote_addr or "unknown").encode("utf-8")).hexdigest()
    generic_response = {
        "message": "If the account exists, reset instructions have been sent to its registered email address."
    }

    PasswordResetChallenge.query.filter(
        PasswordResetChallenge.created_at < now - timedelta(days=7)
    ).delete(synchronize_session=False)

    recent_ip_requests = PasswordResetChallenge.query.filter_by(
        request_ip_hash=ip_hash
    ).filter(PasswordResetChallenge.created_at >= now - timedelta(hours=1)).count()
    if recent_ip_requests >= 5:
        db.session.commit()
        return jsonify(generic_response), 200

    user = User.query.filter_by(username=username).first() if isinstance(username, str) else None
    challenge = PasswordResetChallenge(
        request_ip_hash=ip_hash,
        created_at=now,
    )
    reset_code = None

    if user is not None:
        recent_user_requests = PasswordResetChallenge.query.filter_by(
            user_id=user.id
        ).filter(PasswordResetChallenge.created_at >= now - timedelta(hours=1)).count()
        if recent_user_requests < 3:
            PasswordResetChallenge.query.filter_by(
                user_id=user.id, used_at=None
            ).update({"used_at": now}, synchronize_session=False)
            reset_code = generate_reset_code()
            challenge.user_id = user.id
            challenge.token_hash = hash_reset_code(reset_code, app.secret_key)
            challenge.expires_at = now + timedelta(minutes=10)

    db.session.add(challenge)
    db.session.commit()

    if reset_code is not None and user is not None:
        try:
            get_gmail().send_message(
                to=user.email,
                sender=os.getenv("PASSWORD_RESET_SENDER", "alaas072424@gmail.com"),
                subject="ALAAS password reset code",
                msg_plain=(
                    f"Your ALAAS password reset code is {reset_code}. "
                    "It expires in 10 minutes and can be used only once. "
                    "If you did not request this, you can ignore this email."
                ),
            )
        except Exception:
            # Do not expose delivery failures or the account's existence to the caller.
            challenge.used_at = datetime.utcnow()
            db.session.commit()

    return jsonify(generic_response), 200


@app.route('/password-reset/confirm', methods=['POST'])
def confirm_password_reset():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    username = data.get("username")
    reset_code = data.get("code")
    new_password = data.get("new_password")

    if not is_valid_new_password(new_password):
        return jsonify({"error": "Password must be between 10 and 128 characters."}), 400
    if not isinstance(username, str) or not isinstance(reset_code, str):
        return jsonify({"error": "Invalid or expired reset code."}), 400

    user = User.query.filter_by(username=username).first()
    if user is None:
        return jsonify({"error": "Invalid or expired reset code."}), 400

    now = datetime.utcnow()
    challenge = PasswordResetChallenge.query.filter_by(
        user_id=user.id,
        used_at=None,
    ).filter(
        PasswordResetChallenge.token_hash.isnot(None),
        PasswordResetChallenge.expires_at > now,
    ).order_by(PasswordResetChallenge.created_at.desc()).first()

    if challenge is None or challenge.attempts >= 5:
        return jsonify({"error": "Invalid or expired reset code."}), 400

    if not verify_reset_code(reset_code.strip(), challenge.token_hash, app.secret_key):
        challenge.attempts += 1
        db.session.commit()
        return jsonify({"error": "Invalid or expired reset code."}), 400

    user.set_password(new_password)
    user.token_version += 1
    PasswordResetChallenge.query.filter_by(
        user_id=user.id,
        used_at=None,
    ).update({"used_at": now}, synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "Password reset successfully. Please log in again."}), 200


# Legacy endpoints remain disabled to prevent username-only password resets.
@app.route('/verify_user', methods=['POST'])
def verify_user():
    return jsonify({"error": "Use /password-reset/request."}), 410


@app.route('/reset_password', methods=['POST'])
def reset_password():
    return jsonify({"error": "Use /password-reset/confirm."}), 410
    
@app.route('/register_complaint', methods=['POST'])
@require_roles('citizen')
def register_complaint():
    data = request.get_json(silent=True) or {}
    subject = data.get("subject")
    description = data.get("description")
    # Citizens cannot choose or escalate complaint workflow status.
    status = "pending"

    try:
        user_id = int(g.current_principal["sub"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid citizen identity"}), 401
    user = db.session.get(User, user_id)
    if user is None or g.current_principal.get("token_version", 0) != user.token_version:
        return jsonify({"error": "Citizen session is no longer valid"}), 401
    from_user = user.username

    # Get system's current date and time
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not all([ subject, description]):
        return jsonify({"message": "All fields are required"}), 400

    try:
        new_complaint = UserComplaint(
            from_user=from_user,
            subject=subject,
            description=description,
            status=status,
            date=current_time
        )
        db.session.add(new_complaint)
        db.session.commit()

        return jsonify({"message": "Complaint registered successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
    
@app.route('/view_user_complaints', methods=['GET'])
@require_roles('citizen')
def view_user_complaints():
    try:
        user_id = int(g.current_principal["sub"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid citizen identity"}), 401
    user = db.session.get(User, user_id)
    if user is None or g.current_principal.get("token_version", 0) != user.token_version:
        return jsonify({"error": "Citizen session is no longer valid"}), 401

    complaints = UserComplaint.query.filter(
        citizen_complaint_filter(UserComplaint, user.username)
    ).all()

    complaints_data = [
        {
            'id': c.id,
            'from_user': c.from_user,
            'subject': c.subject,
            'description': c.description,
            'status': c.status
        } for c in complaints
    ]

    return jsonify(complaints_data), 200

# ----------------------
# ✅ AUTHORITY SIDE ROUTES
# ----------------------

@app.route('/login_authority', methods=['POST'])
def login_authority():
    data = request.get_json(silent=True) or {}
    name = data.get('name')
    password = data.get('password')

    matching_authorities = Authority.query.filter_by(name=name).all()
    authority = matching_authorities[0] if len(matching_authorities) == 1 else None
    if authority and authority.check_password(password):
        token = issue_access_token(
            subject=authority.id,
            role="authority",
            authority_name=authority.name,
            token_version=authority.token_version,
        )
        return jsonify({
            'message': 'Login successful',
            'authority_name': authority.name,
            'authority_id': authority.id,
            'access_token': token,
            'token_type': 'Bearer',
            'expires_in': app.config["ACCESS_TOKEN_TTL_SECONDS"],
            'role': 'authority',
        }), 200

    return jsonify({'message': 'Invalid credentials'}), 401



@app.route('/view_authority_complaints', methods=['GET'])
@require_roles('authority')
def view_authority_complaints():
    authority = _current_authority()
    if authority is None:
        return jsonify({"error": "Authority account no longer exists"}), 401
    complaints = ProcessedEmail.query.filter(
        _authority_assignment_filter(ProcessedEmail, authority)
    ).all()

    if not complaints:
        return jsonify({"message": "No complaints found"}), 200

    complaints_data = [
        {
            'id': c.id,
            'sender': c.sender,
            'subject': c.subject,
            'date': c.date,
            'summary': c.summary,  # Email summary
            'matches': json.loads(c.matches) if isinstance(c.matches, str) else c.matches,  # Ensure JSON format
            'status': c.status
        } for c in complaints
    ]

    return jsonify(complaints_data), 200

def process_notification_outbox(batch_size=25, max_attempts=5):
    """Deliver queued notifications with bounded retries (at-least-once)."""
    now = datetime.utcnow()
    stale_lock = now - timedelta(minutes=10)

    # Recover jobs abandoned by a worker that exited while sending.
    NotificationOutbox.query.filter(
        NotificationOutbox.status == "processing",
        NotificationOutbox.locked_at < stale_lock,
    ).update(
        {"status": "pending", "locked_at": None},
        synchronize_session=False,
    )
    db.session.commit()

    event_ids = [
        row.id for row in NotificationOutbox.query.filter(
            NotificationOutbox.status == "pending",
            NotificationOutbox.next_attempt_at <= now,
        ).order_by(NotificationOutbox.created_at.asc()).limit(batch_size).all()
    ]

    sent = 0
    retried = 0
    permanently_failed = 0
    for event_id in event_ids:
        claimed = NotificationOutbox.query.filter(
            NotificationOutbox.id == event_id,
            NotificationOutbox.status == "pending",
            NotificationOutbox.next_attempt_at <= datetime.utcnow(),
        ).update(
            {
                "status": "processing",
                "locked_at": datetime.utcnow(),
                "attempts": NotificationOutbox.attempts + 1,
            },
            synchronize_session=False,
        )
        db.session.commit()
        if claimed != 1:
            continue

        event = db.session.get(NotificationOutbox, event_id)
        if event is None:
            continue

        try:
            get_gmail().send_message(
                to=event.recipient_email,
                sender=os.getenv("NOTIFICATION_SENDER", "alaas072424@gmail.com"),
                subject=event.subject,
                msg_plain=event.body,
            )
        except Exception as exc:
            event.status = retry_state(event.attempts, max_attempts)
            event.next_attempt_at = datetime.utcnow() + retry_delay(event.attempts)
            event.locked_at = None
            # Store only the exception class; provider errors can contain addresses or tokens.
            event.last_error = type(exc).__name__[:100]
            if event.status == "failed":
                permanently_failed += 1
            else:
                retried += 1
            db.session.commit()
            app.logger.warning(
                "Notification delivery failed for event %s (attempt %s)",
                event.id,
                event.attempts,
            )
        else:
            event.status = "sent"
            event.sent_at = datetime.utcnow()
            event.locked_at = None
            event.last_error = None
            db.session.commit()
            sent += 1

    return {
        "sent": sent,
        "retry_scheduled": retried,
        "permanently_failed": permanently_failed,
    }


@app.route('/update_authority_complaint_status', methods=['PUT'])
@require_roles('authority')
def update_authority_complaint_status():
    data = request.get_json(silent=True) or {}
    requested_status = str(data.get('status', '')).strip().lower()
    status_map = {
        "forwarded": "forwarded",
        "resolved": "resolved",
        "rejected": "rejected",
        "in progress": "in progress",
    }
    new_status = status_map.get(requested_status)
    complaint_id = data.get('complaint_id')
    authority = _current_authority()
    if authority is None:
        return jsonify({"error": "Authority account no longer exists"}), 401
    if new_status is None or not complaint_id:
        return jsonify({'error': 'A valid status and complaint_id are required'}), 400
    processed_email = ProcessedEmail.query.filter(
        ProcessedEmail.id == str(complaint_id),
        _authority_assignment_filter(ProcessedEmail, authority),
    ).first()

    if not processed_email:
        return jsonify({'error': 'Processed email not found'}), 404

    # Migrate a unique legacy name-only assignment to the stable authority ID.
    processed_email.authority_id = authority.id
    processed_email.status = new_status

    if processed_email.user_complaint_id is not None:
        user_complaint = db.session.get(UserComplaint, processed_email.user_complaint_id)
        if user_complaint is not None:
            user_complaint.status = new_status

    # Keep non-terminal status changes in the active queue.
    if new_status not in {"resolved", "rejected"}:
        db.session.commit()
        return jsonify({'message': 'Complaint status updated.'}), 200

    # Queue the notification in the same transaction as the status change.
    # Citizen complaints store a username in from_user, not an email address.
    recipient = None
    if new_status == "resolved":
        if processed_email.user_complaint_id is not None:
            linked_complaint = db.session.get(
                UserComplaint, processed_email.user_complaint_id
            )
            if linked_complaint is not None:
                citizen = User.query.filter_by(
                    username=linked_complaint.from_user
                ).first()
                recipient = valid_recipient(citizen.email) if citizen else None
        else:
            recipient = valid_recipient(processed_email.sender)

        if recipient:
            event_id = resolution_event_id(processed_email.id)
            if db.session.get(NotificationOutbox, event_id) is None:
                db.session.add(NotificationOutbox(
                    id=event_id,
                    recipient_email=recipient,
                    subject=NOTIFICATION_SUBJECT,
                    body=resolution_notification_body(
                        processed_email.subject, processed_email.date
                    ),
                ))
        else:
            app.logger.warning(
                "No registered recipient email found for resolved complaint %s",
                processed_email.id,
            )

    # Move terminal states to the resolved table.
    resolved_complaint = ResolvedComplaint(
        id=processed_email.id,
        sender=processed_email.sender,
        subject=processed_email.subject,
        date=processed_email.date,
        summary=processed_email.summary,
        matches=processed_email.matches,
        status=new_status,
        authority_name=processed_email.authority_name
    )
    db.session.add(resolved_complaint)
   
    # Delete the processed email after saving it to ResolvedComplaint
    db.session.delete(processed_email)

    # Commit all changes
    db.session.commit()

    return jsonify({
        'message': 'Status updated and complaint moved to ResolvedComplaint table.',
        'notification_queued': bool(
            new_status == "resolved" and recipient
        ),
    }), 200


#------------
# ✅ CHATBOT
#------------
class LegalChatbot:
    def __init__(self, excel_file_path, api_key=None):
        """
        Initialize the legal chatbot using an Excel knowledge base
        """
        self.excel_file_path = excel_file_path
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY is not configured")
        from groq import Groq
        from langchain_huggingface import HuggingFaceEmbeddings
        self.client = Groq(api_key=self.api_key)
        self.embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        self.load_data()

    def load_data(self):
        """Load legal information from Excel and create a vector store."""
        print(f"Loading data from {self.excel_file_path}...")
        try:
            df = pd.read_excel(self.excel_file_path, engine='openpyxl')
        except FileNotFoundError:
            print(f"ERROR: Excel file not found at {self.excel_file_path}")
            return  # Stop loading if the file isn't found
        except Exception as e:
            print(f"Error with openpyxl: {e}")
            try:
                df = pd.read_excel(self.excel_file_path, engine='xlrd')
            except Exception as e2:
                print(f"Error with xlrd: {e2}")
                df = pd.read_excel(self.excel_file_path)

        print(f"Loaded database with {len(df)} rows and {len(df.columns)} columns")

        from langchain_community.vectorstores import FAISS
        from langchain_core.documents import Document
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        documents = []
        for idx, row in df.iterrows():
            try:
                clean_row = {}
                for col, val in row.items():
                    if pd.isna(val):
                        clean_row[col] = ""
                    else:
                        try:
                            clean_row[col] = str(val)
                        except UnicodeEncodeError:
                            clean_row[col] = str(val).encode('utf-8', 'replace').decode('utf-8')

                content = " ".join([f"{col}: {clean_val}" for col, clean_val in clean_row.items()])
                documents.append(Document(page_content=content, metadata={"source": f"legal_entry_{idx}"}))
            except Exception as e:
                print(f"Skipping row {idx} due to error: {e}")

        print(f"Created {len(documents)} documents")

        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = text_splitter.split_documents(documents)

        print(f"Split into {len(chunks)} chunks")
        self.vector_store = FAISS.from_documents(chunks, self.embeddings)
        print(f"Created vector store with {len(chunks)} chunks")

    def get_relevant_context(self, query, k=5):
        """Retrieve relevant context from the vector store."""
        docs = self.vector_store.similarity_search(query, k=k)
        contexts = [doc.page_content for doc in docs]
        return "\n\n".join(contexts)

    def generate_response(self, query, system_prompt=None):
        """Generate a legal response, returning a list of points."""
        # Check for greetings
        greeting_patterns = [r"\bhello\b", r"\bhi\b", r"\bgreetings\b", r"\bhey\b"]  # Add more if needed
        if any(re.search(pattern, query.lower()) for pattern in greeting_patterns):
            return ["Hello! How can I assist you with your legal questions today?"]

        context = self.get_relevant_context(query)

        if system_prompt is None:
            system_prompt = """You are a helpful legal assistant that provides information based ONLY on the provided context.
            Format your response like this:

            Here is the answer to the user's legal question:

            **[Legal Topic]:**
            - [Point 1]
            - [Point 2]
            ...
            Remember to extract the topic and create points.
            If the context doesn't contain relevant information, reply with "I don't have enough information to address this question. Please consult with a qualified attorney."
            Do not make up legal information or use external knowledge.
            """

        full_prompt = f"""
        Legal Context:
        {context}

        User's legal question: {query}
        """

        chat_completion = self.client.chat.completions.create(
            model="llama3-70b-8192",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": full_prompt}
            ],
            temperature=0.2,
            max_tokens=1024,
        )

        response_text = chat_completion.choices[0].message.content

        # Parse the response and extract the information
        try:
            # Split by lines
            lines = response_text.split('\n')
            points = []
            topic = None

            # Check if the response starts with "Here is the answer to the user's legal question:"
            if lines and "Here is the answer to the user's legal question:" in lines[0]:
                points.append(lines[0])  # Add the introductory line

                # Extract the topic
                for line in lines[1:]:
                    if line.startswith("**"):
                        topic = line.replace("**", "").strip()
                        points.append(f"* {topic}")  # Add the topic

                # Collect other information
                for line in lines[1:]:
                    line = line.strip()
                    if line.startswith("-"):
                        points.append(line.replace("-", "•").strip())
            else:
                return ["I'm sorry, I couldn't understand the response."]


            return points

        except Exception as e:
            print(f"Error parsing response: {e}")
            return ["I encountered an error processing your request."]

def get_legal_chatbot():
    """Initialize the public legal chatbot only when its endpoint is used."""
    global legal_chatbot
    if legal_chatbot is None:
        if not API_KEY:
            raise RuntimeError("GROQ_API_KEY is not configured")
        excel_file = str(Path(__file__).resolve().parent / "BNS_off.xlsx")
        if not Path(excel_file).is_file():
            raise RuntimeError("BNS knowledge base is unavailable")
        legal_chatbot = LegalChatbot(excel_file, api_key=API_KEY)
    return legal_chatbot


@app.route('/ask', methods=['POST'])
@limiter.limit("10 per minute")
def ask():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request payload"}), 400
    legal_question = data.get('question', '')

    if not isinstance(legal_question, str) or not legal_question.strip():
        return jsonify({"error": "No legal question provided"}), 400
    if len(legal_question) > 5000:
        return jsonify({"error": "Question exceeds the allowed length"}), 400

    try:
        chatbot = get_legal_chatbot()
    except Exception:
        app.logger.exception("Legal chatbot initialization failed")
        return jsonify({"error": "Legal chatbot is temporarily unavailable"}), 503

    try:
        response = chatbot.generate_response(legal_question)
        if isinstance(response, list):
            response = " ".join(response)
        return jsonify({"response": response})
    except Exception:
        app.logger.exception("Legal chatbot request failed")
        return jsonify({"error": "Unable to process the legal question right now"}), 500

# -------------------------------
# ✅ EVIDENCE COLLECTION ROUTES
# -------------------------------
@app.route('/complaints', methods=['GET'])
@require_roles('authority')
def get_complaints():
    authority = _current_authority()
    if authority is None:
        return jsonify({"error": "Authority account no longer exists"}), 401
    complaints = Report.query.filter(
        authority_report_filter(Report, authority.id)
    ).all()
    return jsonify([{
        "id": c.id,
        "title": c.title,
        "description": c.description,
        "location": c.location,
        "time": c.time,
        "image_url": f"/complaints/{c.id}/evidence" if c.image_url else None
    } for c in complaints])

@app.route('/complaints/<int:id>', methods=['GET'])
@require_roles('authority')
def get_complaint(id):
    authority = _current_authority()
    if authority is None:
        return jsonify({"error": "Authority account no longer exists"}), 401
    complaint = Report.query.filter_by(id=id, authority_id=authority.id).first_or_404()
    image_url = (
        request.host_url.rstrip('/') + f"/complaints/{complaint.id}/evidence"
        if complaint.image_url else None
    )
    return jsonify({
        "id": complaint.id,
        "title": complaint.title,
        "description": complaint.description,
        "location": complaint.location,
        "time": complaint.time,
        "image_url": image_url
    })

@app.route('/complaints/<int:report_id>/evidence', methods=['GET'])
@require_roles('authority')
def serve_report_evidence(report_id):
    authority = _current_authority()
    if authority is None:
        abort(401)
    report = Report.query.filter_by(
        id=report_id,
        authority_id=authority.id,
    ).first_or_404()
    if not report.image_url:
        abort(404)
    if not re.fullmatch(r"[0-9a-f]{32}\.(?:png|jpg|webp)", report.image_url):
        abort(404)
    image_path = PRIVATE_EVIDENCE_DIR / report.image_url
    if image_path.is_symlink() or image_path.resolve().parent != PRIVATE_EVIDENCE_DIR:
        abort(404)
    if not image_path.is_file():
        abort(404)
    try:
        _, mime_type = detect_image_type(image_path.read_bytes())
    except ValueError:
        abort(404)
    response = send_file(
        image_path,
        mimetype=mime_type,
        as_attachment=False,
        download_name=image_path.name,
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.route('/complaints', methods=['POST'])
@require_roles('authority')
def create_complaint():
    authority = _current_authority()
    if authority is None:
        return jsonify({"error": "Authority account no longer exists"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid complaint payload"}), 400

    stored_filename = None
    try:
        title = data.get("title")
        description = data.get("description")
        location = data.get("location")
        time_value = data.get("time")
        image_data = data.get("image_url")

        if not all(isinstance(value, str) and value.strip() for value in
                   (title, description, location, time_value)):
            return jsonify({"error": "Title, description, location, and time are required"}), 400
        if len(title) > 100 or len(description) > 10000 or len(location) > 200:
            return jsonify({"error": "One or more complaint fields exceed the allowed length"}), 400
        if not isinstance(image_data, str) or not image_data:
            return jsonify({"error": "A valid evidence image is required"}), 400

        time_obj = datetime.fromisoformat(time_value)
        stored_filename = store_evidence_image(
            image_data, PRIVATE_EVIDENCE_DIR, MAX_EVIDENCE_BYTES
        )

        complaint = Report(
            title=title.strip(),
            description=description.strip(),
            location=location.strip(),
            time=time_obj.isoformat(),
            image_url=stored_filename,
            authority_id=authority.id,
        )
        db.session.add(complaint)
        db.session.commit()

        image_url = (
            request.host_url.rstrip('/') + f"/complaints/{complaint.id}/evidence"
            if stored_filename else None
        )
        return jsonify({
            "message": "Complaint registered successfully!",
            "complaint_id": complaint.id,
            "image_url": image_url,
        }), 201
    except ValueError as exc:
        db.session.rollback()
        if stored_filename:
            (PRIVATE_EVIDENCE_DIR / stored_filename).unlink(missing_ok=True)
        return jsonify({"error": str(exc)}), 400
    except Exception:
        db.session.rollback()
        if stored_filename:
            (PRIVATE_EVIDENCE_DIR / stored_filename).unlink(missing_ok=True)
        app.logger.exception("Failed to store evidence report")
        return jsonify({"message": "Failed to register complaint."}), 400
    

# Run the Flask app
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port, debug=False)