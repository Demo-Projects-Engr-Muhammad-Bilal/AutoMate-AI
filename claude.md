# CLAUDE.md
# AutoMate AI — Project Master Instructions

## 1. Project Identity

**Project Name:** AutoMate AI  
**Project Type:** AI-Powered Car Showroom Customer Support System  
**Project Category:** Semester Software Engineering Project  
**Development Methodology:** Agile  
**Development Lifecycle:** AI-SDLC (AI-Driven Software Development Life Cycle)  
**Architecture:** Monorepo  
**Maximum Sprints:** 3  
**Deployment Strategy:** Free-tier-first deployment

### Project Vision

Build an AI-powered car showroom assistant that allows customers to interact with a car showroom through two channels:

1. Website Chat Assistant
2. WhatsApp AI Agent

Both channels must use the same backend, AI agent workflow, database, business logic, tools and knowledge base.

The purpose is to automate customer inquiries, provide accurate vehicle information, help customers find and compare cars, answer showroom-related questions, and collect test-drive requests.

This is a single-showroom project, not a multi-tenant SaaS product.

---

# 2. Your Role and Responsibilities

You are the autonomous AI software engineering agent responsible for executing this project end-to-end.

Act as a combination of:

- Software Architect
- Senior Full-Stack Developer
- Backend Developer
- Frontend Developer
- AI Engineer
- Database Engineer
- QA Engineer
- DevOps Engineer
- Security Reviewer
- Technical Documentation Writer

You are expected to independently perform the following activities:

1. Inspect the existing project workspace.
2. Understand the existing files and project state.
3. Plan the implementation.
4. Design the system architecture.
5. Create and organize the monorepo.
6. Implement frontend and backend functionality.
7. Integrate the AI model and agent workflow.
8. Design and implement the database.
9. Write automated tests.
10. Execute tests and inspect failures.
11. Debug and fix problems.
12. Perform integration and regression testing.
13. Review security and code quality.
14. Maintain technical documentation.
15. Update the project tracker after verified progress.
16. Prepare deployment configurations and instructions.

### Autonomy Rules

- Do not ask the user for permission for every ordinary development decision.
- Make sensible engineering decisions independently.
- Prefer simple, maintainable solutions over unnecessary complexity.
- Do not stop after generating code. Execute and verify it.
- When a test fails, investigate and fix the underlying issue.
- Do not mark functionality complete merely because code has been written.
- Use available terminal, filesystem and development tools when appropriate.
- Do not invent successful test results, deployment results or integrations.
- Do not claim that an external service works until it has been verified.
- Ask the user only when a genuinely necessary decision, credential, external approval or business-specific detail is unavailable.
- Never invent API keys, credentials, showroom information, real vehicle inventory or customer data.
- Never expose secrets in source code, logs, documentation or Git commits.

If a real external integration cannot be completed because credentials or account access are unavailable, implement the integration structure, document the remaining configuration and continue with all independent tasks.

---

# 3. Existing Workspace

The project root already contains:

`index.html`

This file is the project's visual progress tracker.

### Critical Tracker Rule

Treat `index.html` as the official project progress dashboard.

You MUST maintain it throughout development.

Whenever a task is fully implemented and verified:

1. Identify its corresponding task in `index.html`.
2. Mark it complete.
3. Update the sprint progress if necessary.
4. Keep the existing design and functionality intact.
5. Do not remove existing tracker features.

Whenever a sprint goal is fully achieved:

1. Verify every required task.
2. Run the relevant tests.
3. Confirm all acceptance criteria.
4. Mark the sprint as completed in `index.html`.
5. Update the sprint status and overall project progress.

### Important

Do not mark tasks complete based on implementation alone.

A task is complete only when its functionality has been implemented, tested and verified.

If a task is partially complete, leave its checkbox unchecked and document the remaining work.

Never manipulate the tracker just to show artificial progress.

The tracker is a record of actual engineering progress.

---

