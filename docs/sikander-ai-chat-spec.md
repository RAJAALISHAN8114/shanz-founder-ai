# SIKANDER AI — Chat AI Product Specification (SHA-AI-001)

Status: Founder-approved; implementation discovery in progress
Date: 2026-12-24
Company: SHANZ TECH
Product: SHANZ AI
Assistant name: SIKANDER AI

## Founder decisions
- The Master AI Chat Assistant is named **SIKANDER AI** (not generic Chat AI).
- The chat experience should closely follow the familiar ChatGPT conversation pattern, while retaining SHANZ TECH's approved dark navy/black and cyan/turquoise visual identity.
- Reuse the official SHANZ TECH logo exactly; do not redraw, replace, or approximate it.
- Logo synchronization should use one canonical official website asset/source so that a website logo update is reflected in Sikander AI without manually uploading a second copy. The canonical website URL/repository/asset path still needs to be identified before wiring this.
- Do not impose arbitrary app-level daily message caps. Maximize practical use under the free-first constraint. Provider, hosting, compute, storage, file-size, rate, and fair-use quotas still exist and must be surfaced honestly; never promise literally unlimited external compute or free API calls.
- Existing production project and user data must be preserved. No destructive schema changes or production deployment without the relevant approval.

## Product experience
- Mobile-first responsive chat UI, closely modeled on the usability patterns of ChatGPT.
- New chat, searchable/listed conversation history, rename where supported, and per-chat delete with confirmation. Deletion must be scoped to the authenticated owner and must not delete project memory or other conversations.
- Composer with text, attachments, image/video/file inputs, voice input, and spoken responses where supported.
- Render rich answers: Markdown, tables, code, charts, diagrams, generated/selected images, visual roadmaps, and presentation-style explanations when useful.
- The assistant should explain a roadmap or presentation with relevant visual material rather than text-only responses when visuals materially improve understanding.

## Capability roadmap (free-first, capability-by-capability verified)
1. Core chat, conversation persistence, history, rename/delete, and project memory.
2. Planning mode: clarify requirements, research available tools, produce a phased roadmap, cost/free-tier disclosure, and wait for Founder approval before execution.
3. Approved task handoff to JARVIS with task IDs, progress, audit trail, and final verified report.
4. Image understanding and image generation; photo editing workflows.
5. Video understanding, video generation, and editing workflows.
6. ZIP upload/read/list/extract/analyze and ZIP creation; PDF, Word, Excel, text, code, and common document handling.
7. Voice input, transcription/understanding, text-to-speech and spoken responses.
8. Tool discovery/integration and controlled delegation to authorized departments.
9. Presentation outputs: visual roadmaps, diagrams, charts, slide-style content, and relevant images.

Each capability is marked separately as Planned, Integrated, Tested, or Limited. Never label a capability Ready unless a real end-to-end test passes. If no genuinely free provider is available, disclose the limitation and wait for Founder approval before any paid service.

## Autonomy and approval
- Sikander AI plans first and asks for a clear Founder START/approval.
- After approval, JARVIS may discover suitable tools and connected integrations, configure permitted project access, delegate least-privilege access to the relevant department, execute, test, and report.
- Do not repeatedly interrupt the Founder for routine reversible work.
- Ask only when a human-only authorization is required (e.g. OTP, account consent, payment, new external account, privileged/destructive action, or unavailable integration). Never request passwords in chat or bypass provider security.
- Do not claim a tool is connected, an account is logged in, or a task is complete unless verified.

## Current discovery findings (read-only)
- Existing Supabase project: `shanz-ai` (project ref `herkiaykfdmkopuuajkp`); preserve it.
- Existing tables `public.shanz_sikander_conversations`, `public.shanz_sikander_messages`, and `public.shanz_sikander_project_memory` already exist with RLS enabled; the inventory reported zero rows in these Sikander tables at inspection time.
- Existing JARVIS tables contain live data and must not be overwritten: `shanz_jarvis_conversations` (2 rows), `shanz_jarvis_messages` (152 rows), and `shanz_jarvis_project_memory` (1 row) at inspection time.
- Nine Supabase Edge Functions are active. There is no dedicated `sikander-engine` function in the current list. The existing `jarvis-engine` system instruction already distinguishes Sikander as the Master AI Chat Assistant and JARVIS as the Autonomous AI Builder/Technical Coordinator.
- The GitHub repository `RAJAALISHAN8114/shanz-founder-ai` currently contains infrastructure docs, SQL drafts, scripts and workflows; no frontend application source was present in its root listing.
- The connected Netlify account returned no projects. The official company website URL, its source repository, and canonical logo asset path have not yet been identified.

## Required next discovery before implementation
1. Locate the live Sikander/JARVIS frontend source and its current deployment target; do not start a parallel replacement app.
2. Identify the official SHANZ TECH website and canonical logo asset URL/repository path; wire a shared source of truth, not a manually copied logo.
3. Inspect existing Sikander table definitions, RLS policies, and relevant frontend/API calls before any schema or function changes.
4. Review free options and real limits for each media/voice capability; do not add paid services.
5. Implement first on an isolated branch/staging target; preserve existing login, JARVIS, chat history, and project memory.
6. Run owner-isolation, delete-confirmation, persistence, approval-handoff, mobile UI, and capability-specific tests. Production release remains a separate explicit approval.

## Definition of done for SHA-AI-001
- ChatGPT-style mobile chat interface with working new chat/history and owner-scoped delete.
- Sikander AI identity and official synchronized logo source.
- Planning response with clear roadmap and visual presentation support.
- Founder approval state persisted and approved tasks safely handed to JARVIS.
- No arbitrary app-imposed daily message limit; actual provider quotas are clearly disclosed.
- Every supported media/file/voice feature has a tested status and limitations report.
- No production data loss, no exposed secrets, and no unapproved paid service.
