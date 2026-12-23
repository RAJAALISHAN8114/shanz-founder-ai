-- EMERGENCY ROLLBACK ONLY if the reviewed grant change breaks a required caller.
-- Reopens EXECUTE to PUBLIC (and therefore anon/authenticated); this restores the
-- prior exposure. Use only with explicit Founder authorization and incident record.

GRANT EXECUTE ON FUNCTION public.handle_new_user() TO PUBLIC;
GRANT EXECUTE ON FUNCTION public.rls_auto_enable() TO PUBLIC;