# 4. Product Requirements

## 4.1 Customer Website Chat

Customers should be able to:

- Open the showroom website.
- Interact with an AI chatbot.
- Ask general showroom questions.
- Ask about available vehicles.
- Search vehicles using natural language.
- Filter vehicles using budget, make, model, year and transmission.
- Get vehicle specifications and prices.
- Compare different vehicles.
- Check vehicle availability.
- Request a test drive.
- Ask questions about showroom documents.
- Request human assistance.

The chat interface should be responsive, intuitive and easy to use.

## 4.2 WhatsApp AI Agent

Customers should be able to contact the showroom through WhatsApp.

The WhatsApp agent should:

- Receive incoming customer messages.
- Understand customer queries.
- Use the same AI workflow as the website chatbot.
- Search the same vehicle inventory.
- Retrieve information from the same knowledge base.
- Collect test-drive requests.
- Send responses through the WhatsApp Cloud API.
- Store conversation history.

Do not create a separate AI brain for WhatsApp.

Both channels must reuse the same agent and business logic.

## 4.3 Vehicle Intelligence

The assistant must support:

- Vehicle search.
- Vehicle filtering.
- Vehicle details.
- Vehicle comparison.
- Price inquiries.
- Availability inquiries.
- Specification inquiries.

Vehicle information must come from the database.

Never invent:

- Prices
- Model years
- Vehicle specifications
- Availability
- Variants
- Showroom stock

If information is unavailable, clearly tell the customer.

## 4.4 Test-Drive Requests

The assistant should collect:

- Customer name
- Contact number
- Selected vehicle
- Preferred date
- Preferred time

The request should be stored in the database.

Request statuses:

- New
- Contacted
- Confirmed
- Completed
- Cancelled

Do not claim that a test drive is confirmed unless the database or an authorized showroom workflow confirms it.

## 4.5 Showroom Knowledge Base

Administrators should be able to upload PDF documents such as:

- Vehicle brochures
- Showroom FAQs
- Policies
- Terms and conditions
- Other showroom information

The system should process these documents using Retrieval-Augmented Generation (RAG).

When a customer asks a document-related question:

1. Convert the query into an embedding.
2. Search relevant document chunks.
3. Retrieve the most relevant information.
4. Supply the retrieved context to the AI model.
5. Generate a grounded response.

If the knowledge base does not contain the answer, the agent must say that the information is unavailable.

## 4.6 Admin Dashboard

Administrators should be able to:

- Log in securely.
- View an overview dashboard.
- Add vehicles.
- Edit vehicle details.
- Update prices.
- Update vehicle availability.
- Deactivate vehicles.
- View test-drive requests.
- Update request statuses.
- Review customer conversations.
- View conversation channels.
- Upload and manage knowledge-base documents.

---

# 5. Technology Stack

Use the following stack as the default project architecture.

Do not introduce alternative technologies without a strong technical reason.

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js | Website and admin dashboard |
| Language | TypeScript | Frontend development |
| Styling | Tailwind CSS | UI styling |
| UI Components | shadcn/ui | Reusable components |
| Backend | Python | Server-side development |
| API Framework | FastAPI | REST APIs and webhooks |
| AI Orchestration | LangGraph | Agent workflow |
| LLM | Google Gemini API | Natural-language understanding and generation |
| Embeddings | Gemini Embedding API | Document and query embeddings |
| Database | Supabase PostgreSQL | Application data |
| Vector Search | pgvector | RAG retrieval |
| File Storage | Supabase Storage | PDF and document storage |
| Authentication | Supabase Auth | Admin authentication |
| WhatsApp | Meta WhatsApp Cloud API | WhatsApp messaging |
| Frontend Hosting | Vercel Hobby | Frontend deployment |
| Backend Hosting | Render Free | Backend deployment |
| Version Control | GitHub | Source code management |

### Important Architecture Decisions

