const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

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

export async function getCurrentUser(): Promise<AuthUser | null> {
  const response = await fetch(`${API_BASE_URL}/api/auth/me`, {
    method: 'GET',
    credentials: 'include',
  })

  if (response.status === 401) {
    return null
  }

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to fetch current user')
  }

  return (await response.json()) as AuthUser
}

export async function logout(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/auth/logout`, {
    method: 'POST',
    credentials: 'include',
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to logout')
  }
}

export async function streamChat(
  prompt: string,
  onToken: (chunk: string) => void,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/chat`, {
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

export async function listChatSessions(): Promise<ChatSession[]> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to load chat sessions')
  }

  return (await response.json()) as ChatSession[]
}

export async function createChatSession(initialPrompt?: string): Promise<ChatSession> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify({ initial_prompt: initialPrompt ?? null }),
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to create chat session')
  }

  return (await response.json()) as ChatSession
}

export async function getChatSession(sessionId: string): Promise<ChatSessionDetail> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to load chat session')
  }

  return (await response.json()) as ChatSessionDetail
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
    method: 'DELETE',
    credentials: 'include',
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to delete chat session')
  }
}

export async function updateChatSessionTitle(sessionId: string, title: string): Promise<ChatSession> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}/title`, {
    method: 'PUT',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ title }),
  })

  if (!response.ok) {
    const text = await response.text()
    throw new Error(text || 'Failed to update chat session title')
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
