import type { FormEvent } from 'react'
import { useEffect, useRef, useState } from 'react'
import type { Components } from 'react-markdown'
import ReactMarkdown from 'react-markdown'
import rehypeKatex from 'rehype-katex'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import 'katex/dist/katex.min.css'
import { AuthForm } from './components/auth/AuthForm'
import {
  createChatSession,
  deleteChatSession,
  getChatSession,
  getCurrentUser,
  listChatSessions,
  logout,
  streamChatInSession,
  updateChatSessionTitle,
  type AuthUser,
  type ChatSession,
} from './lib/api'

type Message = {
  id: string
  role: 'user' | 'assistant'
  text: string
}

function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [inputValue, setInputValue] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [isLoadingSessions, setIsLoadingSessions] = useState(false)
  const [deletingSessionId, setDeletingSessionId] = useState<string | null>(null)
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false)
  const [isAuthLoading, setIsAuthLoading] = useState(true)
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState('')
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const skipNextAutoScrollRef = useRef(false)

  const mapApiMessages = (apiMessages: Array<{ id: string; role: 'user' | 'assistant'; content: string }>) =>
    apiMessages.map((item) => ({
      id: item.id,
      role: item.role,
      text: item.content,
    }))

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    if (skipNextAutoScrollRef.current) {
      skipNextAutoScrollRef.current = false
      return
    }
    scrollToBottom()
  }, [messages])

  const loadSession = async (sessionId: string) => {
    const detail = await getChatSession(sessionId)
    setActiveSessionId(detail.id)
    skipNextAutoScrollRef.current = true
    setMessages(mapApiMessages(detail.messages))
  }

  const loadSessions = async () => {
    setIsLoadingSessions(true)
    try {
      const items = await listChatSessions()
      setSessions(items)

      if (items.length > 0) {
        await loadSession(items[0].id)
      } else {
        setActiveSessionId(null)
        setMessages([])
      }
    } finally {
      setIsLoadingSessions(false)
    }
  }

  useEffect(() => {
    const loadUser = async () => {
      try {
        const user = await getCurrentUser()
        setCurrentUser(user)
        if (user) {
          await loadSessions()
        }
      } catch {
        setCurrentUser(null)
      } finally {
        setIsAuthLoading(false)
      }
    }

    void loadUser()
  }, [])

  const appendAssistantChunk = (id: string, chunk: string) => {
    setMessages((current) =>
      current.map((message) =>
        message.id === id ? { ...message, text: message.text + chunk } : message,
      ),
    )
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const prompt = inputValue.trim()
    if (!prompt || isSending) {
      return
    }

    setError(null)
    setIsSending(true)
    setInputValue('')

    const userMessage: Message = {
      id: `user-${Date.now()}`,
      role: 'user',
      text: prompt,
    }

    const assistantId = `assistant-${Date.now()}`
    const assistantMessage: Message = {
      id: assistantId,
      role: 'assistant',
      text: '',
    }

    setMessages((current) => [...current, userMessage, assistantMessage])

    try {
      let targetSessionId = activeSessionId
      if (!targetSessionId) {
        const created = await createChatSession()
        setSessions((current) => [created, ...current])
        targetSessionId = created.id
        setActiveSessionId(created.id)
      }

      await streamChatInSession(targetSessionId, prompt, (chunk) => {
        appendAssistantChunk(assistantId, chunk)
      })
      const refreshed = await listChatSessions()
      setSessions(refreshed)
    } catch (err) {
      setError('Unable to get a response from the assistant.')
      appendAssistantChunk(assistantId, '\n\n[Stream interrupted]')
    } finally {
      setIsSending(false)
    }
  }

  const handleLogout = async () => {
    try {
      await logout()
      setCurrentUser(null)
      setMessages([])
      setSessions([])
      setActiveSessionId(null)
      setError(null)
    } catch {
      setError('Unable to logout. Try again.')
    }
  }

  const handleCreateNewChat = async () => {
    try {
      const created = await createChatSession()
      setSessions((current) => [created, ...current])
      setActiveSessionId(created.id)
      setMessages([])
      setError(null)
    } catch {
      setError('Unable to create a new chat session.')
    }
  }

  const handleOpenChat = async (sessionId: string) => {
    if (sessionId === activeSessionId) {
      return
    }

    try {
      await loadSession(sessionId)
      setError(null)
    } catch {
      setError('Unable to open the selected chat session.')
    }
  }

  const handleDeleteChat = async (sessionId: string) => {
    if (deletingSessionId === sessionId) {
      return
    }

    try {
      setDeletingSessionId(sessionId)
      await deleteChatSession(sessionId)
      const remaining = sessions.filter((item) => item.id !== sessionId)
      setSessions(remaining)

      if (activeSessionId === sessionId) {
        if (remaining.length > 0) {
          await loadSession(remaining[0].id)
        } else {
          setActiveSessionId(null)
          setMessages([])
        }
      }
    } catch {
      setError('Unable to delete chat session.')
    } finally {
      setDeletingSessionId(null)
    }
  }

  const handleStartEditTitle = (sessionId: string, currentTitle: string) => {
    setEditingSessionId(sessionId)
    setEditingTitle(currentTitle)
  }

  const handleSaveTitle = async () => {
    if (!editingSessionId || !editingTitle.trim()) {
      setEditingSessionId(null)
      setEditingTitle('')
      return
    }

    try {
      const updated = await updateChatSessionTitle(editingSessionId, editingTitle.trim())
      setSessions((prev) =>
        prev.map((s) => (s.id === editingSessionId ? updated : s))
      )
    } catch {
      setError('Unable to update chat title.')
    } finally {
      setEditingSessionId(null)
      setEditingTitle('')
    }
  }

  const handleCancelEdit = () => {
    setEditingSessionId(null)
    setEditingTitle('')
  }

  const markdownComponents: Components = {
    table: ({ children }) => (
      <div className="my-3 overflow-x-auto rounded-xl border border-white/10">
        <table className="w-full border-collapse text-left text-sm">{children}</table>
      </div>
    ),
    thead: ({ children }) => <thead className="bg-white/5">{children}</thead>,
    th: ({ children }) => <th className="border-b border-white/10 px-3 py-2 font-semibold">{children}</th>,
    td: ({ children }) => <td className="border-b border-white/10 px-3 py-2 align-top">{children}</td>,
    pre: ({ children }) => (
      <pre className="my-3 overflow-x-auto rounded-xl bg-slate-950/90 p-3 text-xs leading-6">{children}</pre>
    ),
    code: ({ children, className }) => {
      const isBlockCode = Boolean(className && className.includes('language-'))
      if (isBlockCode) {
        return <code className={className}>{children}</code>
      }

      return <code className="rounded bg-slate-950/80 px-1.5 py-0.5 text-xs text-slate-100">{children}</code>
    },
    blockquote: ({ children }) => (
      <blockquote className="my-3 border-l-4 border-violet-400/70 bg-white/5 px-4 py-2 italic text-slate-200">
        {children}
      </blockquote>
    ),
    a: ({ href, children }) => (
      <a
        href={href}
        target="_blank"
        rel="noreferrer"
        className="font-medium text-sky-300 underline decoration-sky-300/50 underline-offset-2"
      >
        {children}
      </a>
    ),
    hr: () => <hr className="my-4 border-white/15" />,
  }

  if (isAuthLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-violet-950 text-slate-100">
        <div className="mx-auto flex min-h-screen max-w-4xl items-center justify-center px-4">
          <div className="rounded-3xl border border-white/10 bg-white/5 px-8 py-6 text-slate-200 shadow-2xl shadow-black/20">
            Logging you in...
          </div>
        </div>
      </div>
    )
  }

  if (!currentUser) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-violet-950 text-slate-100">
        <div className="mx-auto flex min-h-screen max-w-4xl items-center justify-center px-4">
          <div className="flex flex-col items-center gap-4">
            <AuthForm
              onAuthSuccess={() => {
                void getCurrentUser().then((user) => {
                  setCurrentUser(user)
                  if (user) {
                    void loadSessions()
                  }
                })
              }}
              onAuthError={(err) => setError(err)}
            />
            {error && (
              <div className="w-full max-w-md rounded-lg border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
                {error}
              </div>
            )}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-violet-950 text-slate-100">
      <div className="mx-auto flex min-h-screen max-w-7xl flex-col px-3 py-3 lg:px-5">
        <header className="mb-3 rounded-2xl border border-white/10 bg-slate-900/70 px-4 py-3 shadow-xl shadow-black/20 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-4">
            <h1 className="text-base font-semibold tracking-tight text-white">Amzur AI Chat</h1>
            <div className="flex items-center gap-3">
              <span className="hidden text-xs text-slate-300 sm:inline">{currentUser.email}</span>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex h-9 items-center justify-center rounded-xl border border-white/20 px-3 text-xs font-semibold text-slate-100 transition hover:bg-white/10"
              >
                Logout
              </button>
            </div>
          </div>
        </header>

        <div className={`grid flex-1 gap-3 ${isSidebarCollapsed ? 'lg:grid-cols-[72px_1fr]' : 'lg:grid-cols-[320px_1fr]'}`}>
          <aside className="flex h-[calc(100vh-6.75rem)] flex-col rounded-3xl border border-white/10 bg-slate-900/80 p-3 shadow-inner shadow-black/20">
            <button
              type="button"
              onClick={() => setIsSidebarCollapsed((current) => !current)}
              className="mb-3 inline-flex h-10 w-full items-center justify-center rounded-xl border border-white/15 bg-white/5 text-slate-200 transition hover:bg-white/10"
              aria-label={isSidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              <svg viewBox="0 0 24 24" className={`h-5 w-5 transition-transform ${isSidebarCollapsed ? 'rotate-180' : ''}`} fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M15 6L9 12L15 18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            <button
              type="button"
              onClick={handleCreateNewChat}
              className="mb-4 inline-flex h-11 w-full items-center justify-center rounded-2xl bg-violet-500 px-4 text-sm font-semibold text-white transition hover:bg-violet-400"
            >
              {isSidebarCollapsed ? '+' : '+ New Chat'}
            </button>

            <div className={`space-y-2 overflow-y-auto pr-1 ${isSidebarCollapsed ? 'hidden' : 'block'}`}>
              {isLoadingSessions ? (
                <p className="text-sm text-slate-400">Loading chats...</p>
              ) : null}

              {!isLoadingSessions && sessions.length === 0 ? (
                <p className="text-sm text-slate-400">No chats yet. Start a new conversation.</p>
              ) : null}

              {sessions.map((session) => (
                <div
                  key={session.id}
                  className={`relative overflow-hidden rounded-2xl border px-3 py-3 transition ${
                    activeSessionId === session.id
                      ? 'border-violet-400 bg-violet-500/20'
                      : 'border-white/10 bg-slate-800/70'
                  } ${deletingSessionId === session.id ? 'chat-tile-deleting' : ''}`}
                >
                  <div className="flex items-center justify-between">
                    {editingSessionId === session.id ? (
                      <input
                        type="text"
                        value={editingTitle}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            void handleSaveTitle()
                          } else if (e.key === 'Escape') {
                            handleCancelEdit()
                          }
                        }}
                        onBlur={() => void handleSaveTitle()}
                        className="flex-1 truncate bg-transparent text-sm font-semibold text-slate-100 outline-none"
                        autoFocus
                      />
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleOpenChat(session.id)}
                        className="flex-1 text-left"
                        disabled={deletingSessionId === session.id}
                      >
                        <p className="truncate text-sm font-semibold text-slate-100">
                          {isSidebarCollapsed ? session.title.charAt(0).toUpperCase() : session.title}
                        </p>
                      </button>
                    )}
                    {!isSidebarCollapsed && editingSessionId !== session.id && (
                      <button
                        type="button"
                        onClick={() => handleStartEditTitle(session.id, session.title)}
                        className="ml-2 text-slate-400 hover:text-slate-200"
                        aria-label="Edit title"
                      >
                        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                        </svg>
                      </button>
                    )}
                  </div>
                  {!isSidebarCollapsed ? (
                    <p className="mt-1 truncate text-xs text-slate-400">{session.summary || 'No summary yet'}</p>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => void handleDeleteChat(session.id)}
                    disabled={deletingSessionId === session.id}
                    className="mt-2 text-xs font-semibold text-rose-300 transition hover:text-rose-200 disabled:cursor-not-allowed disabled:opacity-70"
                  >
                    {deletingSessionId === session.id ? 'Deleting...' : isSidebarCollapsed ? 'Del' : 'Delete'}
                  </button>
                </div>
              ))}
            </div>
          </aside>

          <div className="flex min-h-[65vh] max-h-[calc(100vh-6.75rem)] min-w-0 flex-col">
            <section className="flex-1 overflow-hidden rounded-3xl border border-white/10 bg-slate-900/70 p-4 shadow-inner shadow-black/20">
              <div
                className="flex h-full flex-col gap-4 overflow-y-auto pr-2 pt-8 pb-4 text-justify"
                style={{ minHeight: '380px', scrollPaddingTop: '2rem' }}
              >
                {messages.length === 0 ? (
                  <div className="mx-auto mt-24 max-w-xl text-center text-slate-400">
                    {activeSessionId
                      ? 'Send a prompt to continue this chat.'
                      : 'Create a new chat or send a prompt to start one.'}
                  </div>
                ) : null}

                {messages.map((message, index) => (
                  <div
                    key={message.id}
                    className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'} ${index === 0 ? 'mt-2' : ''}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-3xl px-5 py-4 text-sm leading-7 shadow-xl shadow-black/20 transition-all duration-200 ${
                        message.role === 'user'
                          ? 'bg-violet-500 text-white'
                          : 'bg-slate-800 text-slate-100'
                      }`}
                    >
                      {message.role === 'assistant' ? (
                        <div className="prose prose-invert max-w-none overflow-x-auto break-words text-justify prose-p:my-2 prose-li:my-1">
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm, remarkMath]}
                            rehypePlugins={[rehypeKatex]}
                            components={markdownComponents}
                          >
                            {message.text || 'Thinking...'}
                          </ReactMarkdown>
                        </div>
                      ) : (
                        <p className="whitespace-pre-wrap text-justify">{message.text}</p>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            </section>

            <form
              onSubmit={handleSubmit}
              className="sticky bottom-0 mt-4 flex flex-col gap-4 rounded-3xl border border-white/10 bg-slate-950/75 p-5 shadow-2xl shadow-black/20 backdrop-blur-xl sm:flex-row"
            >
              <label htmlFor="prompt" className="sr-only">
                Enter your prompt
              </label>
              <input
                id="prompt"
                value={inputValue}
                onChange={(event) => setInputValue(event.target.value)}
                placeholder="Ask the AI anything..."
                autoComplete="off"
                autoCorrect="off"
                autoCapitalize="off"
                spellCheck={false}
                className="min-h-[56px] flex-1 rounded-3xl border border-white/10 bg-slate-950/90 px-4 text-base text-slate-100 outline-none ring-1 ring-transparent transition focus:border-violet-400 focus:ring-violet-300/20"
                disabled={isSending}
              />
              <button
                type="submit"
                disabled={isSending}
                className="inline-flex h-14 items-center justify-center rounded-3xl bg-violet-500 px-6 text-sm font-semibold text-white shadow-lg shadow-violet-500/20 transition hover:bg-violet-400 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isSending ? 'Streaming...' : 'Send'}
              </button>
            </form>
          </div>
        </div>

        {error ? <p className="mt-2 text-sm text-rose-300">{error}</p> : null}
      </div>
    </div>
  )
}

export default App