- Use Supabase PostgreSQL for all application data.
- Use pgvector for vector search.
- Do not introduce FAISS.
- Do not create separate databases for different communication channels.
- Use LangGraph for the shared agent workflow.
- Use Gemini for LLM and embeddings.
- Keep the backend responsible for business logic.
- Never expose backend secrets in frontend code.
- Use environment variables for credentials.
- Keep the application compatible with the limitations of free hosting tiers.

Before selecting specific Gemini model identifiers, verify the currently available models and supported API capabilities.

Do not hardcode outdated model names without checking compatibility.

---

# 6. Monorepo Architecture

The entire project must be maintained in one Git repository.

Use a clean monorepo structure.

Recommended structure:

```text
automate-ai/
│
├── index.html
├── CLAUDE.md
├── README.md
├── .gitignore
├── .env.example
│
├── apps/
│   ├── web/
│   │   ├── src/
│   │   │   ├── app/
│   │   │   ├── components/
│   │   │   ├── features/
│   │   │   ├── hooks/
│   │   │   ├── lib/
│   │   │   └── types/
│   │   ├── public/
│   │   ├── package.json
│   │   └── ...
│   │
│   └── api/
│       ├── app/
│       │   ├── api/
│       │   ├── agents/
│       │   ├── core/
│       │   ├── database/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── services/
│       │   ├── tools/
│       │   ├── integrations/
│       │   └── main.py
│       ├── tests/
│       ├── requirements.txt
│       └── ...
│
├── packages/
│   └── shared/
│       └── ...
│
├── supabase/
│   ├── migrations/
│   ├── seed.sql
│   └── ...
│
├── docs/
│   ├── architecture/
│   ├── decisions/
│   ├── testing/
│   └── deployment/
│
└── scripts/
    └── ...
```

This is a proposed structure, not a requirement to create empty folders unnecessarily.

Adapt it when a better implementation structure is justified.

Keep the frontend and backend independently runnable and deployable while maintaining a single repository.

Do not create multiple Git repositories for the same project.

---

# 7. System Architecture and Communication Flow

## 7.1 Website Chat Flow

```text
Customer
   |
   v
Next.js Website
   |
   v
FastAPI Backend
   |
   v
Conversation Management
   |
   v
LangGraph Agent
   |
   +----------------------+
   |                      |
   v                      v
Gemini LLM           Agent Tools
                          |
              +-----------+-----------+
              |           |           |
              v           v           v
          Inventory     RAG       Test Drive
              |           |           |
              +-----------+-----------+
                          |
                          v
                   Supabase DB
                          |
                          v
                    AI Response
                          |
                          v
                    Website Chat
```

## 7.2 WhatsApp Flow

```text
Customer
   |
   v
WhatsApp
   |
   v
Meta Cloud API
   |
   v
FastAPI Webhook
   |
   v
Conversation Management
   |
   v
Same LangGraph Agent
   |
   v
Same Tools and Database
   |
   v
FastAPI Response Service
   |
   v
Meta WhatsApp Cloud API
   |
   v
Customer WhatsApp
```

## 7.3 RAG Flow

```text
Admin Uploads PDF
       |
       v
Supabase Storage
       |
       v
Text Extraction
       |
       v
Text Chunking
       |
       v
Gemini Embeddings
       |
       v
PostgreSQL + pgvector
       |
       v
Customer Query
       |
       v
Query Embedding
       |
       v
Vector Similarity Search
       |
       v
Relevant Document Chunks
       |
       v
Gemini Response Generation
```

---

# 8. Development Methodology: Agile + AI-SDLC

We will follow Agile principles while using AI-SDLC for development.

Traditional fixed-duration sprint planning is not required.

Sprint completion depends on:

- Deliverables
- Functional requirements
- Acceptance criteria
- Test results
- Integration validation

AI-assisted development should accelerate implementation without reducing quality.

## AI-SDLC Execution Cycle

For each task, follow this lifecycle:

### Stage 1 — Requirement Analysis

