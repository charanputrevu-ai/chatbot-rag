import type { FormEvent } from 'react'
import { useState } from 'react'
import { GOOGLE_LOGIN_URL, login, signup } from '../../lib/api'

type AuthFormProps = {
  onAuthSuccess: () => void
  onAuthError: (error: string) => void
}

type Tab = 'signin' | 'signup'

export function AuthForm({ onAuthSuccess, onAuthError }: AuthFormProps) {
  const [activeTab, setActiveTab] = useState<Tab>('signin')
  const [isLoading, setIsLoading] = useState(false)
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({})

  // Sign In form state
  const [signInEmail, setSignInEmail] = useState('')
  const [signInPassword, setSignInPassword] = useState('')

  // Sign Up form state
  const [signUpName, setSignUpName] = useState('')
  const [signUpEmail, setSignUpEmail] = useState('')
  const [signUpPassword, setSignUpPassword] = useState('')
  const [signUpConfirmPassword, setSignUpConfirmPassword] = useState('')

  const validateEmail = (email: string): boolean => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
    return emailRegex.test(email)
  }

  const validateSignIn = (): boolean => {
    const errors: Record<string, string> = {}

    if (!signInEmail.trim()) {
      errors.email = 'Email is required'
    } else if (!validateEmail(signInEmail)) {
      errors.email = 'Please enter a valid email'
    }

    if (!signInPassword) {
      errors.password = 'Password is required'
    } else if (signInPassword.length < 6) {
      errors.password = 'Password must be at least 6 characters'
    }

    setValidationErrors(errors)
    return Object.keys(errors).length === 0
  }

  const validateSignUp = (): boolean => {
    const errors: Record<string, string> = {}

    if (!signUpName.trim()) {
      errors.name = 'Name is required'
    }

    if (!signUpEmail.trim()) {
      errors.email = 'Email is required'
    } else if (!validateEmail(signUpEmail)) {
      errors.email = 'Please enter a valid email'
    } else if (!signUpEmail.toLowerCase().endsWith('@amzur.com')) {
      errors.email = 'Only @amzur.com emails are allowed'
    }

    if (!signUpPassword) {
      errors.password = 'Password is required'
    } else if (signUpPassword.length < 6) {
      errors.password = 'Password must be at least 6 characters'
    }

    if (!signUpConfirmPassword) {
      errors.confirmPassword = 'Please confirm your password'
    } else if (signUpPassword !== signUpConfirmPassword) {
      errors.confirmPassword = 'Passwords do not match'
    }

    setValidationErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSignIn = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()

    if (!validateSignIn()) {
      return
    }

    setIsLoading(true)
    try {
      await login(signInEmail, signInPassword)
      onAuthSuccess()
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Sign in failed. Please try again.'
      onAuthError(message)
    } finally {
      setIsLoading(false)
    }
  }

  const handleSignUp = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()

    if (!validateSignUp()) {
      return
    }

    setIsLoading(true)
    try {
      await signup(signUpName, signUpEmail, signUpPassword)
      onAuthSuccess()
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Sign up failed. Please try again.'
      onAuthError(message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="w-full max-w-md rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl shadow-black/20 backdrop-blur-xl">
      <h1 className="text-3xl font-semibold tracking-tight text-white">Amzur AI Chat</h1>
      <p className="mt-3 text-sm leading-6 text-slate-300">
        {activeTab === 'signin'
          ? 'Sign in with your email or Google account.'
          : 'Create an account with your @amzur.com email.'}
      </p>

      {/* Tabs */}
      <div className="mt-6 flex gap-2 border-b border-white/10">
        <button
          type="button"
          onClick={() => {
            setActiveTab('signin')
            setValidationErrors({})
          }}
          className={`flex-1 pb-3 text-sm font-semibold transition ${
            activeTab === 'signin'
              ? 'border-b-2 border-violet-400 text-violet-300'
              : 'text-slate-400 hover:text-slate-300'
          }`}
        >
          Sign In
        </button>
        <button
          type="button"
          onClick={() => {
            setActiveTab('signup')
            setValidationErrors({})
          }}
          className={`flex-1 pb-3 text-sm font-semibold transition ${
            activeTab === 'signup'
              ? 'border-b-2 border-violet-400 text-violet-300'
              : 'text-slate-400 hover:text-slate-300'
          }`}
        >
          Sign Up
        </button>
      </div>

      {/* Sign In Form */}
      {activeTab === 'signin' && (
        <form onSubmit={handleSignIn} className="mt-6 space-y-4">
          <div>
            <label htmlFor="signin-email" className="block text-sm font-medium text-slate-300">
              Email
            </label>
            <input
              id="signin-email"
              type="email"
              value={signInEmail}
              onChange={(e) => {
                setSignInEmail(e.target.value)
                if (validationErrors.email) {
                  setValidationErrors((prev) => ({ ...prev, email: '' }))
                }
              }}
              placeholder="you@amzur.com"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.email && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.email}</p>
            )}
          </div>

          <div>
            <label htmlFor="signin-password" className="block text-sm font-medium text-slate-300">
              Password
            </label>
            <input
              id="signin-password"
              type="password"
              value={signInPassword}
              onChange={(e) => {
                setSignInPassword(e.target.value)
                if (validationErrors.password) {
                  setValidationErrors((prev) => ({ ...prev, password: '' }))
                }
              }}
              placeholder="••••••••"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.password && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.password}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full rounded-lg bg-violet-500 py-2 font-semibold text-white transition hover:bg-violet-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLoading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
      )}

      {/* Sign Up Form */}
      {activeTab === 'signup' && (
        <form onSubmit={handleSignUp} className="mt-6 space-y-4">
          <div>
            <label htmlFor="signup-name" className="block text-sm font-medium text-slate-300">
              Full Name
            </label>
            <input
              id="signup-name"
              type="text"
              value={signUpName}
              onChange={(e) => {
                setSignUpName(e.target.value)
                if (validationErrors.name) {
                  setValidationErrors((prev) => ({ ...prev, name: '' }))
                }
              }}
              placeholder="John Doe"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.name && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.name}</p>
            )}
          </div>

          <div>
            <label htmlFor="signup-email" className="block text-sm font-medium text-slate-300">
              Email
            </label>
            <input
              id="signup-email"
              type="email"
              value={signUpEmail}
              onChange={(e) => {
                setSignUpEmail(e.target.value)
                if (validationErrors.email) {
                  setValidationErrors((prev) => ({ ...prev, email: '' }))
                }
              }}
              placeholder="you@amzur.com"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.email && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.email}</p>
            )}
          </div>

          <div>
            <label htmlFor="signup-password" className="block text-sm font-medium text-slate-300">
              Password
            </label>
            <input
              id="signup-password"
              type="password"
              value={signUpPassword}
              onChange={(e) => {
                setSignUpPassword(e.target.value)
                if (validationErrors.password) {
                  setValidationErrors((prev) => ({ ...prev, password: '' }))
                }
              }}
              placeholder="••••••••"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.password && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.password}</p>
            )}
          </div>

          <div>
            <label htmlFor="signup-confirm" className="block text-sm font-medium text-slate-300">
              Confirm Password
            </label>
            <input
              id="signup-confirm"
              type="password"
              value={signUpConfirmPassword}
              onChange={(e) => {
                setSignUpConfirmPassword(e.target.value)
                if (validationErrors.confirmPassword) {
                  setValidationErrors((prev) => ({ ...prev, confirmPassword: '' }))
                }
              }}
              placeholder="••••••••"
              className="mt-2 w-full rounded-lg border border-white/20 bg-slate-950/90 px-4 py-2 text-slate-100 placeholder-slate-500 outline-none transition focus:border-violet-400 focus:ring-1 focus:ring-violet-300/20"
              disabled={isLoading}
            />
            {validationErrors.confirmPassword && (
              <p className="mt-1 text-xs text-rose-400">{validationErrors.confirmPassword}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full rounded-lg bg-violet-500 py-2 font-semibold text-white transition hover:bg-violet-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLoading ? 'Creating account...' : 'Sign Up'}
          </button>
        </form>
      )}

      {/* Google Sign In Button */}
      <div className="mt-6">
        <div className="relative mb-4 flex items-center">
          <div className="flex-1 border-t border-white/10" />
          <span className="px-3 text-xs text-slate-400">or</span>
          <div className="flex-1 border-t border-white/10" />
        </div>
        <a
          href={GOOGLE_LOGIN_URL}
          className="inline-flex h-11 w-full items-center justify-center rounded-lg bg-white px-4 text-sm font-semibold text-slate-900 transition hover:bg-slate-100"
        >
          Continue with Google
        </a>
      </div>
    </div>
  )
}
