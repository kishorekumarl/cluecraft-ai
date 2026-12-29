export type Subject = "AMC_MATH" | "ELA" | "SCIENCE" | "SOCIAL_STUDIES";
export type SessionMode = "PRACTICE" | "ASSESSMENT" | "AMC8_MOCK" | "MISSED_REVIEW";
export type QuestionType = "MULTIPLE_CHOICE" | "NUMERIC_INPUT";
export type SessionStatus = "IN_PROGRESS" | "COMPLETED";
export type TutorRole = "USER" | "ASSISTANT";

export interface DemoUser {
  id: string;
  email: string;
  full_name: string;
  grade_level: 6 | 7 | 8;
  avatar_icon?: string;
  created_at: string;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  grade_level: 6 | 7 | 8;
  password: string;
  avatar_icon?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: DemoUser;
}

export interface RecentSessionItem {
  session_id: string;
  subject: Subject;
  mode: SessionMode;
  status: SessionStatus;
  current_difficulty: number;
  answered_count: number;
  correct_count: number;
  started_at: string;
  completed_at: string | null;
}

export interface StudentDashboardResponse {
  user: DemoUser;
  total_sessions_completed: number;
  overall_accuracy: number;
  highest_difficulty_by_subject: Record<Subject, number>;
  recent_sessions: RecentSessionItem[];
}

export interface ChoiceOption {
  label: string;
  text: string;
}

export interface PassageSummary {
  id: string;
  title: string;
  content: string;
}

export interface SessionProgress {
  answered_count: number;
  correct_count: number;
  current_difficulty: number;
}

export interface StartSessionRequest {
  user_id: string;
  subject: Subject;
  mode: SessionMode;
  topic_filter?: string | null;
}

export interface QuestionResponse {
  session_id: string;
  question_id: string;
  subject: Subject;
  grade_level: 6 | 7 | 8;
  topic: string;
  difficulty: number;
  question_type: QuestionType;
  prompt_latex: string;
  choices: ChoiceOption[] | null;
  passage: PassageSummary | null;
  session_progress: SessionProgress;
  mode?: SessionMode | null;
  topic_filter?: string | null;
}

export interface SubmitAnswerRequest {
  session_id: string;
  question_id: string;
  student_answer: string;
  time_spent_seconds: number;
  hints_used?: number;
}

export interface SubmitAnswerResponse {
  is_correct: boolean;
  correct_answer: string;
  explanation: string;
  updated_difficulty: number;
  next_question: QuestionResponse | null;
}

export interface TopicAccuracy {
  topic: string;
  answered: number;
  correct: number;
  accuracy: number;
}

export interface SessionSummaryResponse {
  session_id: string;
  subject: Subject;
  mode: SessionMode;
  status: SessionStatus;
  total_answered: number;
  total_correct: number;
  overall_accuracy: number;
  accuracy_by_topic: TopicAccuracy[];
  average_difficulty: number;
  total_hints_used: number;
}

export interface TutorChatRequest {
  session_id: string;
  question_id: string;
  student_message: string;
  current_draft_answer?: string | null;
}

export interface TutorChatResponse {
  reply_markdown: string;
  hint_level: number;
  hints_remaining: number;
  step_verified: boolean | null;
}