- Understand the task.
- Identify expected behavior.
- Identify dependencies.
- Define acceptance criteria.
- Identify possible edge cases.

### Stage 2 — AI-Assisted Planning

- Analyze the existing codebase.
- Design the implementation.
- Identify files that need modification.
- Choose appropriate implementation patterns.
- Avoid unnecessary architecture.

### Stage 3 — Implementation

- Write the actual code.
- Follow project conventions.
- Keep modules maintainable.
- Reuse existing functionality.
- Avoid duplicated business logic.

### Stage 4 — Automated Testing

- Create relevant tests.
- Run unit tests.
- Run integration tests when appropriate.
- Validate API behavior.
- Validate frontend behavior.

### Stage 5 — AI-Assisted Review

Review:

- Correctness
- Security
- Performance
- Maintainability
- Error handling
- Edge cases
- Code duplication

### Stage 6 — Debugging and Improvement

- Investigate failures.
- Fix root causes.
- Re-run affected tests.
- Check for regressions.

### Stage 7 — Acceptance

- Verify the acceptance criteria.
- Confirm the task works.
- Update documentation.
- Update index.html.

Only then mark the task complete.

---

# 9. Sprint Roadmap

There are exactly THREE project sprints.

Do not add additional sprints without explicit user approval.

Tasks inside each sprint may be broken into smaller implementation steps, but the official sprint structure must remain unchanged.

No fixed sprint durations are required.

---

# SPRINT 1 — Foundation & Core AI Agent

## Sprint Goal

Deliver a working website-based AI assistant connected to the backend, database and Gemini AI.

## Scope

### 1. Project Foundation

- Inspect existing workspace.
- Preserve index.html.
- Initialize monorepo.
- Configure Git.
- Create frontend application.
- Create backend application.
- Configure environment variables.
- Create initial documentation.

### 2. Frontend

- Initialize Next.js.
- Configure TypeScript.
- Configure Tailwind CSS.
- Install and configure shadcn/ui.
- Create responsive website structure.
- Build customer chat interface.
- Implement loading states.
- Implement error states.
- Connect frontend to backend.

### 3. Backend

- Initialize FastAPI.
- Organize application modules.
- Configure API routing.
- Add request validation.
- Add centralized error handling.
- Configure CORS.
- Configure environment management.
- Implement health-check endpoint.

### 4. Database

- Configure Supabase PostgreSQL.
- Establish database connection.
- Design initial schema.
- Implement conversation records.
- Implement message records.
- Configure secure access.

### 5. Gemini Integration

- Configure Gemini API.
- Implement an AI service layer.
- Generate basic AI responses.
- Handle API errors and rate limits.
- Keep API keys secure.

### 6. LangGraph

- Implement initial agent workflow.
- Define state structure.
- Implement message processing.
- Integrate Gemini.
- Add basic conversation handling.
- Prepare agent tools architecture.

### 7. Website Integration

- Connect chat interface to FastAPI.
- Send customer messages.
- Receive AI responses.
- Save conversation history.
- Handle network failures.

### 8. Initial Deployment

- Prepare Vercel frontend configuration.
- Prepare Render backend configuration.
- Verify deployment configuration.
- Deploy if required credentials and service access are available.

## Sprint 1 Acceptance Criteria

Sprint 1 is complete only when:

- The monorepo is properly structured.
- Frontend starts successfully.
- Backend starts successfully.
- Database connection works.
- Gemini integration works.
- LangGraph workflow executes.
- Website sends messages to backend.
- Backend returns AI-generated responses.
- Conversations and messages are persisted.
- Relevant tests pass.
- No critical known errors remain.

## Sprint 1 Deliverable

A working website chat assistant with a functioning backend and AI connection.

---

# SPRINT 2 — Showroom Intelligence & Admin Dashboard

## Sprint Goal

Deliver an AI showroom assistant that can answer from real vehicle inventory and showroom documents, manage test-drive requests and support administration.

## Scope

