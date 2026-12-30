CREATE TABLE public.users (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  email text NOT NULL UNIQUE,
  fullname text NOT NULL,
  password_hash text NOT NULL,
  department text,
  bio text,
  CONSTRAINT users_pkey PRIMARY KEY (id)
);

CREATE TABLE public.topics (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  course text NOT NULL,
  name text NOT NULL,
  description text,
  created_by uuid,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  category text,
  CONSTRAINT topics_pkey PRIMARY KEY (id),
  CONSTRAINT topics_created_by_fkey
    FOREIGN KEY (created_by) REFERENCES public.users(id)
);

CREATE TABLE public.study_requests (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL,
  topic_id uuid NOT NULL,
  start_time timestamp with time zone NOT NULL,
  duration_minutes integer NOT NULL DEFAULT 60
    CHECK (duration_minutes > 0),
  max_members integer NOT NULL DEFAULT 2
    CHECK (max_members >= 2 AND max_members <= 4),
  status text NOT NULL DEFAULT 'open'
    CHECK (status = ANY (
      ARRAY['open', 'matched', 'in_progress', 'completed', 'cancelled']
    )),
  started_at timestamp with time zone,
  ended_at timestamp with time zone,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT study_requests_pkey PRIMARY KEY (id),
  CONSTRAINT study_requests_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES public.users(id),
  CONSTRAINT study_requests_topic_id_fkey
    FOREIGN KEY (topic_id) REFERENCES public.topics(id)
);

CREATE TABLE public.request_members (
  request_id uuid NOT NULL,
  user_id uuid NOT NULL,
  joined_at timestamp with time zone NOT NULL DEFAULT now(),
  attended boolean NOT NULL DEFAULT false,
  CONSTRAINT request_members_pkey
    PRIMARY KEY (request_id, user_id),
  CONSTRAINT request_members_request_id_fkey
    FOREIGN KEY (request_id) REFERENCES public.study_requests(id),
  CONSTRAINT request_members_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES public.users(id)
);

CREATE TABLE public.checklist_items (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  request_id uuid NOT NULL,
  title text NOT NULL,
  done boolean NOT NULL DEFAULT false,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT checklist_items_pkey PRIMARY KEY (id),
  CONSTRAINT checklist_items_request_id_fkey
    FOREIGN KEY (request_id) REFERENCES public.study_requests(id)
);

CREATE TABLE public.questions (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  request_id uuid NOT NULL,
  topic_id uuid NOT NULL,
  question_number integer NOT NULL
    CHECK (question_number BETWEEN 1 AND 5),
  question text NOT NULL,
  options jsonb NOT NULL
    CHECK (
      CASE
        WHEN jsonb_typeof(options) = 'array' THEN jsonb_array_length(options) = 4
        ELSE false
      END
    ),
  correct_option integer NOT NULL
    CHECK (correct_option BETWEEN 0 AND 3),
  explanation text NOT NULL,
  CONSTRAINT questions_pkey PRIMARY KEY (id),
  CONSTRAINT questions_request_id_question_number_key UNIQUE (request_id, question_number),
  CONSTRAINT questions_request_id_fkey
    FOREIGN KEY (request_id) REFERENCES public.study_requests(id) ON DELETE CASCADE,
  CONSTRAINT questions_topic_id_fkey
    FOREIGN KEY (topic_id) REFERENCES public.topics(id)
);

CREATE TABLE public.attempts (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  request_id uuid NOT NULL,
  user_id uuid NOT NULL,
  score integer NOT NULL CHECK (score >= 0 AND score <= total_questions),
  total_questions integer NOT NULL CHECK (total_questions > 0),
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT attempts_pkey PRIMARY KEY (id),
  CONSTRAINT attempts_request_id_user_id_key UNIQUE (request_id, user_id),
  CONSTRAINT attempts_request_id_fkey
    FOREIGN KEY (request_id) REFERENCES public.study_requests(id) ON DELETE CASCADE,
  CONSTRAINT attempts_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES public.users(id)
);

CREATE TABLE public.messages (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  request_id uuid NOT NULL,
  sender_id uuid NOT NULL,
  body text NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT messages_pkey PRIMARY KEY (id),
  CONSTRAINT messages_request_id_fkey
    FOREIGN KEY (request_id) REFERENCES public.study_requests(id),
  CONSTRAINT messages_sender_id_fkey
    FOREIGN KEY (sender_id) REFERENCES public.users(id)
);
