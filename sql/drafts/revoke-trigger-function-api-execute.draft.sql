-- DRAFT ONLY — DO NOT APPLY TO PRODUCTION UNTIL A RESTORABLE BACKUP EXISTS.
-- Goal: remove API-role EXECUTE exposure from trigger-only SECURITY DEFINER functions.
-- Both functions are owned by postgres and attached to database triggers.
-- Recheck dependencies and run the staging tests documented alongside this draft.

BEGIN;

REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM anon, authenticated;

REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM anon, authenticated;

COMMIT;

-- Post-apply verification (run separately):
-- SELECT p.proname,
--        has_function_privilege('anon', p.oid, 'EXECUTE') AS anon_execute,
--        has_function_privilege('authenticated', p.oid, 'EXECUTE') AS authenticated_execute,
--        has_function_privilege('postgres', p.oid, 'EXECUTE') AS owner_execute
-- FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
-- WHERE n.nspname='public'
--   AND p.proname IN ('handle_new_user','rls_auto_enable');
--
-- Expected: anon_execute=false, authenticated_execute=false, owner_execute=true.
-- Also verify event trigger ensure_rls still exists and a test CREATE TABLE in
-- a disposable/staging database automatically receives ENABLE ROW LEVEL SECURITY.
-- Verify signup creates profiles in staging before production approval.