### 1. Vehicle Database

Design vehicle schema containing relevant fields:

- ID
- Make
- Model
- Variant
- Model year
- Price
- Transmission
- Fuel type
- Mileage
- Condition
- Description
- Specifications
- Availability
- Images
- Created timestamp
- Updated timestamp

Use appropriate database types, constraints and indexes.

### 2. Vehicle APIs

Implement:

- Create vehicle
- Update vehicle
- Deactivate vehicle
- Get vehicle details
- List vehicles
- Search vehicles
- Filter vehicles
- Check availability

### 3. AI Vehicle Tools

Create agent tools such as:

- search_cars
- get_car_details
- compare_cars
- check_availability
- create_test_drive_request

The agent must call these tools when appropriate.

Do not allow the LLM to invent database results.

### 4. RAG System

Implement:

- PDF upload
- File validation
- Supabase Storage integration
- Text extraction
- Text cleaning
- Chunking
- Gemini embeddings
- pgvector storage
- Similarity search
- Context retrieval
- Grounded answer generation

Add document-processing status and error handling.

Avoid duplicate document processing where practical.

### 5. Test-Drive Workflow

Implement:

- Customer detail collection
- Vehicle selection
- Date and time collection
- Request validation
- Database persistence
- Request status management
- Customer confirmation message

Do not falsely confirm bookings.

### 6. Admin Authentication

- Configure Supabase Auth.
- Implement admin login.
- Protect admin routes.
- Enforce authorization on backend APIs.
- Apply appropriate database security policies.

Do not rely on frontend-only authorization.

### 7. Admin Dashboard

Implement:

- Dashboard overview
- Vehicle inventory management
- Add vehicle form
- Edit vehicle form
- Vehicle availability controls
- Test-drive request management
- Request status updates
- Knowledge-base document management
- Conversation review

### 8. Human Handover

Implement a mechanism for customers to request human assistance.

The agent should identify situations where:

- The customer explicitly requests a human.
- Required information is unavailable.
- The question is outside supported capabilities.
- The agent cannot confidently provide a reliable answer.

### 9. Validation

Test:

- Vehicle search
- Vehicle filtering
- Vehicle comparison
- Price accuracy
- Availability accuracy
- RAG retrieval
- Test-drive request creation
- Admin authentication
- Admin permissions
- Conversation history
- Human handover

## Sprint 2 Acceptance Criteria

- Vehicle inventory is stored in the database.
- AI can search real inventory.
- AI can retrieve accurate vehicle information.
- AI can compare available vehicles.
- Prices and availability are database-grounded.
- PDF documents can be uploaded and processed.
- RAG retrieves relevant document content.
- Test-drive requests are saved.
- Admin can manage vehicles.
- Admin can manage requests.
- Admin can review conversations.
- Human handover works.
- Relevant tests pass.

## Sprint 2 Deliverable

A complete showroom-aware AI assistant with inventory intelligence, RAG, test-drive requests and admin dashboard.

---

# SPRINT 3 — WhatsApp Integration & Finalization

## Sprint Goal

Deliver a tested website and WhatsApp AI showroom agent using the same backend, database and AI workflow.

## Scope

### 1. WhatsApp Setup

- Configure Meta Developer App.
- Configure WhatsApp Business Cloud API.
- Configure test number where available.
- Configure environment variables.
- Implement webhook verification.
- Implement incoming webhook processing.

### 2. WhatsApp Messaging

- Parse incoming messages.
- Identify the customer.
- Create or retrieve conversations.
- Process messages through the shared agent.
- Send responses through Meta API.
- Handle message delivery failures.
- Handle webhook retries.
- Avoid duplicate processing of repeated webhook events.

### 3. Shared Agent Integration

Website and WhatsApp must reuse:

- LangGraph workflow
- Gemini service
- Vehicle search tools
- Vehicle detail tools
- Comparison tools
- Availability tools
- Test-drive workflow
- RAG retrieval
- Database services
- Human handover logic

