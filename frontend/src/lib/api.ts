const DEFAULT_API_BASE_URL =
  typeof window !== 'undefined'
    ? `${window.location.protocol}//${window.location.hostname}:8000`
    : 'http://localhost:8000'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL

type ApiErrorPayload = {
  detail?: string | { error?: string; message?: string }
  message?: string
}

async function parseErrorMessage(response: Response, fallback: string): Promise<string> {
  const text = await response.text()
  if (!text) {
    return fallback
  }

  try {
    const data = JSON.parse(text) as ApiErrorPayload
    if (typeof data.detail === 'string' && data.detail) {
      return data.detail
    }
    if (typeof data.detail === 'object' && data.detail?.message) {
      return data.detail.message
    }
    if (typeof data.message === 'string' && data.message) {
      return data.message
    }
  } catch {
    // Not JSON; return raw response text.
  }

  return text
}

async function request(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init)
  } catch {
    throw new Error(`Unable to reach backend at ${API_BASE_URL}. Ensure backend is running on port 8000.`)
  }
}

export type AuthUser = {
  id: string
  email: string
  google_id?: string | null
  full_name?: string | null
  picture?: string | null
  created_at: string
}

export type ChatSession = {
  id: string
  title: string
  summary?: string | null
  created_at: string
  updated_at: string
}

export type ChatMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export type ChatSessionDetail = ChatSession & {
  messages: ChatMessage[]
}

export const GOOGLE_LOGIN_URL = `${API_BASE_URL}/api/auth/google/login`

export async function signup(name: string, email: string, password: string): Promise<AuthUser> {
  const response = await request(`${API_BASE_URL}/api/auth/signup`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ name, email, password }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Signup failed'))
  }

  return (await response.json()) as AuthUser
}

export async function login(email: string, password: string): Promise<AuthUser> {
  const response = await request(`${API_BASE_URL}/api/auth/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ email, password }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Login failed'))
  }

  return (await response.json()) as AuthUser
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  const response = await request(`${API_BASE_URL}/api/auth/me`, {
    method: 'GET',
    credentials: 'include',
  })

  if (response.status === 401) {
    return null
  }

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to fetch current user'))
  }

  return (await response.json()) as AuthUser
}

export async function logout(): Promise<void> {
  const response = await request(`${API_BASE_URL}/api/auth/logout`, {
    method: 'POST',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to logout'))
  }
}

export async function streamChat(
  prompt: string,
  onToken: (chunk: string) => void,
): Promise<void> {
  const response = await request(`${API_BASE_URL}/api/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ prompt }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to stream chat response.'))
  }

  if (!response.body) {
    throw new Error('Streaming is not supported by this browser.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()

  while (true) {
    const { value, done } = await reader.read()
    if (done) {
      break
    }

    if (value) {
      const chunk = decoder.decode(value, { stream: true })
      onToken(chunk)
    }
  }

  const tail = decoder.decode()
  if (tail) {
    onToken(tail)
  }
}

export async function listChatSessions(): Promise<ChatSession[]> {
  const response = await request(`${API_BASE_URL}/api/chat/sessions`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to load chat sessions'))
  }

  return (await response.json()) as ChatSession[]
}

export async function createChatSession(initialPrompt?: string): Promise<ChatSession> {
  const response = await request(`${API_BASE_URL}/api/chat/sessions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ initial_prompt: initialPrompt ?? null }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to create chat session'))
  }

  return (await response.json()) as ChatSession
}

export async function getChatSession(sessionId: string): Promise<ChatSessionDetail> {
  const response = await request(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to load chat session'))
  }

  return (await response.json()) as ChatSessionDetail
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  const response = await request(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
    method: 'DELETE',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to delete chat session'))
  }
}

export async function updateChatSessionTitle(sessionId: string, title: string): Promise<ChatSession> {
  const response = await request(`${API_BASE_URL}/api/chat/sessions/${sessionId}/title`, {
    method: 'PUT',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ title }),
  })

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response, 'Failed to update chat session title'))
  }

  return (await response.json()) as ChatSession
}

export async function streamChatInSession(
  sessionId: string,
  prompt: string,
  onToken: (chunk: string) => void,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ prompt }),
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to stream chat response.')
  }

  if (!response.body) {
    throw new Error('Streaming is not supported by this browser.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()

  while (true) {
    const { value, done } = await reader.read()
    if (done) {
      break
    }

    if (value) {
      const chunk = decoder.decode(value, { stream: true })
      onToken(chunk)
    }
  }

  const tail = decoder.decode()
  if (tail) {
    onToken(tail)
  }
}