export interface TutorHistoryMessage {
  id: string;
  role: TutorRole;
  content: string;
  hint_level: number;
  created_at: string;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://localhost:8000/api";

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const token =
    typeof window !== "undefined"
      ? localStorage.getItem("cluecraft_token")
      : null;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) {
        detail = errBody.detail;
      }
    } catch {
      // Ignore JSON parse errors on non-JSON error responses.
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export function getDemoUsers(): Promise<DemoUser[]> {
  return apiRequest<DemoUser[]>("/auth/demo-users");
}

export function listDemoUsers(): Promise<DemoUser[]> {
  return getDemoUsers();
}

export function registerStudent(
  payload: RegisterRequest
): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginStudent(payload: LoginRequest): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getStudentDashboard(
  userId: string
): Promise<StudentDashboardResponse> {
  return apiRequest<StudentDashboardResponse>(
    `/users/${encodeURIComponent(userId)}/dashboard`
  );
}

export function startTestSession(
  payload: StartSessionRequest
): Promise<QuestionResponse> {
  return apiRequest<QuestionResponse>("/tests/sessions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitAnswer(
  payload: SubmitAnswerRequest
): Promise<SubmitAnswerResponse> {
  return apiRequest<SubmitAnswerResponse>("/tests/submit", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getSessionSummary(
  sessionId: string
): Promise<SessionSummaryResponse> {
  return apiRequest<SessionSummaryResponse>(
    `/tests/sessions/${encodeURIComponent(sessionId)}/summary`
  );
}

export function sendTutorMessage(
  payload: TutorChatRequest
): Promise<TutorChatResponse> {
  return apiRequest<TutorChatResponse>("/tutor/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getTutorHistory(
  sessionId: string,
  questionId: string
): Promise<TutorHistoryMessage[]> {
  return apiRequest<TutorHistoryMessage[]>(
    `/tutor/history/${encodeURIComponent(sessionId)}/${encodeURIComponent(
      questionId
    )}`
  );
}

export interface MockExamSavedAnswer {
  student_answer: string;
  is_flagged: boolean;
}

export interface MockExamQuestionItem {
  question_number: number;
  question_id: string;
  subject: Subject;
  grade_level: 6 | 7 | 8;
  topic: string;
  difficulty: number;
  question_type: QuestionType;
  prompt_latex: string;
  choices: ChoiceOption[] | null;
}

export interface MockExamStateResponse {
  session_id: string;
  expires_at: string;
  server_now: string;
  questions: MockExamQuestionItem[];
  saved_answers: Record<string, MockExamSavedAnswer>;
}

export interface MockExamTopicBreakdown {
  topic: string;
  total: number;
  correct: number;
  accuracy: number;
}

export interface MockExamReviewItem {
  question_number: number;
  question_id: string;
  topic: string;
  difficulty: number;
  question_type: QuestionType;
  prompt_latex: string;
  choices: ChoiceOption[] | null;
  student_answer: string;
  correct_answer: string;
  is_correct: boolean;
  is_flagged: boolean;
  solution_steps: string[];
}

export interface MockExamResultResponse {
  session_id: string;
  total_score: number;
  max_score: number;
  answered_count: number;
  blank_count: number;
  time_taken_seconds: number;
  topic_breakdown: MockExamTopicBreakdown[];
  review_items: MockExamReviewItem[];
}

export function startMockExam(userId: string): Promise<MockExamStateResponse> {
  return apiRequest<MockExamStateResponse>("/mock-exam/start", {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
}

export function getMockExamState(
  sessionId: string
): Promise<MockExamStateResponse> {
  return apiRequest<MockExamStateResponse>(
    `/mock-exam/${encodeURIComponent(sessionId)}`
  );
}

export function saveMockExamAnswer(
  sessionId: string,
  payload: {
    question_id: string;
    student_answer?: string | null;
    is_flagged?: boolean | null;
  }
): Promise<MockExamSavedAnswer> {
  return apiRequest<MockExamSavedAnswer>(
    `/mock-exam/${encodeURIComponent(sessionId)}/answer`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export function submitMockExam(
  sessionId: string
): Promise<MockExamResultResponse> {
  return apiRequest<MockExamResultResponse>(
    `/mock-exam/${encodeURIComponent(sessionId)}/submit`,
    {
      method: "POST",
    }
  );
}


export type SubjectStatusLabel =
  | "Strong"
  | "Developing"
  | "Needs Focus"
  | "Not Started";

export type TopicMasteryTier = "Mastered" | "Practicing" | "Priority Focus";

export interface SubjectBreakdownItem {
  subject: Subject;
  attempted_count: number;
  correct_count: number;
  accuracy_pct: number;
  peak_difficulty: number;
  avg_hints_used: number;
  status_label: SubjectStatusLabel;
}

export interface TopicDiagnosticItem {
  subject: Subject;
  topic: string;
  attempted: number;
  correct: number;
  accuracy_pct: number;
  unassisted_correct: number;
  avg_time_seconds: number;
  mastery_tier: TopicMasteryTier;
}

export interface HintDistributionItem {
  hints_used: number;
  label: string;
  count: number;
  correct_count: number;
  accuracy_pct: number;
}

export interface StudentInsightsResponse {
  user_id: string;
  full_name: string;
  grade_level: number;
  total_questions_answered: number;
  overall_accuracy_pct: number;
  unassisted_solve_rate_pct: number;
  avg_time_per_question_seconds: number;
  mock_exam_best_score: number | null;
  subject_breakdown: SubjectBreakdownItem[];
  topic_diagnostics: TopicDiagnosticItem[];
  hint_distribution: HintDistributionItem[];
  recommendations: string[];
}

export function getStudentInsights(
  userId: string
): Promise<StudentInsightsResponse> {
  return apiRequest<StudentInsightsResponse>(
    `/api/users/${encodeURIComponent(userId)}/insights`
  );
}

export function getInsightsCsvExportUrl(userId: string): string {
  const base =
    process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
    "http://localhost:8000";
  return `${base}/api/users/${encodeURIComponent(userId)}/insights/export.csv`;
}


export interface WeakestTopicItem {
  subject: Subject;
  topic: string;
  accuracy_pct: number;
  attempted: number;
}

export interface ReviewQueueResponse {
  missed_questions_count: number;
  missed_by_subject: Record<Subject, number>;
  weakest_topics: WeakestTopicItem[];
}

export function getReviewQueue(userId: string): Promise<ReviewQueueResponse> {
  return apiRequest<ReviewQueueResponse>(
    `/api/users/${encodeURIComponent(userId)}/review-queue`
  );
}


export interface BadgeInfo {
  badge_code: string;
  title: string;
  description: string;
  earned: boolean;
  earned_at: string | null;
}

export interface GamificationUpdate {
  xp_earned: number;
  total_xp: number;
  current_streak: number;
  newly_unlocked_badges: BadgeInfo[];
}

export interface UserGamificationResponse {
  user_id: string;
  total_xp: number;
  level: number;
  xp_into_level: number;
  xp_for_next_level: number;
  current_streak: number;
  longest_streak: number;
  last_active_date: string | null;
  badges: BadgeInfo[];
}

export function getUserGamification(
  userId: string
): Promise<UserGamificationResponse> {
  return apiRequest<UserGamificationResponse>(
    `/api/users/${encodeURIComponent(userId)}/gamification`
  );
}