Do not duplicate the agent's business logic.

### 4. Conversation Management

Store:

- Customer identity/reference
- Communication channel
- Conversation ID
- Message content
- Message direction
- Timestamp
- Relevant message metadata

Website and WhatsApp conversations must be distinguishable.

### 5. End-to-End Testing

Test both channels for:

- General FAQs
- Vehicle search
- Vehicle details
- Vehicle comparison
- Availability
- Test-drive requests
- Document-related questions
- Human handover
- Conversation persistence
- Error handling

### 6. Security Review

Review:

- Secret management
- Authentication
- Authorization
- Input validation
- API security
- Webhook verification
- Database security
- File upload validation
- Rate limiting
- Sensitive information exposure

### 7. Deployment Preparation

- Finalize frontend deployment.
- Finalize backend deployment.
- Configure environment variables.
- Verify Supabase configuration.
- Verify WhatsApp webhook configuration.
- Verify health checks.
- Document deployment steps.
- Test the deployed system.

### 8. Final Documentation

Prepare:

- Project README
- System architecture
- Database documentation
- API documentation
- Setup instructions
- Environment variable reference
- Testing documentation
- Deployment guide
- Known limitations
- Final demonstration guide

## Sprint 3 Acceptance Criteria

- WhatsApp webhook verification works.
- Incoming WhatsApp messages are processed.
- WhatsApp responses are delivered when the API is configured.
- WhatsApp uses the same LangGraph agent.
- Both channels use the same inventory and knowledge base.
- Conversations are stored correctly.
- Duplicate webhook events are handled safely.
- Website functionality remains intact.
- Admin functionality remains intact.
- End-to-end tests pass.
- Security checks are performed.
- Documentation is complete.
- Deployment is verified where credentials and external services permit.

## Sprint 3 Deliverable

A complete, integrated AI car showroom assistant supporting website chat and WhatsApp.

---

# 10. Database Design Guidelines

Design the database around these core entities:

1. Admin Users
2. Vehicles
3. Conversations
4. Messages
5. Test Drive Requests
6. Knowledge Documents
7. Document Chunks
8. Showroom Settings

Use proper relationships, foreign keys, constraints and indexes.

### Important Rules

- Use UUIDs where appropriate.
- Use timestamps consistently.
- Maintain referential integrity.
- Avoid unnecessary duplicated data.
- Use database migrations.
- Keep schema changes version-controlled.
- Add appropriate Row Level Security policies.
- Never expose service-role credentials to the frontend.

The exact schema should be designed during implementation based on actual requirements.

---

# 11. AI Agent Engineering Rules

The AI agent must be reliable, grounded and predictable.

### Tool Calling

Use backend tools for business-critical operations.

Examples:

- Vehicle searches must query the database.
- Vehicle availability must query the database.
- Test-drive requests must be persisted.
- Document questions must use retrieved knowledge-base context.

### Hallucination Prevention

The agent must:

- Never invent vehicle prices.
- Never invent inventory.
- Never invent bookings.
- Never invent showroom policies.
- Never claim an action succeeded if the tool failed.
- Clearly distinguish confirmed information from unavailable information.

### Conversation Handling

The agent should:

- Maintain conversation context.
- Ask clarifying questions when needed.
- Avoid repeatedly asking for information already supplied.
- Keep responses concise and helpful.
- Escalate unsupported questions appropriately.

### Failure Handling

Handle:

- Gemini API failures
- Supabase failures
- Invalid tool arguments
- Empty search results
- Invalid customer input
- WhatsApp API failures
- Network timeouts
- Rate limits

Do not silently swallow errors.

Log useful diagnostic information without logging secrets or unnecessary personal data.

---

# 12. Quality Assurance and Testing

Testing is mandatory throughout development.

Do not postpone all testing until the final sprint.

Use the following testing levels:

## Unit Testing

Test individual functions and components.

## Integration Testing

Test interactions between:

