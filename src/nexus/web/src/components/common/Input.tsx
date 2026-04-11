import type { InputHTMLAttributes } from 'react'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
}

export function Input({ label, className = '', ...props }: InputProps) {
  return (
    <div className="flex flex-col gap-1.5">
      {label && <label className="text-xs text-gray-400 uppercase">{label}</label>}
      <input
        className={`px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500 transition-colors ${className}`}
        {...props}
      />
    </div>
  )
}
