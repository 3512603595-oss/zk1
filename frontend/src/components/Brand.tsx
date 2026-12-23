export function Brand({ subtitle }: { subtitle?: string }) {
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="flex items-center gap-2">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
          <rect width="36" height="36" rx="10" fill="#4d6bfe" />
          <path
            d="M9 20.5c2.2-5.6 7.1-9 12.5-9 3.6 0 6.3 1.6 7.5 4.1-1.8-.9-3.9-1.1-6-.5-3.9 1.1-6.9 3.8-9.2 7.3l-2 3.1c-1.3-1.4-2.3-3.1-2.8-5z"
            fill="white"
            opacity="0.95"
          />
          <circle cx="23.5" cy="15.2" r="1.2" fill="#4d6bfe" />
        </svg>
        <span className="text-2xl font-semibold tracking-tight text-gray-900">deepseek</span>
      </div>
      {subtitle && <p className="text-sm text-gray-500">{subtitle}</p>}
    </div>
  );
}