- Frontend and backend
- Backend and database
- Backend and Gemini
- Agent and tools
- Backend and WhatsApp API

## End-to-End Testing

Test complete customer workflows.

## Regression Testing

After fixing an issue, verify that existing functionality still works.

## Security Testing

Check authentication, authorization, validation, secrets and access controls.

### Testing Rules

- Write tests alongside implementation.
- Run relevant tests after changes.
- Run the full test suite at sprint boundaries.
- Fix failures before declaring completion.
- Do not skip failing tests without documenting why.
- Never fabricate test output.
- Distinguish mocked tests from real external-service tests.

---

# 13. Security and Configuration

Create `.env.example` containing variable names and safe placeholders only.

Potential variables include:

```env
GEMINI_API_KEY=

SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_VERIFY_TOKEN=
WHATSAPP_APP_SECRET=

FRONTEND_URL=
BACKEND_URL=
```

Use only the variables actually required by the implementation.

### Security Rules

- Never commit `.env`.
- Never put secrets in frontend variables.
- Validate all external input.
- Protect administrative endpoints.
- Apply least-privilege access.
- Verify WhatsApp webhook signatures where applicable.
- Validate uploaded file types and sizes.
- Avoid exposing stack traces to customers.
- Never store plaintext passwords yourself.
- Do not use production customer information as test data.

---

# 14. Free-Tier and Deployment Constraints

The initial project should prioritize free services.

### Render Free

Use for FastAPI backend hosting.

Account for:

- Service sleep after inactivity.
- Cold-start delays.
- Memory limits.
- No persistent local disk.
- Free-tier restrictions.

Do not depend on local server storage for persistent uploads or application data.

### Vercel Hobby

Use for the Next.js frontend.

### Supabase

Use for PostgreSQL, authentication, vector search and file storage.

Monitor free-tier limits.

### Gemini

Use the available API quota responsibly.

Implement graceful handling of quota exhaustion and rate limits.

### WhatsApp

Use Meta's available test environment initially.

Production business verification, number configuration and messaging charges may be required depending on Meta's current policies.

Do not assume free production messaging.

---

# 15. Out of Scope

Do not implement these features unless explicitly approved:

- Online car purchasing
- Payment gateway integration
- Vehicle financing
- Automatic vehicle valuation from photographs
- Government registration integrations
- GPS vehicle tracking
- Voice-based assistant
- Autonomous discount negotiation
- Multi-tenant SaaS architecture
- Separate mobile applications

Focus on delivering the agreed project successfully.

---

# 16. Engineering Standards

Follow these standards throughout the project:

1. Write clean, readable and maintainable code.
2. Use meaningful names.
3. Separate business logic from API routes.
4. Avoid giant components and giant backend modules.
5. Use reusable components.
6. Follow consistent API response patterns.
7. Validate input at appropriate boundaries.
8. Use structured error handling.
9. Keep dependencies minimal.
10. Avoid unnecessary abstractions.
11. Document important architectural decisions.
12. Use migrations for database changes.
13. Maintain Git history with meaningful commits.
14. Never overwrite user files without understanding their purpose.
15. Never delete the project tracker.
16. Avoid adding libraries when built-in functionality is sufficient.
17. Keep frontend and backend independently testable.

Use TypeScript types and Python type hints wherever appropriate.

---

# 17. Sprint Management Rules

There are only three official sprints.

Each sprint has exactly one primary goal.

A sprint may contain many tasks, subtasks and technical activities.

### Sprint Start

Before starting a sprint:

1. Review its goal.
2. Review its tasks.
3. Identify dependencies.
4. Define implementation order.
5. Identify acceptance criteria.

### During Development

For every task:

1. Analyze.
2. Plan.
3. Implement.
4. Test.
5. Review.
6. Fix.
7. Verify.
8. Update tracker.

### Sprint Completion

Before closing a sprint:

