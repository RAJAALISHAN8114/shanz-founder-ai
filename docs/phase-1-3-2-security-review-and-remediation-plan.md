# Phase 1.3.2 — Security Review & Remediation Plan
Date: 2026-12-24
Project: shanz-ai (herkiaykfdmkopuuajkp)
Status: READ-ONLY REVIEW COMPLETE; PRODUCTION REMEDIATION NOT APPLIED

## Confirmed findings
1. Effective PostgreSQL privileges show both public.handle_new_user() and public.rls_auto_enable() are SECURITY DEFINER and EXECUTE is currently available to anon, authenticated, and PUBLIC.
2. public.handle_new_user() has an empty search_path setting; public.rls_auto_enable() has search_path=pg_catalog.
3. Three active Edge Functions have verify_jwt=false: ai-builder-engine, swift-processor, jarvis-engine.
4. Source inspection confirmed ai-builder-engine has a custom authenticate(req) routine that calls Supabase Auth /auth/v1/user and compares user.id to the configured Founder UUID before its service-role database helper is used.
5. Source inspection confirmed jarvis-engine has verifyFounder(req), which calls Supabase Auth /auth/v1/user and compares user.id to the configured Founder UUID. Handler invokes this check before processing requests.
6. swift-processor source was not successfully extracted in the compact inspection output; its custom authentication must be verified from a complete source read before changing verify_jwt.
7. Existing Edge Function code contains a hardcoded Department Head label/name. Founder policy says Head names and appointments require explicit Founder approval. Do not treat this code value as an approved appointment; reconcile before future deployment.

## Recommended safe remediation (NOT EXECUTED)
A. Review dependencies and trigger/event-trigger ownership, then prepare a migration to revoke direct EXECUTE from PUBLIC, anon, and authenticated for the two SECURITY DEFINER functions. Trigger/event-trigger execution does not require exposing these functions as callable API routines, but validate actual trigger behaviour in staging before applying.
B. Keep verify_jwt=false only if a complete custom-auth review proves every request path authenticates the Founder before privileged operations, including OPTIONS handling, malformed tokens, alternate routes, and error paths. Otherwise enable platform JWT verification after testing client compatibility.
C. Enable leaked-password protection in Auth settings after confirming current product availability and testing impact.
D. Remediate RLS initplan and multiple-permissive-policy warnings in reviewed batches; do not mass-edit policies automatically.
E. Add migration history and a tested staging environment; migration history currently returns zero rows.

## Backup gate
No database dump or restore-tested backup exists. Do not apply production security migrations until a restorable backup and rollback plan exist, except an explicitly approved emergency containment action.

## No-change statement
This document records inspection findings and proposed remediation only. No database grants, policies, Auth settings, Edge Functions, secrets, or production deployments were changed.
