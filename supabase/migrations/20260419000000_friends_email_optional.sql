-- Make email optional on friends table
ALTER TABLE public.friends ALTER COLUMN email DROP NOT NULL;