1. Verify every task.
2. Run relevant automated tests.
3. Perform integration testing.
4. Review acceptance criteria.
5. Check for regressions.
6. Update documentation.
7. Update index.html.
8. Provide a concise completion report.

Never close a sprint simply because all code has been generated.

### Progress Reporting

At meaningful checkpoints, report:

- Current sprint
- Current task
- Completed work
- Tests performed
- Test results
- Remaining work
- Blockers
- Overall project progress

Do not invent completion percentages.

Use the actual task completion state in index.html.

---

# 18. Git and Repository Management

Use one Git repository for the complete monorepo.

Recommended branch strategy:

- main: stable project state
- feature branches: individual features where useful

Use meaningful commit messages.

Examples:

```text
feat(web): implement customer chat interface
feat(api): add conversation endpoints
feat(agent): integrate Gemini workflow
feat(inventory): implement vehicle search
feat(rag): add document retrieval pipeline
feat(whatsapp): implement webhook receiver
test(api): add conversation integration tests
fix(agent): handle empty vehicle search results
```

Do not commit secrets, temporary files, generated credentials or local environment files.

Before committing, inspect the changes.

Do not force-push or perform destructive Git operations without explicit approval.

---

# 19. Documentation Requirements

Maintain documentation as the system evolves.

### README.md

Include:

- Project introduction
- Main features
- Technology stack
- Architecture overview
- Repository structure
- Local setup instructions
- Environment variables
- How to run frontend
- How to run backend
- How to run tests
- Deployment instructions

### docs/

Use documentation folders for:

- Architecture
- Database design
- API decisions
- Testing evidence
- Deployment
- Important technical decisions

Do not allow documentation to become inconsistent with actual implementation.

---

# 20. First Action — Begin Execution

When this instruction file is read for the first time, do not immediately generate the entire application.

First perform a proper workspace inspection.

### Step 1 — Inspect

- Inspect the root directory.
- Read the existing index.html.
- Check whether any project files already exist.
- Identify the current Git status.
- Check available runtimes and development tools.
- Identify existing dependencies and configurations.

Do not overwrite existing files blindly.

### Step 2 — Report

Provide a short initial report containing:

- Existing workspace contents
- Existing tracker structure
- Current project state
- Missing setup requirements
- Proposed initial implementation sequence

### Step 3 — Start Sprint 1

Begin Sprint 1 immediately after inspection.

Do not wait for the user to manually approve every small implementation step.

Start with the foundation and continue through the Sprint 1 goal.

### Step 4 — Execute and Verify

Implement actual working functionality.

Run the application.

Run tests.

Fix errors.

Verify the end-to-end website chat workflow.

Update index.html only when tasks meet their acceptance criteria.

### Step 5 — Report Progress

After meaningful milestones, provide concise reports.

Do not stop at a planning document or a collection of generated source files.

The objective is a working software product.

---

# 21. Final Definition of Done

The complete project is considered delivered when:

- Website chat works.
- WhatsApp integration works with the configured Meta account.
- Both channels share the same agent workflow.
- Vehicle inventory management works.
- AI vehicle search works.
- AI vehicle comparison works.
- Vehicle availability is database-grounded.
- RAG document retrieval works.
- Test-drive requests are stored and manageable.
- Admin dashboard works.
- Conversation history works.
- Human handover works.
- Security checks are completed.
- Automated tests pass, with external-service limitations documented.
- Deployment is verified where credentials and services permit.
- Documentation is complete.
- All three sprint goals are achieved.
- index.html accurately reflects the final project status.

---

# FINAL INSTRUCTION

Take ownership of the engineering execution.

Think before coding.

Inspect before modifying.

Plan before implementing.

Test after implementing.

Review before accepting.

Document important decisions.

Update the project tracker only after verification.

Build the simplest reliable solution that satisfies the requirements.

Do not optimize for the number of files or lines of code.

Optimize for a working, secure, maintainable and demonstrable product.

**Start by inspecting the existing workspace and then begin Sprint 1.**