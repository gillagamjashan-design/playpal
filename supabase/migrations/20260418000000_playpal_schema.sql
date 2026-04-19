-- =============================================================
-- PlayPal Schema
-- RLS is auto-enabled on CREATE TABLE by existing trigger
-- =============================================================

-- --------------------------
-- USERS
-- --------------------------
CREATE TABLE public.users (
    id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email           TEXT NOT NULL UNIQUE,
    display_name    TEXT,
    avatar_url      TEXT,
    onboarding_done BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE POLICY "users_self_only"
    ON public.users
    FOR ALL
    USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public AS $$
BEGIN
    INSERT INTO public.users (id, email, display_name, avatar_url)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'full_name', NEW.email),
        NEW.raw_user_meta_data->>'avatar_url'
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();


-- --------------------------
-- FRIENDS
-- --------------------------
CREATE TABLE public.friends (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(owner_id, email)
);

CREATE POLICY "friends_owner_only"
    ON public.friends
    FOR ALL
    USING (auth.uid() = owner_id)
    WITH CHECK (auth.uid() = owner_id);


-- --------------------------
-- SCHEDULES
-- day_of_week: 0=Monday ... 6=Sunday
-- is_busy=true means BUSY during this slot
-- --------------------------
CREATE TABLE public.schedules (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id     UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    friend_id    UUID REFERENCES public.friends(id) ON DELETE CASCADE,
    day_of_week  SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_time   TIME NOT NULL,
    end_time     TIME NOT NULL,
    label        TEXT,
    is_busy      BOOLEAN NOT NULL DEFAULT true,
    CONSTRAINT end_after_start CHECK (end_time > start_time)
);

CREATE INDEX idx_schedules_owner ON public.schedules(owner_id);
CREATE INDEX idx_schedules_friend ON public.schedules(friend_id);

CREATE POLICY "schedules_owner_only"
    ON public.schedules
    FOR ALL
    USING (auth.uid() = owner_id)
    WITH CHECK (auth.uid() = owner_id);


-- --------------------------
-- HANGOUTS
-- --------------------------
CREATE TABLE public.hangouts (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id            UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    friend_ids          UUID[] NOT NULL DEFAULT '{}',
    proposed_date       DATE NOT NULL,
    start_time          TIME NOT NULL,
    end_time            TIME NOT NULL,
    suggested_activity  TEXT,
    ai_message          TEXT NOT NULL,
    raw_ai_response     JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_hangouts_owner ON public.hangouts(owner_id);

CREATE POLICY "hangouts_owner_only"
    ON public.hangouts
    FOR ALL
    USING (auth.uid() = owner_id)
    WITH CHECK (auth.uid() = owner_id);
